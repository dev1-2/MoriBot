"""PilzBot-Gehäuse – alle Maße an einer Stelle (mm). Werte mit (MESSEN) vor dem Druck am echten Teil prüfen.
Koordinaten: z nach oben (Tischfläche z=0), +y = vorne (Gesicht), +x = rechts (vom Pilz aus gesehen links)."""
import math

WALL = 2.4            # Wandstärke Stiel und Hut
H = 0.45              # Voxelgröße für den Export (kleiner = feiner, aber langsamer)

# ---------------- Stiel (Außenprofil: (z, Radius))
STEM_TOP = 126.0
STEM_PROFILE = [(0, 58.5), (1.5, 60.8), (5, 63.0), (14, 64.6), (38, 65.2), (60, 64.5),
                (80, 61.8), (98, 57.6), (112, 52.6), (121, 48.2), (126, 44.8)]
SHOULDER_T = 3.0      # Deckel des Stiels (oben), trägt den Dreh-Servo
SHOULDER_OPEN_R = 0   # (nur Servo-Ausschnitt + Kabeldurchlass, siehe parts.py)

# ---------------- Elektronik-Stapel im Stiel (aus PilzBot.kicad_pcb)
# Stiel-Koordinaten:  y = board_x - 132.5,  x = board_y - 128
BASE_T = 3.0                   # Bodenplatte
PI_Z = 27.0                    # Unterseite Pi-Platine
PI_STANDOFF = 22.0             # M2.5-Abstandsbolzen Boden -> Pi (Boss 2 mm + 22 = 27)
HAT_Z = PI_Z + 1.6 + 16.0      # Unterseite HAT (16 mm Stapelleiste wegen Active Cooler)
PI_HOLES = [(-24.5, -29), (-24.5, 29), (24.5, -29), (24.5, 29)]      # Pi + HAT
HAT_EXTRA_HOLES = [(-24.5, -49), (24.5, -49)]                         # HAT-Überhang (MH5/MH6)
USB_C = (-10.0, -48.2)         # Mitte USB-C-Buchse (x, y), Öffnung nach hinten (-y)
USB_C_Z = HAT_Z + 1.6 + 1.6    # Höhe Buchsenmitte
BATTERY = (38.0, 72.0, 21.0)   # 2S-Akku (2x 18650 nebeneinander, mit Schrumpfschlauch)  (MESSEN)
BATTERY_Y = 8.0                # Akku-Mitte in y

# ---------------- Gesicht
EYE_Z = 95.0
EYE_ANGLE = 21.0               # Augen schauen leicht nach außen (folgen der Rundung)
EYE_WINDOW_D = 33.2            # Sichtfenster GC9A01 (aktive Fläche 32.4)
EYE_MODULE_D = 40.0            # runde Display-Platine  (MESSEN)
NOSE_Z = 60.0                  # Kamera = Mund (unten im Lächeln)
CAM_LENS_D = 8.6               # Loch für das Objektiv Camera Module 3
CAM_HOLES = [(-10.5, -5.0), (10.5, -5.0), (-10.5, 7.5), (10.5, 7.5)]   # M2, relativ zur Linse (MESSEN)
CHEEK_Z = 71.5
CHEEK_ANGLE = 42.0
CHEEK = (15.0, 9.5)            # Bäckchen-Oval (Breite, Höhe)
MIC_Z = 99.0                  # Mikrofone links/rechts
SPEAKER_Z = 84.0               # Lautsprecher hinten
SPEAKER_D = 40.0               # Lautsprecher-Durchmesser  (MESSEN)

# ---------------- Servo MG90S  (MESSEN)
SV_L, SV_W, SV_H = 22.8, 12.2, 22.7   # Gehäuse Länge, Breite, Höhe (Boden -> Oberseite)
SV_SHAFT = 6.1                         # Abtriebsachse -> nächstes Gehäuseende (in Längsrichtung)
SV_TAB_Z = 15.9                        # Unterseite Befestigungslaschen über Gehäuseboden
SV_TAB_T = 2.5
SV_TAB_L = 32.4                        # Länge über die Laschen
SV_TAB_HOLE = 27.8                     # Lochabstand Laschen
HORN_PLANE = 4.5                       # Oberseite Servo -> Außenfläche Servohorn
HORN_D = 21.0                          # Scheibenhorn Ø (Kreuzhorn passt in dieselbe Tasche)

# ---------------- Hals / Kopf-Mechanik
PAN_TOP = STEM_TOP + SV_H - SV_TAB_Z            # Oberseite Dreh-Servo (Laschen liegen auf dem Stiel)
TT_Z0 = PAN_TOP + HORN_PLANE - 1.5              # Unterseite Drehteller
TT_T, TT_R = 4.0, 24.0
TILT_Z = STEM_TOP + 26.5                                  # Neige-Achse (Achse entlang x)
YOKE_Z0 = STEM_TOP + 48.0                                 # Unterseite Joch-Brücke
YOKE_T = 4.0
TILT_MAX = 12.0                                 # Grad, in der Firmware begrenzen!

# ---------------- Hut
CAP_Z0 = STEM_TOP + 10.0  # Bezugsebene Hut (Äquator der Kuppel)
CAP_A, CAP_C = 85.0, 74.0   # Halbachsen (Radius, Höhe) – Hut Ø 170 mm
CAP_N = 2.35            # Form-Exponent (größer = "brötchenförmiger")
CAP_RIM_Z = STEM_TOP - 2.0  # Unterkante Hutrand (hängt tief, wie ein echter Pilzhut)
PLATE_Z = STEM_TOP + 12.0  # Unterseite Hutboden (Lamellen)
PLATE_T = 3.0
PLATE_HOLE_R = 30.0
POST_R = 35.0           # Säulen Hutboden -> Joch
