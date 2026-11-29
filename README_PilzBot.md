# PilzBot – Pilz-Roboter für Mama

Ein eigener Pilz-Roboter mit den Funktionen von Mori (Licht, Klang, Bewegung, Touch, Naturszenen, Akku),
plus einem Raspberry Pi 5, auf dem komplett offline eine KI mit deiner Stimme und deiner Art zu reden läuft.

## Ordner

| Ordner/Datei | Inhalt |
|---|---|
| `PilzBot.kicad_pro/.kicad_sch/.kicad_pcb` | KiCad-9-Projekt (Schaltplan + 4-Lagen-Platine 85 × 56 mm) |
| `fertigung/PilzBot_Gerber_JLCPCB.zip` | Gerber + Bohrdaten für die Platinenbestellung |
| `fertigung/PilzBot_BOM_JLCPCB.csv` | Stückliste mit LCSC-Nummern (JLCPCB-Bestückung) |
| `fertigung/PilzBot_CPL_JLCPCB.csv` | Bestückungsdatei (Positionen) |
| `fertigung/PilzBot_Schaltplan.pdf` | Schaltplan zum Ansehen |
| `software/esp32/` | Firmware für den ESP32-S3 (PlatformIO) |
| `software/pi/` | KI-Software für den Pi 5 + Installationsskript |
| `software/training/` | Stimme und Persönlichkeit trainieren |

## Aufbau der Elektronik

- **Strom:** USB-C (5 V / 3 A, Ladegerät mit min. 15 W) → BQ25886 lädt einen 2S-Li-Ionen-Akku (8,4 V, 2 A Ladestrom)
  → zwei 5-V-Wandler (TPS565208): einer immer an (ESP32, LEDs, Servos, Sensoren), einer schaltbar für den Pi 5 (bis 5 A über die GPIO-Leiste)
  → 3,3 V (TLV62569) für die Logik.
- **ESP32-S3 (Körper):** 3 Touch-Flächen, LED-Ring, 2 Servos, Bewegungssensor (LIS3DH), Lichtsensor (LTR-303),
  mmWave-Radar (LD2410C), zwei runde Augen-Displays (GC9A01), Akku-/Ladeüberwachung, schaltet den Pi an/aus und fährt ihn sauber herunter.
- **Raspberry Pi 5 (Gehirn):** 2 Mikrofone + 3-W-Verstärker über I2S, Kamera über Flachkabel, KI offline.
- **HAT-EEPROM** (AT24C32) für die Pi-HAT-Kennung, 2 Taster (Reset, Boot/Wecken), Lade-LED, Debug-Anschluss.

## Bestellung bei JLCPCB
1. Gerber-ZIP hochladen → **4 Lagen**, 1,6 mm, Standard-Lagenaufbau (z. B. JLC04161H-7628), Kupfer außen 1 oz.
2. „PCB Assembly“ → Oberseite bestücken; BOM + CPL hochladen.
3. **Drehungen in der Vorschau prüfen!** KiCad und JLCPCB drehen manche Bauteile unterschiedlich
   (typisch: USB-C, SOT-23, QFN, JST-Stecker). In der 3D-Vorschau jedes IC mit Pin-1-Punkt kontrollieren.
4. Die Pi-Buchsenleiste **J12 sitzt auf der Unterseite** (THT). Entweder bei JLC mitbestücken lassen oder selbst löten.
5. Die Lötbrücke JP1 (EEPROM beschreiben) bleibt offen.

