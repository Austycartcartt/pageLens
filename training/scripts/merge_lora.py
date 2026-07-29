"""Merge a standalone LoRA adapter into its base model.

Skip this if you used the Colab notebook's `model.save_pretrained_merged(...)`
step (finetune_qwen2.5-1.5b.ipynb, cell 6) — that already produces a merged
checkpoint. This script is only for the case where you trained elsewhere
with plain peft/transformers and have a separate adapter directory to fold
in yourself.

Usage:
    python merge_lora.py \
        --base unsloth/Qwen2.5-1.5B-Instruct \
        --adapter ./lora_adapter \
        --out ./merged_model
"""

from __future__ import annotations

import argparse

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, help="Base model name or path")
    parser.add_argument("--adapter", required=True, help="Path to the trained LoRA adapter")
    parser.add_argument("--out", default="merged_model")
    args = parser.parse_args()

    print(f"Loading base model {args.base}...")
    base_model = AutoModelForCausalLM.from_pretrained(args.base, torch_dtype=torch.bfloat16)
    tokenizer = AutoTokenizer.from_pretrained(args.base)

    print(f"Loading LoRA adapter from {args.adapter}...")
    model = PeftModel.from_pretrained(base_model, args.adapter)

    print("Merging adapter into base weights...")
    model = model.merge_and_unload()

    print(f"Saving merged model to {args.out}...")
    model.save_pretrained(args.out, safe_serialization=True)
    tokenizer.save_pretrained(args.out)
    print("Done.")


if __name__ == "__main__":
    main()
