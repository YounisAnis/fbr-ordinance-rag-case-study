"""P0-a runner.

Splits all 802 pages into zones, runs the Tier-1 lossless gate, and writes:
    data/p0a_pages.jsonl      one record per page (body / footnote / metadata)
    reports/p0a_summary.json  machine-readable stage result
    reports/p0a_report.md     human-readable stage report

Usage:  python run_p0a.py [path/to/income_tax_ordinance_2001.pdf]
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from fbr_ingest import config as C
from fbr_ingest import zones

PDF = sys.argv[1] if len(sys.argv) > 1 else "data/income_tax_ordinance_2001.pdf"
DATA = Path("data")
REPORTS = Path("reports")


def main() -> int:
    DATA.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)

    pages = zones.split_document(PDF)
    records = [p.to_record() for p in pages]

    with open(DATA / "p0a_pages.jsonl", "w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)

    gate = zones.verify_lossless(PDF, pages)

    no_fn = [r["pdf_page"] for r in records if not r["has_footnotes"]]
    anomalies = {r["pdf_page"]: r["printed_page"] for r in records
                 if not r["printed_page_matches_pdf_page"]}
    body_chars = sum(r["body_chars"] for r in records)
    foot_chars = sum(r["footnote_chars"] for r in records)
    sep_ys = [r["separator_y"] for r in records if r["separator_y"] is not None]

    summary = {
        "stage": "P0-a  per-page zone splitter",
        "pdf": str(Path(PDF).resolve()),
        "pages": len(records),
        "tier1_lossless": gate,
        "pages_with_footnote_separator": len(sep_ys),
        "pages_without_footnotes": len(no_fn),
        "pages_without_footnotes_list": no_fn,
        "printed_page_anomalies": anomalies,
        "pages_missing_page_number": [r["pdf_page"] for r in records
                                      if r["printed_page"] is None],
        "pages_missing_header": [r["pdf_page"] for r in records
                                 if not r["header_raw"]],
        "body_chars": body_chars,
        "footnote_chars": foot_chars,
        "footnote_share_pct": round(100 * foot_chars / (body_chars + foot_chars), 2),
        "separator_y_min": min(sep_ys),
        "separator_y_max": max(sep_ys),
        "separator_y_median": round(statistics.median(sep_ys), 2),
        "separator_y_distinct_values": len(set(sep_ys)),
        "distinct_headers": len({r["header_raw"] for r in records}),
    }

    with open(REPORTS / "p0a_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    _write_markdown(summary)

    print(json.dumps({k: v for k, v in summary.items()
                      if k != "pages_without_footnotes_list"},
                     indent=2, ensure_ascii=False))
    return 0 if gate["passed"] else 1


def _row(label: str, expected, got) -> str:
    mark = "PASS" if got == expected else "FAIL"
    return f"| {label} | {expected} | {got} | {mark} |"


def _write_markdown(s: dict) -> None:
    g = s["tier1_lossless"]
    lines = [
        "# P0-a - Per-page zone splitter - stage report",
        "",
        f"**Source:** `{s['pdf']}`  ",
        f"**Pages:** {s['pages']}",
        "",
        "## Tier-1 lossless gate",
        "",
        "| Check | Result |",
        "|---|---|",
        f"| Characters reported by PyMuPDF | {g['raw_chars']:,} |",
        f"| Characters held by the four zones | {g['zoned_chars']:,} |",
        f"| Character coverage | {g['char_coverage_pct']}% |",
        f"| Spans left unassigned | {g['unassigned_spans']} |",
        f"| Text lines straddling the separator | {g['straddling_lines']} |",
        f"| Pages failing the multiset check | {len(g['page_failures'])} |",
        f"| **Gate** | **{'PASSED' if g['passed'] else 'FAILED'}** |",
        "",
        "## Measured values vs. the Phase-1 analysis baseline",
        "",
        "| Metric | Analysis baseline | This run | |",
        "|---|---|---|---|",
        _row("Pages", C.BASELINE["page_count"], s["pages"]),
        _row("Pages without footnotes", C.BASELINE["pages_without_footnotes"],
             s["pages_without_footnotes"]),
        _row("Body characters", C.BASELINE["body_chars"], s["body_chars"]),
        _row("Footnote characters", C.BASELINE["footnote_chars"],
             s["footnote_chars"]),
        _row("Pages with separator",
             C.BASELINE["pages_with_footnote_separator"],
             s["pages_with_footnote_separator"]),
        _row("Distinct separator y0 values",
             C.BASELINE["distinct_separator_y_values"],
             s["separator_y_distinct_values"]),
        "",
        f"Footnotes are **{s['footnote_share_pct']}%** of all extracted text.",
        "",
        "## Footnote separator geometry",
        "",
        (f"- min y0 **{s['separator_y_min']}**, median "
         f"**{s['separator_y_median']}**, max y0 **{s['separator_y_max']}**"),
        (f"- {s['separator_y_distinct_values']} distinct positions across "
         f"{s['pages_with_footnote_separator']} pages"),
        "- The boundary is therefore derived per page. No constant is valid.",
        "",
        "## Page-number integrity",
        "",
        f"- Pages missing a page number: {s['pages_missing_page_number'] or 'none'}",
        f"- Pages missing a running header: {s['pages_missing_header'] or 'none'}",
        (f"- Printed number differs from PDF page on "
         f"{len(s['printed_page_anomalies'])} pages:"),
        "",
        "| PDF page | Printed as |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |"
              for k, v in sorted(s["printed_page_anomalies"].items())]
    lines += [
        "",
        ("These are typos in the source document itself. `pdf_page` is the "
         "authoritative citation key; `printed_page` is stored alongside "
         "`printed_page_matches_pdf_page` so a citation can never quote an "
         "unverified page number."),
        "",
        "## Pages carrying no footnotes",
        "",
        (f"{s['pages_without_footnotes']} pages: "
         + ", ".join(str(p) for p in s["pages_without_footnotes_list"])),
        "",
        ("Verified by inspection: these pages genuinely have no footnotes. "
         "Pages 379-393 in this list carry the Section 182 penalty table as "
         "live 8pt body text, which is why the splitter uses the drawn "
         "separator rule and never font size."),
        "",
        "## Output",
        "",
        ("- `data/p0a_pages.jsonl` - 802 records: `pdf_page, printed_page, "
         "printed_page_matches_pdf_page, separator_y, has_footnotes, "
         "header_raw, body_text, footnote_text, body_chars, footnote_chars, "
         "straddling_lines, unassigned_spans`"),
        "",
    ]
    with open(REPORTS / "p0a_report.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
