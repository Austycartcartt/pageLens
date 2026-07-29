"""Build training pairs for the "extract" mode.

Fetches random Wikipedia articles (wikitext, via Wikipedia's public API — no
API key, no download of a full dump) and derives two versions of each
article:

- "messy" input: the article flattened to plain running text with headings
  folded into the paragraph flow and list markers stripped — approximating
  what @mozilla/readability's innerText extraction hands the extension in
  content/content.ts.
- clean target: the same content re-rendered as tidy markdown (## headings,
  "- " list items, blank lines between paragraphs) — exactly what the
  "extract" system prompt in extension/lib/prompts.ts asks the model to
  produce. Content is never summarized or altered, only reformatted.

Both sides are derived deterministically from the same parsed wikitext, so
they always describe the same content — no model involved.

Usage:
    python prepare_extract.py --count 500 --out extract_pairs.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time

import mwparserfromhell
import requests

API_URL = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "pagelens-training-dataprep/0.1 (personal project; contact via github)"

# Sections that are boilerplate/navigational rather than article prose —
# skip them on both sides so the model isn't trained on reference clutter.
SKIP_SECTIONS = {
    "see also",
    "references",
    "external links",
    "further reading",
    "notes",
    "bibliography",
    "citations",
    "sources",
}

MIN_CHARS = 400
MAX_CHARS = 6000
REQUEST_DELAY = 0.5  # seconds between requests — be polite to Wikipedia's API


def get_with_backoff(session: requests.Session, params: dict, max_retries: int = 6) -> requests.Response:
    delay = 1.0
    for attempt in range(max_retries):
        resp = session.get(API_URL, params=params, timeout=15)
        if resp.status_code == 429 or resp.status_code >= 500:
            retry_after = resp.headers.get("Retry-After")
            wait = float(retry_after) if retry_after else delay
            print(f"  rate limited ({resp.status_code}), waiting {wait:.1f}s", file=sys.stderr)
            time.sleep(wait)
            delay = min(delay * 2, 30.0)
            continue
        resp.raise_for_status()
        return resp
    resp.raise_for_status()
    return resp


def fetch_random_titles(session: requests.Session, n: int) -> list[str]:
    titles: list[str] = []
    while len(titles) < n:
        batch = min(50, n - len(titles))
        resp = get_with_backoff(
            session,
            {
                "action": "query",
                "list": "random",
                "rnnamespace": 0,
                "rnlimit": batch,
                "format": "json",
            },
        )
        titles.extend(page["title"] for page in resp.json()["query"]["random"])
        time.sleep(REQUEST_DELAY)
    return titles


def fetch_wikitext(session: requests.Session, title: str) -> str | None:
    resp = get_with_backoff(
        session,
        {
            "action": "query",
            "prop": "revisions",
            "rvprop": "content",
            "rvslots": "main",
            "titles": title,
            "format": "json",
        },
    )
    pages = resp.json().get("query", {}).get("pages", {})
    for page in pages.values():
        revisions = page.get("revisions")
        if not revisions:
            return None
        return revisions[0]["slots"]["main"]["*"]
    return None


def clean_inline(node_str: str) -> str:
    """Strip wiki inline markup (links, bold/italic, templates, refs) to plain text."""
    wikicode = mwparserfromhell.parse(node_str)
    for tpl in wikicode.filter_templates(recursive=True):
        try:
            wikicode.remove(tpl)
        except ValueError:
            pass
    for tag in wikicode.filter_tags(recursive=True):
        if tag.tag in ("ref", "table", "gallery"):
            try:
                wikicode.remove(tag)
            except ValueError:
                pass
    text = wikicode.strip_code(normalize=True, collapse=True)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def parse_sections(wikitext: str) -> list[tuple[int, str, list[str], list[str]]]:
    """Return [(level, heading, paragraphs, list_items)] in document order.

    level 0 = the lead section (no heading).
    """
    wikicode = mwparserfromhell.parse(wikitext)
    sections = wikicode.get_sections(flat=True, include_lead=True, include_headings=True)

    parsed: list[tuple[int, str, list[str], list[str]]] = []
    for section in sections:
        section_code = mwparserfromhell.parse(str(section))

        heading_nodes = section_code.filter_headings()
        level = 0
        heading = ""
        if heading_nodes:
            heading_node = heading_nodes[0]
            level = heading_node.level
            heading = clean_inline(str(heading_node.title))
            for hn in heading_nodes:
                try:
                    section_code.remove(hn)
                except ValueError:
                    pass

        if heading.lower() in SKIP_SECTIONS:
            continue

        # Remove infoboxes/citation templates etc — must happen at the node
        # level, since a multi-line template like {{Infobox ...}} would
        # otherwise leave its "| key = value" lines behind once flattened.
        for tpl in section_code.filter_templates(recursive=True):
            try:
                section_code.remove(tpl)
            except ValueError:
                pass

        for tag in section_code.filter_tags(recursive=True):
            if tag.tag in ("ref", "table", "gallery", "div", "span", "sup", "small"):
                try:
                    section_code.remove(tag)
                except ValueError:
                    pass

        for link in section_code.filter_wikilinks(recursive=True):
            target = str(link.title).strip().lower()
            if target.startswith("file:") or target.startswith("image:"):
                try:
                    section_code.remove(link)
                except ValueError:
                    pass

        paragraphs: list[str] = []
        list_items: list[str] = []
        for line in str(section_code).split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith(("{|", "|}", "|-", "!")):
                continue  # stray table syntax that survived tag stripping
            if stripped.startswith(("*", "#")):
                item = clean_inline(stripped.lstrip("*#: "))
                if item:
                    list_items.append(item)
            else:
                para = clean_inline(stripped)
                if para:
                    paragraphs.append(para)

        if paragraphs or list_items:
            parsed.append((level, heading, paragraphs, list_items))

    return parsed


def render_messy(sections: list[tuple[int, str, list[str], list[str]]]) -> str:
    """Flatten to plain running text, like innerText: headings become plain
    lines with no markup, list items become plain lines with no bullet char."""
    lines: list[str] = []
    for _level, heading, paragraphs, list_items in sections:
        if heading:
            lines.append(heading)
        lines.extend(paragraphs)
        lines.extend(list_items)
    return "\n".join(lines)


def render_markdown(sections: list[tuple[int, str, list[str], list[str]]]) -> str:
    """Render clean markdown: ## headings scaled by wiki heading level, blank
    lines between paragraphs, "- " list items."""
    blocks: list[str] = []
    for level, heading, paragraphs, list_items in sections:
        if heading:
            hashes = "#" * min(max(level, 2), 6)
            blocks.append(f"{hashes} {heading}")
        blocks.extend(paragraphs)
        if list_items:
            blocks.append("\n".join(f"- {item}" for item in list_items))
    return "\n\n".join(blocks)


def build_pair(title: str, wikitext: str) -> dict | None:
    sections = parse_sections(wikitext)
    if not sections:
        return None

    messy = render_messy(sections)
    markdown = render_markdown(sections)

    if not (MIN_CHARS <= len(messy) <= MAX_CHARS):
        return None

    return {"mode": "extract", "title": title, "input": messy, "target": markdown}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--out", default="extract_pairs.jsonl")
    args = parser.parse_args()

    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT

    written = 0
    attempts = 0
    max_attempts = args.count * 4

    with open(args.out, "w", encoding="utf-8") as f:
        while written < args.count and attempts < max_attempts:
            remaining = args.count - written
            titles = fetch_random_titles(session, min(50, remaining * 2))
            for title in titles:
                attempts += 1
                if attempts > max_attempts:
                    break
                try:
                    wikitext = fetch_wikitext(session, title)
                except requests.RequestException as e:
                    print(f"  skip {title!r}: request failed ({e})", file=sys.stderr)
                    continue
                finally:
                    time.sleep(REQUEST_DELAY)
                if not wikitext:
                    continue
                pair = build_pair(title, wikitext)
                if pair is None:
                    continue
                f.write(json.dumps(pair, ensure_ascii=False) + "\n")
                written += 1
                if written % 25 == 0:
                    print(f"  {written}/{args.count} written", file=sys.stderr)
                if written >= args.count:
                    break

    print(f"Wrote {written} extract pairs to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
