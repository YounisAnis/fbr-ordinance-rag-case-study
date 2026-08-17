# Data

## Source

`income_tax_ordinance_2001.pdf` — the **Income Tax Ordinance, 2001**, amended up
to 20 February 2026, published by the Federal Board of Revenue, Government of
Pakistan. It is a public document, included here so the pipeline is reproducible
from a single `git clone`.

**802 pages.** The published file carries a cover page and an 18-page table of
contents in front of the body; those 19 pages were removed before analysis
because the contents pages have no folio numbers and the running-header rule
does not apply to them. Every page number in this repository refers to this
802-page file.

The earlier RAG attempt (see `../evidence/`) read the full 821-page file, so its
page numbers are offset by 19: its page 750 is this file's page 731.

## Generated files

These are produced by the runners and committed so the results can be inspected
without installing anything.

| File | Produced by | Contents |
|---|---|---|
| `p0a_pages.jsonl` | `run_p0a.py` | 802 records — one per page: body text, footnote text, separator position, header, printed page number and whether it matches |
| `p0b_structure.json` | `run_p0b.py` | Every heading and every structural unit with its page span, part, division and breadcrumb |
| `p0c_tables.json` | `run_p0c.py` | Every ruled table with its rows, live/footnote placement, quality grade, multi-page group and Markdown rendering |

To regenerate:

```bash
python run_p0a.py
python run_p0b.py
python run_p0c.py
```

The runners are deterministic: the same PDF produces byte-identical output.
