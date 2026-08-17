"""
P0-a  --  Per-page zone splitter.

Splits every page into four mutually exclusive, collectively exhaustive zones:

    HEADER       running header line (y < 55)
    PAGE_NUMBER  bottom-centre page number (y > 598, pure digits)
    BODY         live-law text (above the footnote separator rule)
    FOOTNOTE     amendment history / repealed text (below the separator rule)

Design decisions, each backed by a measurement on this PDF:

*   The footnote boundary is taken from the *drawn separator rule*
    (x0=72, width=144), re-derived for every page.  Font size is deliberately
    NOT used: pages 379-393 carry the whole Section 182 penalty table in 8pt
    live body text with no footnotes at all, and pages 640 / 773-783 carry
    live 8.3-8.4pt Schedule tables.  A size-based rule would delete them.

*   Classification is span-level and total.  Every span produced by PyMuPDF
    lands in exactly one zone; an `UNASSIGNED` bucket exists only so that a
    failure is visible instead of silent.  (Audit bug pattern #9.)

*   Reading order is re-imposed by sorting lines on (y, x).  PyMuPDF's native
    block order is not top-to-bottom on this file - the page number block is
    frequently emitted second.  This ordering is correct for prose; ruled
    tables are handled separately in P0-c and are not relied on here.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field

import pymupdf

from . import config as C

HEADER = "header"
PAGE_NUMBER = "page_number"
BODY = "body"
FOOTNOTE = "footnote"
UNASSIGNED = "unassigned"

_PURE_DIGITS = re.compile(r"^\s*\d{1,4}\s*$")


@dataclass
class Span:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    size: float
    font: str
    line_idx: int
    zone: str = UNASSIGNED

    @property
    def is_bold(self) -> bool:
        return "Bold" in self.font

    @property
    def is_italic(self) -> bool:
        return "Italic" in self.font


@dataclass
class PageZones:
    pdf_page: int                      # 1-based
    separator_y: float | None          # None => page has no footnotes
    header_raw: str
    printed_page: int | None
    spans: list[Span] = field(default_factory=list)
    straddling_lines: int = 0

    # -- zone accessors ----------------------------------------------------
    def zone_spans(self, zone: str) -> list[Span]:
        return [s for s in self.spans if s.zone == zone]

    def zone_lines(self, zone: str) -> list[str]:
        """Lines of a zone, in (y, x) reading order, spans joined verbatim."""
        by_line: dict[int, list[Span]] = {}
        for s in self.spans:
            if s.zone == zone:
                by_line.setdefault(s.line_idx, []).append(s)
        ordered = sorted(
            by_line.items(),
            key=lambda kv: (round(min(s.y0 for s in kv[1]), 1),
                            min(s.x0 for s in kv[1])),
        )
        out = []
        for _, group in ordered:
            group.sort(key=lambda s: s.x0)
            line = "".join(s.text for s in group)
            if line.strip():
                out.append(line)
        return out

    def zone_text(self, zone: str) -> str:
        return "\n".join(self.zone_lines(zone))

    @property
    def body_text(self) -> str:
        return self.zone_text(BODY)

    @property
    def footnote_text(self) -> str:
        return self.zone_text(FOOTNOTE)

    @property
    def has_footnotes(self) -> bool:
        return self.separator_y is not None

    @property
    def printed_page_matches(self) -> bool:
        return self.printed_page == self.pdf_page

    def to_record(self) -> dict:
        return {
            "pdf_page": self.pdf_page,
            "printed_page": self.printed_page,
            "printed_page_matches_pdf_page": self.printed_page_matches,
            "separator_y": self.separator_y,
            "has_footnotes": self.has_footnotes,
            "header_raw": self.header_raw,
            "body_text": self.body_text,
            "footnote_text": self.footnote_text,
            "body_chars": len(self.body_text),
            "footnote_chars": len(self.footnote_text),
            "straddling_lines": self.straddling_lines,
            "unassigned_spans": len(self.zone_spans(UNASSIGNED)),
        }


# ---------------------------------------------------------------------------
# separator detection
# ---------------------------------------------------------------------------
def find_separator_y(page: pymupdf.Page) -> float | None:
    """Return the y0 of this page's footnote separator rule, or None.

    Re-derived per page on purpose: the observed range across this document
    is 67.6 .. 582.8, so no constant offset is valid.
    """
    candidates = []
    for drawing in page.get_drawings():
        r = drawing["rect"]
        if (r.height < C.SEP_MAX_HEIGHT
                and C.SEP_WIDTH_RANGE[0] <= r.width <= C.SEP_WIDTH_RANGE[1]
                and C.SEP_X0_RANGE[0] <= r.x0 <= C.SEP_X0_RANGE[1]
                and r.y0 > C.SEP_MIN_Y):
            candidates.append(r.y0)
    return min(candidates) if candidates else None


# ---------------------------------------------------------------------------
# main splitter
# ---------------------------------------------------------------------------
def split_page(page: pymupdf.Page, pdf_page: int) -> PageZones:
    sep_y = find_separator_y(page)
    boundary = sep_y if sep_y is not None else float("inf")

    spans: list[Span] = []
    line_idx = 0
    line_bounds: dict[int, tuple[float, float, bool]] = {}

    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:          # image block; this PDF has exactly 1
            continue
        for line in block["lines"]:
            ly0, ly1 = line["bbox"][1], line["bbox"][3]
            has_text = any(s["text"].strip() for s in line["spans"])
            line_bounds[line_idx] = (ly0, ly1, has_text)
            for s in line["spans"]:
                spans.append(Span(
                    text=s["text"],
                    x0=s["bbox"][0], y0=s["bbox"][1],
                    x1=s["bbox"][2], y1=s["bbox"][3],
                    size=round(s["size"], 2),
                    font=s["font"].split("+")[-1],
                    line_idx=line_idx,
                ))
            line_idx += 1

    header_parts: list[str] = []
    printed_page: int | None = None

    for s in spans:
        top = s.y0
        # Order matters: the page number sits at y ~= 604, which on most pages
        # is *below* the footnote separator.  It must be claimed before the
        # footnote test, otherwise every page number is swallowed as a footnote.
        if top < C.HEADER_MAX_Y:
            s.zone = HEADER
            header_parts.append(s.text)
        elif (top > C.PAGE_NUMBER_MIN_Y
              and _PURE_DIGITS.match(s.text)
              and C.PAGE_NUMBER_X_RANGE[0] <= s.x0 <= C.PAGE_NUMBER_X_RANGE[1]):
            s.zone = PAGE_NUMBER
            if printed_page is None:
                printed_page = int(s.text.strip())
        elif top > boundary:
            s.zone = FOOTNOTE
        else:
            s.zone = BODY

    # A line carrying real text that physically crosses the separator would
    # make the split ambiguous.  Blank spacer lines legitimately bracket the
    # rule on nearly every page and are excluded.  Counted anyway so that a
    # future edition cannot regress silently.
    straddling = 0
    if sep_y is not None:
        for ly0, ly1, has_text in line_bounds.values():
            if has_text and ly0 <= sep_y < ly1:
                straddling += 1

    return PageZones(
        pdf_page=pdf_page,
        separator_y=round(sep_y, 2) if sep_y is not None else None,
        header_raw="".join(header_parts).strip(),
        printed_page=printed_page,
        spans=spans,
        straddling_lines=straddling,
    )


def split_document(pdf_path: str) -> list[PageZones]:
    doc = pymupdf.open(pdf_path)
    C.verify_document_fingerprint(doc)
    pages = [split_page(page, i + 1) for i, page in enumerate(doc)]
    doc.close()
    return pages


# ---------------------------------------------------------------------------
# Tier-1 lossless verification
# ---------------------------------------------------------------------------
def raw_page_text(page: pymupdf.Page) -> str:
    """Verbatim concatenation of every span PyMuPDF reports, in native order."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        if block["type"] != 0:
            continue
        for line in block["lines"]:
            for s in line["spans"]:
                out.append(s["text"])
    return "".join(out)


