// =====================================================================
//  PilzBot – ESP32-S3 "Körper"-Firmware
//  Licht, Touch, Bewegung, Augen, Sensoren, Akku und Strom für den Pi 5.
//  Passt zur Platine PilzBot.kicad_pcb (Pinbelegung siehe unten).
// =====================================================================
#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include <ESP32Servo.h>
#include <Adafruit_LIS3DH.h>
#include <Arduino_GFX_Library.h>
#include <ArduinoJson.h>
#include "driver/gpio.h"
#include "esp_sleep.h"

// ---------------- Pinbelegung (aus dem Schaltplan) -------------------
constexpr int PIN_TOUCH1      = 1;   // Hut-Elektrode 1 (Kopf)
constexpr int PIN_TOUCH2      = 2;   // Hut-Elektrode 2 (links)
constexpr int PIN_TOUCH3      = 4;   // Hut-Elektrode 3 (rechts)
constexpr int PIN_VBAT        = 5;   // Akku-Teiler 1M/330k
constexpr int PIN_CHG_STAT    = 6;   // BQ25886 STAT (low = lädt)
constexpr int PIN_CHG_PG      = 7;   // BQ25886 /PG  (low = Netzteil ok)
constexpr int PIN_SDA         = 8;
constexpr int PIN_SCL         = 9;
constexpr int PIN_IMU_INT     = 10;
constexpr int PIN_LCD_MOSI    = 11;
constexpr int PIN_LCD_SCK     = 12;
constexpr int PIN_LCD_DC      = 13;
constexpr int PIN_LCD_RST     = 14;
constexpr int PIN_LCD_CS_L    = 15;
constexpr int PIN_LCD_CS_R    = 16;
constexpr int PIN_RADAR_TX    = 17;  // ESP TX -> LD2410 RX
constexpr int PIN_RADAR_RX    = 18;  // ESP RX <- LD2410 TX
constexpr int PIN_LCD_BL      = 21;
constexpr int PIN_LED_DIN     = 38;  // -> 74AHCT1G125 -> LED-Ring
constexpr int PIN_SERVO_NOD   = 39;
constexpr int PIN_SERVO_TILT  = 40;  // im Gehäuse: Drehen (Pan) des Hutes
constexpr int PIN_PI_OFF      = 41;  // HIGH = Pi-Spannung AUS (über Q3)
constexpr int PIN_PI_SHUTREQ  = 42;  // LOW  = Pi soll herunterfahren (gpio-shutdown, GPIO27)
constexpr int PIN_PI_POWEROFF = 47;  // HIGH = Pi ist heruntergefahren (gpio-poweroff, GPIO26)
constexpr int PIN_RADAR_OUT   = 48;  // HIGH = jemand ist da
constexpr int PIN_BUTTON      = 0;   // Boot/Wake-Taster

constexpr int   LED_COUNT        = 24;     // Anzahl LEDs im Hut-Ring (anpassen!)
constexpr float VBAT_DIVIDER     = (1000.0f + 330.0f) / 330.0f;
constexpr float VBAT_PI_CUTOFF   = 6.4f;   // darunter Pi sauber herunterfahren (3,2 V/Zelle)
constexpr float VBAT_SLEEP       = 6.1f;   // darunter alles schlafen legen
constexpr uint32_t PI_IDLE_OFF_MS = 30UL * 60UL * 1000UL;  // 30 min niemand da -> Pi aus
constexpr uint32_t SLEEP_AFTER_MS = 45UL * 60UL * 1000UL;  // 45 min niemand da -> Deep-Sleep

// ---------------- Objekte --------------------------------------------
Adafruit_NeoPixel ring(LED_COUNT, PIN_LED_DIN, NEO_GRB + NEO_KHZ800);
Servo servoNod, servoTilt;
Adafruit_LIS3DH imu;
Arduino_DataBus *lcdBus = new Arduino_ESP32SPI(PIN_LCD_DC, GFX_NOT_DEFINED, PIN_LCD_SCK, PIN_LCD_MOSI, GFX_NOT_DEFINED);
Arduino_GFX *lcd = new Arduino_GC9A01(lcdBus, PIN_LCD_RST, 0, true);
HardwareSerial &PiSerial = Serial0;     // UART0 (GPIO43/44) <-> Raspberry Pi GPIO14/15
HardwareSerial RadarSerial(1);

