"""Regression tests for P0-c (table extractor).

The highest-stakes assertion in this file is
`test_page_490_live_and_repealed_slab_tables_are_separated`: page 490 carries
two nearly identical income-tax slab tables, one live and one superseded. If
the live/footnote split ever inverts, the assistant starts quoting repealed tax
rates as current law.
"""

from __future__ import annotations

import os

import pytest

from fbr_ingest import config as C
from fbr_ingest import structure, tables, zones

PDF = os.environ.get("ITO_PDF", "data/income_tax_ordinance_2001.pdf")


@pytest.fixture(scope="module")
def pages():
    return zones.split_document(PDF)


@pytest.fixture(scope="module")
def unit_start_pages(pages):
    st = structure.build_structure(pages)
    return {u.pdf_page for u in st.units} | {h.pdf_page for h in st.headings}


@pytest.fixture(scope="module")
def full(pages, unit_start_pages):
    """The whole document. Slow (pdfplumber sweeps 802 pages) but the counts
    only mean something over the whole file."""
    return tables.extract_document_tables(PDF, pages, unit_start_pages)


def _subset(pages, unit_start_pages, page_numbers):
    return tables.extract_document_tables(
        PDF, pages, unit_start_pages, only_pages=set(page_numbers))


# --------------------------------------------------------------------------
# coordinate frame - everything else depends on this
# --------------------------------------------------------------------------
def test_pymupdf_and_pdfplumber_share_a_coordinate_frame():
    tables.assert_coordinate_frames_agree(PDF)


def test_coordinate_guard_rejects_a_page_without_a_separator():
    """The guard is only meaningful on a page that has a separator; it must
    say so rather than pass vacuously."""
    with pytest.raises(ValueError):
        tables.assert_coordinate_frames_agree(PDF, probe_page=31)


# --------------------------------------------------------------------------
# Tier-3 gate over the whole document
# --------------------------------------------------------------------------
def test_tier3_table_gate(full):
    tabs, dropped = full
    checks = tables.validate_tables(tabs, dropped)
    assert checks["straddling"] == C.BASELINE["ruled_tables_straddling"]
    assert checks["ragged_column_counts"] == []
    assert checks["empty_markdown_for_clean_tables"] == []
    assert checks["cells_lost_in_markdown"] == []
    assert checks["passed"] is True


def test_counts_match_the_analysis_baseline(full):
    tabs, dropped = full
    checks = tables.validate_tables(tabs, dropped)
    assert checks["tables_found_total"] == C.BASELINE["ruled_tables_total"]
    assert (checks["live_including_dropped_duplicates"]
            == C.BASELINE["ruled_tables_live"])
    assert (checks["footnote_including_dropped_duplicates"]
            == C.BASELINE["ruled_tables_in_footnotes"])


# --------------------------------------------------------------------------
# the decisive correctness case
# --------------------------------------------------------------------------
def test_page_490_live_and_repealed_slab_tables_are_separated(
        pages, unit_start_pages):
    """Page 490 holds two income-tax slab tables that differ only in numbers.

    Live (above the separator):    600,000-1,200,000 -> 15%
    Footnote (below, superseded):  600,000-800,000   -> 7.5%

    Nothing but the drawn separator distinguishes them. Serving the footnote
    one would hand a user a repealed tax slab as current law.
    """
    tabs, _ = _subset(pages, unit_start_pages, [490])
    live = [t for t in tabs if t.placement == tables.LIVE]
    footnote = [t for t in tabs if t.placement == tables.FOOTNOTE]
    assert len(live) == 1 and len(footnote) == 1

    live_text = " ".join(c for r in live[0].rows for c in r)
    foot_text = " ".join(c for r in footnote[0].rows for c in r)
    assert "1,200,000" in live_text and "15%" in live_text
    assert "800,000" in foot_text and "7.5%" in foot_text

    assert live[0].use_markdown is True
    assert footnote[0].use_markdown is False


def test_no_footnote_table_is_ever_marked_usable(full):
    tabs, _ = full
    for t in tabs:
        if t.placement == tables.FOOTNOTE:
            assert t.use_markdown is False


def test_page_489_carries_only_repealed_rate_tables(pages, unit_start_pages):
    """Both tables on page 489 sit below the separator - both are superseded."""
    tabs, _ = _subset(pages, unit_start_pages, [489])
    assert tabs, "page 489 must yield tables"
    assert all(t.placement == tables.FOOTNOTE for t in tabs)
    assert all(t.use_markdown is False for t in tabs)


