#!/usr/bin/env bash
# ESP32-Firmware direkt vom Pi aus flashen (ohne USB-Kabel).
# GPIO5 -> Q1 -> ESP_EN  (HIGH = ESP im Reset)
# GPIO6 -> Q2 -> ESP_IO0 (HIGH = Bootloader-Modus)
# Aufruf: bash flash_esp32.sh firmware.bin   (firmware.bin aus .pio/build/pilzbot/firmware.bin,
#         plus bootloader.bin + partitions.bin – siehe README)
set -e
BIN_DIR=${1:-.}
sudo systemctl stop pilzbot || true

pinctrl set 6 op dh      # IO0 low halten
pinctrl set 5 op dh; sleep 0.2; pinctrl set 5 op dl   # Reset-Puls
sleep 0.3

esptool.py --chip esp32s3 --port /dev/ttyAMA0 --baud 460800 --before no_reset --after no_reset \
  write_flash 0x0 "$BIN_DIR/bootloader.bin" 0x8000 "$BIN_DIR/partitions.bin" 0x10000 "$BIN_DIR/firmware.bin"

pinctrl set 6 op dl      # IO0 loslassen
pinctrl set 5 op dh; sleep 0.2; pinctrl set 5 op dl   # normal neu starten
pinctrl set 5 ip pd; pinctrl set 6 ip pd
sudo systemctl start pilzbot
echo "ESP32 geflasht."
