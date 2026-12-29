"""Download Citizens Information pages and extract the article sections."""

from __future__ import annotations

import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data" / "sources.json"
RAW = ROOT / "data" / "raw"
CORPUS = ROOT / "data" / "corpus.json"

SKIP_HEADINGS = {
    "cookies on citizensinformation.ie",
    "cookie preferences",
    "contact information",
    "find information on...",
    "about",
    "related documents",
    "contact us",
    "workplace relations commission - information and customer service",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def fetch(url: str) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-IE,en;q=0.9",
        },
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read().decode("utf-8", errors="replace")


def clean_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def page_date(soup: BeautifulSoup) -> str | None:
    main = soup.select_one("main")
    if not main:
        return None
    for line in main.get_text("\n", strip=True).splitlines():
        if re.fullmatch(r"\d{1,2} [A-Z][a-z]+ 20\d{2}", line.strip()):
            return line.strip()
    return None


def extract_sections(html: str) -> tuple[str, str | None, list[dict]]:
    soup = BeautifulSoup(html, "lxml")
    main = soup.select_one("main")
    if main is None:
        raise RuntimeError("Page has no main content")
    title = soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else ""
    sections: list[dict] = []
    current_h2 = title
    current_heading = title
    buffer: list[str] = []

    def flush() -> None:
        text = clean_text("\n".join(buffer))
        is_contents = current_heading == title and text.startswith("- ")
        if text and current_heading.lower() not in SKIP_HEADINGS and not is_contents:
            sections.append(
                {
                    "heading": current_heading,
                    "parent_heading": current_h2,
                    "text": text,
                }
            )
        buffer.clear()

    for node in main.find_all(["h2", "h3", "p", "li", "td", "th"]):
        name = node.name
        text = clean_text(node.get_text(" ", strip=True))
        if not text:
            continue
        if name == "h2":
            flush()
            current_h2 = text
            current_heading = text
            continue
        if name == "h3":
            flush()
            current_heading = text
            continue
        if current_heading.lower() in SKIP_HEADINGS or current_h2.lower() in SKIP_HEADINGS:
            continue
        if name in {"td", "th"}:
            buffer.append(text)
        elif name == "li":
            buffer.append(f"- {text}")
        else:
            buffer.append(text)
    flush()
    return title, page_date(soup), sections


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    pages = []
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for source in sources:
        html = fetch(source["url"])
        raw_path = RAW / f"{source['id']}.html"
        raw_path.write_text(html, encoding="utf-8")
        title, updated, sections = extract_sections(html)
        if not sections:
            raise RuntimeError(f"No sections extracted from {source['url']}")
        pages.append(
            {
                "id": source["id"],
                "title": title or source["title"],
                "url": source["url"],
                "page_updated": updated,
                "fetched_at": fetched_at,
                "sections": sections,
            }
        )
        print(f"{source['id']}: {len(sections)} sections, updated {updated}")
        time.sleep(0.6)
    CORPUS.write_text(json.dumps(pages, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {CORPUS}")


if __name__ == "__main__":
    main()
