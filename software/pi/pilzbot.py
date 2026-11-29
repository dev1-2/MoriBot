#!/usr/bin/env python3
"""
PilzBot – "Gehirn" auf dem Raspberry Pi 5 (komplett offline)

Ablauf:  Berührung/Name -> zuhören (Mikrofone) -> Sprache zu Text (faster-whisper)
         -> Antwort vom eigenen Sprachmodell (llama.cpp-Server, deine Persönlichkeit)
         -> Text zu Sprache mit deiner Stimme (Piper) -> Lautsprecher
Nebenbei:  Augen/Licht/Kopf über den ESP32 steuern, Naturszenen mit Klang abspielen.
"""
import json, os, queue, random, re, subprocess, threading, time, wave, datetime
from pathlib import Path

import numpy as np
import requests
import serial
import sounddevice as sd
import webrtcvad
from faster_whisper import WhisperModel

BASE = Path(__file__).resolve().parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))

SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME = SAMPLE_RATE * FRAME_MS // 1000

# ------------------------------------------------------------------ ESP32
class Body:
    """Serielle Verbindung zum ESP32 (JSON-Zeilen)."""
    def __init__(self, port, events):
        self.ser = serial.Serial(port, 115200, timeout=0.1)
        self.events = events
        threading.Thread(target=self._reader, daemon=True).start()
        self.send(cmd="hello")

    def send(self, **msg):
        try:
            self.ser.write((json.dumps(msg) + "\n").encode())
        except serial.SerialException:
            pass

    def _reader(self):
        buf = b""
        while True:
            buf += self.ser.read(256)
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    self.events.put(json.loads(line))
                except ValueError:
                    pass

# ------------------------------------------------------------------ Audio
class Ears:
    def __init__(self):
        self.vad = webrtcvad.Vad(2)
        self.stt = WhisperModel(CFG["whisper_model"], device="cpu", compute_type="int8")

    def listen(self, max_s=15, silence_s=1.0):
        """Nimmt auf, bis ~1 s Stille kommt. Gibt Mono-16-bit-Audio zurück."""
        frames, silent, heard = [], 0, False
        with sd.RawInputStream(samplerate=SAMPLE_RATE, channels=CFG["mic_channels"], dtype="int16",
                               blocksize=FRAME, device=CFG["audio_device"]) as stream:
            t0 = time.time()
            while time.time() - t0 < max_s:
                data, _ = stream.read(FRAME)
                pcm = np.frombuffer(data, dtype=np.int16)
                if CFG["mic_channels"] == 2:                      # beide Mikrofone mitteln
                    pcm = pcm.reshape(-1, 2).mean(axis=1).astype(np.int16)
                frames.append(pcm)
                speech = self.vad.is_speech(pcm.tobytes(), SAMPLE_RATE)
                heard |= speech
                silent = 0 if speech else silent + FRAME_MS / 1000
                if heard and silent > silence_s:
                    break
                if not heard and time.time() - t0 > 6:          # niemand hat etwas gesagt
                    return None
        return np.concatenate(frames) if heard else None

    def transcribe(self, pcm):
        audio = pcm.astype(np.float32) / 32768.0
        segs, _ = self.stt.transcribe(audio, language="de", beam_size=1, vad_filter=True)
        return " ".join(s.text.strip() for s in segs).strip()

