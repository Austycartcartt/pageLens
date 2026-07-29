"""System prompts for each PageLens mode.

Keep these byte-for-byte identical to extension/lib/prompts.ts — the model is
trained against these exact strings, and the extension sends these exact
strings at inference time. If you change one side, change the other.
"""

SYSTEM_PROMPTS = {
    "summarize": (
        "Condense the following content into key points. Use a short markdown bulleted list. "
        "Preserve important names, numbers, and dates. Do not include commentary about the task itself."
    ),
    "reformat": (
        "Restructure the following messy or unstructured content (e.g. a schedule, list, or loosely "
        "formatted data) into a clean markdown table where appropriate, or a well-organized markdown list "
        "if a table does not fit. Preserve all the original information — do not summarize or omit rows."
    ),
    "extract": (
        "The following text has already been extracted from a webpage with ads, navigation, and banners "
        "removed. Lightly format it as clean, readable markdown (headings, paragraphs, lists as appropriate). "
        "Do not summarize, condense, or alter the content — reproduce it faithfully, just formatted."
    ),
}