# --------------------------------------------------------------------------
# markdown correctness
# --------------------------------------------------------------------------
def test_section_182_table_is_readable_as_markdown(pages, unit_start_pages):
    """Plain reading order interleaves the four columns into nonsense; the
    table rendering must keep offence, penalty and referenced section apart."""
    tabs, _ = _subset(pages, unit_start_pages, [379])
    t = next(x for x in tabs if x.placement == tables.LIVE)
    assert t.n_cols == 4
    assert t.header[0] == "S. No."
    assert "Penalties" in t.header
    md = t.markdown.split("\n")
    assert md[1] == "|---|---|---|---|"
    # the column-number row the Ordinance cites must survive into the body
    assert "| (1) | (2) | (3) | (4) |" in t.markdown


def test_column_number_row_is_kept_in_the_body():
    """The Ordinance cites its own column numbers ("the rates specified in
    column (4)"), so that row is data, not decoration."""
    rows = [["S. No.", "Offences"], ["(1)", "(2)"], ["1.", "x"]]
    header, body = tables.split_header(rows)
    assert header == ["S. No.", "Offences"]
    assert body[0] == ["(1)", "(2)"]


def test_split_header_never_loses_a_row():
    rows = [["a", "b"], ["c", "d"], ["e", "f"]]
    header, body = tables.split_header(rows)
    assert len(header) + 0 == 2
    assert len(body) + (1 if any(header) else 0) == len(rows)


def test_pipe_characters_are_escaped():
    md = tables.to_markdown(["a|b"], [["c|d", "e"]])
    assert r"a\|b" in md
    assert r"c\|d" in md


def test_multipage_group_propagates_the_header(pages, unit_start_pages):
    """Only the first fragment of the section 182 table carries headings in
    the PDF. Every continuation must still name its columns."""
    group_pages = [379, 380, 381, 382, 383, 384, 385, 386,
                   387, 388, 389, 390, 391, 392, 393, 394]
    tabs, _ = _subset(pages, unit_start_pages, group_pages)
    live = sorted([t for t in tabs if t.placement == tables.LIVE],
                  key=lambda t: t.pdf_page)
    assert len(live) == 12
    assert {t.group_id for t in live} == {live[0].group_id}
    assert live[0].group_size == 12
    for t in live:
        assert t.header[0] == "S. No."
        assert t.markdown.startswith("| S. No. | Offences | Penalties |")


# --------------------------------------------------------------------------
# grading guards
# --------------------------------------------------------------------------
def test_prose_boxed_by_stray_rules_is_not_graded_clean(pages, unit_start_pages):
    """Pages 227, 228 and 734 are provisos the source drew boxes around.
    pdfplumber reports them as tables; they must not be used as tables."""
    tabs, _ = _subset(pages, unit_start_pages, [227, 228, 734])
    live = [t for t in tabs if t.placement == tables.LIVE]
    assert live, "these pages do produce table detections"
    for t in live:
        assert t.quality == tables.REVIEW
        assert t.use_markdown is False


def test_nested_duplicate_detections_are_dropped(pages, unit_start_pages):
    """On pages 511 and 512 pdfplumber re-reports a table's own cells as
    separate tables."""
    tabs, dropped = _subset(pages, unit_start_pages, [511, 512])
    assert dropped, "nested detections exist on these pages"
    for d in dropped:
        siblings = [t for t in tabs if t.pdf_page == d.pdf_page]
        assert any(tables._is_nested(d, s) for s in siblings)


def test_genuine_tables_are_graded_clean(pages, unit_start_pages):
    """Verified by eye: the PCT code lists and the Thirteenth Schedule list."""
    tabs, _ = _subset(pages, unit_start_pages, [774, 779, 796])
    live = [t for t in tabs if t.placement == tables.LIVE and t.n_rows >= 5]
    assert live
    for t in live:
        assert t.quality == tables.CLEAN
        assert t.use_markdown is True


def test_markdown_is_absent_for_nothing_and_present_for_every_live_table(full):
    tabs, _ = full
    for t in tabs:
        if t.placement == tables.LIVE and t.rows:
            assert t.markdown, f"page {t.pdf_page} live table has no markdown"
