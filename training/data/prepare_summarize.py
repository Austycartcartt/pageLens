"""Build training pairs for the "summarize" mode.

Uses the CNN/DailyMail dataset (via Hugging Face `datasets`, streaming mode
so it doesn't require downloading the full ~1GB+ dataset up front). Its
`highlights` field is already written as several newline-separated sentences
— exactly bullet-point shaped — so the target is a direct reformatting of
existing human-written reference summaries into markdown, not a model
paraphrase.

Usage:
    python prepare_summarize.py --count 500 --out summarize_pairs.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys

from datasets import load_dataset

MIN_ARTICLE_CHARS = 400
MAX_ARTICLE_CHARS = 8000


def to_bullets(highlights: str) -> str:
    lines = [line.strip() for line in highlights.split("\n") if line.strip()]
    bullets = []
    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        # CNN/DailyMail's highlights have a known detokenization quirk where
        # punctuation is separated by a stray space (e.g. "Camp David .").
        line = re.sub(r"\s+([.,;:])", r"\1", line)
        line = line.rstrip(".") + "."
        bullets.append(f"- {line}")
    return "\n".join(bullets)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--out", default="summarize_pairs.jsonl")
    parser.add_argument("--split", default="train")
    args = parser.parse_args()

    ds = load_dataset("abisee/cnn_dailymail", "3.0.0", split=args.split, streaming=True)

    written = 0
    with open(args.out, "w", encoding="utf-8") as f:
        for row in ds:
            article = row["article"].strip()
            highlights = row["highlights"].strip()
            if not (MIN_ARTICLE_CHARS <= len(article) <= MAX_ARTICLE_CHARS):
                continue
            if not highlights:
                continue

            target = to_bullets(highlights)
            if not target:
                continue

            pair = {"mode": "summarize", "title": None, "input": article, "target": target}
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")
            written += 1
            if written % 100 == 0:
                print(f"  {written}/{args.count} written", file=sys.stderr)
            if written >= args.count:
                break

    print(f"Wrote {written} summarize pairs to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
