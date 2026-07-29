import { useEffect, useState } from 'react'
import type { Mode } from '../lib/messages'
import { getSettings, setDefaultMode } from '../lib/storage'

const MODES: { value: Mode; label: string }[] = [
  { value: 'summarize', label: 'Summarize' },
  { value: 'reformat', label: 'Reformat' },
  { value: 'extract', label: 'Extract' },
]

export default function App() {
  const [defaultMode, setDefaultModeState] = useState<Mode>('summarize')
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    getSettings().then((settings) => {
      if (settings.defaultMode) setDefaultModeState(settings.defaultMode)
    })
  }, [])

  function flashSaved() {
    setSaved(true)
    setTimeout(() => setSaved(false), 1500)
  }

  async function chooseDefaultMode(mode: Mode) {
    setDefaultModeState(mode)
    await setDefaultMode(mode)
    flashSaved()
  }

  return (
    <div className="mx-auto flex max-w-md flex-col gap-5 bg-white p-6 text-slate-900">
      <h1 className="text-lg font-semibold">PageLens Settings</h1>

      <p className="text-xs text-slate-500">
        PageLens runs a small language model fully on-device via WebGPU — there's no API key to
        set up and no data leaves your browser. The model downloads once (a couple hundred MB to
        ~1GB) and is cached for future use.
      </p>

      <div className="flex flex-col gap-2">
        <span className="text-sm font-medium text-slate-700">Default mode</span>
        <div className="flex gap-1 rounded-lg bg-slate-100 p-1">
          {MODES.map((m) => (
            <button
              key={m.value}
              type="button"
              onClick={() => chooseDefaultMode(m.value)}
              className={`flex-1 rounded-md px-2 py-1.5 text-sm font-medium transition-colors ${
                defaultMode === m.value
                  ? 'bg-white text-slate-900 shadow'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      <div className="h-4 text-sm text-emerald-600">{saved ? 'Saved' : ''}</div>
    </div>
  )
}
