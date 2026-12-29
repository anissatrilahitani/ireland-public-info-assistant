# Model card: Ireland Public Information Assistant

## Intended use

Help a reviewer see whether a question about Irish employment leave or pay can be answered from a small set of saved Citizens Information pages, and show the quote and the source.

The tool is a portfolio demonstration. It is not a legal adviser, an HR case system, or a substitute for Citizens Information or the Workplace Relations Commission.

## Out of scope

- Tax, USC, passports, weather, medicine, and Leap card prices
- Employment rights in another country
- Personal contract terms that are not stated on the saved pages
- Live monitoring of Citizens Information updates

## System

| Item | Choice |
| --- | --- |
| Corpus | 12 Citizens Information pages, 228 headed sections |
| Retrieval chosen on validation | Sentence embeddings, `all-MiniLM-L6-v2` |
| Baselines | BM25 and hybrid retrieval |
| Answer style | Extractive quote |
| Refusal threshold | 0.55 cosine similarity |
| Citation | Page title, section heading, URL, and page date |

If the question names a page topic, retrieval stays on that page. Age-rate questions use the published minimum-wage rates table.

## Evaluation

Validation: 11 questions, used only to choose the method and threshold.

Held-out test: 24 questions. Embedding retrieval answered 18/18 answerable questions with the required page and fact, and refused 6/6 unsupported questions.

Challenge: 8 harder questions, scored after the method was chosen. The selected method scored 8/8. Some earlier challenge failures were inspected while the retrieval rules were being fixed, so this set is not a clean unseen test.

BM25 test accuracy was 87.5%, with one false answer. Hybrid retrieval at weight 0.65 also scored 100% on the held-out test. Embedding retrieval was selected because validation tied and the selection rule prefers embeddings when the other scores are equal.

## Risks

- A high score on 24 hand-written questions can hide a weak quote on a new wording.
- The saved pages can go out of date.
- A quote can be legally incomplete even when the page is cited correctly.
- The refusal rules include hand-written topic checks. A new out-of-scope topic may still be answered if it looks close to the saved pages.

## Data and licence note

The source pages are public Citizens Information pages. This project stores a local copy for retrieval and evaluation. Check the site terms before any use beyond a personal portfolio demonstration.