// ---------------- Zustand ("VIBE") -----------------------------------
// Vitalität, Interaktion, Bindung, Emotion – steuern Tempo/Helligkeit der Reaktionen
struct Vibe { float vitality = 0.6, interaction = 0.3, bonding = 0.5, emotion = 0.5; } vibe;

enum class Mood  { Calm, Happy, Sleepy, Listening, Thinking, Talking, Sad };
enum class Scene { None, Rain, Forest, Campfire, Sunrise, Stars };
Mood  mood  = Mood::Calm;
Scene scene = Scene::None;

enum class PiState { Off, Booting, On, ShuttingDown };
PiState piState = PiState::Off;
uint32_t piStateSince = 0;

uint32_t lastPresenceMs = 0, lastTouchMs = 0, lastStatusMs = 0, lastEyeMs = 0;
uint16_t touchBase[3];
bool touchDown[3] = {false, false, false};
float lookX = 0, lookY = 0, lookTargetX = 0, lookTargetY = 0;
bool imuOk = false, lightOk = false;

// ---------------- Hilfsfunktionen ------------------------------------
float readBattery() {
  uint32_t mv = 0;
  for (int i = 0; i < 8; i++) mv += analogReadMilliVolts(PIN_VBAT);
  return (mv / 8.0f) / 1000.0f * VBAT_DIVIDER;
}
bool isCharging()  { return digitalRead(PIN_CHG_STAT) == LOW; }
bool hasCharger()  { return digitalRead(PIN_CHG_PG) == LOW; }
bool presence()    { return digitalRead(PIN_RADAR_OUT) == HIGH; }

void sendEvent(const char *ev, JsonDocument *extra = nullptr) {
  if (piState != PiState::On && piState != PiState::Booting) return;  // Pi nicht über TX rückspeisen
  JsonDocument doc;
  if (extra) doc.set(*extra);
  doc["ev"] = ev;
  serializeJson(doc, PiSerial);
  PiSerial.print('\n');
}

// LTR-303ALS (0x29) – sehr einfacher Treiber
bool ltrBegin() {
  Wire.beginTransmission(0x29); Wire.write(0x80); Wire.write(0x01);   // ALS aktiv, Gain 1x
  return Wire.endTransmission() == 0;
}
float ltrLux() {
  Wire.beginTransmission(0x29); Wire.write(0x88);
  if (Wire.endTransmission(false) != 0) return -1;
  Wire.requestFrom(0x29, 4);
  if (Wire.available() < 4) return -1;
  uint16_t ch1 = Wire.read() | (Wire.read() << 8);
  uint16_t ch0 = Wire.read() | (Wire.read() << 8);
  if (ch0 + ch1 == 0) return 0;
  float ratio = (float)ch1 / (ch0 + ch1);
  if (ratio < 0.45f) return 1.7743f * ch0 + 1.1059f * ch1;
  if (ratio < 0.64f) return 4.2785f * ch0 - 1.9548f * ch1;
  if (ratio < 0.85f) return 0.5926f * ch0 + 0.1185f * ch1;
  return 0;
}

// ---------------- Augen (2x GC9A01, gemeinsamer Bus) -----------------
void selectEye(int which) {   // 0=links, 1=rechts, 2=beide
  digitalWrite(PIN_LCD_CS_L, (which == 0 || which == 2) ? LOW : HIGH);
  digitalWrite(PIN_LCD_CS_R, (which == 1 || which == 2) ? LOW : HIGH);
}
uint16_t moodColor() {
  switch (mood) {
    case Mood::Happy:     return lcd->color565(255, 200, 80);
    case Mood::Sleepy:    return lcd->color565(90, 90, 160);
    case Mood::Listening: return lcd->color565(80, 200, 255);
    case Mood::Thinking:  return lcd->color565(180, 120, 255);
    case Mood::Talking:   return lcd->color565(120, 255, 160);
    case Mood::Sad:       return lcd->color565(80, 120, 200);
    default:              return lcd->color565(200, 230, 255);
  }
}
void drawEye(int which, float openness) {
  const int cx = 120 + (int)(lookX * 35), cy = 120 + (int)(lookY * 25);
  static uint32_t lastKey[2] = {0, 0};
  uint32_t key = (cx << 20) ^ (cy << 10) ^ ((int)(openness * 100) << 3) ^ (int)mood;
  if (which >= 0 && which < 2) { if (lastKey[which] == key) return; lastKey[which] = key; }   // nur neu zeichnen, wenn sich etwas ändert
  selectEye(which);
  lcd->fillScreen(BLACK);
  int r = 70;
  lcd->fillCircle(cx, cy, r, moodColor());
  lcd->fillCircle(cx, cy, 30, BLACK);
  lcd->fillCircle(cx - 12, cy - 14, 9, WHITE);                       // Glanzpunkt
  int lid = (int)((1.0f - openness) * 240);
  if (lid > 0) lcd->fillRect(0, 0, 240, lid / 2, BLACK);             // Oberlid
  if (lid > 0) lcd->fillRect(0, 240 - lid / 2, 240, lid / 2, BLACK); // Unterlid
  if (mood == Mood::Happy) lcd->fillRect(0, 170, 240, 70, BLACK);   // "Lächel-Augen"
  selectEye(-1);
}
void updateEyes(uint32_t now) {
  static uint32_t nextBlink = 3000; static int blinkPhase = 0;
  lookX += (lookTargetX - lookX) * 0.2f; lookY += (lookTargetY - lookY) * 0.2f;
  float open = (mood == Mood::Sleepy) ? 0.35f : 1.0f;
  if (now > nextBlink) { blinkPhase++; }
  if (blinkPhase == 1) open = 0.1f;
  if (blinkPhase >= 2) { blinkPhase = 0; nextBlink = now + random(2500, 6500); }
  if (piState == PiState::Off && !presence()) open = 0.0f;           // schläft
  drawEye(0, open); drawEye(1, open);
}

