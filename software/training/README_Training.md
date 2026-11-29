# Deine Stimme und deine Art zu reden für den Pilz

Das Training passiert auf einem PC mit NVIDIA-Grafikkarte (oder in Google Colab), **nicht** auf dem Pi.
Der Pi bekommt am Ende nur zwei fertige Dateien:

| Datei auf dem Pi | Was es ist |
|---|---|
| `~/pilzbot/voices/meine_stimme.onnx` (+ `.onnx.json`) | deine Stimme (Piper) |
| `~/pilzbot/models/pilz.gguf` | Sprachmodell mit deiner Art zu reden |

Dazu kommt `persona.md` – die füllst du einfach von Hand aus (wer du bist, wie du redest, gemeinsame Erinnerungen).
Das allein bringt schon sehr viel, auch ohne Feintuning.

---

## Teil 1 – Stimme (Piper)

1. **Sätze vorbereiten:** `saetze.txt` mit 600–1000 deutschen Sätzen (ein Satz pro Zeile). Gut sind
   ganz normale Alltagssätze plus Sätze, die du zu Mama sagen würdest („Hey Mama, wie geht's dir?").
2. **Aufnehmen:** `python record_prompts.py` – ruhiger Raum, gutes USB-Mikro oder Headset, immer gleicher Abstand.
   Locker und natürlich sprechen, so wie du wirklich redest. Pausen sind okay, das Skript schneidet Stille ab.
   Ergebnis: `datensatz/wavs/*.wav` + `datensatz/metadata.csv`.
3. **Trainieren:** Mit dem offiziellen Piper-Trainingscode (Repository `OHF-Voice/piper1-gpl`, Ordner für Training).
   Du startest **nicht bei null**, sondern trainierst die deutsche Stimme „thorsten-medium“ auf deine Stimme weiter
   (Fine-Tuning) – das braucht viel weniger Daten und Zeit. Grob:
   - Checkpoint `de_DE-thorsten-medium` (.ckpt) aus dem Piper-Checkpoint-Repository herunterladen
   - Training mit `--data.espeak_voice de`, `sample_rate 22050`, deinem `metadata.csv` und `wavs/`,
     Start-Checkpoint = thorsten-medium
   - ca. 1000–3000 Schritte weiter trainieren (RTX 3060: einige Stunden), zwischendurch Hörproben anhören
   - Am Ende nach ONNX exportieren → `meine_stimme.onnx` + `meine_stimme.onnx.json`
   Die genauen Befehle stehen in der README des Repos und ändern sich gelegentlich – nimm die aktuelle Version.
4. **Auf den Pi kopieren:** beide Dateien nach `~/pilzbot/voices/`, dann `sudo systemctl restart pilzbot`.

## Teil 2 – Persönlichkeit (LoRA-Feintuning)

1. **Chat exportieren:** WhatsApp → Chat mit Mama → Chat exportieren → „Ohne Medien“.
2. **Datensatz bauen:** `python prepare_chat_dataset.py chat.txt "Dein Name" > chat_dataset.jsonl`
   Danach einmal durchlesen und alles löschen, was nicht in den Pilz soll.
   Je mehr Beispiele, desto besser (ab ~500 merkt man deinen Stil deutlich).
3. **Trainieren:** `python finetune_lora.py chat_dataset.jsonl` (PC mit Grafikkarte oder Colab).
4. **Auf den Pi kopieren:** `pilz_gguf/*.Q4_K_M.gguf` → `~/pilzbot/models/pilz.gguf`, dann
   `sudo systemctl restart pilz-llm pilzbot`.

## Ehrlich gesagt
- Das Modell imitiert deinen Stil, es *ist* nicht du. Es kann sich Dinge ausdenken. Darum steht in `persona.md`,
  dass der Pilz ehrlich sagt, was er ist, und bei wichtigen Dingen auf dich verweist.
- Am meisten wird deine Mama sich freuen, wenn der Pilz sie ab und zu daran erinnert, dich anzurufen.
