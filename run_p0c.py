"""P0-c runner.

Extracts every ruled table, classifies live vs footnote, renders the live ones
as Markdown, and writes:
    data/p0c_tables.json       every table with rows, grade, group and Markdown
    reports/p0c_summary.json   machine-readable stage result
    reports/p0c_report.md      human-readable stage report
    reports/p0c_review_list.md the manual spot-check list

Usage:  python run_p0c.py [path/to/income_tax_ordinance_2001.pdf]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fbr_ingest import config as C
from fbr_ingest import structure, tables, zones

PDF = sys.argv[1] if len(sys.argv) > 1 else "data/income_tax_ordinance_2001.pdf"
DATA = Path("data")
REPORTS = Path("reports")


def main() -> int:
    DATA.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)

    pages = zones.split_document(PDF)
    st = structure.build_structure(pages)
    unit_start_pages = ({u.pdf_page for u in st.units}
                        | {h.pdf_page for h in st.headings})

    tabs, dropped = tables.extract_document_tables(PDF, pages, unit_start_pages)
    checks = tables.validate_tables(tabs, dropped)

    with open(DATA / "p0c_tables.json", "w", encoding="utf-8") as fh:
        json.dump({"tables": [t.to_record() for t in tabs],
                   "nested_duplicates_dropped": [t.to_record() for t in dropped]},
                  fh, indent=2, ensure_ascii=False)

    summary = {"stage": "P0-c  table extractor",
               "pdf": str(Path(PDF).resolve()),
               "tier3_tables": checks}
    with open(REPORTS / "p0c_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    _write_markdown(checks, tabs, dropped)
    _write_review_list(tabs)

    print(json.dumps({k: v for k, v in checks.items()
                      if k not in ("multipage_groups", "review_pages")},
                     indent=2, ensure_ascii=False))
    print("multipage groups:", json.dumps(checks["multipage_groups"]))
    return 0 if checks["passed"] else 1


def _row(label: str, expected, got) -> str:
    return f"| {label} | {expected} | {got} | {'PASS' if got == expected else 'FAIL'} |"


def _write_markdown(checks: dict, tabs: list[tables.Table],
                    dropped: list[tables.Table]) -> None:
    lines = [
        "# P0-c - Table extractor - stage report",
        "",
        "## Tier-3 table gate",
        "",
        "| Check | Result |",
        "|---|---|",
        f"| Tables straddling the footnote separator | {checks['straddling']} |",
        ("| Live tables with ragged column counts | "
         f"{len(checks['ragged_column_counts'])} |"),
        ("| Clean live tables rendering to empty Markdown | "
         f"{len(checks['empty_markdown_for_clean_tables'])} |"),
        ("| Cells lost in Markdown rendering | "
         f"{len(checks['cells_lost_in_markdown'])} |"),
        f"| **Gate** | **{'PASSED' if checks['passed'] else 'FAILED'}** |",
        "",
        "## Counts vs. the Phase-1 analysis baseline",
        "",
        "| Metric | Analysis baseline | This run | |",
        "|---|---|---|---|",
        _row("Ruled tables found", C.BASELINE["ruled_tables_total"],
             checks["tables_found_total"]),
        _row("Live (incl. nested duplicates)", C.BASELINE["ruled_tables_live"],
             checks["live_including_dropped_duplicates"]),
        _row("Inside footnotes (incl. duplicates)",
             C.BASELINE["ruled_tables_in_footnotes"],
             checks["footnote_including_dropped_duplicates"]),
        _row("Straddling the separator", C.BASELINE["ruled_tables_straddling"],
             checks["straddling"]),
        "",
        (f"After dropping {checks['nested_duplicates_dropped']} nested "
         f"duplicate detections: **{checks['live']} live**, "
         f"**{checks['footnote']} footnote** tables."),
        "",
        "## Why the footnote tables matter",
        "",
        ("The 84 footnote tables are superseded rate tables. Page 490 carries "
         "two nearly identical income-tax slab tables: the live one (above the "
         "separator) reads *Rs.600,000-1,200,000 -> 15%*, the footnote one "
         "reads *Rs.600,000-800,000 -> 7.5%*. Only the separator tells them "
         "apart. `use_markdown` is false for every footnote table, so a "
         "repealed slab can never be served as live law."),
        "",
        "## Grading of live tables",
        "",
        "| Grade | Count | Meaning |",
        "|---|---|---|",
        (f"| clean | {checks['live_clean']} | Markdown is used in place of the "
         "page's body text |"),
        (f"| review | {checks['live_review']} | Markdown kept alongside, but the "
         "P0-a body text stays authoritative; on the spot-check list |"),
        "",
        ("Grading uses two independent signals (`multi_col_row_ratio` >= "
         f"{C.TABLE_MIN_MULTI_COL_ROW_RATIO}, `fill_ratio` >= "
         f"{C.TABLE_MIN_FILL_RATIO}) because pdfplumber also finds phantom "
         "tables where the source boxes ordinary prose - pages 227, 228 and "
         "734 are provisos, not tables. Because the Markdown is additive, a "
         "misgrade costs a manual look, never a corrupted chunk."),
        "",
        "## Multi-page table groups",
        "",
        "| Group | Pages | Fragments |",
        "|---|---|---|",
    ]
    for gid, pgs in sorted(checks["multipage_groups"].items(),
                           key=lambda kv: -len(kv[1])):
        lines.append(f"| {gid} | {pgs[0]}-{pgs[-1]} | {len(pgs)} |")
    lines += [
        "",
        ("The section 182 penalty table is twelve fragments across pages "
         "379-394; the Twelfth Schedule PCT list is seventeen across 778-794. "
         "Only the first fragment of a group carries column headings in the "
         "PDF, so the group's header is propagated to every fragment - "
         "otherwise eleven of the twelve section 182 fragments would be served "
         "with no column names."),
        "",
        "## Output",
        "",
        ("- `data/p0c_tables.json` - every table with `placement, quality, "
         "use_markdown, rows, header, markdown, group_id, group_index, "
         "group_size, fill_ratio, multi_col_row_ratio`"),
        "- `reports/p0c_review_list.md` - the manual spot-check list",
        "",
    ]
    with open(REPORTS / "p0c_report.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def _write_review_list(tabs: list[tables.Table]) -> None:
    review = [t for t in tabs
              if t.placement == tables.LIVE and t.quality == tables.REVIEW]
    lines = [
        "# P0-c - manual spot-check list",
        "",
        (f"{len(review)} live tables graded `review`. Their Markdown is NOT "
         "used in place of body text; the P0-a body text stays authoritative "
         "until each is checked by eye against the PDF page."),
        "",
        "| PDF page | Rows | Cols | fill_ratio | multi_col_row_ratio | First row |",
        "|---|---|---|---|---|---|",
    ]
    for t in sorted(review, key=lambda t: (t.multi_col_row_ratio, t.fill_ratio)):
        first = " / ".join(c[:24] for c in t.rows[0]) if t.rows else ""
        lines.append(f"| {t.pdf_page} | {t.n_rows} | {t.n_cols} | "
                     f"{t.fill_ratio} | {t.multi_col_row_ratio} | "
                     f"{first.replace('|', ' ')[:70]} |")
    lines += ["",
              ("Already verified by eye during P0-c development: pages 227, "
               "228 and 734 are prose (provisos), not tables - correctly "
               "graded `review`. Pages 511 (17x9) and 512 are over-segmented "
               "detections - also correctly `review`."),
              ""]
    with open(REPORTS / "p0c_review_list.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
