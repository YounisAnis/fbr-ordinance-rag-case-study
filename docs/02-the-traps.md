# The traps, with evidence

Every claim on this page was produced by code in this repository running against
`data/income_tax_ordinance_2001.pdf`. Page numbers refer to that 802-page file.

---

## 1. Font size is not the footnote boundary

**The tempting rule.** Body text is 10pt, footnote text is 8pt. Split on size.

**Why it fails.** Measured across the whole document:

| Font size | Characters |
|---|---|
| 10.0 | 972,353 |
| 8.0 | 764,577 |
| 12.0 | 50,045 (running header + page number) |
| 8.4 | 51,273 |

The 8pt bucket is not all footnotes. **Pages 379–393 carry Section 182's penalty
schedule as live 8pt body text, and those pages have no footnote separator at
all** — they have no footnotes. Pages 640 and 773–783 carry live 8.3–8.4pt tables
in the Second and Twelfth Schedules.

A size-based split deletes the penalty schedule and the PCT code lists.

**What works.** Word draws a rule above every footnote block. Measured on this
file: `x0 = 72`, `width = 144`, `height < 3`.

| | |
|---|---|
| Pages carrying the separator | 712 |
| Pages without it (genuinely no footnotes) | 90 |
| **Distinct y-positions of the separator** | **349** |
| Range | y = 67.58 … 582.82 |

349 distinct positions across 712 pages. There is no constant to hardcode; the
boundary is a per-page measurement.

Guarded by `tests/test_p0a_zones.py::test_font_size_rule_would_destroy_section_182_table`
and `::test_separator_y_is_not_constant`.

---

## 2. The running header lies on 25 pages

The header is the obvious place to read a chunk's chapter from. It is wrong twice:

| Pages | Header prints | Body heading says |
|---|---|---|
| 169–187 (19 pages) | `Chapter VII – International` | `CHAPTER VI / SPECIAL INDUSTRIES` |
| 762–767 (6 pages) | `Eleventh Schedule` | still the **Tenth Schedule** — the real `ELEVENTH SCHEDULE` heading is on page 768 |

Chapter VI holds sections 99 through 100E — special industries, builders and
developers, banking. Labelling all of it "Chapter VII – International" corrupts
the metadata of an entire chapter.

This pipeline takes labels from bold in-body headings and re-derives the conflict
live rather than reading it from a constant, so a change in the source cannot
pass unnoticed.

Guarded by `test_header_conflicts_are_detected_live`,
`test_no_unit_on_pages_169_187_is_labelled_chapter_vii`,
`test_no_unit_on_pages_762_767_is_labelled_eleventh_schedule`.

---

## 3. The printed page number is wrong on 11 pages

`printed_page == pdf_page` on 791 of 802 pages. On these 11 it does not:

| PDF page | Printed as |
|---|---|
| 169 | 189 |
| 205, 214, 221, 417, 456, 480, 488, 514, 518, 519 | +3 |

Every one is a chapter or part opening. These are typos in the source document.

A pipeline that derives a constant offset from one sample — a real bug in an
earlier version of this project — is wrong on all 11. This repo stores
`pdf_page` as the citation key and `printed_page` alongside it with a
`printed_page_matches_pdf_page` flag, so a citation can never quote an
unverified folio.

Guarded by `test_printed_page_anomalies_are_exactly_the_known_eleven`.

---

## 4. The same pattern means different things in different regions

`\d+\.` is a section number in Chapters I–XIII. It is something else everywhere
else.

**The Thirteenth Schedule** (pages 796–798) lists 65 charitable institutions:

```
17.  Cancer Research Foundation of Pakistan, Lahore.
52.  Ghulam Ishaq Khan Institute of Engineering Sciences and Technology.
62.  Waqf for Research on Islamic History, Art and Culture, Istanbul.
```

Sections **17, 52 and 62 are all omitted** from the Ordinance. A region-blind
regex resurrects three repealed sections out of a list of charities.

**Page 7** prints `5[17A. "Developmental REIT Scheme" means …]`. That is clause
(17A) of section 2 — a definition — not section 17A. It is distinguishable only
because real section headings are bold and this is not.

**Page 379** prints `1.` as a serial number in the penalty table, in **8pt bold**.
Real section headings are ≥9.5pt bold. Without that size floor the parser emits a
"section 1" on page 379 and the whole section sequence runs backwards.

Verified omitted sections, absent from the live body:
`17, 52, 62, 93, 135, 157, 184, 185, 186, 187, 188, 189, 190, 232`.

Guarded by `test_thirteenth_schedule_entries_are_not_sections`,
`test_definition_clause_17a_is_not_read_as_a_section`,
`test_section_182_table_serial_numbers_are_not_sections`.

---

## 5. Repealed rate tables look exactly like live ones

205 ruled tables. **84 of them sit inside footnotes** — superseded rate tables
quoted in an amendment note.

Page 490 is the clearest case. Two income-tax slab tables, same columns, same
formatting, on one page:

