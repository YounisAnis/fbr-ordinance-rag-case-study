# Document analysis: Income Tax Ordinance, 2001

Reference description of the source document and of the ingestion design built on
top of it. Every measurement was produced by code in this repository against
`data/income_tax_ordinance_2001.pdf` (802 pages).

---

## 1. File profile

| | |
|---|---|
| Pages | 802 |
| Page size | 504 × 648 pt (7″ × 9″), identical on every page, rotation 0 |
| Encryption | none |
| Images in the entire file | **1** — born-digital text, OCR never required |
| Producer | Nitro Pro 8 |
| Fonts | ArialMT, Arial-BoldMT, Arial-Italic / BoldItalic, TimesNewRomanPSMT, Century, Wingdings2 |
| Body text | 1,094,215 characters |
| Footnote text | 800,779 characters (**42.26%**) |
| Bookmarks | 3, all pointing at page 1 — merge boundaries of the source files, not a usable outline |

The published file also carries a cover page and an 18-page table of contents.
Those 19 pages were removed before analysis: they carry no folio numbers and the
running-header rule does not apply to them. Page 1 of this file is the first page
of the Ordinance body.

---

## 2. Page anatomy

Every page has the same four zones:

```
y 36 – 50    RUNNING HEADER      12 pt Arial-Bold, followed by underscores
y ~ 49       header rule         drawn line, x0 = 72
y 55 – ~600  BODY                10 pt ArialMT / Arial-BoldMT
   ... anywhere in that span ...
[FOOTNOTE SEPARATOR RULE]        drawn line: x0 = 72, width = 144, height < 3
   below it                      FOOTNOTE zone, mostly 8 pt
y ~ 604      PAGE NUMBER         bottom-centre, 12 pt
```

### The footnote boundary

The drawn separator is the only reliable boundary.

| | |
|---|---|
| Pages carrying it | 712 |
| Pages without it (verified: genuinely no footnotes) | 90 |
| Distinct y-positions | **349** |
| Range | y = 67.58 … 582.82 |

Font size cannot substitute for it — see [`02-the-traps.md`](02-the-traps.md) §1.

### Page numbers

`printed_page == pdf_page` on 791 pages. On 11 (169, 205, 214, 221, 417, 456,
480, 488, 514, 518, 519) the document prints a different number. These are typos
in the source. `pdf_page` is the citation key; `printed_page` is stored beside it
with a match flag.

---

## 3. Structure map

Derived from bold in-body headings, **not** from the running header.

### Chapters (pages 1–487)

| Chapter | Title | Pages |
|---|---|---|
| I | Preliminary | 1–31 |
| II | Charge of Tax | 32–45 |
| III | Tax on Taxable Income | 46–136 |
| IV | Common Rules | 137–147 |
| V | Provisions Governing Persons | 148–168 |
| **VI** | **Special Industries** | **169–187** |
| VII | International | 188–204 |
| VIII | Anti-Avoidance | 205–213 |
| IX | Minimum Tax | 214–220 |
| X | Procedure | 221–416 |
| XI | Administration | 417–455 |
| XII | Transitional Advance Tax Provisions | 456–479 |
| XIII | Miscellaneous | 480–487 |

### Schedules (pages 488–802)

| Schedule | Pages | Internal structure |
|---|---|---|
| First | 488–554 | Parts I, II, IIB, III, IV → Divisions → rate tables |
| Second | 555–697 | Parts I–IV → numbered clauses `(1)…(153)` |
| Third | 698–700 | Parts I–III, depreciation tables |
| Fourth | 701–705 | Insurance rules |
| Fifth | 706–714 | Parts I–II, petroleum / mineral rules |
| Sixth | 715–730 | Parts I–III, fund rules |
| Seventh | 731–750 | Banking company rules |
| Eighth | 751–754 | Capital gains on listed securities |
| Ninth | 755–760 | Parts I–III, trader rules |
| **Tenth** | **761–767** | Non-ATL rules |
| **Eleventh** | **768–773** | Builder / developer rules (s.100D) |
| Twelfth | 774–795 | Parts I–III, PCT code lists |
| Thirteenth | 796–798 | Named institutions (s.61) |
| Fourteenth | 799–800 | SME rules (s.100E) |
| Fifteenth | 801–802 | Economic transaction thresholds (s.114C) |

