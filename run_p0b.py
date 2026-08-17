"""P0-b runner.

Builds the structural spine and runs the Tier-2 structural gate, then writes:
    data/p0b_structure.json    headings + units with page spans and breadcrumbs
    reports/p0b_summary.json   machine-readable stage result
    reports/p0b_report.md      human-readable stage report

Usage:  python run_p0b.py [path/to/income_tax_ordinance_2001.pdf]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fbr_ingest import config as C
from fbr_ingest import structure, zones

PDF = sys.argv[1] if len(sys.argv) > 1 else "data/income_tax_ordinance_2001.pdf"
DATA = Path("data")
REPORTS = Path("reports")


def main() -> int:
    DATA.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)

    pages = zones.split_document(PDF)
    st = structure.build_structure(pages)
    checks = structure.validate_structure(st, pages)

    payload = {
        "headings": [
            {"kind": h.kind, "number": h.number, "pdf_page": h.pdf_page,
             "y": round(h.y, 2), "raw": h.raw}
            for h in st.headings
        ],
        "units": [
            {**u.to_dict(), "breadcrumb": u.breadcrumb,
             "y": round(u.y, 2),
             "end_y": round(u.end_y, 2) if u.end_y is not None else None}
            for u in st.units
        ],
        "header_conflict_pages": st.header_conflict_pages,
        "demoted_units": st.demoted_units,
        "schedule_marker_indent": st.schedule_marker_indent,
    }
    with open(DATA / "p0b_structure.json", "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)

    summary = {
        "stage": "P0-b  structural parser",
        "pdf": str(Path(PDF).resolve()),
        "tier2_structure": checks,
        "totals": {
            "chapters": checks["chapters_found"],
            "parts": checks["parts_found"],
            "divisions": checks["divisions_found"],
            "schedules": checks["schedules_found"],
            "sections": checks["sections_detected"],
            "schedule_units": sum(1 for u in st.units if u.kind != "section"),
            "units_total": len(st.units),
        },
        "schedule_marker_indent": st.schedule_marker_indent,
        "demoted_units": st.demoted_units,
        "header_conflict_ranges": _conflict_ranges(st.header_conflict_pages),
    }
    with open(REPORTS / "p0b_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)

    _write_markdown(summary, checks, st)

    printable = dict(summary)
    printable["tier2_structure"] = {
        k: v for k, v in checks.items() if k != "units_per_region"
    }
    print(json.dumps(printable, indent=2, ensure_ascii=False))
    return 0 if checks["passed"] else 1


def _conflict_ranges(conflicts: list[dict]) -> list[dict]:
    ranges: list[dict] = []
    for c in conflicts:
        if (ranges and ranges[-1]["header_says"] == c["header_says"]
                and ranges[-1]["page_end"] == c["pdf_page"] - 1):
            ranges[-1]["page_end"] = c["pdf_page"]
        else:
            ranges.append({"page_start": c["pdf_page"], "page_end": c["pdf_page"],
                           "header_says": c["header_says"],
                           "structure_map_says": c["structure_map_says"]})
    return ranges


def _row(label: str, expected, got) -> str:
    return f"| {label} | {expected} | {got} | {'PASS' if got == expected else 'FAIL'} |"


def _write_markdown(summary: dict, checks: dict, st: structure.Structure) -> None:
    t = summary["totals"]
    lines = [
        "# P0-b - Structural parser - stage report",
        "",
        f"**Source:** `{summary['pdf']}`",
        "",
        "## Tier-2 structural gate",
        "",
        "| Check | Result |",
        "|---|---|",
        ("| Duplicate section numbers | "
         f"{checks['duplicate_section_numbers'] or 'none'} |"),
        f"| Sections out of document order | {len(checks['sections_out_of_order'])} |",
        ("| Verified-omitted sections wrongly present | "
         f"{checks['verified_omitted_sections_wrongly_present'] or 'none'} |"),
        ("| Sections detected outside pages 1-487 | "
         f"{checks['sections_outside_chapter_body'] or 'none'} |"),
        ("| Chapter-body pages with no section | "
         f"{checks['chapter_body_pages_without_a_section'] or 'none'} |"),
        ("| Schedule units running backwards in a Part | "
         f"{len(checks['schedule_units_non_ascending'])} |"),
        f"| Units demoted as nested sub-units | {checks['units_demoted_as_nested']} |",
        f"| **Gate** | **{'PASSED' if checks['passed'] else 'FAILED'}** |",
        "",
        "## Structural totals vs. the Phase-1 analysis baseline",
        "",
        "| Element | Analysis baseline | This run | |",
        "|---|---|---|---|",
        _row("Chapters", C.BASELINE_STRUCTURE["chapters"], t["chapters"]),
        _row("Parts", C.BASELINE_STRUCTURE["parts"], t["parts"]),
        _row("Divisions", C.BASELINE_STRUCTURE["divisions"], t["divisions"]),
        _row("Schedules", C.BASELINE_STRUCTURE["schedules"], t["schedules"]),
        _row("Sections", C.BASELINE_STRUCTURE["sections"], t["sections"]),
        ("| Schedule units | (measured this stage) | "
         f"{t['schedule_units']} | - |"),
        f"| Units total | - | {t['units_total']} | - |",
        "",
        "## Units per region",
        "",
        "| Region | Units |",
        "|---|---|",
    ]
    lines += [f"| {r} | {n} |" for r, n in checks["units_per_region"].items()]

    lines += [
        "",
        "## Running header vs. body content",
        "",
        ("The running header is not used as a label source. These ranges are "
         "where it contradicts the body, detected live rather than read from a "
         "constant:"),
        "",
        "| Pages | Header says | Body actually is |",
        "|---|---|---|",
    ]
    lines += [
        f"| {r['page_start']}-{r['page_end']} | {r['header_says']} | "
        f"{r['structure_map_says']} |"
        for r in summary["header_conflict_ranges"]
    ]

    lines += [
        "",
        (f"Total pages carrying a wrong header: "
         f"**{checks['header_conflict_pages']}**. Every chunk from these pages "
         "will carry `header_conflict: true`."),
        "",
        "## Schedule unit-marker indent (derived, not hardcoded)",
        "",
        "| Schedule | Unit kind | Modal marker x0 |",
        "|---|---|---|",
    ]
    lines += [
        f"| {name} | {C.SCHEDULE_UNIT_POLICY[name]} | "
        f"{st.schedule_marker_indent.get(name) or '-'} |"
        for name, _, _ in C.SCHEDULE_RANGES
    ]

    lines += [
        "",
        ("The indent is the mode of that Schedule's own unit rows. It differs "
         "per Schedule (72.0 for most, 99.0 for the Ninth, 81.9 for the "
         "Thirteenth, 54.0 for the Fourteenth), which is why no single "
         "constant is used."),
        "",
        "## Units demoted as nested sub-units",
        "",
    ]
    if st.demoted_units:
        lines += ["| Region | Part | Number | Page | Follows | Raw |",
                  "|---|---|---|---|---|---|"]
        lines += [
            f"| {d['region']} | {d['part']} | ({d['number']}) | {d['pdf_page']} | "
            f"({d['after']}) | `{d['raw'][:60]}` |"
            for d in st.demoted_units
        ]
        lines += ["",
                  ("Demoted because the number runs backwards inside its Part, "
                   "which means it is a sub-unit sitting at the same left "
                   "indent as its parent. Recorded, never dropped silently.")]
    else:
        lines.append("None.")

    lines += [
        "",
        "## Output",
        "",
        ("- `data/p0b_structure.json` - every heading and every unit with "
         "`kind, number, title, region, part, division, pdf_page, y, end_page, "
         "end_y, breadcrumb`"),
        "",
    ]
    with open(REPORTS / "p0b_report.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
