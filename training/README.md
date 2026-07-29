# PageLens local model — training pipeline

Produces a fine-tuned, browser-ready model for the PageLens extension's three
modes (summarize / reformat / extract, see `../extension/lib/prompts.ts`), so
the extension can run entirely on-device via WebGPU instead of calling the
Anthropic API.

Base model: **Qwen2.5-1.5B-Instruct**. Training: LoRA fine-tune on Colab's
free T4 GPU (a local GPU is not required or used here). All training data is
generated from free/open sources — no paid API calls anywhere in this
pipeline.

**Expectation to set going in:** a 1.5B model fine-tuned on free/synthetic
data will not match Claude Haiku's quality, especially on `reformat` (no
natural open dataset exists for "messy text -> table", so those examples are
synthetic/templated rather than real-world messy text). Build and validate
one mode at a time — start with `extract` (purest mechanical transform),
then `summarize`, then `reformat` last.

## Pipeline overview

```
data prep (this machine, free)  ->  fine-tune (Colab, free T4)  ->
convert + quantize (this machine)  ->  host on HF Hub (free)  ->
point the extension at it
```

## 1. Generate training data (run locally)

```bash
cd training
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dataprep.txt

cd data
python3 prepare_extract.py   --count 600 --out extract_pairs.jsonl
python3 prepare_summarize.py --count 600 --out summarize_pairs.jsonl
python3 prepare_reformat.py  --count 600 --out reformat_pairs.jsonl
python3 build_dataset.py \
    --extract extract_pairs.jsonl \
    --summarize summarize_pairs.jsonl \
    --reformat reformat_pairs.jsonl
```

This writes `data/dataset.jsonl` (train) and `data/dataset_val.jsonl`
(held-out validation) — chat-format rows matching exactly what the extension
sends at inference time (system prompt from `prompts.py`/`lib/prompts.ts`,
user turn = `title + "\n\n" + text` or just `text`, assistant turn = target
markdown).

Notes:
- `prepare_extract.py` calls Wikipedia's public API directly (no dump
  download, no API key) with rate-limit backoff built in — expect it to take
  a while for larger `--count` values; it's polite-paced on purpose.
- `prepare_summarize.py` streams CNN/DailyMail from Hugging Face — no full
  dataset download required.
- `prepare_reformat.py` is fully synthetic/offline (Faker + templates) — fast,
  no network needed. Pass `--seed` for reproducible output.
- Re-run any of these with a larger `--count` any time; `build_dataset.py`
  just needs the three `*_pairs.jsonl` files to exist.

## 2. Fine-tune on Colab (free T4 GPU)

1. Open `notebooks/finetune_qwen2.5-1.5b.ipynb` in Google Colab.
2. Runtime -> Change runtime type -> **T4 GPU**.
3. Upload `data/dataset.jsonl` and `data/dataset_val.jsonl` into the Colab
   session (drag into the Files pane, or mount Drive and adjust paths).
4. Run all cells top to bottom. It will:
   - install Unsloth,
   - load Qwen2.5-1.5B-Instruct in 4-bit,
   - LoRA fine-tune on your dataset (~10-30 min for a few thousand examples
     on a T4),
   - **print model output on held-out validation examples** — actually read
     these before moving on; loss decreasing is not sufficient evidence of
     quality,
   - save a merged (LoRA-folded-into-base) model to `merged_model/`,
   - zip and download it (or push straight to a private HF repo — see the
     commented alternative in that cell).

## 3. Convert for the browser (run locally, after downloading from Colab)

```bash
cd training
pip install -r requirements-convert.txt
# mlc-llm needs its own platform-specific install — see requirements-convert.txt
pip install --pre -U -f https://mlc.ai/wheels mlc-llm-nightly mlc-ai-nightly

python3 scripts/convert_mlc.py \
    --model /path/to/merged_model \
    --out ./mlc_model \
    --hf-repo <your-hf-username>/pagelens-qwen2.5-1.5b-q4f16_1-MLC
```

This only converts/quantizes weights — it reuses WebLLM's existing prebuilt
compiled WASM runtime for Qwen2.5-1.5B-Instruct (same architecture, same
`q4f16_1` quantization as the stock model), so there's no need to recompile a
custom WASM lib via the full TVM-Unity/emscripten toolchain.

Omit `--hf-repo` to convert without uploading, then push manually with
`huggingface-cli upload`.

If you trained outside the Colab notebook and only have a raw LoRA adapter
directory (not a merged checkpoint), run `scripts/merge_lora.py` first.

## 4. Point the extension at your model

In `extension/lib/localModel.ts`, set the `model_list` entry's `model` field
to your HF repo id from step 3 (e.g.
`https://huggingface.co/<your-username>/pagelens-qwen2.5-1.5b-q4f16_1-MLC`).
Then follow the extension build/verification steps in the main plan —
`npm run build`, load `extension/dist` unpacked in Chrome, and exercise all
three modes.
