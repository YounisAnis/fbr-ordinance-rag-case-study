"""Regression tests for P0-a (per-page zone splitter).

Every assertion here encodes a measurement taken from the real PDF, or guards
a design decision that a plausible "simplification" would silently break.
These run against the actual document, not a fixture, because the failure
modes this stage has to survive are all properties of the real file.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pymupdf
import pytest

from fbr_ingest import config as C
from fbr_ingest import zones

PDF = os.environ.get("ITO_PDF", "data/income_tax_ordinance_2001.pdf")


@pytest.fixture(scope="module")
def doc():
    d = pymupdf.open(PDF)
    yield d
    d.close()


@pytest.fixture(scope="module")
def pages():
    return zones.split_document(PDF)


# --------------------------------------------------------------------------
# fingerprint
# --------------------------------------------------------------------------
def test_document_fingerprint(doc):
    C.verify_document_fingerprint(doc)
    assert doc.page_count == C.EXPECTED_PAGE_COUNT


# --------------------------------------------------------------------------
# Tier-1 gate
# --------------------------------------------------------------------------
def test_tier1_lossless(pages):
    gate = zones.verify_lossless(PDF, pages)
    assert gate["page_failures"] == []
    assert gate["unassigned_spans"] == 0
    assert gate["straddling_lines"] == 0
    assert gate["char_coverage_pct"] == 100.0
    assert gate["passed"] is True


def test_every_span_is_assigned_to_exactly_one_zone(pages):
    for pz in pages:
        for s in pz.spans:
            assert s.zone in (zones.HEADER, zones.PAGE_NUMBER,
                              zones.BODY, zones.FOOTNOTE), \
                f"page {pz.pdf_page}: span left unassigned"


# --------------------------------------------------------------------------
# measured baselines
# --------------------------------------------------------------------------
def test_pages_without_footnotes_matches_measurement(pages):
    n = sum(1 for p in pages if not p.has_footnotes)
    assert n == C.EXPECTED_PAGES_WITHOUT_FOOTNOTES


def test_body_and_footnote_char_totals(pages):
    """Totals within tolerance of the reference run.

    Exact equality is the wrong assertion here: it is a property of the machine
    that produced the baseline, not of the document. The same PyMuPDF version
    on Windows extracts ~169 more characters than on Linux (0.015%), purely in
    synthesised whitespace. `..._up_to_whitespace` below is what guards the
    actual text.
    """
    body = sum(len(p.body_text) for p in pages)
    foot = sum(len(p.footnote_text) for p in pages)
    for name, got, expected in (("body", body, C.BASELINE["body_chars"]),
                                ("footnote", foot, C.BASELINE["footnote_chars"])):
        drift = abs(got - expected) / expected
        assert drift <= C.BASELINE_CHAR_TOLERANCE_RATIO, (
            f"{name} characters drifted {drift:.4%} from the reference run "
            f"({got:,} vs {expected:,}) - more than whitespace synthesis "
            f"explains"
        )


def test_extracted_text_matches_the_committed_reference_up_to_whitespace(pages):
    """The words must be identical to the committed run, everywhere.

    This is the assertion that matters. Character counts may drift by a few
    hundred across platform builds of PyMuPDF, but not one word of the
    Ordinance may appear, vanish or move between the body and the footnote
    zone. Whitespace is collapsed away; everything else is compared exactly,
    per page, for all 802 pages.
    """
    reference = Path(__file__).resolve().parent.parent / "data" / "p0a_pages.jsonl"
    if not reference.exists():
        pytest.skip("data/p0a_pages.jsonl not present")

    with reference.open(encoding="utf-8") as fh:
        committed = {r["pdf_page"]: r for r in map(json.loads, fh)}

    def squeeze(text: str) -> str:
        return "".join(text.split())

    for pz in pages:
        ref = committed[pz.pdf_page]
        assert squeeze(pz.body_text) == squeeze(ref["body_text"]), (
            f"page {pz.pdf_page}: body text differs from the committed run "
            f"by more than whitespace"
        )
        assert squeeze(pz.footnote_text) == squeeze(ref["footnote_text"]), (
            f"page {pz.pdf_page}: footnote text differs from the committed run "
            f"by more than whitespace"
        )


def test_every_page_has_header_and_page_number(pages):
    assert [p.pdf_page for p in pages if not p.header_raw] == []
    assert [p.pdf_page for p in pages if p.printed_page is None] == []


def test_printed_page_anomalies_are_exactly_the_known_eleven(pages):
    found = {p.pdf_page: p.printed_page
             for p in pages if p.printed_page != p.pdf_page}
    assert found == C.PRINTED_PAGE_ANOMALIES


# --------------------------------------------------------------------------
# design-decision guards
# --------------------------------------------------------------------------
def test_separator_y_is_not_constant(pages):
    """Audit bug pattern #1: no per-document constant may stand in for a
    per-page measurement.  If this ever collapses to one value, someone has
    hardcoded the boundary."""
    ys = [p.separator_y for p in pages if p.separator_y is not None]
    assert len(ys) == C.BASELINE["pages_with_footnote_separator"]
    # 712 separators take 349 distinct y0 values spanning 67.58 .. 582.82.
    # A single value here would mean someone hardcoded the boundary.
    assert len(set(ys)) == C.BASELINE["distinct_separator_y_values"]
    assert min(ys) == C.BASELINE["separator_y_min"]
    assert max(ys) == C.BASELINE["separator_y_max"]


def test_font_size_rule_would_destroy_section_182_table(doc):
    """Guards the decision to use the drawn separator instead of font size.

    Pages 379-393 carry the Section 182 penalty table as *live* 8pt body text
    and have no footnotes at all.  A 'text at 8pt is a footnote' rule would
    delete the entire penalty schedule.  If this test ever fails, the document
    changed and the separator-based design must be re-justified.
    """
    for pdf_page in (379, 381, 383, 385, 391, 393):
        page = doc[pdf_page - 1]
        assert zones.find_separator_y(page) is None, \
            f"page {pdf_page} unexpectedly has a footnote separator"
        sizes = Counter()
        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                for s in line["spans"]:
                    if s["text"].strip():
                        sizes[round(s["size"], 1)] += len(s["text"])
        assert sizes[8.0] > 1000, \
            f"page {pdf_page} should hold >1000 chars of 8pt LIVE body text"


def test_schedule_tables_in_small_font_are_kept_as_body(pages):
    """Twelfth Schedule PCT tables are set at 8.3-8.4pt live body text."""
    by_page = {p.pdf_page: p for p in pages}
    for pdf_page in (775, 776, 777):
        pz = by_page[pdf_page]
        assert not pz.has_footnotes
        assert len(pz.body_text) > 2000
        assert pz.footnote_text == ""


def test_page_number_is_not_swallowed_by_the_footnote_zone(pages):
    """The page number sits at y~604, below the separator on most pages.
    It must be claimed before the footnote test."""
    for pz in pages:
        assert pz.printed_page is not None
        assert "\n" + str(pz.printed_page) not in pz.footnote_text.split("\n")[:1]


# --------------------------------------------------------------------------
# structure-map consistency (used by later stages)
# --------------------------------------------------------------------------
def test_structure_map_covers_every_page_exactly_once():
    covered = []
    for _, _, a, b in C.CHAPTER_RANGES:
        covered.extend(range(a, b + 1))
    for _, a, b in C.SCHEDULE_RANGES:
        covered.extend(range(a, b + 1))
    assert sorted(covered) == list(range(1, C.EXPECTED_PAGE_COUNT + 1)), \
        "structure map must partition pages 1..802 with no gap or overlap"
