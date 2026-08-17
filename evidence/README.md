# Evidence from the earlier RAG attempt

These four reports were produced by the **second attempt** — a complete, working,
fully local RAG system over the Ordinance (PostgreSQL + pgvector, bge embeddings,
BM25, a reranker, and a local LLM through Ollama).

That codebase is **not included in this repository**. The reason is documented in
[`../docs/03-the-rag-system.md`](../docs/03-the-rag-system.md) §5: an independent
re-audit found that its live corpus still contained repealed law — two chunks of
a Schedule repealed in 2007, stored as in force, plus a fabricated `Part III`
label on 11 of 12 live Seventh Schedule chunks. Publishing a system whose single
claim is citation integrity, while it serves cancelled law as current law, would
be dishonest.

The **measurements**, however, are real, were produced by that system, and are
the quantitative backbone of the case study. They are reproduced here unedited.

| File | What it measures |
|---|---|
| `chunking_report.md` | Corpus coverage, v1 vs v2, chunk sizes, and the 27 questions v1 could never answer |
| `retrieval_report.md` | hit@1 / hit@3 / hit@5 on 91 questions, reranker and BM25 ablations, shortlist sizing, citation-location verification, confidence calibration |
| `model_comparison.md` | Three local models on the same 20 questions, scored by the same function |
| `full_eval_report.md` | A 10-question end-to-end run: accuracy, fabricated citations, answer usefulness |

## Headline numbers

| | |
|---|---|
| Chunks | 700 |
| Live sections covered | 363 / 363 (100%) |
| Retrieval hit@1 | 77 / 91 (85%) |
| Retrieval hit@5 | 89 / 91 (98%) |
| Citation locations verified | **455 / 455** |
| Best local model | `qwen2.5:3b-instruct`, 14 / 20 |
| Fabricated citations in the end-to-end run | **0 / 10** |

## Three results that came out badly, and are published anyway

1. **The reranker made things worse.** `ms-marco-MiniLM-L-6-v2` scored below the
   no-reranker baseline (hit@5 88/91 vs 89/91) at 9× the latency. It was switched
   off.
2. **Hybrid search made things worse.** The measured best BM25 weight on this
   corpus was 0.0 — i.e. keyword search off entirely.
3. **The confidence score failed calibration.** Out-of-scope questions reached
   0.995 while correct answers started at 0.040. No threshold separates them,
   because a similarity score measures *"is this about the same topic"*, not
   *"does this answer the question"*.

An earlier version of `chunking_report.md` also claimed **86.6% coverage**. That
number came from a biased denominator (217 of 427 contents entries — the subset
matching a rigid pattern, which is also the easiest subset to capture). It is
corrected in the file to 51.2% / 100.0%, and the correction is left visible on
purpose.