| | Slab | Rate |
|---|---|---|
| Above the separator | Rs. 600,000 → 1,200,000 | **15%** |
| Below the separator | Rs. 600,000 → 800,000 | 7.5% |

Page 489 carries two complete slab tables and **both** are below the separator —
both repealed.

Serving the wrong one hands a user an obsolete tax rate under a citation that
looks authoritative. The classification therefore compares each table's bounding
box against that page's separator, and the two libraries involved
(PyMuPDF for geometry, pdfplumber for tables) are **asserted to share a
coordinate frame before any comparison is made** — if their y-axes disagreed,
every table would be classified backwards and nothing would look wrong.

| | |
|---|---|
| Live tables | 121 |
| Inside footnotes | 84 |
| Straddling the separator | **0** |

Guarded by `test_pymupdf_and_pdfplumber_share_a_coordinate_frame`,
`test_page_490_live_and_repealed_slab_tables_are_separated`,
`test_no_footnote_table_is_ever_marked_usable`.

---

## 6. Amendment brackets carry meaning

Live law is wrapped in `N[…]`, where `N` is a superscript footnote marker:

```
(1) "accumulated profits" in relation to 1[distribution or payment of] a dividend
```

An **empty** bracket marks a provision that has been removed:

```
1[  ]
2[  ]
3[   ]
```

There are **1,140** of these in the body, and the removed text exists only in the
footnote. 35 pages have a body consisting of *nothing but* these markers.

Two further properties make naive footnote handling fail:

- **Footnote numbering restarts on every page**, so marker `1` on page 5 has
  nothing to do with marker `1` on page 6. Footnotes must be keyed by
  `(page, number)`.
- **A marker's footnote can be printed on a later page.** Page 379 carries
  markers 1–5 and no footnotes; their footnotes are on page 380.
- **A footnote can continue across a page break.** Page 599's footnote 5 finishes
  on page 600, below that page's separator but before its own numbering starts.

That last shape is what broke the previous attempt — see below.

---

## 7. The defect that ended the previous attempt

An independent re-audit of the working v2 system found repealed law in the live
corpus:

| Defect | Measured |
|---|---|
| Chunks holding the repealed pre-2007 Seventh Schedule, stored as in-force | 2 (4,311 chars) |
| Live Seventh Schedule chunks carrying a **fabricated** `Part III` | 11 of 12 |
| Live chunks with footnote lines spliced into a sentence | 17 of 644 |
| Live chunks quoting removed wording verbatim | 3 |

Its footnote stripper rested on three heuristics, each of which failed in a
different shape:

1. a minimum-length threshold — a short footnote block at the foot of a page
   never triggered the cut;
2. a regex that only matched footnote marker `1` — a block starting at `2` or `4`,
   because earlier markers wrapped from the previous page, was invisible;
3. no handling of a footnote block that continues onto the next page — the
   continuation page has no marker line at all.

**And the evaluation could not see it.** Question 81 scored `hit@1: true` while
printing `Seventh Schedule, Part III, printed page 748` — a Part that exists only
in cancelled law. `hit@k` asks which chunk was found. It never asks whether the
label printed beside it is real.

### How this pipeline handles the same pages

The separator rule needs no special case for any of the three shapes:

| Page | Body zone | Footnote zone |
|---|---|---|
| 731 | 142 chars — the live heading only | 2,038 chars, containing `EXPORTED GOODS` |
| 732 | **0 chars** | 2,156 chars — the entire page is footnote continuation |
| 733 | 2,132 chars — the live banking rules begin | 156 chars |

Pages 731–750 whose body still contains the repealed Schedule: **0**.

And the fabricated Part disappears because it was never there: pages 731–750
contain **no Part heading at all**, so all 14 Seventh Schedule units carry
`part = None`.

---

## What the tests are for

The 46 tests in `tests/` are not happy-path coverage. Each one pins a specific
way this document breaks a reasonable assumption — and three of them pin
mistakes made while building *this* pipeline:

| Test | The mistake it prevents |
|---|---|
| `test_second_schedule_heading_is_found_although_it_is_not_bold` | "THE SECOND SCHEDULE" is 16pt **ArialMT with no bold**. A bold-only test found 14 of 15 Schedules and reported success. |
| `test_fourth_schedule_rule_1_is_not_lost` | The Fourth Schedule prints rule numbers in plain text with a bold cross-heading above. A bold-based rule detector dropped rule 1 silently. |
| `test_page_number_is_not_swallowed_by_the_footnote_zone` | The page number sits at y≈604, *below* the separator on most pages. Until the check order was fixed, ~750 of 802 page numbers were classified as footnotes. |
| `test_left_aligned_division_xa_is_found` | "Division XA" (page 544) is 14pt bold but left-aligned. Requiring a centred heading loses it. |
| `test_nested_subclause_is_demoted_and_recorded` | Sub-clause (3) of clause (56) sits at the same indent as a top-level clause. Geometry cannot separate them; the number sequence can. |
| `test_prose_boxed_by_stray_rules_is_not_graded_clean` | Pages 227, 228 and 734 are provisos the source drew boxes around. pdfplumber reports them as tables. |