The bold ranges are the two where the running header contradicts the body.

### Totals

| Element | Count |
|---|---|
| Chapters | 13 |
| Parts | 64 |
| Divisions | 52 |
| Schedules | 15 |
| Sections | 369 |
| Schedule units (clauses / rules / entries) | 416 |
| **Structural units total** | **785** |

Verified omitted sections, absent from the live body:
`17, 52, 62, 93, 135, 157, 184, 185, 186, 187, 188, 189, 190, 232`.

### Heading typography

| Element | Signal |
|---|---|
| CHAPTER / PART / DIVISION / SCHEDULE | ≥12 pt **or** fully bold, whole-row pattern match |
| Section heading | left margin (x0 ≤ 110) + bold run ≥ 9.5 pt |
| Schedule unit marker | that Schedule's own modal left indent, derived per Schedule |

Each replaced a simpler rule that had a measured failure — see
[`02-the-traps.md`](02-the-traps.md), "What the tests are for".

Schedule unit indents differ, which is why no single constant is used:

| Schedule | Unit kind | Modal marker x0 |
|---|---|---|
| Second, Fourth–Eighth, Tenth, Eleventh | clause / rule | 72.0 |
| Ninth | rule | 99.0 |
| Thirteenth | list item | 81.9 |
| Fourteenth | rule | 54.0 |

---

## 4. Amendment layer

| | |
|---|---|
| Footnote entries (approx.) | 3,556 |
| Footnotes containing `read as follows` (quoting repealed text) | 787 |
| `omitted` / `substituted` / `inserted` / `added` mentions in footnotes | 1,470 / 1,571 / 735 / 333 |
| Empty `N[  ]` omitted markers in the body | **1,140** |
| Pages whose body is *only* omitted markers | 35 |
| Finance Act years referenced | 1996 – 2025 |

Distribution of omitted markers: 505 in Chapters I–XIII, 462 in the Second
Schedule, 103 in the First Schedule, 70 across the rest.

Three properties make footnote handling non-trivial:

1. **Numbering restarts on every page.** Footnotes must be keyed `(page, number)`.
2. **A marker's footnote may be printed on a later page.** Page 379 carries
   markers 1–5 and no footnotes; theirs are on page 380.
3. **A footnote may continue across a page break.** Page 599's footnote 5
   finishes on page 600, below that page's separator and before its own numbering
   starts. This is the shape that broke the previous attempt.

---

## 5. Tables

| | |
|---|---|
| Ruled tables detected | 205 |
| Live (above the separator) | 121 |
| Inside footnotes (superseded) | 84 |
| Straddling the separator | **0** |
| Nested duplicate detections dropped | 5 |
| Live tables graded `clean` / `review` | 94 / 23 |
| Multi-page groups | 12 (largest: 17 fragments, pages 778–794) |

Plain reading order destroys these tables. Page 379 extracts as:

```
1[Where any person  2[   ]  1.  114 *[and 118]  fails to furnish a return
3[Such person shall pay a penalty equal to higher  of income as required
```

— four columns interleaved. Read as a table it is four clean cells per row.

The `(1) (2) (3)` column-number row is kept in the table body rather than treated
as decoration, because the Ordinance's own text cites it: *"the rates specified
in column (4)"*.

**Grading, not a binary flag.** pdfplumber also finds phantom tables where the
source draws boxes around ordinary prose (pages 227, 228, 734 are provisos). Two
independent signals grade each live table, and the Markdown is *additive* — it
replaces body text only when the grade is `clean`. A misgrade therefore costs a
manual look, never a corrupted chunk. The 23 `review` tables are listed in
`reports/p0c_review_list.md`.

---

## 6. Ingestion design

Stages marked *designed* were specified but not built. This section is the design
record; see [`04-why-i-stopped.md`](04-why-i-stopped.md).

