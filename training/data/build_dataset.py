"""Combine prepare_extract.py / prepare_summarize.py / prepare_reformat.py
output into one chat-format SFT dataset, split into train/val.

Each output row matches the exact shape the extension builds at inference
time (extension/lib/anthropic.ts today, extension/lib/localModel.ts after the
rewrite): a system turn with the mode's system prompt, a user turn with
`title + "\n\n" + text` (or just `text` when there's no title), and an
assistant turn with the target markdown. Training and inference must agree on
this shape or fine-tuning won't transfer.

Usage:
    python build_dataset.py \
      --extract extract_pairs.jsonl \
      --summarize summarize_pairs.jsonl \
      --reformat reformat_pairs.jsonl \
      --out-dir .
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path

from prompts import SYSTEM_PROMPTS


def load_pairs(path: str) -> list[dict]:
    pairs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                pairs.append(json.loads(line))
    return pairs


def to_chat_record(pair: dict) -> dict:
    mode = pair["mode"]
    title = pair.get("title")
    text = pair["input"]
    user_content = f"{title}\n\n{text}" if title else text

    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPTS[mode]},
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": pair["target"]},
        ],
        "mode": mode,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract", default="extract_pairs.jsonl")
    parser.add_argument("--summarize", default="summarize_pairs.jsonl")
    parser.add_argument("--reformat", default="reformat_pairs.jsonl")
    parser.add_argument("--out-dir", default=".")
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    all_pairs: list[dict] = []
    for path in (args.extract, args.summarize, args.reformat):
        if Path(path).exists():
            all_pairs.extend(load_pairs(path))
        else:
            print(f"warning: {path} not found, skipping")

    if not all_pairs:
        raise SystemExit("No input pairs found — run the prepare_*.py scripts first.")

    records = [to_chat_record(p) for p in all_pairs]

    rng = random.Random(args.seed)
    rng.shuffle(records)

    n_val = max(1, int(len(records) * args.val_fraction))
    val_records = records[:n_val]
    train_records = records[n_val:]

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    train_path = out_dir / "dataset.jsonl"
    val_path = out_dir / "dataset_val.jsonl"

    with open(train_path, "w", encoding="utf-8") as f:
        for r in train_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    with open(val_path, "w", encoding="utf-8") as f:
        for r in val_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    mode_counts = Counter(r["mode"] for r in records)
    print(f"Total examples: {len(records)}  (train={len(train_records)}, val={len(val_records)})")
    print("By mode:", dict(mode_counts))
    print(f"Wrote {train_path} and {val_path}")


if __name__ == "__main__":
    main()
