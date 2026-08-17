# The RAG system that was built, and what it measured

This page documents the second attempt — a complete, working, fully local RAG
system over the Ordinance. Its **measurements are in `evidence/`**; its code is
not in this repository. The reason is in section 5.

Every number here comes from a saved report file in `evidence/`, not from memory.

---

## 1. Architecture

```
PDF ─► extract ─► clean ─► chunk ─┬─► embed (bge-base-en-v1.5) ─► PostgreSQL + pgvector
                                  └─► BM25 index (rank-bm25)

question ─► embed ─► vector search ─┐
          └─► BM25 search ──────────┴─► merge ─► rerank ─► top-k passages
                                                              │
                                              ┌───────────────┘
                                              ▼
                            Ollama (local LLM) with a grounded prompt
                                              │
                                              ▼
                          citation verification ─► confidence score ─► answer
```

| Layer | Choice | Why |
|---|---|---|
| Language model | `qwen2.5:3b-instruct` via **Ollama** | Free, Apache-2.0, runs on 16 GB RAM with no GPU |
| Embeddings | `BAAI/bge-base-en-v1.5` | Strong quality, acceptable on CPU |
| Keyword search | `rank-bm25` | Catches exact terms that vector search misses |
| Reranker | `ms-marco-MiniLM-L-6-v2` | Evaluated, then **switched off** — see below |
| Store | **PostgreSQL + pgvector** | One database for rows and vectors |
| Packaging | **Docker Compose** | Database starts with one command |

Nothing in it was paid or cloud-hosted.

---

## 2. Corpus

From `evidence/chunking_report.md`:

| | v1 | v2 |
|---|---|---|
| Total chunks | 191 | **700** |
| From the main body | 191 | 461 |
| From the Schedules | **0** | 175 |
| Unique sections captured | 190 | 371 |
| Live sections covered | 186 / 363 (51.2%) | **363 / 363 (100%)** |
| Test questions whose answer was absent from the corpus | 27 / 84 | **0 / 84** |

v1 produced **zero** chunks from the Schedules — pages 507–821 of the source file
were skipped entirely. Those pages hold every tax rate table and every exemption
in the Ordinance, which is why 27 of 84 questions were unanswerable no matter
which model was used.

v2 also produced **64 repeal stubs** — one per repealed section, recording the
fact of repeal and the Act that did it, and carrying **none** of the repealed
wording. So *"was section 62 repealed?"* is answerable without cancelled law
entering the corpus.

Chunk sizes: median 378 tokens, mean 442, max 900. No chunk exceeds 1,000 tokens,
so five fit comfortably in the model's context.

### A note on a number that was wrong

An earlier version of that report claimed **86.6% coverage**. That figure came
from dividing by 217 — the subset of contents entries that happened to match a
rigid three-line pattern. Those 217 are the single-line titles, which are also
the easiest to capture, so the sample was biased in the project's favour. The
corrected denominator is all 427 identifiers on the contents page, of which 64
are marked "Omitted", leaving 363 in force. The report now says 51.2% and 100.0%.

Quoting a percentage from a filter nobody checked for bias is its own class of
bug, and it is worth naming.

---

## 3. Retrieval, measured on 91 questions

From `evidence/retrieval_report.md`. No language model is involved in these
numbers — they measure only whether the right passage is found.

| Setup | hit@1 | hit@3 | hit@5 | Time / question |
|---|---|---|---|---|
| Vector search only | 77/91 (85%) | 87/91 (96%) | **89/91 (98%)** | 0.12 s |
| + BM25 at equal weight | 76/91 (84%) | 84/91 (92%) | 86/91 (95%) | 0.10 s |
| + BM25 at weight 0.0 | 77/91 (85%) | 87/91 (96%) | **89/91 (98%)** | 0.10 s |

**Hybrid search made this corpus worse.** The measured best BM25 weight was 0.0 —
i.e. off. It is written up rather than quietly dropped.

### The reranker was measured, then switched off

| Reranker | hit@1 | hit@5 | Time / question |
|---|---|---|---|
| None | 77/91 (85%) | **89/91 (98%)** | 0.10 s |
| `ms-marco-MiniLM-L-6-v2` | 76/91 (84%) | 88/91 (97%) | 0.95 s |

The reranker cost 9× the latency and scored below the baseline. A reranker is
only worth its cost if it beats the baseline; here it did not.

### Shortlist size matters more than the reranker

The reranker can only reorder what it is handed. For *"what is taxable income?"*
the correct section sat at rank 19 in the first-stage search, so a shortlist of
12 discarded the right answer before the reranker ever saw it.

