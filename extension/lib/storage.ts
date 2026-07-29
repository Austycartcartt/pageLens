import type { Mode } from './messages'

export interface Settings {
  defaultMode: Mode
}

export async function getSettings(): Promise<Partial<Settings>> {
  return chrome.storage.local.get(['defaultMode'])
}

export async function setDefaultMode(defaultMode: Mode): Promise<void> {
  await chrome.storage.local.set({ defaultMode })
}
