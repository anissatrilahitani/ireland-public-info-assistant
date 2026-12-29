# Decision memo: whether to use the public-information assistant

**To:** HR operations reviewer  
**From:** Anissa Tri Lahitani  
**Subject:** Cited answers from saved Citizens Information employment pages

## Decision

Use the assistant only as a cited lookup over the 12 saved pages. Do not use it as an HR decision tool, and do not treat a quoted sentence as legal advice.

On the held-out test set, embedding retrieval answered 18 of 18 supported questions with the required page and fact, and refused 6 of 6 unsupported questions. BM25 scored 87.5% on the same test and gave one false answer. Hybrid retrieval also scored 100% on that test. Embedding retrieval was selected because the validation scores tied and the selection rule prefers embeddings when the other scores are equal.

## What the tool is for

A reviewer can ask a plain question, read the quoted sentence, and open the Citizens Information page. That is useful when the question is already covered by the saved leave and pay pages.

The tool should refuse when the question is about another country, tax, or a topic the pages do not cover. On the test set it refused a UK sick-leave question, a Christmas bonus question, a USC question, a 2019 minimum-wage question, a medicine question, and a Leap card price question.

## Why the score is not enough

The validation, test, and challenge sets are small and hand-written from the same pages. A perfect held-out score shows that the current rules work on those questions. It does not show that the tool can handle a live employee question, a contract exception, or a page that changed after 29 December 2026.

The challenge set was written after the first build. Some of those failures were inspected before the final page-routing and quote rules were fixed. The later 8/8 challenge score should be read with that limit.

## Operating rule

1. Read the quote and open the source page before using the answer.
2. If the tool refuses, do not rephrase the question until it answers. Check Citizens Information or the WRC instead.
3. Fetch the pages again before relying on a rate or a leave rule.
4. Keep the tool away from case decisions, disciplinary issues, and personal contract disputes.

## Limits

- The corpus is 12 pages, not Irish employment law.
- The answer is a quote from the saved copy, which may lag the live page.
- Sick leave, minimum wage, and public-holiday rules have conditions that a short quote can leave out.
- The tool does not know the employee's contract, sector, or hours unless the question states them and the page covers that case.
