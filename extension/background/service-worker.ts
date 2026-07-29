import type {
  GetContentRequest,
  GetContentResponse,
  GetPageTextRequest,
  GetPageTextResponse,
  Mode,
  Scope,
} from '../lib/messages'

chrome.runtime.onInstalled.addListener(() => {
  chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(console.error)
})

async function sendToContentScript(
  tabId: number,
  message: GetContentRequest,
): Promise<GetContentResponse | undefined> {
  try {
    return await chrome.tabs.sendMessage(tabId, message)
  } catch {
    return undefined
  }
}

async function getPageContent(
  tabId: number,
  mode: Mode,
  scope: Scope,
): Promise<GetContentResponse> {
  const request: GetContentRequest = { type: 'GET_CONTENT', payload: { mode, scope } }

  let response = await sendToContentScript(tabId, request)
  if (!response) {
    const contentScriptFiles = chrome.runtime.getManifest().content_scripts?.[0]?.js
    if (!contentScriptFiles) return { success: false, error: 'Could not read page content' }
    try {
      await chrome.scripting.executeScript({ target: { tabId }, files: contentScriptFiles })
    } catch (e) {
      return { success: false, error: 'Could not access this page (restricted browser page?)' }
    }
    response = await sendToContentScript(tabId, request)
  }

  return response ?? { success: false, error: 'Could not read page content' }
}

async function handleGetPageText({ mode, scope }: { mode: Mode; scope: Scope }): Promise<GetPageTextResponse> {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
  if (!tab?.id) return { success: false, error: 'No active tab' }

  return getPageContent(tab.id, mode, scope)
}

chrome.runtime.onMessage.addListener((message: GetPageTextRequest, _sender, sendResponse) => {
  if (message.type !== 'GET_PAGE_TEXT') return false
  handleGetPageText(message.payload).then(sendResponse)
  return true
})
