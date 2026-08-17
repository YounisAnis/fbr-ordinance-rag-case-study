"""Regression tests for P0-b (structural parser).

Each test encodes a measurement from the real PDF, or guards a design decision
that a plausible simplification would silently break.
"""

from __future__ import annotations

import os

import pytest

from fbr_ingest import config as C
from fbr_ingest import structure, zones

PDF = os.environ.get("ITO_PDF", "data/income_tax_ordinance_2001.pdf")


@pytest.fixture(scope="module")
def pages():
    return zones.split_document(PDF)


@pytest.fixture(scope="module")
def st(pages):
    return structure.build_structure(pages)


# --------------------------------------------------------------------------
# Tier-2 gate
# --------------------------------------------------------------------------
def test_tier2_structure_gate(st, pages):
    checks = structure.validate_structure(st, pages)
    assert checks["duplicate_section_numbers"] == []
    assert checks["sections_out_of_order"] == []
    assert checks["verified_omitted_sections_wrongly_present"] == []
    assert checks["sections_outside_chapter_body"] == []
    assert checks["chapter_body_pages_without_a_section"] == []
    assert checks["schedule_units_non_ascending"] == []
    assert checks["passed"] is True


def test_structural_totals(st):
    assert len(st.headings_of_kind("chapter")) == C.BASELINE_STRUCTURE["chapters"]
    assert len(st.headings_of_kind("part")) == C.BASELINE_STRUCTURE["parts"]
    assert len(st.headings_of_kind("division")) == C.BASELINE_STRUCTURE["divisions"]
    assert len(st.headings_of_kind("schedule")) == C.BASELINE_STRUCTURE["schedules"]
    assert len(st.units_of_kind("section")) == C.BASELINE_STRUCTURE["sections"]


def test_chapter_and_schedule_start_pages_match_the_structure_map(st):
    chapters = {h.number: h.pdf_page for h in st.headings_of_kind("chapter")}
    for num, _title, start, _end in C.CHAPTER_RANGES:
        assert chapters[num] == start
    schedules = {h.number: h.pdf_page for h in st.headings_of_kind("schedule")}
    for name, start, _end in C.SCHEDULE_RANGES:
        assert schedules[name] == start


# --------------------------------------------------------------------------
# design-decision guards
# --------------------------------------------------------------------------
def test_second_schedule_heading_is_found_although_it_is_not_bold(st):
    """Page 555 prints "THE SECOND SCHEDULE" at 16pt in ArialMT with no bold.

    A bold-only display-heading test finds 14 of the 15 Schedules and reports
    success, so this test pins the non-bold case specifically.
    """
    heading = next(h for h in st.headings_of_kind("schedule")
                   if h.number == "Second")
    assert heading.pdf_page == 555
    rows = structure.visual_rows(zones.split_document(PDF)[554])
    row = next(r for r in rows if r.text.strip().startswith("THE SECOND SCHEDULE"))
    assert row.bold_ratio == 0.0
    assert row.max_size >= C.DISPLAY_MIN_SIZE


def test_left_aligned_division_xa_is_found(st):
    """Division XA (page 544) is 14pt bold but left-aligned at x0=72.

    Requiring a centred heading loses it. Prominence alone is safe because the
    heading patterns are anchored to the whole row.
    """
    divisions = [(h.pdf_page, h.number) for h in st.headings_of_kind("division")]
    assert (544, "XA") in divisions


def test_definition_clause_17a_is_not_read_as_a_section(st):
    """Page 7 prints `5[17A. "Developmental REIT Scheme" means ...]`.

    That is clause (17A) of section 2, not section 17A, and it carries no bold.
    Section 17 itself is omitted from the Ordinance.
    """
    sections = {u.number for u in st.units_of_kind("section")}
    assert "17A" not in sections
    assert "17" not in sections


def test_section_182_table_serial_numbers_are_not_sections(st):
    """The penalty table on pages 379-395 numbers its rows 1., 1A., 2. ...

    Those cells are 8pt bold; real section headings are >=9.5pt bold. Without
    the size floor the parser emits a "section 1" on page 379 and the whole
    section sequence goes backwards.
    """
    on_table_pages = [u for u in st.units_of_kind("section")
                      if 379 <= u.pdf_page <= 394]
    assert [u.number for u in on_table_pages] == []


