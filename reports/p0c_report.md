# P0-c - Table extractor - stage report

## Tier-3 table gate

| Check | Result |
|---|---|
| Tables straddling the footnote separator | 0 |
| Live tables with ragged column counts | 0 |
| Clean live tables rendering to empty Markdown | 0 |
| Cells lost in Markdown rendering | 0 |
| **Gate** | **PASSED** |

## Counts vs. the Phase-1 analysis baseline

| Metric | Analysis baseline | This run | |
|---|---|---|---|
| Ruled tables found | 205 | 205 | PASS |
| Live (incl. nested duplicates) | 121 | 121 | PASS |
| Inside footnotes (incl. duplicates) | 84 | 84 | PASS |
| Straddling the separator | 0 | 0 | PASS |

After dropping 5 nested duplicate detections: **117 live**, **83 footnote** tables.

## Why the footnote tables matter

The 84 footnote tables are superseded rate tables. Page 490 carries two nearly identical income-tax slab tables: the live one (above the separator) reads *Rs.600,000-1,200,000 -> 15%*, the footnote one reads *Rs.600,000-800,000 -> 7.5%*. Only the separator tells them apart. `use_markdown` is false for every footnote table, so a repealed slab can never be served as live law.

## Grading of live tables

| Grade | Count | Meaning |
|---|---|---|
| clean | 94 | Markdown is used in place of the page's body text |
| review | 23 | Markdown kept alongside, but the P0-a body text stays authoritative; on the spot-check list |

Grading uses two independent signals (`multi_col_row_ratio` >= 0.8, `fill_ratio` >= 0.8) because pdfplumber also finds phantom tables where the source boxes ordinary prose - pages 227, 228 and 734 are provisos, not tables. Because the Markdown is additive, a misgrade costs a manual look, never a corrupted chunk.

## Multi-page table groups

| Group | Pages | Fragments |
|---|---|---|
| 63 | 778-794 | 17 |
| 3 | 379-394 | 12 |
| 47 | 643-649 | 7 |
| 61 | 774-777 | 4 |
| 41 | 577-579 | 3 |
| 5 | 492-493 | 2 |
| 11 | 507-508 | 2 |
| 20 | 515-516 | 2 |
| 40 | 567-568 | 2 |
| 52 | 733-734 | 2 |
| 53 | 737-738 | 2 |
| 71 | 801-802 | 2 |

The section 182 penalty table is twelve fragments across pages 379-394; the Twelfth Schedule PCT list is seventeen across 778-794. Only the first fragment of a group carries column headings in the PDF, so the group's header is propagated to every fragment - otherwise eleven of the twelve section 182 fragments would be served with no column names.

## Output

- `data/p0c_tables.json` - every table with `placement, quality, use_markdown, rows, header, markdown, group_id, group_index, group_size, fill_ratio, multi_col_row_ratio`
- `reports/p0c_review_list.md` - the manual spot-check list
