# Why I stopped, and what I would do differently

## What was actually finished

| | Status |
|---|---|
| Structural analysis of all 802 pages | Complete, reproducible |
| Zone splitter (P0-a) with a lossless gate | Complete — 100% character coverage |
| Structural parser (P0-b) | Complete — 13 chapters, 64 parts, 52 divisions, 15 schedules, 369 sections |
| Table extractor (P0-c) with live/footnote classification | Complete — 121 live, 84 footnote, 0 straddling |
| 46 regression tests, ruff clean | Complete |
| Marker↔footnote resolver, repeal stubs | **Designed, not built** |
| Chunk builder on top of the new structure | **Designed, not built** |
| Embeddings / retrieval / generation rebuilt on the new corpus | **Not started** |
| API and web interface | **Not started** |

The design for the unbuilt parts is written up in
[`01-document-analysis.md`](01-document-analysis.md) — the chunk schema, the seven
chunk types, the overlap strategy and the five-tier validation plan. It is a plan,
and this file says so rather than implying more was done than was.

## Why stop here

Three honest reasons.

**1. The remaining work was large, and it was more of the same.**
The marker↔footnote resolver has to handle numbering that restarts per page,
markers whose footnotes are printed on a later page, footnotes that continue
across a page break, and non-numeric `*` markers. Then 1,140 repeal stubs. Then
seven chunk types. Then re-embedding, re-evaluation, an API and a frontend. At
the standard the first three stages were held to, that is several more weeks, and
every week of it is document engineering rather than anything a portfolio reader
would recognise as machine learning.

**2. The citation format is intrinsically hard to present.**
A correct citation here reads *"Section 149 – Salary, Chapter X Part V Division
III, printed page 308"* — and on 11 pages the printed folio is itself wrong, so it
needs a verification flag next to it. Getting that in front of a user in a way
that is both honest and readable is a genuine design problem, and it exists
because of the source document, not because of anything I could simplify.

**3. The interesting result was already in hand.**
The thing worth showing is not a chatbot. It is the measured account of a
document that defeats the standard recipe, and a pipeline that survives it. That
result is complete. Finishing the chatbot would have added polish, not insight.

## What I would do differently

**Measure the corpus before choosing an architecture.**
I picked embeddings, a reranker and a hybrid search before I knew that 42% of the
extracted text was repealed law. Every one of those choices was reasonable and
none of them addressed the actual failure mode. One afternoon spent measuring the
footnote share would have reordered the whole project.

**Never trust a metric that cannot see the failure you care about.**
`hit@k` reported 85% while the corpus was serving a Schedule repealed in 2007.
The metric was working exactly as designed; it simply measured a different promise
than the one the project was making. Retrieval quality and citation validity are
two different properties and need two different measurements — which is why
`evidence/retrieval_report.md` reports 455/455 verified locations as a separate
table.

**Prefer typography over heuristics on a typeset document.**
The three heuristics that failed — a length threshold, a marker-`1` regex, a
constant page offset — were all attempts to infer structure statistically. The
separator rule, the bold heading and the per-schedule indent are all things the
document itself draws on the page. Every one of them replaced a heuristic that
had a measured failure rate with a rule that has none.

**Write the test at the moment of the fix.**
Three of the 46 tests exist because I made the mistake first: a bold-only heading
test that found 14 of 15 Schedules, a bold-based rule detector that dropped the
Fourth Schedule's rule 1, and a zone splitter that classified ~750 of 802 page
numbers as footnotes because two checks were in the wrong order. All three passed
a casual eyeball. Only a test that names the specific failure catches them.

**Pick the document before picking the problem.**
The Ordinance is a poor first choice for a retrieval system, and that is a
statement about the document, not about the technique. A corpus that arrives as
structured records — with stable public identifiers and no superseded layer — lets
the same architecture be built and evaluated in a fraction of the time. The
architecture was never the hard part.

## What this pipeline is good for

If you are building retrieval over a typeset legal or regulatory PDF, four things
here transfer directly:

1. **Split zones on the drawn footnote separator, re-derived per page.** Not font
   size, not position, not a length threshold.
2. **Take labels from in-body headings, never from the running header** — and
   record the conflict when they disagree instead of silently preferring one.
3. **Classify every table against the separator before rendering it.** A repealed
   rate table is typographically identical to a live one.
4. **Measure citation validity separately from retrieval quality.** They are
   different promises and one can pass while the other fails.
