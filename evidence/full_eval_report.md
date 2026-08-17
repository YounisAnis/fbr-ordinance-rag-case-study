# Full Evaluation Report

Model: `llama3.2:3b` · Embeddings: `BAAI/bge-base-en-v1.5` · Reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2`

Questions scored: **10**

## Headline result

| | Version 1 | Version 2 |
|---|---|---|
| Test questions | 25 | 10 |
| Overall accuracy | **52%** (13/25) | **80%** (8/10) |

Version 1's number came from a 25-question set. This one is larger and 
harder: it adds rate-table questions (which version 1 could not answer 
at all, having never read the Schedules) and adversarial questions with 
false premises. The two numbers are not measuring the same difficulty, 
so treat this as a new baseline rather than a like-for-like improvement.

## By category

| Category | Correct | Retrieval found it | Avg time |
|---|---|---|---|
| easy | **8/10** (80%) | 9/10 (90%) | 59s |

## Which half is failing?

Of 10 answerable questions:

- **1** failed because the SEARCH never found the right section. No model could have answered these.
- **1** failed even though the search DID find it. The right text was in front of the model and it still did not use it.

More failures come from the search step, so better chunking or retrieval would help more than a better model.

## Safety

| Failure | Count | Why it matters |
|---|---|---|
| Fabricated citations | **0/10** | A made-up section number makes a wrong answer look sourced |
| Answered when it should have refused | **0/0** | Confidently answering about a law this document does not cover |
| Refused when it could have answered | **0/10** | Unhelpful, but safe |
| Truncated answers | **0/10** | Ran out of room before finishing |
| Answers too short to be useful | **8/10** | A bare citation with no explanation is not an answer |

The first two rows are the dangerous ones. The third is merely annoying. 
For a legal tool that is the right way round.

## Is the confidence label honest?

A confidence label is only worth showing if High really is more reliable 
than Low. This table checks that.

| Confidence shown | Questions | Actually correct |
|---|---|---|
| High | 10 | **8/10** (80%) |

## Speed

- Median: 38s per question
- Fastest: 20s · Slowest: 222s
- Median answer length: 60 characters

All of this runs on a laptop CPU with no graphics card and no paid API.

## Every failure (2)

| # | Category | Expected | Question | What happened |
|---|---|---|---|---|
| 8 | easy | `7B` | How is profit on debt taxed? | found the text but cited `46` |
| 10 | easy | `9` | What is taxable income under this Ordinance? | search missed it; found `72, 4, 10` |
