"""Grounded question answering over the Citizens Information corpus."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

ROOT = Path(__file__).resolve().parent
CORPUS_PATH = ROOT / "data" / "corpus.json"
CHUNKS_PATH = ROOT / "data" / "chunks.json"
EMBEDDINGS_PATH = ROOT / "data" / "embeddings.npy"
CONFIG_PATH = ROOT / "data" / "retrieval_config.json"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EVIDENCE_K = 5

PAGE_HINTS = (
    ("parent's leave", "parents-leave"),
    ("parents leave", "parents-leave"),
    ("parent’s leave", "parents-leave"),
    ("parental leave", "parental-leave"),
    ("public holiday", "public-holidays"),
    ("bank holiday", "public-holidays"),
    ("saint patrick", "public-holidays"),
    ("annual leave", "annual-leave"),
    ("holiday pay", "annual-leave"),
    ("sick leave", "sick-leave"),
    ("sick pay", "sick-leave"),
    ("sick day", "sick-leave"),
    ("minimum wage", "minimum-wage"),
    ("minimum hourly", "minimum-wage"),
    ("maternity", "maternity-leave"),
    ("paternity", "paternity-leave"),
    ("adoptive", "adoptive-leave"),
    ("carer's leave", "carers-leave"),
    ("carers leave", "carers-leave"),
    ("carer’s leave", "carers-leave"),
    ("domestic violence", "domestic-violence-leave"),
    ("working week", "employee-rights"),
    ("year old", "minimum-wage"),
    ("years old", "minimum-wage"),
)

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "is", "are",
    "was", "were", "be", "been", "do", "does", "did", "can", "could", "should",
    "would", "i", "me", "my", "you", "your", "we", "our", "they", "their",
    "it", "this", "that", "with", "from", "as", "at", "by", "if", "what",
    "when", "where", "who", "how", "many", "much", "which", "there", "have",
    "has", "had", "will", "about", "into", "than", "then", "also", "any",
}

_model = None
_index = None


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9€.]+", text.lower())


def content_terms(text: str) -> set[str]:
    return {token for token in tokenize(text) if token not in STOPWORDS and len(token) > 1}


def hinted_pages(question: str) -> list[str]:
    lowered = question.lower()
    found: list[str] = []
    for phrase, page_id in PAGE_HINTS:
        if phrase in lowered and page_id not in found:
            found.append(page_id)
    return found


def asks_about_pay(question: str) -> bool:
    return bool(re.search(r"\b(paid|pay|pays)\b", question.lower()))


def asked_age(question: str) -> int | None:
    match = re.search(r"\b(\d{1,2})\s*(?:year[- ]old|years old)\b", question.lower())
    if match:
        return int(match.group(1))
    match = re.search(r"\baged\s+(\d{1,2})\b", question.lower())
    if match:
        return int(match.group(1))
    return None


def readable_rates(text: str) -> str:
    return " ".join(text.split())


def age_rate(age: int) -> str:
    if age < 18:
        return "€9.91"
    if age == 18:
        return "€11.32"
    if age == 19:
        return "€12.74"
    return "€14.15"


def mentions_pay(chunk: dict) -> bool:
    text = f"{chunk['heading']} {chunk['text']}".lower()
    return "unpaid" in text or " paid" in f" {text}" or "not have to pay" in text


def candidate_pool(question: str, index: SearchIndex, scores: np.ndarray) -> list[dict]:
    order = np.argsort(scores)[::-1]
    pool = [index.chunks[i] | {"score": float(scores[i])} for i in order]
    pages = hinted_pages(question)
    if pages:
        routed = [chunk for chunk in pool if chunk["page_id"] in pages]
        if routed:
            pool = routed
    if asks_about_pay(question):
        pool = sorted(
            pool,
            key=lambda chunk: chunk["score"] + (0.08 if mentions_pay(chunk) else 0.0),
            reverse=True,
        )
    return pool[:EVIDENCE_K]


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.replace("\n", " "))
    return [part.strip() for part in parts if len(part.strip()) > 30]


def load_chunks() -> list[dict]:
    if CHUNKS_PATH.exists():
        return json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    pages = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    chunks = []
    for page in pages:
        for index, section in enumerate(page["sections"]):
            chunks.append(
                {
                    "chunk_id": f"{page['id']}-{index}",
                    "page_id": page["id"],
                    "title": page["title"],
                    "heading": section["heading"],
                    "text": section["text"],
                    "url": page["url"],
                    "page_updated": page.get("page_updated"),
                }
            )
    CHUNKS_PATH.write_text(json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8")
    return chunks


def get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL_NAME)
    return _model


def chunk_text(chunk: dict) -> str:
    return f"{chunk['title']}. {chunk['heading']}. {chunk['text']}"


def load_embeddings(chunks: list[dict]) -> np.ndarray:
    if EMBEDDINGS_PATH.exists():
        matrix = np.load(EMBEDDINGS_PATH)
        if len(matrix) == len(chunks):
            return matrix
    model = get_model()
    matrix = np.asarray(
        model.encode([chunk_text(chunk) for chunk in chunks], normalize_embeddings=True),
        dtype=np.float32,
    )
    np.save(EMBEDDINGS_PATH, matrix)
    return matrix


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    return {"method": "hybrid", "embedding_weight": 0.65, "threshold": 0.42}


class SearchIndex:
    def __init__(self) -> None:
        self.chunks = load_chunks()
        self.bm25 = BM25Okapi([tokenize(chunk_text(chunk)) for chunk in self.chunks])
        self.embeddings = load_embeddings(self.chunks)
        self.config = load_config()

    def scores(self, question: str, method: str) -> np.ndarray:
        bm25 = np.asarray(self.bm25.get_scores(tokenize(question)), dtype=np.float32)
        query = np.asarray(get_model().encode([question], normalize_embeddings=True)[0], dtype=np.float32)
        dense = self.embeddings @ query
        if method == "bm25":
            return bm25
        if method == "embedding":
            return dense
        bm25_norm = normalize(bm25)
        dense_norm = normalize(dense)
        weight = float(self.config.get("embedding_weight", 0.65))
        return weight * dense_norm + (1.0 - weight) * bm25_norm

    def confidence(self, question: str, method: str, chunk_index: int) -> float:
        if method == "bm25":
            return float(self.bm25.get_scores(tokenize(question))[chunk_index])
        query = np.asarray(get_model().encode([question], normalize_embeddings=True)[0], dtype=np.float32)
        return float(self.embeddings[chunk_index] @ query)


def normalize(values: np.ndarray) -> np.ndarray:
    low = float(values.min())
    high = float(values.max())
    if high - low < 1e-9:
        return np.zeros_like(values)
    return (values - low) / (high - low)


def get_index() -> SearchIndex:
    global _index
    if _index is None:
        _index = SearchIndex()
    return _index


def years_in(text: str) -> set[str]:
    return set(re.findall(r"\b20\d{2}\b", text))


OUT_OF_SCOPE_PLACES = (
    "united kingdom",
    "great britain",
    "england",
    "scotland",
    "wales",
    " uk ",
    "germany",
    "france",
    "spain",
    "united states",
    " usa ",
)

OUT_OF_SCOPE_TOPICS = (
    "usc",
    "universal social charge",
    "income tax",
    "passport",
    "weather",
    "medicine",
    " flu",
    "christmas bonus",
    "company pay me",
)


def asks_for_figure(question: str) -> bool:
    lowered = question.lower()
    return any(
        phrase in lowered
        for phrase in ("how many", "how much", "how long", "minimum", "maximum", "rate", "percentage")
    )


def sentence_score(question: str, sentence: str) -> float:
    terms = content_terms(question)
    overlap = len(terms & content_terms(sentence))
    score = float(overlap)
    if asks_for_figure(question) and re.search(r"\d", sentence):
        score += 1.5
    if "minimum" in question.lower() and "maximum" in question.lower():
        if "minimum" in sentence.lower() and "maximum" in sentence.lower():
            score += 3
    if "additional" in sentence.lower() and "additional" not in question.lower():
        score -= 1.5
    lowered_question = question.lower()
    lowered_sentence = sentence.lower()
    if "full time" in lowered_question or "full-time" in lowered_question:
        if "part-time" in lowered_sentence and "full-time" not in lowered_sentence:
            score -= 2
        if "full-time" in lowered_sentence:
            score += 1.5
    if "part-time" in lowered_question or "part time" in lowered_question:
        if "part-time" in lowered_sentence:
            score += 1.5
    if "have to pay" in lowered_question or "does my employer pay" in lowered_question:
        if "do not have to pay" in lowered_sentence or "does not have to pay" in lowered_sentence:
            score += 3
    if "paid" in lowered_question or " pay" in f" {lowered_question}":
        if "unpaid" in lowered_sentence or " paid" in f" {lowered_sentence}" or "not have to pay" in lowered_sentence:
            score += 2.5
    if "carry" in lowered_question and "carry" in lowered_sentence:
        score += 2
    if "carry" in lowered_question and "sick" not in lowered_question and "illness" not in lowered_question:
        if "sick" in lowered_sentence or "illness" in lowered_sentence:
            score -= 3
    return score


def select_evidence(question: str, candidates: list[dict]) -> tuple[dict, str]:
    best_chunk = candidates[0]
    best_quote = candidates[0]["text"]
    best_score = -1.0
    for chunk in candidates:
        sentences = split_sentences(chunk["text"]) or [chunk["text"]]
        ranked = sorted(sentences, key=lambda sentence: sentence_score(question, sentence), reverse=True)
        chosen = ranked[:2]
        if asks_for_figure(question) and not re.search(r"\d", " ".join(chosen)):
            numbered = next((sentence for sentence in ranked if re.search(r"\d", sentence)), None)
            if numbered and numbered not in chosen:
                chosen.append(numbered)
        if any(token in chosen[0].lower() for token in ("above", "below", "method 3")):
            index = sentences.index(chosen[0]) if chosen[0] in sentences else -1
            if 0 <= index < len(sentences) - 1 and sentences[index + 1] not in chosen:
                chosen.append(sentences[index + 1])
        chosen = keep_audience_sentence(question, sentences, chosen)
        chosen = keep_pay_sentence(question, sentences, chosen)
        quote = " ".join(chosen)
        age = asked_age(question)
        if age is not None and "rates" in chunk["heading"].lower():
            quote = readable_rates(chunk["text"])
        title_bonus = 0.8 if content_terms(question) & content_terms(chunk["title"]) else 0.0
        carry_bonus = 3.0 if "carry" in question.lower() and "carry" in chunk["heading"].lower() else 0.0
        audience_penalty = 0.0
        lowered_question = question.lower()
        if ("full time" in lowered_question or "full-time" in lowered_question) and "part-time" in chunk["heading"].lower():
            audience_penalty -= 3.0
        if ("full time" in lowered_question or "full-time" in lowered_question) and "full-time worker" in chunk["text"].lower():
            audience_penalty += 2.0
        if "parental leave" in lowered_question and "parent's leave" not in lowered_question and "parent’s leave" not in lowered_question:
            if "parent's leave" in chunk["title"].lower() or "parent’s leave" in chunk["title"].lower():
                audience_penalty -= 3.0
        if asks_about_pay(question) and "share" not in lowered_question and "partner" not in lowered_question:
            if "share" in chunk["heading"].lower() or "partner" in chunk["heading"].lower():
                audience_penalty -= 2.5
            if chunk["heading"].lower().startswith("what is "):
                audience_penalty += 1.5
        if "sick" not in lowered_question and "illness" not in lowered_question:
            if "on sick leave during a public holiday" in chunk["text"].lower():
                audience_penalty -= 3.0
        age = asked_age(question)
        if age is not None and "rates" in chunk["heading"].lower() and age_rate(age) in chunk["text"]:
            audience_penalty += 3.0
        score = (
            sentence_score(question, quote)
            + 0.15 * float(chunk["score"])
            + title_bonus
            + carry_bonus
            + audience_penalty
        )
        if score > best_score:
            best_score = score
            best_chunk = chunk
            best_quote = quote
    return best_chunk, best_quote


def keep_audience_sentence(question: str, sentences: list[str], chosen: list[str]) -> list[str]:
    lowered = question.lower()
    markers = []
    if "full time" in lowered or "full-time" in lowered:
        markers.extend(("full-time worker", "full-time employee", "work full time", "work full-time"))
    if "part-time" in lowered or "part time" in lowered:
        markers.extend(("part-time worker", "part-time employee", "part-time employees", "work part-time", "work part time"))
    if not markers:
        return chosen
    audience = [
        sentence
        for sentence in sentences
        if any(marker in sentence.lower() for marker in markers)
    ]
    if not audience:
        return chosen
    best = max(audience, key=lambda sentence: sentence_score(question, sentence))
    if best not in chosen:
        return [best, *chosen]
    return chosen


def keep_pay_sentence(question: str, sentences: list[str], chosen: list[str]) -> list[str]:
    if not asks_about_pay(question):
        return chosen
    pay_sentences = [
        sentence
        for sentence in sentences
        if "unpaid" in sentence.lower()
        or " paid" in f" {sentence.lower()}"
        or "not have to pay" in sentence.lower()
    ]
    if not pay_sentences:
        return chosen
    best = max(pay_sentences, key=lambda sentence: sentence_score(question, sentence))
    if best not in chosen:
        return [best, *chosen]
    return chosen


def ask(question: str, method: str | None = None, threshold: float | None = None) -> dict:
    question = question.strip()
    index = get_index()
    method = method or index.config.get("method", "hybrid")
    threshold = index.config.get("threshold", 0.42) if threshold is None else threshold
    if len(content_terms(question)) < 2:
        return refusal(question, "Ask a fuller question about Irish employment leave or pay.")

    scores = index.scores(question, method)
    order = np.argsort(scores)[::-1]
    top = candidate_pool(question, index, scores)
    best, quote = select_evidence(question, top)
    overlap = content_terms(question) & content_terms(quote + " " + best["heading"] + " " + best["title"])
    asked_years = years_in(question)
    padded = f" {question.lower()} "

    reason = None
    if any(place in padded for place in OUT_OF_SCOPE_PLACES):
        reason = "The saved pages cover employment rights in Ireland, not another country."
    elif any(topic in padded for topic in OUT_OF_SCOPE_TOPICS):
        reason = "The saved pages do not cover tax, passports, or weather."
    elif index.confidence(question, method, order[0]) < float(threshold):
        reason = "The saved pages do not contain a close enough match for this question."
    elif len(overlap) < 1:
        reason = "The closest page does not share the key terms in the question."
    elif asked_years and not (asked_years & years_in(best["text"] + " " + best["heading"] + " " + quote)):
        reason = "The closest page does not state the year asked in the question."

    if reason:
        result = refusal(question, reason)
        result["candidates"] = [
            {"title": item["title"], "heading": item["heading"], "score": round(item["score"], 3), "url": item["url"]}
            for item in top
        ]
        return result

    return {
        "question": question,
        "status": "answered",
        "answer": quote,
        "quote": quote,
        "source_title": best["title"],
        "source_heading": best["heading"],
        "source_url": best["url"],
        "page_updated": best.get("page_updated"),
        "score": round(float(best["score"]), 3),
        "method": method,
        "candidates": [
            {"title": item["title"], "heading": item["heading"], "score": round(item["score"], 3), "url": item["url"]}
            for item in top
        ],
        "note": "This quotes Citizens Information. It is not legal advice.",
    }


def refusal(question: str, reason: str) -> dict:
    return {
        "question": question,
        "status": "refused",
        "answer": "I cannot answer that from the saved Citizens Information pages.",
        "reason": reason,
        "note": "This tool only quotes the saved public pages. It is not legal advice.",
    }
