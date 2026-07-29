import { CreateMLCEngine, type AppConfig, type InitProgressReport, type MLCEngine } from '@mlc-ai/web-llm'
import type { Mode } from './messages'
import { SYSTEM_PROMPTS } from './prompts'

// This model is produced by ../../training/ (see training/README.md) — a
// LoRA fine-tune of Qwen2.5-1.5B-Instruct on PageLens's three modes. Because
// fine-tuning doesn't change the model architecture, it reuses WebLLM's
// stock Qwen2.5-1.5B-Instruct q4f16_1 WASM runtime (bundled locally at
// public/models/, see model_lib below) — only the *weights* differ, hosted
// at MODEL_WEIGHTS_URL.
const MODEL_ID = 'pagelens-qwen2.5-1.5b-q4f16_1-MLC'

// TODO: replace with your own Hugging Face repo once you've trained,
// converted, and uploaded a model per training/README.md.
const MODEL_WEIGHTS_URL = 'https://huggingface.co/REPLACE_ME/pagelens-qwen2.5-1.5b-q4f16_1-MLC'

const appConfig: AppConfig = {
  model_list: [
    {
      model: MODEL_WEIGHTS_URL,
      model_id: MODEL_ID,
      model_lib: chrome.runtime.getURL('models/qwen2.5-1.5b-instruct-q4f16_1-webgpu.wasm'),
      overrides: { context_window_size: 4096 },
    },
  ],
}

let enginePromise: Promise<MLCEngine> | null = null

function assertWebGPUSupported(): void {
  if (!('gpu' in navigator)) {
    throw new Error(
      'This browser does not support WebGPU, which the local model requires. Try a recent version of Chrome or Edge.',
    )
  }
}

export function loadEngine(onProgress?: (report: InitProgressReport) => void): Promise<MLCEngine> {
  assertWebGPUSupported()
  if (!enginePromise) {
    enginePromise = CreateMLCEngine(MODEL_ID, {
      appConfig,
      initProgressCallback: onProgress,
    })
  }
  return enginePromise
}

export async function runLocalModel(params: {
  mode: Mode
  text: string
  title?: string
  onProgress?: (report: InitProgressReport) => void
}): Promise<string> {
  const { mode, text, title, onProgress } = params
  const engine = await loadEngine(onProgress)

  const content = title ? `${title}\n\n${text}` : text

  const response = await engine.chat.completions.create({
    messages: [
      { role: 'system', content: SYSTEM_PROMPTS[mode] },
      { role: 'user', content },
    ],
  })

  const message = response.choices[0]?.message?.content
  if (!message) {
    throw new Error('No text content returned from the local model')
  }
  return message
}
