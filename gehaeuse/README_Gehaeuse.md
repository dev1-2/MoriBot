# PilzBot – Gehäuse (eigenes Design, passt zur Platine PilzBot.kicad_pcb)

Höhe 210 mm, Hut Ø 170 mm, Stiel Ø 130 mm. Jedes Teil passt auf den **Bambu A1 mini** (180 × 180 × 180 mm).
Alles ist per Code erzeugt (`code/`, nur Python 3 + numpy): Maße in `code/params.py` ändern, dann
`python3 export.py <ordner>` – nach ca. 1 Minute sind alle Dateien neu da.

## Teile (`druck/`)

| Datei | Teile im 3MF (Farbe je Teil zuweisen) | Material / Druck |
|---|---|---|
| `01_Stiel.3mf` | Stiel · Bäckchen · Mund | PLA/PETG creme, Bäckchen rosa, Mund dunkelbraun. **Kopfüber** (so liegt es schon), ohne Stützen |
| `02_Hut.3mf` | Hut · Punkte | Hut: **rotes transparentes PETG** (leuchtet von innen), Punkte: weiß/natur. Rand nach unten. **Baumstützen nur innen** (Kuppel-Decke + 4 Schraubendome) |
| `03_Hutboden.3mf` | Hutboden (Lamellen) | creme oder weiß-transluzent, Lamellen nach unten, ohne Stützen |
| `04_Joch.3mf` | Joch (Nicken + LED-Ring-Sitz) | PETG, ohne Stützen |
| `05_Drehteller.3mf` | Drehteller + Halter für den Nick-Servo | PETG, ohne Stützen |
| `06_Bodenplatte.3mf` | Bodenplatte mit Akkuwanne, Pi-Sockeln, HAT-Stützen | PETG, ohne Stützen |

Einzelfarbig drucken geht auch: dann einfach alle Teile eines 3MF mit derselben Farbe drucken.
Vorschlag: 0,2 mm Schicht, 3 Wände, 15 % Gyroid; Mechanikteile (Joch, Drehteller) 5 Wände, 40 %.

## Was wo sitzt
- **Stiel:** unten Akku + Raspberry Pi 5 + PilzBot-Platine (HAT), USB-C-Öffnung und Lüftungsschlitze hinten,
  Lautsprecher-Gitter hinten, Mikrofon-Löcher links/rechts, **zwei Display-Augen** vorne (schauen leicht nach oben/außen),
  **Kamera im Lächeln** (4 Stifte für Camera Module 3), Radar (LD2410C) innen vorne mit Klebepad (strahlt durch das Plastik).
- **Hals:** Dreh-Servo steht oben im Stiel (Laschen auf der Schulter), darauf der Drehteller mit dem Nick-Servo,
  darauf das Joch. Am Joch hängen Hutboden und Hut. Der LED-Ring (Ø 66 mm, 24 LEDs) liegt oben auf dem Joch
  und beleuchtet den Hut von innen.
- **Touch:** 3 Stücke Kupferklebeband innen in den Hut kleben (oben, links, rechts), Litzen zu J4.

## Bewegung (geprüft)
`pruefbericht.json` enthält eine Kollisionsprüfung: Nicken ±12° bei Drehen ±30° → mindestens 2,4 mm Abstand
zwischen Hut und Stiel. **Die Firmware ist schon auf diese Grenzen eingestellt** (Nicken 78–102, Drehen 60–120).
Vor dem Einbau beide Servos auf 90° stellen, dann Horn so aufstecken, dass der Hut gerade steht und nach vorne schaut.

## Kleinteile
| Teil | Anzahl | Wofür |
|---|---|---|
| M3-Einschmelzmutter (Ø 4 mm, 5,7 mm lang) | 11 | 4 Stiel unten, 4 Hut-Dome, 2 Hutboden-Säulen, 1 Drehteller (Lagerachse) |
| M3×8 Senkkopf | 10 | Bodenplatte → Stiel (4), Hutboden → Hut (4), Joch → Säulen (2) |
| M3×12 Zylinderkopf + 2 Unterlegscheiben | 1 | Lagerachse Joch ↔ Drehteller (nicht ganz festziehen) |
| M2.5-Abstandsbolzen 22 mm (Innen/Innen) + M2.5×6 | 4 + 8 | Bodenplatte → Pi 5 |
| 2×20-Stapelleiste/Abstandsbolzen 16 mm | 4 | Pi 5 → HAT (wegen Active Cooler) |
| M2.5×8 | 2 | HAT-Überhang auf die gedruckten Stützen (selbstschneidend) |
| 2× MG90S + Scheiben- oder Kreuzhorn | 2 | Drehen + Nicken (Horn mit 4 kleinen Schrauben oder 2K-Kleber im Teller/Joch) |
| Klettband 20 mm | 30 cm | Akku in der Wanne |
| Gummifüße Ø 10 mm | 4 | Bodenplatte |
| Heißkleber | – | Augen-Displays, Mikro-Platinen, Lautsprecher Ø 40 mm, Kamera auf den Stiften |

## Zusammenbau (kurz)
1. Einschmelzmuttern setzen (Stiel unten, Hut-Dome, Säulen, Drehteller-Ohr).
2. Augen-Displays von innen in die runden Taschen (Stecker nach unten), Kamera auf die 4 Stifte, Mikros, Lautsprecher, Radar einkleben.
3. Dreh-Servo von oben in die Schulter, Laschen festschrauben. Kabel nach innen.
4. Drehteller mit Horn auf den Dreh-Servo, Hornschraube durch das Loch im Boden des Halters.
5. Nick-Servo von oben in den Halter, Laschen an den Flansch schrauben.
6. Joch: Horn-Seite aufs Horn, andere Seite mit der M3-Achse ins Ohr. LED-Ring oben aufkleben.
7. Hutboden mit 2 Schrauben ans Joch, Touch-Litzen + LED-Kabel durch die Aussparung nach unten.
8. Hut über den Hutboden setzen, 4 Senkschrauben von unten.
9. Unten: Akku in die Wanne, Pi + HAT auf die Bolzen, Kabel anstecken, Bodenplatte mit 4 Schrauben zu.

## Ehrlich gesagt
- Servo-, Display- und Kameramaße sind Standardwerte und in `params.py` mit **(MESSEN)** markiert –
  am besten einmal nachmessen, bevor du alles druckst. Schnell-Test: erst `05_Drehteller` und `04_Joch` drucken.
- Die Netze kommen aus einem Voxel-Verfahren; der Bericht zeigt bei Stiel und Hut ein paar Dutzend
  „non-manifold“-Kanten an den Farbgrenzen (Punkte/Bäckchen). Bambu Studio/Orca slicen das normal;
  falls er meckert: Rechtsklick → „Modell reparieren“.
- Die Lichtsensor-Messung (LTR-303 auf der Platine) sieht im geschlossenen Stiel kaum Tageslicht. Besser: einen
  kleinen LTR-303/VEML7700-Sensor an J8 (Qwiic) hinter eines der Lüftungslöcher kleben und U8 auf der Platine weglassen.

## Blender (`blender/`)
`flatpak run org.blender.Blender --python ~/3d-objets/kicad/PilzBot/gehaeuse/blender/pilzbot_szene.py`
→ fertige Szene mit leuchtendem Hut, Display-Augen (blinzeln), Kopfbewegung und Licht-Szenen (Regen, Lagerfeuer).
Video: `... --background --python .../pilzbot_szene.py -- --render` (Hochformat zusätzlich `--hoch`).
