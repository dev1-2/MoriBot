#!/usr/bin/env python3
"""
Nimmt deine Stimme für das Piper-Training auf.
- Liest Sätze aus saetze.txt (ein Satz pro Zeile), zeigt sie an, du sprichst sie ein.
- Speichert wavs/0001.wav ... + metadata.csv im LJSpeech-Format (wie Piper es erwartet).
Ziel: 600–1000 Sätze (~45–60 min). Ruhiger Raum, gleiches Mikrofon, gleicher Abstand.
Nutzung: python record_prompts.py   (Enter = Aufnahme starten/stoppen, r = nochmal, q = Ende)
Benötigt: pip install sounddevice soundfile numpy
"""
import sys, queue
from pathlib import Path
import numpy as np, sounddevice as sd, soundfile as sf

RATE = 22050
out = Path("datensatz"); (out / "wavs").mkdir(parents=True, exist_ok=True)
meta = out / "metadata.csv"
done = {l.split("|")[0] for l in meta.read_text(encoding="utf-8").splitlines()} if meta.exists() else set()
saetze = [s.strip() for s in Path("saetze.txt").read_text(encoding="utf-8").splitlines() if s.strip()]

def record():
    q = queue.Queue()
    with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", callback=lambda d, f, t, s: q.put(d.copy())):
        input("  ...sprich jetzt, dann Enter")
    audio = np.concatenate(list(q.queue))[:, 0]
    # Stille am Anfang/Ende abschneiden
    idx = np.where(np.abs(audio) > 0.02)[0]
    return audio[max(0, idx[0] - 2000): idx[-1] + 3000] if len(idx) else audio

for i, satz in enumerate(saetze, 1):
    name = f"{i:04d}"
    if name in done: continue
    while True:
        print(f"\n[{i}/{len(saetze)}]  {satz}")
        cmd = input("Enter = aufnehmen, q = Ende: ").strip().lower()
        if cmd == "q": sys.exit()
        audio = record()
        sd.play(audio, RATE); sd.wait()
        if input("ok? (Enter = ja, r = nochmal) ").strip().lower() != "r": break
    sf.write(out / "wavs" / f"{name}.wav", audio, RATE, subtype="PCM_16")
    with meta.open("a", encoding="utf-8") as f: f.write(f"{name}|{satz}\n")
print("Fertig!")
