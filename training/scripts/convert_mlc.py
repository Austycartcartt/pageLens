"""Convert the merged, fine-tuned model into MLC/WebLLM format.

Produces quantized weight shards + mlc-chat-config.json that
@mlc-ai/web-llm can load in the browser.

Important: this only converts *weights*. Fine-tuning didn't change the
model's architecture, so WebLLM's existing prebuilt q4f16_1 model_lib
(compiled WASM runtime) for Qwen2.5-1.5B-Instruct can be reused as-is —
there's no need to recompile a new WASM lib, which would require the full
TVM-Unity + emscripten toolchain. extension/lib/localModel.ts's model_list
entry points `model_lib` at that existing prebuilt WASM URL and `model` at
the weights this script produces.

Requires the mlc-llm Python package (platform-specific install — see
https://llm.mlc.ai/docs/install/mlc_llm.html). This step needs real compute
but not necessarily a GPU; a GPU speeds up quantization but isn't required
for a 1.5B model.

Usage:
    python convert_mlc.py --model ./merged_model --out ./mlc_model
"""

from __future__ import annotations

import argparse
import subprocess
import sys


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, help="Path to the merged HF model directory")
    parser.add_argument("--out", default="mlc_model")
    parser.add_argument("--quantization", default="q4f16_1")
    parser.add_argument(
        "--conv-template",
        default="qwen2",
        help="MLC conversation template name — 'qwen2' covers the Qwen2.5 family",
    )
    parser.add_argument(
        "--hf-repo",
        default=None,
        help="If set, push the converted output to this Hugging Face Hub model repo "
        "(e.g. your-username/pagelens-qwen2.5-1.5b-q4f16_1-MLC) after conversion",
    )
    args = parser.parse_args()

    run(
        [
            sys.executable, "-m", "mlc_llm", "convert_weight", args.model,
            "--quantization", args.quantization,
            "-o", args.out,
        ]
    )

    run(
        [
            sys.executable, "-m", "mlc_llm", "gen_config", args.model,
            "--quantization", args.quantization,
            "--conv-template", args.conv_template,
            "-o", args.out,
        ]
    )

    print(f"\nConverted weights + config written to {args.out}/")

    if args.hf_repo:
        from huggingface_hub import HfApi

        print(f"Uploading {args.out}/ to Hugging Face Hub repo {args.hf_repo}...")
        api = HfApi()
        api.create_repo(args.hf_repo, exist_ok=True)
        api.upload_folder(folder_path=args.out, repo_id=args.hf_repo)
        print(f"Uploaded. Point extension/lib/localModel.ts's model_list at: {args.hf_repo}")
    else:
        print(
            "\nNext: push this folder to a public Hugging Face Hub model repo, e.g.:\n"
            f"  huggingface-cli upload <your-username>/pagelens-qwen2.5-1.5b-q4f16_1-MLC {args.out} .\n"
            "Then point extension/lib/localModel.ts's model_list at that repo id.\n"
            "(Or re-run this script with --hf-repo <username>/<repo> to do it in one step.)"
        )


if __name__ == "__main__":
    main()
