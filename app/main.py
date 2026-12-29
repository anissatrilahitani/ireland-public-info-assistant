"""Serve the Ireland public-information assistant and its evaluation page."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import assistant  # noqa: E402

EVAL_PATH = ROOT / "outputs" / "evaluation.json"
CORPUS_PATH = ROOT / "data" / "corpus.json"
STATIC = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Ireland Public Information Assistant", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=400)


@app.on_event("startup")
def load_index() -> None:
    assistant.get_index()
    assistant.get_model()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health() -> dict:
    config = assistant.load_config()
    return {"status": "ok", "method": config.get("method"), "threshold": config.get("threshold")}


@app.get("/api/evaluation")
def get_evaluation() -> dict:
    if not EVAL_PATH.exists():
        raise HTTPException(status_code=404, detail="Run scripts/evaluate.py first.")
    return json.loads(EVAL_PATH.read_text(encoding="utf-8"))


@app.get("/api/corpus")
def get_corpus() -> dict:
    pages = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    return {
        "fetched_at": pages[0].get("fetched_at") if pages else None,
        "pages": [
            {
                "id": page["id"],
                "title": page["title"],
                "url": page["url"],
                "page_updated": page.get("page_updated"),
                "sections": len(page["sections"]),
            }
            for page in pages
        ],
    }


@app.post("/api/ask")
def ask(payload: AskRequest) -> dict:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Enter a question.")
    return assistant.ask(question)