// ---------------- Bewegung -------------------------------------------
float nodPos = 90, tiltPos = 90, nodTarget = 90, tiltTarget = 90;
// Mechanische Grenzen des Pilz-Gehäuses (cad/): Nicken max. ±12°, Drehen max. ±30° (Kabel im Hals)
constexpr float NOD_MIN = 78, NOD_MAX = 102, TURN_MIN = 60, TURN_MAX = 120;
void moveTo(float nod, float tilt) { nodTarget = constrain(nod, NOD_MIN, NOD_MAX); tiltTarget = constrain(tilt, TURN_MIN, TURN_MAX); }
void updateServos() {
  float speed = 0.03f + 0.07f * vibe.vitality;
  nodPos += (nodTarget - nodPos) * speed; tiltPos += (tiltTarget - tiltPos) * speed;
  servoNod.write((int)nodPos); servoTilt.write((int)tiltPos);
}
void nod() { moveTo(101, tiltTarget); delay(250); moveTo(82, tiltTarget); delay(250); moveTo(90, tiltTarget); }

// ---------------- Licht / Naturszenen --------------------------------
uint8_t brightnessFromLux(float lux) {
  if (lux < 0) return 80;
  return (uint8_t)constrain(15 + lux * 0.6f, 15, 160);
}
void updateLight(uint32_t now, float lux) {
  uint8_t maxB = brightnessFromLux(lux) * (0.5f + 0.5f * vibe.vitality);
  float t = now / 1000.0f;
  for (int i = 0; i < LED_COUNT; i++) {
    float r = 0, g = 0, b = 0, p = (float)i / LED_COUNT;
    switch (scene) {
      case Scene::Rain: {      // kühles Blau mit fallenden "Tropfen"
        float drop = fmodf(t * 1.7f + p * 5.3f, 1.0f);
        r = 20; g = 60; b = 160 + 95 * (drop > 0.92f); break; }
      case Scene::Forest: {    // ruhiges Grün, das atmet
        float br = 0.6f + 0.4f * sinf(t * 0.6f + p * 6.28f);
        r = 30 * br; g = 180 * br; b = 60 * br; break; }
      case Scene::Campfire: {  // flackerndes Orange
        float f = 0.6f + 0.4f * ((esp_random() & 0xFF) / 255.0f);
        r = 255 * f; g = 90 * f; b = 10; break; }
      case Scene::Sunrise: {   // langsam wärmer und heller
        float k = fminf(1.0f, fmodf(t / 120.0f, 1.0f));
        r = 255 * k; g = 140 * k; b = 40 + 60 * (1 - k); break; }
      case Scene::Stars: {     // dunkles Blau, einzelne Funkel-LEDs
        bool tw = ((esp_random() & 0x3F) == 0);
        r = tw ? 200 : 5; g = tw ? 200 : 5; b = tw ? 255 : 40; break; }
      default: {               // Stimmungsfarbe, sanftes Atmen
        float br = 0.55f + 0.45f * sinf(t * (0.5f + vibe.emotion));
        uint16_t c = moodColor();
        r = ((c >> 11) & 0x1F) * 8 * br; g = ((c >> 5) & 0x3F) * 4 * br; b = (c & 0x1F) * 8 * br; }
    }
    ring.setPixelColor(i, ring.Color(r * maxB / 255, g * maxB / 255, b * maxB / 255));
  }
  ring.show();
}

