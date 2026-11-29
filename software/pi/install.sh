#!/usr/bin/env bash
# PilzBot – Installation auf Raspberry Pi OS (Bookworm/Trixie, 64 bit) für Raspberry Pi 5 (8 GB)
# Aufruf:  cd ~/pilzbot && bash install.sh
set -euo pipefail
cd "$(dirname "$0")"
DIR=$(pwd)

echo "== 1/6 Systempakete =="
sudo apt update
sudo apt install -y git cmake build-essential python3-venv python3-dev libopenblas-dev \
     alsa-utils portaudio19-dev libportaudio2 esptool device-tree-compiler

echo "== 2/6 Hardware-Konfiguration (/boot/firmware/config.txt) =="
if ! grep -q "PilzBot HAT" /boot/firmware/config.txt; then
  sudo tee -a /boot/firmware/config.txt < config_txt_zusatz.txt > /dev/null
fi
# Serielle Konsole abschalten, damit UART0 frei für den ESP32 ist
sudo raspi-config nonint do_serial_cons 1
sudo raspi-config nonint do_serial_hw 0
# Strom kommt über die GPIO-Leiste (5 V / 5 A) -> Pi darf volle USB-Leistung freigeben
sudo rpi-eeprom-config --out /tmp/boot.conf
grep -q PSU_MAX_CURRENT /tmp/boot.conf || echo "PSU_MAX_CURRENT=5000" >> /tmp/boot.conf
sudo rpi-eeprom-config --apply /tmp/boot.conf

echo "== 3/6 llama.cpp (Sprachmodell) =="
if [ ! -d llama.cpp ]; then git clone --depth 1 https://github.com/ggml-org/llama.cpp; fi
cmake -S llama.cpp -B llama.cpp/build -DGGML_NATIVE=ON -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build llama.cpp/build -j4 --target llama-server

echo "== 4/6 Python-Umgebung =="
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install faster-whisper piper-tts sounddevice webrtcvad-wheels pyserial requests numpy huggingface_hub

echo "== 5/6 Modelle laden (einmalig, ~3 GB) =="
mkdir -p models voices sounds
# Basis-Sprachmodell (wird später durch dein eigenes ersetzt – siehe training/README_Training.md)
[ -f models/pilz.gguf ] || ./venv/bin/python -c "
from huggingface_hub import hf_hub_download
p=hf_hub_download('Qwen/Qwen2.5-3B-Instruct-GGUF','qwen2.5-3b-instruct-q4_k_m.gguf',local_dir='models')
import os; os.rename(p,'models/pilz.gguf')"
# Platzhalter-Stimme (Thorsten, Deutsch), bis deine eigene Stimme trainiert ist
if [ ! -f voices/meine_stimme.onnx ]; then
  ./venv/bin/python -c "
from huggingface_hub import hf_hub_download
for f in ['de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx','de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx.json']:
    hf_hub_download('rhasspy/piper-voices',f,local_dir='voices')"
  cp voices/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx voices/meine_stimme.onnx
  cp voices/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx.json voices/meine_stimme.onnx.json
fi
# Whisper-Modell vorladen
./venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"

echo "== 6/6 Dienste einrichten =="
sed "s#__DIR__#$DIR#g; s#__USER__#$USER#g" pilz-llm.service | sudo tee /etc/systemd/system/pilz-llm.service > /dev/null
sed "s#__DIR__#$DIR#g; s#__USER__#$USER#g" pilzbot.service  | sudo tee /etc/systemd/system/pilzbot.service  > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable pilz-llm pilzbot
echo "Fertig. Bitte neu starten: sudo reboot"
