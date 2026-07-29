import type { InitProgressReport } from '@mlc-ai/web-llm'
import { useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { runLocalModel } from '../lib/localModel'
import type { GetPageTextResponse, Mode, Scope } from '../lib/messages'
import { getSettings } from '../lib/storage'

const MODES: { value: Mode; label: string }[] = [
  { value: 'summarize', label: 'Summarize' },
  { value: 'reformat', label: 'Reformat' },
  { value: 'extract', label: 'Extract' },
]

export default function App() {
  const [mode, setMode] = useState<Mode>('summarize')
  const [scope, setScope] = useState<Scope>('page')
  const [loading, setLoading] = useState(false)
  const [modelStatus, setModelStatus] = useState<string | null>(null)
  const [result, setResult] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    getSettings().then(({ defaultMode }) => {
      if (defaultMode) setMode(defaultMode)
    })
  }, [])

  async function run() {
    setLoading(true)
    setError(null)
    setResult(null)
    setCopied(false)
    setModelStatus(null)
    try {
      const response: GetPageTextResponse = await chrome.runtime.sendMessage({
        type: 'GET_PAGE_TEXT',
        payload: { mode, scope },
      })
      if (!response.success) {
        setError(response.error)
        return
      }

      const markdown = await runLocalModel({
        mode,
        text: response.text,
        title: response.title,
        onProgress: (report: InitProgressReport) => setModelStatus(report.text),
      })
      setResult(markdown)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong')
    } finally {
      setLoading(false)
      setModelStatus(null)
    }
  }

  function copy() {
    if (!result) return
    navigator.clipboard.writeText(result)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="flex h-screen flex-col gap-3 bg-white p-4 text-slate-900">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold">PageLens</h1>
        <button
          type="button"
          aria-label="Settings"
          onClick={() => chrome.runtime.openOptionsPage()}
          className="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
        >
          ⚙
        </button>
      </div>

      <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
        {MODES.map((m) => (
          <button
            key={m.value}
            type="button"
            onClick={() => setMode(m.value)}
            className={`flex-1 rounded-md px-2 py-1.5 text-sm font-medium transition-colors ${
              mode === m.value ? 'bg-white text-slate-900 shadow' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            {m.label}
          </button>
        ))}
      </div>

      <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
        {(['page', 'selection'] as Scope[]).map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setScope(s)}
            className={`flex-1 rounded-md px-2 py-1.5 text-sm font-medium transition-colors ${
              scope === s ? 'bg-white text-slate-900 shadow' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            {s === 'page' ? 'Whole page' : 'Selected text'}
          </button>
        ))}
      </div>

      <button
        type="button"
        onClick={run}
        disabled={loading}
        className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
      >
        {loading ? (modelStatus ?? 'Running…') : 'Run'}
      </button>

      {error && (
        <div className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800">{error}</div>
      )}

      <div className="flex-1 overflow-y-auto rounded-lg border border-slate-200 p-3">
        {result ? (
          <article className="prose prose-sm max-w-none">
            <ReactMarkdown>{result}</ReactMarkdown>
          </article>
        ) : (
          !loading && <p className="text-sm text-slate-400">Output will appear here.</p>
        )}
      </div>

      {result && (
        <button
          type="button"
          onClick={copy}
          className="self-start rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          {copied ? 'Copied!' : 'Copy'}
        </button>
      )}
    </div>
  )
}
