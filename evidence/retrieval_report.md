# Retrieval Report

Measured on the search stage only -- no AI model is involved, so these
numbers show purely whether the right section is being found.

## 1. Does each search stage help?

| Setup | hit@1 | hit@3 | hit@5 | Time per question |
|---|---|---|---|---|
| Meaning search only | 77/91 (85%) | 87/91 (96%) | **89/91 (98%)** | 0.12s |
| + keyword search, equal weight | 76/91 (84%) | 84/91 (92%) | **86/91 (95%)** | 0.10s |
| + keyword search, weight 0.0 | 77/91 (85%) | 87/91 (96%) | **89/91 (98%)** | 0.10s |
| + direct section lookup | 77/91 (85%) | 87/91 (96%) | **89/91 (98%)** | 0.10s |

## 2. Which reranker is better on our data?

Both are free and open source. The only way to choose honestly is to
measure them on our own questions.

| Reranker | hit@1 | hit@3 | hit@5 | Time per question |
|---|---|---|---|---|
| No reranker (baseline) | 77/91 (85%) | 87/91 (96%) | **89/91 (98%)** | 0.10s |
| ms-marco-MiniLM-L-6-v2 (small, fast) | 76/91 (84%) | 87/91 (96%) | **88/91 (97%)** | 0.95s |

A reranker is only worth its cost if it beats the baseline. If it does
not, the honest thing is to leave it switched off and say so.

Note that the bigger, slower model is not automatically the better one.
bge-reranker-base is multilingual (built on XLM-RoBERTa); ms-marco-MiniLM
is English-only and trained specifically for ranking search results, which
is exactly our job here.

## 3. How much should keyword search count?

Keyword search feeds the shortlist that the reranker then re-orders, so
its weight has to be judged on the FINAL result, not on the shortlist.
Both columns are shown, because they do not always agree.

| Keyword weight | Shortlist only: hit@1 / hit@5 | With reranker: hit@1 / hit@5 |
|---|---|---|
| 0.0 | 77/91 / 89/91 | **76/91 / 88/91** |
| 0.2 | 76/91 / 86/91 | **76/91 / 88/91** |
| 0.4 | 75/91 / 86/91 | **76/91 / 88/91** |
| 0.6 | 76/91 / 86/91 | **76/91 / 88/91** |
| 1.0 | 76/91 / 86/91 | **75/91 / 88/91** |

**Best setup: keyword weight 0.0** -- hit@1 76/91, hit@5 88/91.
Put `BM25_WEIGHT=0.0` in your .env file.

## 3b. How big should the shortlist be?

The reranker can only choose from the shortlist it is handed. Anything
the first search ranks below the cut-off is gone for good.

We found this out the hard way. For "what is taxable income?", the
correct section sat at rank 19 in the search -- so a shortlist of 12
threw the right answer away before the reranker ever saw it.

| Shortlist size | hit@1 | hit@3 | hit@5 | Time per question |
|---|---|---|---|---|
| 8 | 77/91 (85%) | 88/91 (97%) | **88/91 (97%)** | 0.60s |
| 12 | 76/91 (84%) | 87/91 (96%) | **88/91 (97%)** | 0.86s |
| 24 | 76/91 (84%) | 87/91 (96%) | **87/91 (96%)** | 1.68s |
| 40 | 75/91 (82%) | 87/91 (96%) | **87/91 (96%)** | 3.03s |

**Best: shortlist of 8** -- hit@1 77/91, 
hit@5 88/91, 0.60s per question.
Put `RETRIEVE_TOP_K=8` in your .env file.

## 4. Questions still missed  (setup: shortlist 8, keyword weight 0.0)

| # | Needed | Found instead | Question |
|---|---|---|---|
| 10 | `9` | `4, 10, 66, 18, 4AB` | What is taxable income under this Ordinance? |
| 57 | `127` | `136, 124A, 122D, 131, 129` | How does a taxpayer appeal against an assessment? |
| 74 | `Second Schedule` | `100C, 100C, 61, 100C, 44` | What exemptions are available to charitable institutions? |

## 4b. Do the citations point where they say?

hit@k above asks one question only: was the right passage found?
It says nothing about whether the location printed beside that
passage is real. Those are two different promises, so they are
measured separately.

Every chunk shown is checked against the PDF itself: the printed
page must be the folio on that page, the Schedule must be the one
whose span covers it, the Part and Division must be headings that
are actually in force there, and the text must carry no footnote
or cancelled wording.

| Citations shown | Locations that check out | Wrong |
|---|---|---|
| 455 | **455** | 0 |

Every location checks out.

This is the check that question 81 used to fail. Asked how the
profits of a banking company are computed, retrieval scored
hit@1 while printing `Seventh Schedule, Part III, printed page
748` -- a Part that exists only in the pre-2007 Schedule quoted
inside a footnote on page 750.

## 5. Calibrating the confidence thresholds

A confidence score is only useful if it is HIGH when we found the right
section and LOW when we did not. The three groups below must separate.
If they overlap, the score is telling the user nothing.

| Group | Count | Lowest | Middle | Highest |
|---|---|---|---|---|
| Right section ranked first | 77 | 0.040 | 0.994 | 1.000 |
| Missed entirely | 3 | 0.025 | 0.990 | 0.994 |
| Out of scope (no answer exists) | 18 | 0.000 | 0.192 | 0.995 |

**The groups overlap, and that is a real finding, not a bug.**

Out-of-scope questions reach 0.995, while correct 
answers start at 0.040. No threshold can separate them.

The reason is that a search score answers a different question than we 
assumed. It measures *is this passage about the same topic*, not *does 
this passage answer the question*. Ask about the sales tax rate on 
imports and the search correctly returns an income tax rate table -- 
same topic, wrong law. High score, no answer.

The score does still catch questions from a completely different 
world: 10 of 18 out-of-scope questions scored 
below 0.30 ("what is the capital city of Pakistan?" scored 
0.000). It is blind to the ones from the world next door.

**What we do about it:** confidence is based mainly on whether the AI 
model itself says it could not find the answer, and on whether its 
citations check out. The retrieval score is used only as a supporting 
signal. See the notes in `confidence_scoring.py`.

## 6. A worked example

Question: *What is the tax on dividends?*

| Rank | Source | Reranker | Meaning | Keyword |
|---|---|---|---|---|
| 1 | Section 5 - Tax on dividends (Chapter II: CHARGE OF TAX), printed page 35 | 0.9969 | 0.7445 | 0.0 |
| 2 | Section 150 - Dividends (Chapter X: PROCEDURE, Part V), printed page 310 | 0.9881 | 0.7338 | 0.0 |
| 3 | First Schedule, Part I, Division III, printed page 498 | 0.9227 | 0.6972 | 0.0 |
| 4 | First Schedule, Part III, Division I, printed page 522 | 0.7993 | 0.6834 | 0.0 |
| 5 | Section 94 - Principles of taxation of companies (Chapter V: PROVISIONS GOVERNING PERSONS, Part IV), printed page 159 | 0.6887 | 0.6523 | 0.0 |