class Mouth:
    def __init__(self):
        self.voice = str(BASE / CFG["piper_voice"])

    def say(self, text, body=None):
        if not text:
            return
        if body:
            body.send(cmd="mood", v="talking")
        piper = subprocess.Popen(["piper", "--model", self.voice, "--output-raw",
                                  "--length_scale", str(CFG.get("speech_speed", 1.0))],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        player = subprocess.Popen(["aplay", "-q", "-D", CFG["aplay_device"], "-r", str(CFG["piper_rate"]),
                                   "-f", "S16_LE", "-t", "raw", "-c", "1"], stdin=piper.stdout)
        piper.stdin.write(text.encode()); piper.stdin.close()
        player.wait()
        if body:
            body.send(cmd="mood", v="calm")

# ------------------------------------------------------------------ Gehirn
class Brain:
    def __init__(self):
        self.url = CFG["llm_url"]
        self.persona = (BASE / CFG["persona_file"]).read_text(encoding="utf-8")
        self.mem_file = BASE / "gedaechtnis.json"
        self.memory = json.loads(self.mem_file.read_text()) if self.mem_file.exists() else []

    def _system(self):
        now = datetime.datetime.now()
        tage = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
        return (self.persona + f"\n\nHeute ist {tage[now.weekday()]}, der {now:%d.%m.%Y}, "
                f"es ist {now:%H:%M} Uhr. Antworte kurz (1–3 Sätze), warm und natürlich gesprochen, "
                "ohne Aufzählungen oder Emojis.")

    def reply_stream(self, text):
        msgs = [{"role": "system", "content": self._system()}] + self.memory[-12:] + \
               [{"role": "user", "content": text}]
        r = requests.post(self.url, json={"messages": msgs, "stream": True, "temperature": 0.7,
                                          "max_tokens": 160}, stream=True, timeout=120)
        full, sentence = "", ""
        for raw in r.iter_lines():
            if not raw.startswith(b"data: ") or raw == b"data: [DONE]":
                continue
            delta = json.loads(raw[6:])["choices"][0]["delta"].get("content", "")
            full += delta; sentence += delta
            if re.search(r"[.!?…]\s*$", sentence) and len(sentence) > 12:   # satzweise sprechen
                yield sentence.strip(); sentence = ""
        if sentence.strip():
            yield sentence.strip()
        self.memory += [{"role": "user", "content": text}, {"role": "assistant", "content": full}]
        self.memory = self.memory[-40:]
        self.mem_file.write_text(json.dumps(self.memory, ensure_ascii=False, indent=1))

# ------------------------------------------------------------------ Naturszenen
SCENES = {"regen": "rain", "wald": "forest", "lagerfeuer": "campfire", "feuer": "campfire",
          "sonnenaufgang": "sunrise", "sterne": "stars"}
class Nature:
    def __init__(self, body):
        self.body, self.proc = body, None

    def play(self, name):
        self.stop()
        self.body.send(cmd="scene", v=name)
        f = BASE / "sounds" / f"{name}.wav"
        if f.exists():
            self.proc = subprocess.Popen(["aplay", "-q", "-D", CFG["aplay_device"], str(f)])

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.body.send(cmd="scene", v="off")

# ------------------------------------------------------------------ Hauptschleife
def main():
    events = queue.Queue()
    body = Body(CFG["serial_port"], events)
    ears, mouth, brain = Ears(), Mouth(), Brain()
    nature = Nature(body)
    mouth.say(random.choice(CFG["greetings"]), body)

    last_presence = 0
    while True:
        try:
            ev = events.get(timeout=0.5)
        except queue.Empty:
            ev = None

        start_talk = False
        if ev:
            kind = ev.get("ev")
            if kind == "touch" and ev.get("zone") in (1, 2, 3):
                start_talk = True                     # Hut berühren = "Ich höre dir zu"
            elif kind == "presence" and ev.get("v") and time.time() - last_presence > 3600:
                last_presence = time.time()
                body.send(cmd="mood", v="happy")
                mouth.say(random.choice(CFG["welcome_back"]), body)
            elif kind == "pickup":
                body.send(cmd="mood", v="happy")
            elif kind == "status" and ev.get("vbat", 9) < 6.6 and not ev.get("pg"):
                mouth.say("Mein Akku wird langsam leer. Steckst du mich bitte ans Ladekabel?", body)

        if not start_talk:
            continue

        nature.stop()
        body.send(cmd="mood", v="listening")
        pcm = ears.listen()
        if pcm is None:
            body.send(cmd="mood", v="calm"); continue
        body.send(cmd="mood", v="thinking")
        text = ears.transcribe(pcm)
        print("Gehört:", text)
        low = text.lower()

        # Eingebaute Befehle (ohne Sprachmodell, sofort)
        hit = next((v for k, v in SCENES.items() if k in low), None)
        if hit and any(w in low for w in ("spiel", "mach", "zeig", "lass")):
            mouth.say("Gern.", body); nature.play(hit); continue
        if any(w in low for w in ("stopp", "ruhe", "aus jetzt")):
            nature.stop(); mouth.say("Okay.", body); continue
        if "gute nacht" in low:
            mouth.say(CFG["good_night"], body); nature.play("stars"); continue

        for sentence in brain.reply_stream(text):
            print("Antwort:", sentence)
            mouth.say(sentence, body)
        body.send(cmd="nod")

if __name__ == "__main__":
    main()
