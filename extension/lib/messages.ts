export type Mode = 'summarize' | 'reformat' | 'extract'
export type Scope = 'page' | 'selection'

// sidepanel -> background: "give me the active tab's page content." The
// sidepanel runs the model itself (WebGPU needs a page context, which the
// background service worker doesn't have) — background only relays to the
// content script and hands the raw text back.
export interface GetPageTextRequest {
  type: 'GET_PAGE_TEXT'
  payload: { mode: Mode; scope: Scope }
}

export type GetPageTextResponse =
  | { success: true; text: string; title?: string }
  | { success: false; error: string }

// background -> content script: "extract the page's content."
export interface GetContentRequest {
  type: 'GET_CONTENT'
  payload: { mode: Mode; scope: Scope }
}

export type GetContentResponse =
  | { success: true; text: string; title?: string }
  | { success: false; error: string }