## Zusätzlich kaufen
- Raspberry Pi 5 **8 GB** + Active Cooler + microSD (64 GB, A2) oder NVMe
- Stapelbare 2×20-Buchsenleiste / Abstandshalter (wegen des Kühlers ca. 16 mm Abstand zwischen Pi und Platine)
- 2S-Akku (2× 18650 in Reihe, **mit eingebautem Schutz-/Balancer-BMS**) mit XT30-Stecker
- Lautsprecher 4–8 Ω, 3 W, mit JST-PH-2-Stecker
- 2× INMP441-Mikrofonmodul (an J14/J15, 6-poliges JST-SH-Kabel)
- 2× rundes 1,28"-Display GC9A01 (240×240) an J10/J11
- LD2410C-Radarmodul (J9), WS2812B-Ring (z. B. 24 LEDs, J5), 2× Micro-Servo (MG90S) an J6/J7
- Raspberry Pi Camera Module 3 (direkt am Pi, mit Pi-5-Kabel 22→15 polig)
- Kupferklebeband für die Touch-Flächen innen im Hut (an J4)

## Inbetriebnahme (Schritt für Schritt)
1. **Ohne Pi, ohne Akku:** USB-C anstecken. Messen: VBUS ≈ 5 V, SYS ≈ 7–8 V, 5V_SYS ≈ 5,05 V, 3V3 ≈ 3,3 V.
   Lade-LED darf ohne Akku blinken (Fehler „kein Akku“ ist normal).
2. Akku anstecken → Lade-LED leuchtet beim Laden.
3. Den Pi aufstecken (Pi OS 64 bit vorher auf die SD-Karte). **Nicht** gleichzeitig das Pi-eigene USB-C-Netzteil anschließen!
4. Ordner `software/pi` nach `~/pilzbot` kopieren, `bash install.sh`, neu starten.
5. ESP32-Firmware bauen (`pio run` in `software/esp32` am PC) und die drei Dateien `bootloader.bin`,
   `partitions.bin`, `firmware.bin` aus `.pio/build/pilzbot/` auf den Pi kopieren. Dann `bash flash_esp32.sh <ordner>` –
   der Pi flasht den ESP32 über GPIO5/6 und UART, ganz ohne Kabel.
   (Alternative: J3 mit einem selbstgebauten JST-SH-auf-USB-Kabel – nur GND, D−, D+ verbinden – und `pio run -t upload`.)
   Danach LED-Ring, Augen, Servos und Touch testen.
6. `persona.md` ausfüllen. Dann Stimme und Persönlichkeit trainieren (`software/training/README_Training.md`).
7. Naturgeräusche (Regen, Wald, Lagerfeuer, Sterne/Nacht als WAV, z. B. lizenzfrei von freesound.org) nach
   `~/pilzbot/sounds/rain.wav`, `forest.wav`, `campfire.wav`, `stars.wav`, `sunrise.wav` legen.

## Bedienung
- Hut berühren → Pilz hört zu → antwortet mit deiner Stimme.
- „Spiel Regen / Wald / Lagerfeuer / Sterne“ → Licht + Klang + Bewegung. „Stopp“ beendet.
- Kurz auf den Taster: nächste Lichtszene. 3 s halten: Gehirn (Pi) an/aus.
- Kommt jemand in den Raum (Radar), wacht er auf. Nach 30 min ohne jemanden fährt der Pi herunter,
  nach 45 min schläft alles (Berührung oder Taster weckt ihn).

## Was geprüft ist – und was nicht
- Schaltplan: ERC ohne Fehler. Platine: DRC ohne Fehler, alle Netze verbunden, Abgleich mit dem Schaltplan ok.
  Alle Bauteile haben Footprint und LCSC-Nummer.
- **Nicht** geprüft: ein echter Prototyp. Die Firmware und die Pi-Software sind nicht auf echter Hardware getestet.
  Rechne damit, dass in Version 1 noch Kleinigkeiten nachgebessert werden müssen.
- Bekannte Grenzen: Der Pi wird über die GPIO-Leiste versorgt (ohne die Schutzschaltung des USB-C-Eingangs am Pi).
  Bei sehr leerem Akku (< 6,2 V) sinkt die 5-V-Spannung des Pi-Wandlers – darum fährt der ESP32 den Pi vorher herunter.
  Die WLAN-Antenne des ESP32 sitzt über dem Pi; WLAN wird vom ESP32 aber nicht gebraucht.
