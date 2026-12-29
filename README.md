# Ireland Public Information Assistant

Applied AI portfolio project for roles that need grounded answers, citations, and a clear refusal when the source does not support the question.

The tool answers questions about Irish employment leave and pay by quoting saved Citizens Information pages. It does not generate free legal advice.

## Business question

Can a staff member get a cited answer from public Irish employment pages, and will the tool refuse when those pages do not support the question?

## Why this matters

Large employers in Ireland already have HR, payroll, and employee-relations teams. A useful assistant in that setting has to show the source, stay inside the saved pages, and refuse tax, passport, medical, or other-country questions. A fluent answer without a citation is not enough.

## Data

| Source | Use |
| --- | --- |
| Citizens Information employment pages | 12 public pages on leave, public holidays, sick pay, and the minimum wage |
| Saved HTML | Local copy fetched on 29 December 2026 |
| Extracted sections | 228 sections used as the retrieval corpus |

The pages cover annual leave, public holidays, sick leave, minimum wage, maternity leave, paternity leave, parental leave, parent's leave, adoptive leave, carer's leave, domestic violence leave, and employees' rights.

Page dates on the saved copies run from 14 February 2025 to 2 December 2026. The tool quotes those saved copies. It does not watch the live site for later updates.

## Method

1. Download the pages with `scripts/fetch_pages.py` and rebuild the corpus with `scripts/build_corpus.py`.
2. Split each page into headed sections.
3. Compare three retrieval methods:
   - BM25
   - sentence embeddings from `sentence-transformers/all-MiniLM-L6-v2`
   - a hybrid of the two
4. If the question names a leave type, a public holiday, or an age rate, keep the evidence on that page.
5. Choose the quoted sentences from the strongest sections. The answer stays extractive.
6. Refuse when the question is too short, names another country, asks about tax or another out-of-scope topic, falls below the confidence threshold, or asks for a year that the chosen section does not state.
7. Choose the method and threshold on 11 validation questions. Report 24 held-out test questions and 8 later challenge questions separately.

## Result

Embedding retrieval was selected, with refusal threshold 0.55.

| Method | Test accuracy | Answerable correct | Unsupported questions refused | False answers |
| --- | --- | --- | --- | --- |
| BM25 | 87.5% | 16/18 | 5/6 | 1 |
| Hybrid | 100% | 18/18 | 6/6 | 0 |
| Embedding | 100% | 18/18 | 6/6 | 0 |

On the later challenge set, the selected method scored 8/8. That set was written after the first system was built, and some failures on it were inspected before the final retrieval rules were fixed. The perfect scores come from small hand-written sets. They are not evidence that the tool is ready for live HR use.

BM25 answered a Leap card price question from a minimum-wage page, and it missed the adoptive-leave length and the Good Friday rule. Embedding retrieval refused the Leap card question and quoted the right pages on the held-out test.

## Run

The public demo is at [https://ireland-public-info-assistant.streamlit.app](https://ireland-public-info-assistant.streamlit.app).

To run it locally:

```powershell
python -m pip install -r requirements.txt
python scripts/build_corpus.py
python scripts/evaluate.py
python -m streamlit run streamlit_app.py
```

The same answers are also available from the FastAPI page:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8767
```

Open `http://127.0.0.1:8767/`.

The first start loads the embedding model. `scripts/fetch_pages.py` downloads the pages again if a fresh copy is needed.

## Limits

- The corpus is 12 Citizens Information pages, not the full site and not the statute book.
- Answers quote the saved page. They do not interpret a contract, a sectoral agreement, or an unusual work pattern.
- The evaluation questions were written by hand from the same pages.
- A later update on Citizens Information will not appear until the pages are fetched again.
- This is not legal advice.