// ---------------- Pi-Stromversorgung ---------------------------------
void piPower(bool on) {
  gpio_hold_dis((gpio_num_t)PIN_PI_OFF);
  digitalWrite(PIN_PI_OFF, on ? LOW : HIGH);
  if (on) {
    pinMode(PIN_PI_SHUTREQ, OUTPUT); digitalWrite(PIN_PI_SHUTREQ, HIGH);
    PiSerial.begin(115200, SERIAL_8N1, 44, 43);
    piState = PiState::Booting;
  } else {
    PiSerial.end();                                    // TX hochohmig -> keine Rückspeisung
    pinMode(43, INPUT); pinMode(PIN_PI_SHUTREQ, INPUT);
    piState = PiState::Off;
  }
  piStateSince = millis();
}
void requestPiShutdown() {
  if (piState != PiState::On && piState != PiState::Booting) return;
  pinMode(PIN_PI_SHUTREQ, OUTPUT); digitalWrite(PIN_PI_SHUTREQ, LOW);   // "Taste" gedrückt halten
  piState = PiState::ShuttingDown; piStateSince = millis();
}
void updatePi(uint32_t now) {
  switch (piState) {
    case PiState::Booting:
      if (now - piStateSince > 90000) piState = PiState::On;  // Fallback, falls kein "hello" kommt
      break;
    case PiState::ShuttingDown:
      if (now - piStateSince > 1500) digitalWrite(PIN_PI_SHUTREQ, HIGH);
      // Pi meldet "fertig" über gpio-poweroff (HIGH) – oder spätestens nach 60 s abschalten
      if (digitalRead(PIN_PI_POWEROFF) == HIGH && now - piStateSince > 3000) { delay(2000); piPower(false); }
      else if (now - piStateSince > 60000) piPower(false);
      break;
    default: break;
  }
}

// ---------------- Befehle vom Pi -------------------------------------
Mood parseMood(const char *s) {
  if (!strcmp(s, "happy")) return Mood::Happy;   if (!strcmp(s, "sleepy")) return Mood::Sleepy;
  if (!strcmp(s, "listening")) return Mood::Listening; if (!strcmp(s, "thinking")) return Mood::Thinking;
  if (!strcmp(s, "talking")) return Mood::Talking; if (!strcmp(s, "sad")) return Mood::Sad;
  return Mood::Calm;
}
Scene parseScene(const char *s) {
  if (!strcmp(s, "rain")) return Scene::Rain;   if (!strcmp(s, "forest")) return Scene::Forest;
  if (!strcmp(s, "campfire")) return Scene::Campfire; if (!strcmp(s, "sunrise")) return Scene::Sunrise;
  if (!strcmp(s, "stars")) return Scene::Stars;
  return Scene::None;
}
void handlePiLine(const String &line) {
  JsonDocument doc;
  if (deserializeJson(doc, line)) return;
  const char *cmd = doc["cmd"] | "";
  if (!strcmp(cmd, "hello"))      { piState = PiState::On; }
  else if (!strcmp(cmd, "mood"))  { mood = parseMood(doc["v"] | "calm"); }
  else if (!strcmp(cmd, "scene")) { scene = parseScene(doc["v"] | "off"); }
  else if (!strcmp(cmd, "look"))  { lookTargetX = doc["x"] | 0.0f; lookTargetY = doc["y"] | 0.0f;
                                    moveTo(90 + 20 * lookTargetY, 90 + 25 * lookTargetX); }
  else if (!strcmp(cmd, "nod"))   { nod(); }
  else if (!strcmp(cmd, "vibe"))  { vibe.emotion = doc["emotion"] | vibe.emotion; }
  else if (!strcmp(cmd, "poweroff")) { requestPiShutdown(); }
}