def verify_lossless(pdf_path: str, pages: Sequence[PageZones]) -> dict:
    """Tier-1 gate: no character may be invented, dropped, or duplicated.

    Compares, per page, the multiset of characters PyMuPDF reports against the
    multiset of characters held by the four zones combined.  A Sequence is
    required (not an Iterator) because `pages` is traversed and counted.
    """
    doc = pymupdf.open(pdf_path)
    failures = []
    total_raw = total_zoned = 0
    unassigned_total = straddle_total = 0

    for pz in pages:
        raw = raw_page_text(doc[pz.pdf_page - 1])
        zoned = "".join(s.text for s in pz.spans)
        total_raw += len(raw)
        total_zoned += len(zoned)
        unassigned_total += len(pz.zone_spans(UNASSIGNED))
        straddle_total += pz.straddling_lines

        if Counter(raw) != Counter(zoned):
            diff = Counter(raw) - Counter(zoned)
            failures.append({
                "pdf_page": pz.pdf_page,
                "missing_chars": dict(list(diff.items())[:10]),
            })

    doc.close()
    coverage = round(100.0 * total_zoned / total_raw, 4) if total_raw else 0.0
    return {
        "pages_checked": len(pages),
        "raw_chars": total_raw,
        "zoned_chars": total_zoned,
        "char_coverage_pct": coverage,
        "unassigned_spans": unassigned_total,
        "straddling_lines": straddle_total,
        "page_failures": failures,
        "passed": (not failures
                   and unassigned_total == 0
                   and straddle_total == 0
                   and total_raw == total_zoned),
    }
