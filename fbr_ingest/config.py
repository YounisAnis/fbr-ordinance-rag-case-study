"""
Verified constants for income_tax_ordinance_2001.pdf (Amended upto 20.02.2026).

EVERY value in this file was measured from the actual PDF during the Phase-1
analysis (802 pages).  Nothing here is assumed, inferred from a single sample,
or carried over from a different edition of the document.

If the source PDF is ever replaced, `verify_document_fingerprint()` fails
loudly rather than let a stale constant silently corrupt the corpus.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Document fingerprint (guards against a swapped / re-issued PDF)
# ---------------------------------------------------------------------------
EXPECTED_PAGE_COUNT = 802
EXPECTED_PAGE_WIDTH = 504.0
EXPECTED_PAGE_HEIGHT = 648.0
PAGE_SIZE_TOLERANCE = 1.0

# ---------------------------------------------------------------------------
# Page geometry (points, origin top-left)
# ---------------------------------------------------------------------------
# Running header text sits at y 36..50 on every one of the 802 pages.
HEADER_MAX_Y = 55.0

# Page number is a standalone bottom-centre block at y ~= 604.
PAGE_NUMBER_MIN_Y = 598.0
PAGE_NUMBER_X_RANGE = (200.0, 320.0)

# ---------------------------------------------------------------------------
# Footnote separator rule
# ---------------------------------------------------------------------------
# Word's footnote separator: a thin horizontal rule at the left margin.
# Measured: x0 == 72, width == 144, height < 3.  Present on 712 pages.
# Its y0 is NOT constant - observed range 67.6 .. 582.8 - so it must be
# re-derived for every single page.  (Audit bug pattern #1.)
SEP_X0_RANGE = (70.0, 75.0)
SEP_WIDTH_RANGE = (140.0, 150.0)
SEP_MAX_HEIGHT = 3.0
SEP_MIN_Y = 55.0  # must be below the header rule at y ~= 49

# Pages measured to carry no footnote separator because they genuinely have
# no footnotes.  Used as a regression assertion, never as an input.
EXPECTED_PAGES_WITHOUT_FOOTNOTES = 90

# ---------------------------------------------------------------------------
# Verified structure map  (pdf page numbers, 1-based, inclusive)
# ---------------------------------------------------------------------------
# Derived from bold in-body headings, NOT from the running header.
# The running header is WRONG on two ranges - see HEADER_CONFLICTS.
CHAPTER_RANGES = [
    ("I", "Preliminary", 1, 31),
    ("II", "Charge of Tax", 32, 45),
    ("III", "Tax on Taxable Income", 46, 136),
    ("IV", "Common Rules", 137, 147),
    ("V", "Provisions Governing Persons", 148, 168),
    ("VI", "Special Industries", 169, 187),
    ("VII", "International", 188, 204),
    ("VIII", "Anti-Avoidance", 205, 213),
    ("IX", "Minimum Tax", 214, 220),
    ("X", "Procedure", 221, 416),
    ("XI", "Administration", 417, 455),
    ("XII", "Transitional Advance Tax Provisions", 456, 479),
    ("XIII", "Miscellaneous", 480, 487),
]

SCHEDULE_RANGES = [
    ("First", 488, 554),
    ("Second", 555, 697),
    ("Third", 698, 700),
    ("Fourth", 701, 705),
    ("Fifth", 706, 714),
    ("Sixth", 715, 730),
    ("Seventh", 731, 750),
    ("Eighth", 751, 754),
    ("Ninth", 755, 760),
    ("Tenth", 761, 767),
    ("Eleventh", 768, 773),
    ("Twelfth", 774, 795),
    ("Thirteenth", 796, 798),
    ("Fourteenth", 799, 800),
    ("Fifteenth", 801, 802),
]

CHAPTER_BODY_LAST_PAGE = 487  # pages 1..487 are Chapters I-XIII
SCHEDULES_FIRST_PAGE = 488

# Ranges where the printed running header contradicts the actual body content.
# (page_start, page_end, header_says, body_actually_is)
HEADER_CONFLICTS = [
    (169, 187, "Chapter VII - International", "Chapter VI - Special Industries"),
    (762, 767, "Eleventh Schedule", "Tenth Schedule"),
]

# ---------------------------------------------------------------------------
# Printed page-number anomalies
# ---------------------------------------------------------------------------
# printed_page == pdf_page on 791 pages.  These 11 pages carry a wrong
# printed number in the source document itself.
# {pdf_page: printed_page_as_printed}
PRINTED_PAGE_ANOMALIES = {
    169: 189,
    205: 208,
    214: 217,
    221: 224,
    417: 420,
    456: 459,
    480: 483,
    488: 491,
    514: 517,
    518: 521,
    519: 522,
}

# ---------------------------------------------------------------------------
# Heading typography (measured)
# ---------------------------------------------------------------------------
# A display heading (CHAPTER / PART / DIVISION / SCHEDULE) is >=12pt or fully
# bold.  Two measurements shape this rule:
#   * "THE SECOND SCHEDULE" (page 555) is 16pt ArialMT with NO bold, so a
#     bold-only test finds 14 of the 15 Schedules and reports success.
#   * "Division XA" (page 544) is 14pt bold but left-aligned at x0=72, so a
#     centred-only test loses it.
# Because the heading patterns are anchored to the whole row, prominence alone
# is sufficient: across all 802 pages it yields zero false positives.
DISPLAY_MIN_SIZE = 12.0
DISPLAY_MIN_BOLD_RATIO = 0.9
DISPLAY_CENTRE_X = 252.0
DISPLAY_CENTRE_TOLERANCE = 62.0
DISPLAY_MIN_X0 = 110.0

# A section heading is left-margin text whose bold run is body-size (>=9.5pt).
# The 8pt bold "1." in the Section 182 penalty table on page 379 is the reason
# the size floor exists - it is the pattern's only false positive on p1-487.
SECTION_MAX_X0 = 110.0
SECTION_MIN_BOLD_SIZE = 9.5

# ---------------------------------------------------------------------------
# Per-schedule unit policy  (MEASURED, not assumed)
# ---------------------------------------------------------------------------
# Each Schedule numbers its contents differently.  A single regex across all
# Schedules produces garbage: the Thirteenth Schedule's list items "17.",
# "52.", "62." are not sections 17/52/62 - all three of those sections are in
# fact omitted from the Ordinance.
#
# The value is what one retrievable unit of that Schedule is.  "division" and
# "table" mean the Schedule has no line-level units - its content is Divisions
# and ruled tables, handled by P0-c.
SCHEDULE_UNIT_POLICY = {
    "First":      "division",    # Part -> Division -> rate table
    "Second":     "clause",      # (1) ... (153) exemption clauses
    "Third":      "division",    # depreciation / amortisation tables
    "Fourth":     "rule",
    "Fifth":      "rule",
    "Sixth":      "rule",
    "Seventh":    "rule",
    "Eighth":     "rule",
    "Ninth":      "rule",
    "Tenth":      "rule",
    "Eleventh":   "rule",
    "Twelfth":    "table",       # PCT code lists - P0-c
    "Thirteenth": "list_item",   # named institutions under section 61
    "Fourteenth": "rule",
    "Fifteenth":  "table",       # section 114C thresholds - P0-c
}

# Boldness is deliberately NOT the unit signal.  Measured: the Fourth, Fifth
# and Ninth Schedules set their rule numbers in plain text (with a separate
# bold cross-heading above), while the Sixth, Eighth and Tenth set the rule
# title in bold.  A bold test finds 8 of the Fourth Schedule's 9 rules and
# silently drops rule 1.
#
# The stable signal is the unit marker's left indent, derived per Schedule
# from that Schedule's own rows (the mode) - never hardcoded.  The accepted
# band is asymmetric on purpose:
#   * a footnote-marker prefix ("1[") shifts a row LEFT by the width of the
#     superscript - measured 9pt to 18pt in this document;
#   * paragraph indent drifts a few points RIGHT (72.0 vs 76.6 in the Second
#     Schedule, both genuine clauses).
# Nested sub-clauses and table column headers sit at least 10pt further right
# and are excluded by the tight right edge.
UNIT_MARKER_BAND_LEFT = 25.0
UNIT_MARKER_BAND_RIGHT = 5.0

# ---------------------------------------------------------------------------
# Measured baselines used as regression assertions in tests/
# ---------------------------------------------------------------------------
BASELINE = {
    "page_count": 802,
    "pages_without_footnotes": 90,
    "body_chars": 1_094_215,
    "footnote_chars": 800_779,
    "ruled_tables_total": 205,
    "ruled_tables_live": 121,
    "ruled_tables_in_footnotes": 84,
    "ruled_tables_straddling": 0,
    "sections_detected": 369,
    "omitted_markers_in_body": 1_140,
    # Separator geometry, measured - proves the boundary is per-page, not fixed.
    "pages_with_footnote_separator": 712,
    "distinct_separator_y_values": 349,
    "separator_y_min": 67.58,
    "separator_y_max": 582.82,
}

# Extracted character counts are NOT byte-stable across platform builds of the
# same PyMuPDF version. Measured: the reference run (Linux, PyMuPDF 1.28.2)
# reports 1,094,215 body characters; the same PDF on Windows with the same
# nominal version reports 1,094,384 - a drift of 169 characters, 0.015%.
#
# The page geometry is identical everywhere (separator positions, page-number
# anomalies, structure counts, table counts all match exactly), so the drift is
# in whitespace synthesis inside the text extractor, not in the document.
#
# Character totals are therefore checked against a tolerance, while the words
# themselves are checked exactly by
# `test_extracted_text_matches_the_committed_reference_up_to_whitespace`.
# A whole missing page would be ~0.13% and a missing section ~0.29%, so this
# tolerance still catches anything that matters.
BASELINE_CHAR_TOLERANCE_RATIO = 0.001   # 0.1%

BASELINE_STRUCTURE = {
    "chapters": 13,
    "parts": 64,
    "divisions": 52,
    "schedules": 15,
    "sections": 369,
    "header_conflict_pages": 25,   # 169-187 (19) + 762-767 (6)
}

# Sections verified to be omitted (no live text anywhere in the body).
VERIFIED_OMITTED_SECTIONS = [
    "17", "52", "62", "93", "135", "157",
    "184", "185", "186", "187", "188", "189", "190", "232",
]


def verify_document_fingerprint(doc) -> None:
    """Fail loudly if the PDF is not the document these constants describe."""
    if doc.page_count != EXPECTED_PAGE_COUNT:
        raise ValueError(
            f"Page count {doc.page_count} != expected {EXPECTED_PAGE_COUNT}. "
            "This is a different PDF; every constant in config.py must be "
            "re-measured before continuing."
        )
    for i, page in enumerate(doc):
        w, h = page.rect.width, page.rect.height
        if (abs(w - EXPECTED_PAGE_WIDTH) > PAGE_SIZE_TOLERANCE
                or abs(h - EXPECTED_PAGE_HEIGHT) > PAGE_SIZE_TOLERANCE):
            raise ValueError(
                f"Page {i + 1} is {w}x{h}, expected "
                f"{EXPECTED_PAGE_WIDTH}x{EXPECTED_PAGE_HEIGHT}."
            )
        if page.rotation != 0:
            raise ValueError(
                f"Page {i + 1} has rotation {page.rotation}, expected 0.")
# ---------------------------------------------------------------------------
# Table grading (P0-c)
# ---------------------------------------------------------------------------
# pdfplumber finds ruled tables, but the source also draws boxes around
# ordinary prose - pages 227, 228 and 734 are provisos, not tables.  Rather
# than trust a single threshold to tell prose from tables, every live table is
# graded on two independent signals and the Markdown is ADDITIVE: it is used
# in place of the page's body text only when the grade is `clean`.  A misgrade
# therefore costs a manual look, never a corrupted chunk.
#
# Both thresholds were fixed against a manually verified subset:
#   prose (must grade `review`): p227 x2, p228, p511 (17x9), p512 x2, p734
#   tables (must grade `clean`): p379, p490, p774, p779, p796
TABLE_MIN_MULTI_COL_ROW_RATIO = 0.80
TABLE_MIN_FILL_RATIO = 0.80

# A first row is treated as a header only if every cell is short as well as
# non-empty; a long cell means the row is wrapped prose, not a heading.
TABLE_HEADER_MAX_CELL_CHARS = 60
