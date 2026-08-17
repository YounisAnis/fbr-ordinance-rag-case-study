"""
P0-c  --  Table extractor.

Finds every ruled table, decides whether it is LIVE law or a historical table
quoted inside a footnote, and renders the live ones as GitHub-flavoured
Markdown.

Why this stage exists at all: plain text extraction destroys these tables.
Page 379 (the section 182 penalty schedule) reads, in reading order, as

    1[Where any person  2[   ]  1.  114 *[and 118]  fails to furnish a return
    3[Such person shall pay a penalty equal to higher  of income as required

- four columns interleaved into nonsense.  The same page, read as a table,
gives four clean cells per row.

Design decisions, each backed by a measurement on this PDF:

*   LIVE vs FOOTNOTE is decided by the same drawn separator rule P0-a uses.
    Measured: 205 ruled tables, 121 live, 84 inside footnotes, 0 straddling
    the rule.  The 84 footnote tables are superseded rate tables - page 489
    carries two complete income-tax rate tables, and *both* sit below the
    separator, i.e. both are repealed.  Serving one of those as live law is
    the single worst failure this project can produce.

*   PyMuPDF and pdfplumber are verified to share a coordinate frame before
    any comparison is made (`assert_coordinate_frames_agree`).  If they did
    not, the live/footnote test would silently invert.

*   pdfplumber emits nested detections: on pages 511 and 512 a table's own
    cells are re-reported as separate tables.  Any table wholly contained in
    another on the same page is dropped as a duplicate.

*   pdfplumber also finds *phantom* tables where the source draws boxes around
    ordinary prose - pages 227, 228 and 734 are provisos, not tables.  Rather
    than trust one threshold to tell prose from tables, every live table is
    graded into `clean` or `review` on two independent signals, and
    **P0-c never replaces body text**: the Markdown is additive.  A chunk uses
    it only when the grade is `clean`; `review` tables keep the P0-a body text
    and go on a spot-check list.  A misgrade therefore costs a manual look,
    not a corrupted corpus.  (Audit bug pattern #7: graduated buckets, not a
    binary flag.)

*   A table that runs across pages is grouped, and the group's header row is
    propagated to every fragment.  The section 182 penalty table is twelve
    fragments over pages 379-394; without the group, eleven of them would be
    served with no column headings at all.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pdfplumber
import pymupdf

from . import config as C
from .zones import PageZones, find_separator_y

LIVE = "live"
FOOTNOTE = "footnote"
STRADDLING = "straddling"

CLEAN = "clean"
REVIEW = "review"

# A row of the form "(1) (2) (3)" numbers the columns.  The Ordinance's own
# text refers to them ("the rates specified in column (4)"), so this row is
# kept in the table body and never silently dropped.
_COLUMN_NUMBER_CELL = re.compile(r"^\(\d{1,2}\)$")

# A fragment that starts this close to the top of the body zone is continuing
# a table from an earlier page.  Body text begins at y ~= 57-64 on every page.
_CONTINUATION_TOP_Y = 70.0


@dataclass
class Table:
    pdf_page: int
    bbox: tuple[float, float, float, float]
    separator_y: float | None
    placement: str
    rows: list[list[str]]
    group_id: int | None = None
    group_index: int = 0
    group_size: int = 1
    header: list[str] = field(default_factory=list)
    markdown: str = ""

    # -- shape metrics -----------------------------------------------------
    @property
    def n_rows(self) -> int:
        return len(self.rows)

    @property
    def n_cols(self) -> int:
        return max((len(r) for r in self.rows), default=0)

    @property
    def total_cells(self) -> int:
        return sum(len(r) for r in self.rows)

    @property
    def filled_cells(self) -> int:
        return sum(1 for r in self.rows for c in r if c.strip())

    @property
    def fill_ratio(self) -> float:
        if not self.total_cells:
            return 0.0
        return round(self.filled_cells / self.total_cells, 3)

    @property
    def multi_col_row_ratio(self) -> float:
        """Fraction of rows that actually span two or more columns.

        Prose boxed by stray rules scores near zero here: each visual line
        lands in a single cell.
        """
        if not self.rows:
            return 0.0
        multi = sum(1 for r in self.rows if sum(1 for c in r if c.strip()) >= 2)
        return round(multi / len(self.rows), 3)

    @property
    def quality(self) -> str:
        if (self.multi_col_row_ratio >= C.TABLE_MIN_MULTI_COL_ROW_RATIO
                and self.fill_ratio >= C.TABLE_MIN_FILL_RATIO):
            return CLEAN
        return REVIEW

    @property
    def use_markdown(self) -> bool:
        """Only a clean live table may stand in for the page's body text."""
        return self.placement == LIVE and self.quality == CLEAN

    def to_record(self) -> dict:
        return {
            "pdf_page": self.pdf_page,
            "bbox": [round(v, 2) for v in self.bbox],
            "separator_y": self.separator_y,
            "placement": self.placement,
            "quality": self.quality,
            "use_markdown": self.use_markdown,
            "n_rows": self.n_rows,
            "n_cols": self.n_cols,
            "fill_ratio": self.fill_ratio,
            "multi_col_row_ratio": self.multi_col_row_ratio,
            "group_id": self.group_id,
            "group_index": self.group_index,
            "group_size": self.group_size,
            "header": self.header,
            "rows": self.rows,
            "markdown": self.markdown,
        }


