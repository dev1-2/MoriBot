# 🍄 PilzBot

A mushroom-shaped companion robot with light, sound, touch and motion, plus a **Raspberry Pi 5 "brain" that runs a voice AI completely offline**.

![PCB](PilzBot_2d_view.png)

## Highlights

- **Custom 4-layer PCB** (85 × 56 mm, KiCad 9), ERC/DRC clean, BOM + CPL ready for JLCPCB assembly
- **ESP32-S3 body:** 3 touch zones, LED ring, 2 servos, accelerometer, light sensor, mmWave presence radar, two round eye displays (GC9A01), battery & charge monitoring
- **Raspberry Pi 5 brain:** 2 I2S microphones, 3 W amp, camera, local speech + LLM pipeline with a custom voice and personality
- **Power:** USB-C → BQ25886 charger → 2S Li-ion, separate switchable 5 V rail for the Pi, clean shutdown handled by the ESP32
- The Pi can **flash the ESP32 over GPIO/UART**, no cable needed

## Repository layout

| Path | Contents |
| --- | --- |
| `PilzBot.kicad_*` | Schematic, PCB and project files |
| `fertigung/` | Gerber, BOM, CPL and schematic PDF for manufacturing |
| `software/esp32/` | ESP32-S3 firmware (PlatformIO) |
| `software/pi/` | AI software for the Pi 5 + install script |
| `software/training/` | Voice and personality training |
| `gehaeuse/` | Enclosure |

📖 Full build and bring-up guide (German): [README_PilzBot.md](README_PilzBot.md)

## Status

Schematic and PCB verified (ERC/DRC clean). Firmware and Pi software not yet tested on a physical prototype.