// ---------------- Touch ----------------------------------------------
const int touchPins[3] = {PIN_TOUCH1, PIN_TOUCH2, PIN_TOUCH3};
void calibrateTouch() {
  for (int k = 0; k < 3; k++) { uint32_t s = 0; for (int i = 0; i < 16; i++) { s += touchRead(touchPins[k]); delay(5); } touchBase[k] = s / 16; }
}
void updateTouch(uint32_t now) {
  for (int k = 0; k < 3; k++) {
    uint32_t v = touchRead(touchPins[k]);
    bool on  = v > touchBase[k] * 1.12f;
    bool off = v < touchBase[k] * 1.06f;
    if (on && !touchDown[k]) {
      touchDown[k] = true; lastTouchMs = now; lastPresenceMs = now;
      vibe.interaction = fminf(1, vibe.interaction + 0.15f);
      vibe.bonding     = fminf(1, vibe.bonding + 0.02f);
      if (piState == PiState::Off) piPower(true);          // Berührung weckt das "Gehirn"
      if (scene == Scene::None && k == 0) scene = Scene::Forest;   // Kopf streicheln -> Naturszene
      JsonDocument e; e["zone"] = k + 1; sendEvent("touch", &e);
      mood = Mood::Happy;
    } else if (off && touchDown[k]) {
      touchDown[k] = false;
      JsonDocument e; e["zone"] = k + 1; e["ms"] = now - lastTouchMs; sendEvent("release", &e);
    }
    if (!touchDown[k]) touchBase[k] = touchBase[k] * 0.999f + v * 0.001f;   // langsame Drift-Nachführung
  }
}

// ---------------- Deep-Sleep -----------------------------------------
void goToSleep() {
  ring.clear(); ring.show();
  digitalWrite(PIN_LCD_BL, LOW);
  piPower(false);
  gpio_hold_en((gpio_num_t)PIN_PI_OFF);      // Pi bleibt im Schlaf aus
  gpio_deep_sleep_hold_en();
  touchSleepWakeUpEnable(PIN_TOUCH1, touchBase[0] * 1.12f);
  esp_sleep_enable_touchpad_wakeup();
  esp_sleep_enable_ext0_wakeup((gpio_num_t)PIN_BUTTON, 0);
  esp_deep_sleep_start();
}

// =====================================================================
void setup() {
  Serial.begin(115200);                                  // USB-CDC (Debug)
  // WICHTIG: Bei einem ESP-Reset (z. B. wenn der Pi den ESP neu flasht) läuft der Pi weiter,
  // weil R39 das Gate von Q3 nach GND zieht. Darum hier NICHT ausschalten, sondern LOW (= Pi an) ausgeben.
  gpio_hold_dis((gpio_num_t)PIN_PI_OFF);
  pinMode(PIN_PI_OFF, OUTPUT); digitalWrite(PIN_PI_OFF, LOW);
  pinMode(PIN_PI_SHUTREQ, INPUT);
  pinMode(PIN_PI_POWEROFF, INPUT);
  pinMode(PIN_CHG_STAT, INPUT); pinMode(PIN_CHG_PG, INPUT);
  pinMode(PIN_RADAR_OUT, INPUT); pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_IMU_INT, INPUT);
  pinMode(PIN_LCD_CS_L, OUTPUT); pinMode(PIN_LCD_CS_R, OUTPUT);
  pinMode(PIN_LCD_BL, OUTPUT); digitalWrite(PIN_LCD_BL, HIGH);
  analogSetPinAttenuation(PIN_VBAT, ADC_11db);

  ring.begin(); ring.clear(); ring.show();
  ESP32PWM::allocateTimer(0);
  servoNod.setPeriodHertz(50);  servoNod.attach(PIN_SERVO_NOD, 500, 2400);
  servoTilt.setPeriodHertz(50); servoTilt.attach(PIN_SERVO_TILT, 500, 2400);

  Wire.begin(PIN_SDA, PIN_SCL, 400000);
  imuOk = imu.begin(0x18);
  if (imuOk) { imu.setRange(LIS3DH_RANGE_4_G); imu.setClick(1, 60); }   // Antippen erkennen
  lightOk = ltrBegin();

  selectEye(2); lcd->begin(); lcd->fillScreen(BLACK); selectEye(-1);
  RadarSerial.begin(256000, SERIAL_8N1, PIN_RADAR_RX, PIN_RADAR_TX);
  calibrateTouch();

  float vb = readBattery();
  piPower(true);                                         // Gehirn läuft (oder läuft schon weiter)
  if (vb < VBAT_PI_CUTOFF && !hasCharger()) requestPiShutdown();   // Akku zu leer -> sauber herunterfahren
  lastPresenceMs = millis();
  Serial.printf("PilzBot gestartet. Akku %.2f V, IMU %d, Licht %d\n", vb, imuOk, lightOk);
}