# ---------------------------------------------------------------------------
# coordinate-frame guard
# ---------------------------------------------------------------------------
def assert_coordinate_frames_agree(pdf_path: str, probe_page: int = 489) -> None:
    """Verify PyMuPDF and pdfplumber measure y from the same origin.

    The live/footnote test compares a pdfplumber table bbox against a PyMuPDF
    separator y.  If the two libraries disagreed about the direction or origin
    of the y axis, every table would be classified backwards and the corpus
    would serve repealed rate tables as live law.  This is asserted, not
    assumed.
    """
    with pymupdf.open(pdf_path) as doc:
        rect = doc[probe_page - 1].rect
        sep_y = find_separator_y(doc[probe_page - 1])
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[probe_page - 1]
        box = page.bbox
        matches = [r for r in page.rects
                   if abs(r["bottom"] - r["top"]) < C.SEP_MAX_HEIGHT
                   and C.SEP_WIDTH_RANGE[0] <= r["x1"] - r["x0"] <= C.SEP_WIDTH_RANGE[1]
                   and C.SEP_X0_RANGE[0] <= r["x0"] <= C.SEP_X0_RANGE[1]]

    if (abs(box[2] - rect.width) > 1.0) or (abs(box[3] - rect.height) > 1.0):
        raise ValueError(
            f"page box mismatch: pymupdf {rect.width}x{rect.height} vs "
            f"pdfplumber {box[2]}x{box[3]}"
        )
    if sep_y is None or not matches:
        raise ValueError(
            f"probe page {probe_page} must carry a footnote separator in both "
            "libraries for the coordinate check to mean anything"
        )
    if abs(min(r["top"] for r in matches) - sep_y) > 1.0:
        raise ValueError(
            f"y-axis mismatch on page {probe_page}: pymupdf separator at "
            f"{sep_y}, pdfplumber at {min(r['top'] for r in matches)}"
        )


# ---------------------------------------------------------------------------
# extraction
# ---------------------------------------------------------------------------
def _clean_cell(cell: str | None) -> str:
    if not cell:
        return ""
    return re.sub(r"\s+", " ", cell).strip()


def _is_nested(inner: Table, outer: Table, pad: float = 1.0) -> bool:
    ix0, iy0, ix1, iy1 = inner.bbox
    ox0, oy0, ox1, oy1 = outer.bbox
    inside = (ox0 - pad <= ix0 and oy0 - pad <= iy0
              and ix1 <= ox1 + pad and iy1 <= oy1 + pad)
    smaller = (ix1 - ix0) * (iy1 - iy0) < (ox1 - ox0) * (oy1 - oy0)
    return inside and smaller


def dedupe_nested(tables: list[Table]) -> tuple[list[Table], list[Table]]:
    """Drop tables wholly contained inside another table on the same page."""
    keep, dropped = [], []
    for t in tables:
        siblings = [o for o in tables if o is not t and o.pdf_page == t.pdf_page]
        (dropped if any(_is_nested(t, o) for o in siblings) else keep).append(t)
    return keep, dropped


def classify_placement(bbox, separator_y: float | None) -> str:
    """LIVE if the whole table sits above the footnote separator."""
    if separator_y is None:
        return LIVE
    _x0, top, _x1, bottom = bbox
    if bottom <= separator_y:
        return LIVE
    if top >= separator_y:
        return FOOTNOTE
    return STRADDLING


