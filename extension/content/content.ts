import { Readability } from '@mozilla/readability'
import type { GetContentRequest, GetContentResponse, Mode, Scope } from '../lib/messages'

function runReadability(): GetContentResponse {
  const docClone = document.cloneNode(true) as Document
  const article = new Readability(docClone).parse()
  const text = article?.textContent?.trim()
  if (!article || !text) {
    return { success: false, error: 'Could not extract readable content from this page' }
  }
  return { success: true, text, title: article.title ?? undefined }
}

function getContent({ mode, scope }: { mode: Mode; scope: Scope }): GetContentResponse {
  if (scope === 'selection') {
    const text = window.getSelection()?.toString().trim() ?? ''
    if (!text) return { success: false, error: 'No text selected' }
    return { success: true, text }
  }

  if (mode === 'extract') {
    return runReadability()
  }

  const text = document.body.innerText.trim()
  if (!text) return { success: false, error: 'No readable text found on this page' }
  return { success: true, text }
}

chrome.runtime.onMessage.addListener((message: GetContentRequest, _sender, sendResponse) => {
  if (message.type !== 'GET_CONTENT') return false
  sendResponse(getContent(message.payload))
  return false
})
