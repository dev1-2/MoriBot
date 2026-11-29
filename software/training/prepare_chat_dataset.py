#!/usr/bin/env python3
"""
Macht aus einem exportierten WhatsApp-Chat (Chat mit Mama, "Ohne Medien" exportiert)
einen Trainingsdatensatz: Mamas Nachricht -> deine Antwort.
Nutzung:  python prepare_chat_dataset.py chat.txt "Dein Name im Chat" > chat_dataset.jsonl
Tipp: Lies die Datei danach einmal durch und lösche alles, was privat bleiben soll
(Passwörter, Adressen, Streit, Dinge über andere Leute).
"""
import json, re, sys

datei, ich = sys.argv[1], sys.argv[2]
zeile = re.compile(r"^\[?(\d{1,2}\.\d{1,2}\.\d{2,4}),? (\d{1,2}:\d{2})(?::\d{2})?\]?\s?(?:- )?([^:]+): (.*)$")
nachrichten = []
for line in open(datei, encoding="utf-8"):
    m = zeile.match(line.strip())
    if m:
        nachrichten.append([m.group(3).strip(), m.group(4).strip()])
    elif nachrichten:
        nachrichten[-1][1] += "\n" + line.strip()

# Aufeinanderfolgende Nachrichten derselben Person zusammenfassen
bloecke = []
for wer, text in nachrichten:
    if "<Medien ausgeschlossen>" in text or "Nachricht wurde gelöscht" in text: continue
    if bloecke and bloecke[-1][0] == wer: bloecke[-1][1] += "\n" + text
    else: bloecke.append([wer, text])

for (wer1, t1), (wer2, t2) in zip(bloecke, bloecke[1:]):
    if wer1 != ich and wer2 == ich and len(t2) > 3:
        print(json.dumps({"messages": [{"role": "user", "content": t1},
                                       {"role": "assistant", "content": t2}]}, ensure_ascii=False))
