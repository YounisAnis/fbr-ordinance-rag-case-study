# P0-a - Per-page zone splitter - stage report

**Source:** `/tmp/fbr/repo/fbr-ordinance-rag-case-study/data/income_tax_ordinance_2001.pdf`  
**Pages:** 802

## Tier-1 lossless gate

| Check | Result |
|---|---|
| Characters reported by PyMuPDF | 1,917,267 |
| Characters held by the four zones | 1,917,267 |
| Character coverage | 100.0% |
| Spans left unassigned | 0 |
| Text lines straddling the separator | 0 |
| Pages failing the multiset check | 0 |
| **Gate** | **PASSED** |

## Measured values vs. the Phase-1 analysis baseline

| Metric | Analysis baseline | This run | |
|---|---|---|---|
| Pages | 802 | 802 | PASS |
| Pages without footnotes | 90 | 90 | PASS |
| Body characters | 1094215 | 1094215 | PASS |
| Footnote characters | 800779 | 800779 | PASS |
| Pages with separator | 712 | 712 | PASS |
| Distinct separator y0 values | 349 | 349 | PASS |

Footnotes are **42.26%** of all extracted text.

## Footnote separator geometry

- min y0 **67.58**, median **451.15**, max y0 **582.82**
- 349 distinct positions across 712 pages
- The boundary is therefore derived per page. No constant is valid.

## Page-number integrity

- Pages missing a page number: none
- Pages missing a running header: none
- Printed number differs from PDF page on 11 pages:

| PDF page | Printed as |
|---|---|
| 169 | 189 |
| 205 | 208 |
| 214 | 217 |
| 221 | 224 |
| 417 | 420 |
| 456 | 459 |
| 480 | 483 |
| 488 | 491 |
| 514 | 517 |
| 518 | 521 |
| 519 | 522 |

These are typos in the source document itself. `pdf_page` is the authoritative citation key; `printed_page` is stored alongside `printed_page_matches_pdf_page` so a citation can never quote an unverified page number.

## Pages carrying no footnotes

90 pages: 31, 42, 47, 55, 87, 99, 135, 147, 152, 156, 157, 161, 165, 166, 168, 172, 177, 193, 194, 195, 196, 197, 201, 202, 209, 230, 256, 268, 278, 279, 280, 281, 295, 357, 379, 381, 383, 385, 391, 393, 406, 407, 408, 409, 439, 449, 450, 453, 479, 487, 508, 578, 640, 644, 645, 646, 647, 648, 649, 650, 651, 652, 664, 711, 714, 723, 727, 738, 747, 750, 754, 756, 757, 758, 760, 765, 772, 773, 775, 776, 777, 778, 780, 781, 782, 783, 791, 792, 800, 802

Verified by inspection: these pages genuinely have no footnotes. Pages 379-393 in this list carry the Section 182 penalty table as live 8pt body text, which is why the splitter uses the drawn separator rule and never font size.

## Output

- `data/p0a_pages.jsonl` - 802 records: `pdf_page, printed_page, printed_page_matches_pdf_page, separator_y, has_footnotes, header_raw, body_text, footnote_text, body_chars, footnote_chars, straddling_lines, unassigned_spans`