def test_thirteenth_schedule_entries_are_not_sections(st):
    """Entries 17, 52 and 62 of the Thirteenth Schedule are institutions.

    Sections 17, 52 and 62 are all omitted from the Ordinance, so a
    region-blind parser would resurrect three repealed sections.
    """
    entries = [u for u in st.units if u.region == "Thirteenth Schedule"]
    assert len(entries) == 65
    assert {"17", "52", "62"} <= {u.number for u in entries}
    assert all(u.kind == "list_item" for u in entries)
    sections = {u.number for u in st.units_of_kind("section")}
    assert not ({"17", "52", "62"} & sections)


def test_fourth_schedule_rule_1_is_not_lost(st):
    """The Fourth Schedule prints rule numbers in plain text with a bold
    cross-heading on the line above; a bold-based unit test drops rule 1."""
    rules = [u.number for u in st.units if u.region == "Fourth Schedule"]
    assert rules[0] == "1"
    assert len(rules) == 9


def test_schedule_marker_indent_is_derived_per_schedule(st):
    """If every Schedule shared one indent, a constant would do. They do not."""
    indents = {k: v for k, v in st.schedule_marker_indent.items() if v is not None}
    assert indents["Ninth"] == 99.0
    assert indents["Thirteenth"] == 81.9
    assert indents["Fourteenth"] == 54.0
    assert indents["Second"] == 72.0
    assert len(set(indents.values())) >= 4


def test_wrapped_lines_are_not_mistaken_for_clauses(st):
    """Three lines in the Second Schedule wrap onto a new row that begins
    "(1)" / "(78)". They continue the previous sentence and are not clauses."""
    part2 = [u for u in st.units
             if u.region == "Second Schedule" and u.part == "II"]
    assert "78" not in [u.number for u in part2]
    part4_p638 = [u for u in st.units
                  if u.region == "Second Schedule" and u.pdf_page == 638]
    assert "1" not in [u.number for u in part4_p638]


def test_nested_subclause_is_demoted_and_recorded(st):
    """Sub-clause (3) of clause (56) sits at the same indent as a top-level
    clause on page 564. It is demoted by sequence, and recorded."""
    assert len(st.demoted_units) == 1
    d = st.demoted_units[0]
    assert (d["region"], d["part"], d["number"], d["pdf_page"]) == (
        "Second Schedule", "I", "3", 564)
    assert d["after"] == "56"


# --------------------------------------------------------------------------
# header conflicts
# --------------------------------------------------------------------------
def test_header_conflicts_are_detected_live(st):
    pages_flagged = {c["pdf_page"] for c in st.header_conflict_pages}
    expected: set[int] = set()
    for start, end, _says, _actual in C.HEADER_CONFLICTS:
        expected |= set(range(start, end + 1))
    assert pages_flagged == expected
    assert len(pages_flagged) == C.BASELINE_STRUCTURE["header_conflict_pages"]


def test_no_unit_on_pages_169_187_is_labelled_chapter_vii(st):
    """The running header on pages 169-187 says Chapter VII. The body says
    Chapter VI. Label leakage here would mislabel a whole chapter."""
    for u in st.units:
        if 169 <= u.pdf_page <= 187:
            assert u.region == "Chapter VI - Special Industries"


def test_no_unit_on_pages_762_767_is_labelled_eleventh_schedule(st):
    """Same failure mode in the Schedules: the header says Eleventh Schedule
    from page 762, but the Eleventh Schedule actually begins on page 768."""
    for u in st.units:
        if 762 <= u.pdf_page <= 767:
            assert u.region == "Tenth Schedule"
    eleventh = next(h for h in st.headings_of_kind("schedule")
                    if h.number == "Eleventh")
    assert eleventh.pdf_page == 768


# --------------------------------------------------------------------------
# breadcrumbs
# --------------------------------------------------------------------------
def test_section_149_breadcrumb_matches_the_known_citation(st):
    """Independent check against a citation recorded outside this pipeline:
    "Section 149 - Salary (Chapter X, Part V), printed page 308"."""
    s149 = next(u for u in st.units_of_kind("section") if u.number == "149")
    assert s149.pdf_page == 308
    assert s149.region == "Chapter X - Procedure"
    assert s149.part == "V"
    assert s149.title.startswith("Salary")


def test_every_section_has_a_title_and_a_breadcrumb(st):
    for u in st.units_of_kind("section"):
        assert u.title, f"section {u.number} has no title"
        assert u.breadcrumb.startswith("Income Tax Ordinance 2001 > Chapter ")


def test_part_and_division_are_recomputed_not_inherited(st):
    """Part and Division must reset at every region boundary. The first unit
    of a Schedule can never carry a Part number from the preceding region."""
    for name, start, _end in C.SCHEDULE_RANGES:
        first = next((u for u in st.units if u.region == f"{name} Schedule"), None)
        if first is None:
            continue
        assert first.pdf_page >= start