def extract_page_tables(pdf_path_page, separator_y: float | None,
                        pdf_page: int) -> list[Table]:
    out: list[Table] = []
    for found in pdf_path_page.find_tables():
        data = found.extract() or []
        rows = [[_clean_cell(c) for c in row] for row in data]
        if not rows:
            continue
        out.append(Table(
            pdf_page=pdf_page,
            bbox=tuple(round(v, 2) for v in found.bbox),
            separator_y=separator_y,
            placement=classify_placement(found.bbox, separator_y),
            rows=rows,
        ))
    return out


# ---------------------------------------------------------------------------
# multi-page grouping
# ---------------------------------------------------------------------------
def group_multipage(tables: list[Table], pages: list[PageZones],
                    unit_start_pages: set[int]) -> None:
    """Chain table fragments that continue across pages.

    Two consecutive live fragments join when they have the same column count,
    the later one begins at the very top of its page, every page skipped
    between them carries no body text at all, and no new structural unit
    starts in between.  The last two conditions are what stop two unrelated
    tables on neighbouring pages from being welded together.
    """
    body_chars = {pz.pdf_page: len(pz.body_text.strip()) for pz in pages}
    live = sorted([t for t in tables if t.placement == LIVE],
                  key=lambda t: (t.pdf_page, t.bbox[1]))

    group_id = 0
    current: list[Table] = []

    def close(group: list[Table]) -> None:
        for i, t in enumerate(group):
            t.group_id = group_id
            t.group_index = i
            t.group_size = len(group)

    for t in live:
        if not current:
            current = [t]
            continue
        prev = current[-1]
        skipped = range(prev.pdf_page + 1, t.pdf_page)
        joins = (
            t.n_cols == prev.n_cols
            and t.pdf_page > prev.pdf_page
            and t.bbox[1] <= _CONTINUATION_TOP_Y
            and all(body_chars.get(p, 1) == 0 for p in skipped)
            and not any(p in unit_start_pages
                        for p in range(prev.pdf_page + 1, t.pdf_page + 1))
        )
        if joins:
            current.append(t)
        else:
            close(current)
            group_id += 1
            current = [t]
    if current:
        close(current)


# ---------------------------------------------------------------------------
# markdown
# ---------------------------------------------------------------------------
def _column_number_row_index(rows: list[list[str]]) -> int | None:
    for i, row in enumerate(rows[:3]):
        if not row:
            continue
        numbered = sum(1 for c in row if _COLUMN_NUMBER_CELL.match(c))
        if numbered >= max(2, len(row) - 1):
            return i
    return None


