#!/usr/bin/env python3
"""
Bringt dem Sprachmodell deine Art zu reden bei (LoRA-Feintuning).
Läuft auf einem PC mit NVIDIA-Grafikkarte (ab 8 GB VRAM) oder kostenlos in Google Colab (T4).
Dauer: ca. 20–60 min für 1000–3000 Beispiele.

  pip install unsloth trl datasets
  python finetune_lora.py chat_dataset.jsonl

Ergebnis: Ordner pilz_gguf/ mit pilz.Q4_K_M.gguf -> auf den Pi nach ~/pilzbot/models/pilz.gguf kopieren.
"""
import sys
from unsloth import FastLanguageModel
from unsloth.chat_templates import get_chat_template
from datasets import load_dataset
from trl import SFTTrainer, SFTConfig

BASIS = "unsloth/Qwen2.5-3B-Instruct"
model, tok = FastLanguageModel.from_pretrained(BASIS, max_seq_length=2048, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(model, r=16, lora_alpha=16, lora_dropout=0,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
tok = get_chat_template(tok, chat_template="qwen-2.5")

ds = load_dataset("json", data_files=sys.argv[1], split="train")
ds = ds.map(lambda b: {"text": [tok.apply_chat_template(m, tokenize=False) for m in b["messages"]]}, batched=True)

trainer = SFTTrainer(model=model, tokenizer=tok, train_dataset=ds,
    args=SFTConfig(dataset_text_field="text", per_device_train_batch_size=4, gradient_accumulation_steps=4,
                   num_train_epochs=2, learning_rate=2e-4, warmup_steps=10, logging_steps=10,
                   output_dir="out", optim="adamw_8bit"))
trainer.train()

# Zusammenführen und als GGUF (Q4_K_M) für llama.cpp auf dem Pi speichern
model.save_pretrained_gguf("pilz_gguf", tok, quantization_method="q4_k_m")
print("Fertig: pilz_gguf/  -> die .gguf-Datei auf den Pi kopieren und in models/pilz.gguf umbenennen")
