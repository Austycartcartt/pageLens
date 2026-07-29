import type { Mode } from './messages'

export const SYSTEM_PROMPTS: Record<Mode, string> = {
  summarize:
    'Condense the following content into key points. Use a short markdown bulleted list. ' +
    'Preserve important names, numbers, and dates. Do not include commentary about the task itself.',
  reformat:
    'Restructure the following messy or unstructured content (e.g. a schedule, list, or loosely ' +
    'formatted data) into a clean markdown table where appropriate, or a well-organized markdown list ' +
    'if a table does not fit. Preserve all the original information — do not summarize or omit rows.',
  extract:
    'The following text has already been extracted from a webpage with ads, navigation, and banners ' +
    'removed. Lightly format it as clean, readable markdown (headings, paragraphs, lists as appropriate). ' +
    'Do not summarize, condense, or alter the content — reproduce it faithfully, just formatted.',
}