def split_header(rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """Split a fragment into (header cells, body rows) without losing a row.

    Three cases, in order:
      1. A "(1) (2) (3)" column-number row exists.  Everything above it is the
         header; the column-number row itself stays in the body, because the
         Ordinance cites those column numbers in its own text.
      2. No column-number row, but the first row is fully populated with short
         cells and the table has at least three rows - that row is the header.
      3. Otherwise there is no header.  An empty header is emitted so the
         Markdown stays valid, and every extracted row is kept as data.
    """
    if not rows:
        return [], []
    width = max(len(r) for r in rows)
    padded = [r + [""] * (width - len(r)) for r in rows]

    idx = _column_number_row_index(padded)
    if idx is not None and idx > 0:
        header = [" ".join(p for p in col if p).strip()
                  for col in zip(*padded[:idx], strict=True)]
        return header, padded[idx:]
    if idx == 0:
        return [""] * width, padded

    first = padded[0]
    if (len(padded) >= 3 and all(c.strip() for c in first)
            and all(len(c) <= C.TABLE_HEADER_MAX_CELL_CHARS for c in first)):
        return first, padded[1:]
    return [""] * width, padded


def _escape(cell: str) -> str:
    return cell.replace("|", "\\|")


def to_markdown(header: list[str], body: list[list[str]]) -> str:
    if not body:
        return ""
    width = max(len(header), max(len(r) for r in body))
    header = list(header) + [""] * (width - len(header))
    lines = ["| " + " | ".join(_escape(c) for c in header) + " |",
             "|" + "|".join(["---"] * width) + "|"]
    for row in body:
        row = list(row) + [""] * (width - len(row))
        lines.append("| " + " | ".join(_escape(c) for c in row) + " |")
    return "\n".join(lines)


def render(tables: list[Table]) -> None:
    """Attach header + Markdown to every table, propagating group headers."""
    by_group: dict[int, list[Table]] = {}
    for t in tables:
        if t.group_id is not None:
            by_group.setdefault(t.group_id, []).append(t)

    for t in tables:
        header, body = split_header(t.rows)
        if t.group_id is not None and t.group_index > 0:
            lead = by_group[t.group_id][0]
            lead_header, _ = split_header(lead.rows)
            # a continuation fragment carries no header of its own; take the
            # group's, so the fragment is readable on its own
            if not any(c.strip() for c in header):
                header = lead_header
                body = t.rows
        t.header = header
        t.markdown = to_markdown(header, body)


# ---------------------------------------------------------------------------
# document-level driver
# ---------------------------------------------------------------------------
def extract_document_tables(pdf_path: str, pages: list[PageZones],
                            unit_start_pages: set[int] | None = None,
                            only_pages: set[int] | None = None
                            ) -> tuple[list[Table], list[Table]]:
    """Return (tables, nested_duplicates_dropped).

    `only_pages` restricts the sweep to a subset, so a focused test does not
    have to pay for all 802 pages.  Multi-page grouping is still correct for
    any page range that contains a whole group.
    """
    assert_coordinate_frames_agree(pdf_path)

    separators = {pz.pdf_page: pz.separator_y for pz in pages}
    tables: list[Table] = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            pdf_page = i + 1
            if only_pages is not None and pdf_page not in only_pages:
                continue
            tables.extend(
                extract_page_tables(page, separators[pdf_page], pdf_page))
            page.flush_cache()

    kept, dropped = dedupe_nested(tables)
    group_multipage(kept, pages, unit_start_pages or set())
    render(kept)
    return kept, dropped


# ---------------------------------------------------------------------------
# validation
# ---------------------------------------------------------------------------
def validate_tables(tables: list[Table], dropped: list[Table]) -> dict:
    live = [t for t in tables if t.placement == LIVE]
    footnote = [t for t in tables if t.placement == FOOTNOTE]
    straddling = [t for t in tables if t.placement == STRADDLING]
    dropped_live = [t for t in dropped if t.placement == LIVE]
    dropped_footnote = [t for t in dropped if t.placement == FOOTNOTE]
    total = len(tables) + len(dropped)

    ragged = [t.pdf_page for t in live if len({len(r) for r in t.rows}) > 1]
    empty_markdown = [t.pdf_page for t in live
                      if t.use_markdown and not t.markdown]

    # Lossless check: splitting a fragment into header + body, then rendering
    # it, must not lose any non-empty cell.  Comparing line counts would be
    # wrong - a header row moves out of the body, so the rendered table has one
    # fewer data line by design.  Compare cell content instead.
    cells_lost = []
    for t in live:
        header, body = split_header(t.rows)
        # A two-row header is flattened column-wise, so "Rate of Tax" and
        # "For tax year 2022" become one header cell.  Compare by containment,
        # not by exact cell identity, or every merged header reads as a loss.
        haystack = " ".join(header) + " " + " ".join(c for r in body for c in r)
        missing = [c for row in t.rows for c in row
                   if c.strip() and c not in haystack]
        if missing:
            cells_lost.append({"pdf_page": t.pdf_page, "missing": missing[:5]})

    groups: dict[int, list[Table]] = {}
    for t in live:
        if t.group_id is not None:
            groups.setdefault(t.group_id, []).append(t)
    multipage = {gid: [t.pdf_page for t in ts]
                 for gid, ts in groups.items() if len(ts) > 1}

    checks = {
        "tables_found_total": total,
        "nested_duplicates_dropped": len(dropped),
        "tables_after_dedupe": len(tables),
        "live": len(live),
        "footnote": len(footnote),
        "straddling": len(straddling),
        "live_including_dropped_duplicates": len(live) + len(dropped_live),
        "footnote_including_dropped_duplicates": len(footnote) + len(dropped_footnote),
        "live_clean": sum(1 for t in live if t.quality == CLEAN),
        "live_review": sum(1 for t in live if t.quality == REVIEW),
        "review_pages": sorted({t.pdf_page for t in live if t.quality == REVIEW}),
        "ragged_column_counts": ragged,
        "empty_markdown_for_clean_tables": empty_markdown,
        "cells_lost_in_markdown": cells_lost,
        "multipage_groups": multipage,
        "largest_group_pages": max((len(v) for v in multipage.values()), default=0),
    }
    checks["passed"] = (
        total == C.BASELINE["ruled_tables_total"]
        and len(straddling) == C.BASELINE["ruled_tables_straddling"]
        and checks["live_including_dropped_duplicates"]
        == C.BASELINE["ruled_tables_live"]
        and checks["footnote_including_dropped_duplicates"]
        == C.BASELINE["ruled_tables_in_footnotes"]
        and not ragged
        and not empty_markdown
        and not cells_lost
    )
    return checks