void loop() {
  uint32_t now = millis();
  static float lux = -1; static uint32_t lastLux = 0, lastLight = 0, lastServo = 0;

  // Befehle vom Pi
  while (PiSerial.available()) {
    static String line;
    char c = PiSerial.read();
    if (c == '\n') { handlePiLine(line); line = ""; } else if (line.length() < 512) line += c;
  }

  updateTouch(now);

  // Anwesenheit (mmWave)
  static bool wasPresent = false;
  bool p = presence();
  if (p) lastPresenceMs = now;
  if (p != wasPresent) {
    wasPresent = p;
    JsonDocument e; e["v"] = p; sendEvent("presence", &e);
    if (p && piState == PiState::Off && (readBattery() > VBAT_PI_CUTOFF || hasCharger())) piPower(true);
  }

  // Bewegungssensor: Hochheben / Antippen
  static uint32_t lastImu = 0;
  if (imuOk && now - lastImu > 50) {
    lastImu = now;
    sensors_event_t ev; imu.getEvent(&ev);
    float a = sqrtf(ev.acceleration.x * ev.acceleration.x + ev.acceleration.y * ev.acceleration.y + ev.acceleration.z * ev.acceleration.z);
    static uint32_t lastPick = 0;
    if (fabsf(a - 9.81f) > 4.0f && now - lastPick > 2000) { lastPick = now; sendEvent("pickup"); mood = Mood::Happy; lastPresenceMs = now; }
    uint8_t click = imu.getClick();
    if (click & 0x30) { sendEvent("tap"); vibe.interaction = fminf(1, vibe.interaction + 0.1f); }
  }

  if (lightOk && now - lastLux > 1000) { lastLux = now; lux = ltrLux(); }
  if (now - lastLight > 30)  { lastLight = now; updateLight(now, lux); }
  if (now - lastServo > 20)  { lastServo = now; updateServos(); }
  if (now - lastEyeMs > 80)  { lastEyeMs = now; updateEyes(now); }

  // Gelegentlich von selbst "aufmerksam" werden (kleine Kopfbewegung)
  static uint32_t nextIdleMove = 10000;
  if (now > nextIdleMove && piState != PiState::Off) {
    nextIdleMove = now + random(8000, 25000);
    lookTargetX = random(-60, 61) / 100.0f; lookTargetY = random(-30, 31) / 100.0f;
    moveTo(90 + 15 * lookTargetY, 90 + 20 * lookTargetX);
  }

  // VIBE langsam zur Ruhe kommen lassen
  static uint32_t lastVibe = 0;
  if (now - lastVibe > 5000) {
    lastVibe = now;
    vibe.interaction *= 0.97f;
    vibe.vitality = 0.3f + 0.4f * vibe.interaction + 0.3f * (lux > 50 ? 1 : 0);
    if (mood == Mood::Happy && now - lastTouchMs > 15000) mood = Mood::Calm;
  }

  // Status an den Pi
  if (now - lastStatusMs > 10000) {
    lastStatusMs = now;
    JsonDocument e; e["vbat"] = readBattery(); e["chg"] = isCharging(); e["pg"] = hasCharger(); e["lux"] = lux;
    sendEvent("status", &e);
  }

  // Strom-Management
  updatePi(now);
  float vb = readBattery();
  bool onCharger = hasCharger();
  if (!onCharger && vb < VBAT_PI_CUTOFF && piState == PiState::On) { mood = Mood::Sleepy; requestPiShutdown(); }
  if (piState == PiState::On && now - lastPresenceMs > PI_IDLE_OFF_MS) { mood = Mood::Sleepy; requestPiShutdown(); }
  if (piState == PiState::Off && !onCharger && (now - lastPresenceMs > SLEEP_AFTER_MS || vb < VBAT_SLEEP)) goToSleep();

  // Taste: kurz = Szene wechseln, lang (3 s) = Pi aus/an
  static uint32_t btnDown = 0;
  if (digitalRead(PIN_BUTTON) == LOW) { if (!btnDown) btnDown = now; }
  else if (btnDown) {
    uint32_t held = now - btnDown; btnDown = 0;
    if (held > 3000) { if (piState == PiState::Off) piPower(true); else requestPiShutdown(); }
    else if (held > 50) scene = (Scene)(((int)scene + 1) % 6);
  }
}
