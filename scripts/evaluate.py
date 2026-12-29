"""Choose retrieval settings on validation questions and report a held-out test set."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import assistant  # noqa: E402

QUESTIONS = ROOT / "data" / "eval_questions.json"
CONFIG = ROOT / "data" / "retrieval_config.json"
OUTPUT = ROOT / "outputs" / "evaluation.json"
CHALLENGE = ROOT / "data" / "challenge_questions.json"


def contains_all(text: str, phrases: list[str]) -> bool:
    haystack = text.lower()
    return all(phrase.lower() in haystack for phrase in phrases)


def grade(item: dict, result: dict) -> dict:
    cited = None
    if result.get("candidates"):
        # candidates do not store page_id; recover it from the source url via chunks later
        cited = result.get("source_url")
    if item["answerable"]:
        allowed = item.get("page_ids") or [item["page_id"]]
        page_ok = result.get("status") == "answered" and any(
            page_matches(page_id, result.get("source_url", "")) for page_id in allowed
        )
        fact_ok = page_ok and contains_all(
            f"{result.get('answer', '')} {result.get('quote', '')}",
            item.get("must_include", []),
        )
        hit3 = any(
            page_matches(page_id, candidate["url"])
            for page_id in allowed
            for candidate in result.get("candidates", [])[:3]
        )
        return {
            "id": item["id"],
            "answerable": True,
            "correct": bool(fact_ok),
            "answered": result.get("status") == "answered",
            "citation_ok": bool(page_ok),
            "hit_at_3": hit3,
            "status": result.get("status"),
            "source_title": result.get("source_title"),
            "answer": result.get("answer"),
            "reason": result.get("reason"),
        }
    refused = result.get("status") == "refused"
    return {
        "id": item["id"],
        "answerable": False,
        "correct": refused,
        "answered": result.get("status") == "answered",
        "citation_ok": None,
        "hit_at_3": None,
        "status": result.get("status"),
        "source_title": result.get("source_title"),
        "answer": result.get("answer"),
        "reason": result.get("reason"),
    }


PAGE_URLS = {
    "annual-leave": "/annual-leave/",
    "public-holidays": "/public-holidays/",
    "sick-leave": "/sick-leave-and-sick-pay/",
    "minimum-wage": "/minimum-wage/",
    "maternity-leave": "/maternity-leave/",
    "paternity-leave": "/paternity-leave/",
    "parental-leave": "/parental-leave/",
    "parents-leave": "/parents-leave/",
    "adoptive-leave": "/adoptive-leave/",
    "carers-leave": "/carers-leave/",
    "domestic-violence-leave": "/domestic-violence-leave/",
    "employee-rights": "/employee-rights-and-entitlements/",
}


def page_matches(page_id: str, url: str) -> bool:
    return PAGE_URLS[page_id] in (url or "")


def summarise(rows: list[dict]) -> dict:
    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    return {
        "questions": len(rows),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "answerable_correct": sum(row["correct"] for row in answerable),
        "unanswerable_correct": sum(row["correct"] for row in unanswerable),
        "citation_correct": sum(bool(row["citation_ok"]) for row in answerable),
        "hit_at_3": sum(bool(row["hit_at_3"]) for row in answerable),
        "false_answers": sum(row["answered"] for row in unanswerable),
        "false_refusals": sum(not row["answered"] for row in answerable),
        "accuracy": round(sum(row["correct"] for row in rows) / len(rows), 3) if rows else 0,
    }


def run_split(items: list[dict], method: str, threshold: float) -> list[dict]:
    rows = []
    for item in items:
        result = assistant.ask(item["question"], method=method, threshold=threshold)
        graded = grade(item, result)
        graded["question"] = item["question"]
        rows.append(graded)
    return rows


def main() -> None:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    validation = [item for item in questions if item["split"] == "validation"]
    test = [item for item in questions if item["split"] == "test"]

    assistant.get_index()
    grid = []
    for method in ("bm25", "embedding", "hybrid"):
        for weight in ([0.35, 0.5, 0.65, 0.8] if method == "hybrid" else [None]):
            if weight is not None:
                assistant.get_index().config["embedding_weight"] = weight
            thresholds = (2, 4, 6, 8, 12, 16) if method == "bm25" else (0.35, 0.45, 0.55, 0.62, 0.70)
            for threshold in thresholds:
                rows = run_split(validation, method, threshold)
                summary = summarise(rows)
                grid.append(
                    {
                        "method": method,
                        "embedding_weight": weight,
                        "threshold": threshold,
                        **summary,
                    }
                )
                print(method, weight, threshold, summary["accuracy"], summary["false_answers"], summary["false_refusals"])

    # Prefer fewer unsupported answers, then higher accuracy, then fewer false refusals.
    method_rank = {"embedding": 0, "hybrid": 1, "bm25": 2}
    grid.sort(
        key=lambda row: (
            row["false_answers"],
            -row["accuracy"],
            row["false_refusals"],
            method_rank[row["method"]],
            -row["threshold"],
        )
    )
    chosen = grid[0]
    config = {
        "method": chosen["method"],
        "embedding_weight": chosen["embedding_weight"] if chosen["embedding_weight"] is not None else 0.65,
        "threshold": chosen["threshold"],
        "chosen_on": "validation",
    }
    CONFIG.write_text(json.dumps(config, indent=2), encoding="utf-8")
    assistant._index = None
    assistant.get_index().config.update(config)

    comparisons = {}
    method_thresholds = {}
    for method in ("bm25", "embedding", "hybrid"):
        method_rows = [row for row in grid if row["method"] == method]
        method_rows.sort(
            key=lambda row: (
                row["false_answers"],
                -row["accuracy"],
                row["false_refusals"],
                -row["threshold"],
                abs((row["embedding_weight"] or 0.65) - 0.65),
            )
        )
        method_thresholds[method] = method_rows[0]["threshold"]
        hybrid_weight = method_rows[0]["embedding_weight"]
        if method == "hybrid" and hybrid_weight is not None:
            assistant.get_index().config["embedding_weight"] = hybrid_weight
        rows = run_split(test, method, method_thresholds[method])
        comparisons[method] = {
            "summary": summarise(rows),
            "threshold": method_thresholds[method],
            "embedding_weight": hybrid_weight,
            "rows": rows,
        }
    assistant.get_index().config.update(config)

    selected_rows = run_split(test, config["method"], config["threshold"])
    challenge_items = json.loads(CHALLENGE.read_text(encoding="utf-8"))
    challenge_rows = run_split(challenge_items, config["method"], config["threshold"])
    report = {
        "config": config,
        "validation_choice": chosen,
        "test": summarise(selected_rows),
        "test_rows": selected_rows,
        "challenge": summarise(challenge_rows),
        "challenge_rows": challenge_rows,
        "comparisons": {
            name: value["summary"] | {"threshold": value["threshold"], "embedding_weight": value["embedding_weight"]}
            for name, value in comparisons.items()
        },
        "corpus_pages": 12,
        "evidence_k": 5,
        "note": "Validation chooses the method and threshold. The test set and the later challenge set are scored only after that choice.",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("chosen", config)
    print("test", report["test"])
    print("comparisons", report["comparisons"])


if __name__ == "__main__":
    main()