| Shortlist | hit@1 | hit@5 | Time |
|---|---|---|---|
| **8** | **77/91** | 88/91 | 0.60 s |
| 12 | 76/91 | 88/91 | 0.86 s |
| 24 | 76/91 | 87/91 | 1.68 s |
| 40 | 75/91 | 87/91 | 3.03 s |

### Citation locations were verified separately

`hit@k` asks one question: was the right passage found? It says nothing about
whether the location printed beside it is real. Those are different promises, so
they were measured separately — every citation checked against the PDF: the
printed folio, the Schedule whose span covers it, the Part and Division actually
in force there, and that the text carries no footnote or cancelled wording.

| Citations shown | Locations that check out | Wrong |
|---|---|---|
| 455 | **455** | 0 |

This check is what caught the Seventh Schedule defect described in section 5.

---

## 4. The confidence score failed calibration, and that is a result

A confidence score is only useful if it is high when the answer is right and low
when it is not. Measured:

| Group | Count | Lowest | Median | Highest |
|---|---|---|---|---|
| Right section ranked first | 77 | 0.040 | 0.994 | 1.000 |
| Missed entirely | 3 | 0.025 | 0.990 | 0.994 |
| Out of scope (no answer exists) | 18 | 0.000 | 0.192 | 0.995 |

**The groups overlap and no threshold separates them.** Out-of-scope questions
reach 0.995 while correct answers start at 0.040.

The reason is worth stating plainly: a similarity score answers *"is this passage
about the same topic?"*, not *"does this passage answer the question?"*. Ask
about the sales tax rate on imports and retrieval correctly returns an **income**
tax rate table — same topic, wrong law, high score, no answer.

The score does catch questions from a completely different world: 10 of 18
out-of-scope questions scored below 0.30, and *"what is the capital city of
Pakistan?"* scored 0.000. It is blind to the ones from the world next door.

The system therefore based confidence mainly on whether the model itself said it
could not find the answer, and on whether its citations verified — using the
retrieval score only as a supporting signal.

---

## 5. Generation, and why the project stopped here

Three local models on the same 20 questions, scored by the same function
(`evidence/model_comparison.md`):

| Model | Correct | Cited right source | Usable answer | Fabricated citations | Avg time |
|---|---|---|---|---|---|
| `gemma3:4b` | 12/20 | 10/15 | 14/15 | 4 | 63 s |
| **`qwen2.5:3b-instruct`** | **14/20** | 13/15 | 14/15 | 3 | 70 s |
| `llama3.2:3b` | 12/20 | 10/15 | 14/15 | 4 | 64 s |

"Correct" required all three of: the right section, an explanation, or a correct
refusal. A bare `[Section 3]` was not counted as a correct answer — an earlier
comparison had counted it, and picked a different winner as a result.

A 10-question end-to-end run (`evidence/full_eval_report.md`) scored 80% with
**0 fabricated citations** — but flagged **8 of 10 answers as too short to be
useful**. The safety property held; the usefulness property did not.

### The defect that ended it

An independent re-audit then found repealed law still in the live corpus:

| | |
|---|---|
| Chunks holding the repealed pre-2007 Seventh Schedule, stored in-force | 2 (4,311 chars) |
| Live Seventh Schedule chunks carrying a fabricated `Part III` | 11 of 12 |
| Live chunks with footnote lines spliced into a sentence | 17 of 644 |
| Live chunks quoting removed wording verbatim | 3 |

Ask *"how are the profits of a banking company computed?"* and the system
returned correct text under `Seventh Schedule, Part III, printed page 748` — a
Part that exists only inside cancelled law quoted in a footnote. Retrieval scored
it `hit@1: true`.

For a project whose entire premise was citation integrity, that is a
disqualifying defect, and it lived in the ingestion layer — not in the model, not
in the retriever.

That is why the work in this repository exists, and why the v2 code is not
shipped alongside it: publishing a system that serves repealed law as current law
would contradict the one property it claims.

---

## 6. What carried forward

| From v2 | Kept? |
|---|---|
| Postgres + pgvector schema, Docker packaging | Yes — design validated, not re-shipped |
| bge-base embeddings on CPU | Yes |
| Measured decision to drop the reranker and BM25 | Yes — a real finding |
| Citation-verification-as-a-separate-metric | **Yes — the most valuable idea in the project** |
| Heuristic footnote stripping | **No — replaced by the separator rule** |
| Header-derived chapter labels | **No — replaced by in-body headings** |
| Constant page-number offset | **No — derived per page** |
