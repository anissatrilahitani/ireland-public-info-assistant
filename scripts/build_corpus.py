"""Rebuild the corpus from saved HTML pages."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fetch_pages import CORPUS, RAW, SOURCES, extract_sections

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    pages = []
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for source in sources:
        html_path = RAW / f"{source['id']}.html"
        if not html_path.exists():
            raise FileNotFoundError(f"Missing {html_path}. Run scripts/fetch_pages.py first.")
        title, updated, sections = extract_sections(html_path.read_text(encoding="utf-8"))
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
        print(f"{source['id']}: {len(sections)} sections")
    CORPUS.write_text(json.dumps(pages, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {CORPUS}")


if __name__ == "__main__":
    main()