| Stage | Status |
|---|---|
| **P0-a** zone splitter | Built |
| **P0-b** structural parser | Built |
| **P0-c** table extractor | Built |
| **P0-d** marker ↔ footnote resolver, repeal stubs | Designed |
| **P0-e** chunk builder | Designed |
| **P0-f** validation tiers 3–5 | Partly built |

### Three-layer text model

| Layer | Content | Role in retrieval |
|---|---|---|
| **L1 — live law** | Body text with `N[…]` markers stripped, inner text kept | Primary index |
| **L2 — amendment history** | First sentence of each footnote (*"Clause (126H) omitted by the Finance Act, 2021"*) | Separate `amendment_note` chunks |
| **L3 — repealed text** | Everything after `read as follows:` (787 footnotes) | **Excluded from the live index**, `is_live: false` |

### Repeal stubs

Each omitted provision becomes a factual stub that records the fact of repeal and
never reproduces the repealed wording:

```
Section 188 — Omitted.
Status:  Repealed / omitted by the Finance Act, 2010.
Source:  Income Tax Ordinance 2001, PDF page 397 (footnote 1).
Note:    This provision is no longer part of the Ordinance.
         Its original text is not reproduced.
```

So *"was section 188 repealed?"* is answerable without cancelled law entering the
corpus.

### Chunk types

| Type | Unit |
|---|---|
| `section` | A whole section (median 3,210 chars — ~90% fit in one chunk) |
| `subsection` | Per sub-section, for the 37 sections over 6,000 chars |
| `definition` | Each clause of section 2 (44,000 chars on its own) |
| `schedule_unit` | Per clause / rule / entry, by Schedule |
| `rate_table` | One complete Division or table, atomic |
| `repeal_stub` | One per omitted provision |
| `amendment_note` | The amendment fact from a footnote |

**Never split:** a proviso from its base sub-section (325 in the document), an
`Explanation` from its parent (90), or a table between rows.

**Overlap:** structural, not fixed-size. Fixed token overlap leaks one section's
text into another's chunk and corrupts the citation. Instead each child chunk
repeats its parent's breadcrumb and opening sentence.

### Chunk metadata

```
chunk_id, chunk_type, doc_part, chapter_no, chapter_title, part_no, division_no,
schedule_name, schedule_part, section_no, subsection_no, clause_no, rule_no,
heading_breadcrumb, text, markdown_table,
pdf_page_start, pdf_page_end, printed_page_start, printed_page_verified,
header_conflict, is_live, status, repealed_by, amended_by[], cross_refs[],
footnote_ids[], char_count, token_count
```

Two fields exist because of specific past failures: `printed_page_verified`
(11 pages print the wrong folio) and `header_conflict` (25 pages carry the wrong
header). Every derived field is recomputed per chunk rather than inherited from a
parent — inheritance is what produced 278 wrong page numbers in an earlier
version.

---

## 7. Validation plan

| Tier | Check | Status |
|---|---|---|
| **1** | Lossless: every character lands in exactly one zone | **Built** — 1,917,267 / 1,917,267 |
| **2** | Structural completeness: no duplicate, out-of-order or resurrected sections; full page coverage | **Built** |
| **3** | Content integrity: no footnote phrase in a live chunk, exact live-table count, no residual markers, graduated duplicate buckets, page numbers recomputed | **Partly built** |
| **4** | Human spot-check of ~80 stratified chunks, always including the 11 anomalous pages | Designed |
| **5** | Permanent regression tests | **Built** — 46 tests |

Tier 3's footnote-leakage test is the one that would have caught the defect that
ended the previous attempt: no chunk marked `is_live` may contain
`read as follows`, `omitted by the Finance Act` or `substituted by the Finance
Act`.

---

## 8. Known limits

- **There is no table of contents in this file**, so "is every section present?"
  cannot be answered from the document alone. Confirming completeness needs an
  external section list from the FBR.
- **23 live tables are graded `review`** and need a human look
  (`reports/p0c_review_list.md`). The grading is deliberately conservative: the
  list holds both genuine tables and false positives.
- **Unruled tables are not detected.** Only tables with drawn rules are found; a
  table laid out purely by tab stops is currently read as prose.
- **P0-d and P0-e are designs, not code.** This repository produces no chunks.
