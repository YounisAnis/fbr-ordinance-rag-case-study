"""
P0-b  --  Structural parser.

Builds the document's structural spine from the BODY zone produced by P0-a:

    Chapter -> Part -> Division -> Section              (pages 1-487)
    Schedule -> Part -> Division -> clause/rule/item    (pages 488-802)

Design decisions, each backed by a measurement on this PDF:

*   Chapter / Schedule labels come from the *bold in-body heading*, never from
    the running header.  The running header is verifiably wrong on two ranges:
    pages 169-187 say "Chapter VII - International" while the body says
    CHAPTER VI - SPECIAL INDUSTRIES, and pages 762-767 say "Eleventh Schedule"
    while the content is still the Tenth Schedule.  `header_conflict` records
    every such page instead of letting the wrong label leak into metadata.

*   A display heading is centred and either >=12pt or fully bold - not
    "bold only".  "THE SECOND SCHEDULE" (page 555) is 16pt ArialMT with no
    bold at all; a bold-only test finds 14 of the 15 Schedules and reports
    success.  (Audit bug pattern #5.)

*   A section heading is left-margin text whose bold run is >=9.5pt.  The size
    floor is what rejects the 8pt bold "1." cell in the Section 182 penalty
    table on page 379, which is the only false positive the pattern produces
    across pages 1-487.  Rejecting it by page number would be a hack; rejecting
    it by typography is a rule.

*   Detection is region-scoped.  The same "17." pattern means section 17 in
    Chapter I and a charitable institution in the Thirteenth Schedule - and
    section 17 is in fact omitted.  Each Schedule therefore gets the unit
    policy measured for it in `config.SCHEDULE_UNIT_POLICY`.

*   Text lines are regrouped into *visual rows* (lines sharing a y within
    2pt).  PyMuPDF emits "99." and its bold title as two separate lines at the
    same y; without regrouping, half of every such heading is lost.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field

from . import config as C
from .zones import BODY, PageZones, Span

# ---------------------------------------------------------------------------
# patterns
# ---------------------------------------------------------------------------
# A leading "12[" is a footnote marker wrapping amended text, not part of the
# number.  It can nest, hence the repetition.
_MARKER_PREFIX = r"(?:\d{0,3}\s*\[\s*)*"

RX_CHAPTER = re.compile(rf"^\s*{_MARKER_PREFIX}CHAPTER\s+([IVXL]+)\s*\]?\s*$", re.I)
# `[A-Z]?` (one optional letter), not `[A-Z]*`: with a star and re.I the word
# "Particulars" matches PART + "i" + "culars" and is reported as Part I.
RX_PART = re.compile(
    rf"^\s*{_MARKER_PREFIX}PART\s*[-–—]?\s*([IVXL]+[A-Z]?)\s*\]?\s*$", re.I)
RX_DIVISION = re.compile(
    rf"^\s*{_MARKER_PREFIX}DIVISION\s*[-–—]?\s*([IVXL]+[A-Z]?)\s*\]?\s*$",
    re.I)
_ORDINALS = ("FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH"
             "|ELEVENTH|TWELFTH|THIRTEENTH|FOURTEENTH|FIFTEENTH")
RX_SCHEDULE = re.compile(
    rf"^\s*{_MARKER_PREFIX}(?:THE\s+)?({_ORDINALS})\s+SCHEDULE\s*\]?\s*$", re.I)

RX_SECTION = re.compile(rf"^\s*{_MARKER_PREFIX}(\d{{1,3}}[A-Z]{{0,3}})\s*\.")
RX_CLAUSE = re.compile(rf"^\s*{_MARKER_PREFIX}\((\d{{1,3}}[A-Z]{{0,3}})\)")
RX_RULE = re.compile(rf"^\s*{_MARKER_PREFIX}(\d{{1,3}}[A-Z]{{0,3}})\s*\.\s")

_ORDINAL_CANON = {o.capitalize(): o.capitalize() for o in _ORDINALS.split("|")}


# ---------------------------------------------------------------------------
# visual rows
# ---------------------------------------------------------------------------
@dataclass
class Row:
    text: str
    y: float
    x0: float
    x1: float
    bold_ratio: float
    max_size: float
    max_bold_size: float
    pdf_page: int

    @property
    def is_centred(self) -> bool:
        return (self.x0 > C.DISPLAY_MIN_X0
                and abs((self.x0 + self.x1) / 2 - C.DISPLAY_CENTRE_X)
                < C.DISPLAY_CENTRE_TOLERANCE)

    @property
    def is_display_heading(self) -> bool:
        """Prominent enough to be a CHAPTER / PART / DIVISION / SCHEDULE line.

        Centring is deliberately NOT required.  "Division XA" on page 544 is
        14pt bold but left-aligned at x0=72; requiring centring loses it.
        Prominence alone is safe here because the heading patterns are anchored
        to the whole row - across all 802 pages, relaxing centring adds exactly
        one match, and that match is the genuine Division XA heading.
        """
        return (self.max_size >= C.DISPLAY_MIN_SIZE
                or self.bold_ratio >= C.DISPLAY_MIN_BOLD_RATIO)

    @property
    def has_body_size_bold(self) -> bool:
        return self.max_bold_size >= C.SECTION_MIN_BOLD_SIZE


def visual_rows(pz: PageZones, tolerance: float = 2.0) -> list[Row]:
    """Body lines regrouped into visual rows (same y within `tolerance`)."""
    by_line: dict[int, list[Span]] = {}
    for s in pz.spans:
        if s.zone == BODY:
            by_line.setdefault(s.line_idx, []).append(s)

    items = sorted(
        ((min(s.y0 for s in g), min(s.x0 for s in g), g) for g in by_line.values()),
        key=lambda z: (z[0], z[1]),
    )

    groups: list[list[tuple[float, float, list[Span]]]] = []
    current: list[tuple[float, float, list[Span]]] = []
    anchor: float | None = None
    for y, x, g in items:
        if anchor is None or abs(y - anchor) <= tolerance:
            current.append((y, x, g))
            anchor = y if anchor is None else anchor
        else:
            groups.append(current)
            current = [(y, x, g)]
            anchor = y
    if current:
        groups.append(current)

    rows: list[Row] = []
    for group in groups:
        spans = [s
                 for _, _, g in sorted(group, key=lambda z: z[1])
                 for s in sorted(g, key=lambda s: s.x0)]
        text = "".join(s.text for s in spans)
        if not text.strip():
            continue
        inked = [s for s in spans if s.text.strip()]
        bold = [s for s in inked if s.is_bold]
        bold_chars = sum(len(s.text) for s in bold)
        all_chars = sum(len(s.text) for s in inked)
        rows.append(Row(
            text=text,
            y=min(s.y0 for s in spans),
            x0=min(s.x0 for s in spans),
            x1=max(s.x1 for s in spans),
            bold_ratio=bold_chars / all_chars if all_chars else 0.0,
            max_size=max(s.size for s in inked),
            max_bold_size=max((s.size for s in bold), default=0.0),
            pdf_page=pz.pdf_page,
        ))
    return rows


# ---------------------------------------------------------------------------
# headings
# ---------------------------------------------------------------------------
@dataclass
class Heading:
    kind: str            # chapter | part | division | schedule
    number: str
    pdf_page: int
    y: float
    raw: str


@dataclass
class Unit:
    """A retrievable structural unit: a Section, or a Schedule clause/rule/item."""
    kind: str            # section | clause | rule | list_item
    number: str
    title: str
    pdf_page: int
    y: float
    raw: str
    region: str          # "Chapter <n>" or "<Ordinal> Schedule"
    part: str | None = None
    division: str | None = None
    end_page: int | None = None
    end_y: float | None = None

    @property
    def breadcrumb(self) -> str:
        bits = ["Income Tax Ordinance 2001", self.region]
        if self.part:
            bits.append(f"Part {self.part}")
        if self.division:
            bits.append(f"Division {self.division}")
        label = {"section": "Section", "clause": "Clause",
                 "rule": "Rule", "list_item": "Entry"}[self.kind]
        bits.append(f"{label} {self.number}"
                    + (f" - {self.title}" if self.title else ""))
        return " > ".join(bits)

    def to_dict(self) -> dict:
        return asdict(self)


def detect_headings(rows: list[Row]) -> list[Heading]:
    out: list[Heading] = []
    for r in rows:
        if not r.is_display_heading:
            continue
        text = r.text.strip()
        for kind, rx in (("chapter", RX_CHAPTER), ("schedule", RX_SCHEDULE),
                         ("part", RX_PART), ("division", RX_DIVISION)):
            m = rx.match(text)
            if not m:
                continue
            number = m.group(1)
            if kind == "schedule":
                number = number.capitalize()
            out.append(Heading(kind=kind, number=number.upper()
                               if kind != "schedule" else number,
                               pdf_page=r.pdf_page, y=r.y, raw=text))
            break
    return out


_TITLE_CONTINUATION_GAP = 16.0


def _title_with_continuation(rows: list[Row], bold_by_row: list[str],
                             index: int) -> str:
    """Bold title text of a heading row, plus any bold continuation rows.

    A heading whose title wraps keeps the remainder in bold on the next row -
    section 99A prints "Special provisions relating to payment of tax through
    electricity" then "connections." on the line below.  Taking only the first
    row truncates the title mid-phrase.
    """
    parts = [bold_by_row[index]]
    for j in range(index + 1, len(rows)):
        row, bold = rows[j], bold_by_row[j]
        if not bold.strip():
            break
        if row.y - rows[j - 1].y >= _TITLE_CONTINUATION_GAP:
            break
        if row.x0 > C.SECTION_MAX_X0:
            break
        if RX_SECTION.match(row.text) or RX_CLAUSE.match(row.text):
            break
        # the continuation must *start* the row: a bold word in mid-sentence
        # is emphasis, not the rest of a heading
        if not row.text.lstrip().startswith(bold.lstrip()[:6]):
            break
        parts.append(bold)
    return " ".join(p.strip() for p in parts if p.strip())


def detect_sections(pz: PageZones, rows: list[Row], region: str) -> list[Unit]:
    """Sections in the Chapter body (pages 1-487).

    A section heading is: left-margin row, matching `<number>.`, carrying a
    bold run of at least body size.  The size floor is what separates a real
    heading from the 8pt bold serial numbers inside the Section 182 table.
    """
    out: list[Unit] = []
    bold_by_row = _bold_text_per_row(pz, rows)
    for i, r in enumerate(rows):
        if r.x0 > C.SECTION_MAX_X0 or not r.has_body_size_bold:
            continue
        m = RX_SECTION.match(r.text)
        if not m:
            continue
        bold = _title_with_continuation(rows, bold_by_row, i)
        out.append(Unit(kind="section", number=m.group(1),
                        title=_clean_title(bold, m.group(1)),
                        pdf_page=r.pdf_page, y=r.y,
                        raw=r.text.strip(), region=region))
    return out


# A row that continues the previous sentence is not a new unit, even when it
# happens to begin with "(78)" or "(1)".  Measured on the Second Schedule:
# three such wrapped lines are indistinguishable from real clauses by pattern
# and indent alone.  A genuine unit either opens a new paragraph (a visible
# vertical gap) or follows a row that actually finished a sentence.
_PARAGRAPH_GAP = 16.0
_SENTENCE_END = tuple('.;:]”’")?!')


def _starts_new_paragraph(row: Row, prev: Row | None) -> bool:
    if prev is None:
        return True
    if row.y - prev.y >= _PARAGRAPH_GAP:
        return True
    # a trailing comma after a full stop is a source typo, not a continuation
    return prev.text.strip().rstrip(", ").endswith(_SENTENCE_END)


def detect_schedule_units(pages_of_schedule: list[tuple[PageZones, list[Row]]],
                          schedule: str) -> list[Unit]:
    """Units of one Schedule, using the indent measured for that Schedule.

    The unit marker's left indent is derived from the Schedule's own rows (the
    modal x0 of every row matching the unit pattern) rather than hardcoded, and
    the accepted band is asymmetric: a footnote-marker prefix pulls a row left
    by the width of the superscript, while paragraph indent drifts a little
    right.  Nested sub-clauses and table column headers sit far enough right to
    fall outside the band.

    Boldness is not used.  The Fourth, Fifth and Ninth Schedules print their
    rule numbers in plain text with a bold cross-heading on the line above;
    a bold test finds 8 of the Fourth Schedule's 9 rules and drops rule 1
    without complaint.
    """
    kind = C.SCHEDULE_UNIT_POLICY[schedule]
    if kind in ("division", "table"):
        return []

    rx = RX_CLAUSE if kind == "clause" else RX_RULE
    region = f"{schedule} Schedule"

    candidates: list[tuple[Row, PageZones, re.Match]] = []
    for pz, rows in pages_of_schedule:
        prev: Row | None = None
        for r in rows:
            if r.x0 <= C.SECTION_MAX_X0:
                m = rx.match(r.text)
                if m and _starts_new_paragraph(r, prev):
                    candidates.append((r, pz, m))
            prev = r
    if not candidates:
        return []

    mode_x0 = Counter(round(r.x0, 1) for r, _, _ in candidates).most_common(1)[0][0]
    lo = mode_x0 - C.UNIT_MARKER_BAND_LEFT
    hi = mode_x0 + C.UNIT_MARKER_BAND_RIGHT

    bold_cache: dict[int, list[str]] = {}
    out: list[Unit] = []
    for r, pz, m in candidates:
        if not (lo <= r.x0 <= hi):
            continue
        if pz.pdf_page not in bold_cache:
            rows = next(rr for pp, rr in pages_of_schedule
                        if pp.pdf_page == pz.pdf_page)
            bold_cache[pz.pdf_page] = _bold_text_per_row(pz, rows)
            bold_cache[(pz.pdf_page, "rows")] = rows
        rows = bold_cache[(pz.pdf_page, "rows")]
        bold = bold_cache[pz.pdf_page][rows.index(r)]
        out.append(Unit(kind=kind, number=m.group(1),
                        title=_clean_title(bold, m.group(1)),
                        pdf_page=r.pdf_page, y=r.y,
                        raw=r.text.strip(), region=region))
    return out


def schedule_marker_indent(pages_of_schedule: list[tuple[PageZones, list[Row]]],
                           schedule: str) -> float | None:
    """The modal unit-marker indent measured for a Schedule (diagnostics)."""
    kind = C.SCHEDULE_UNIT_POLICY[schedule]
    if kind in ("division", "table"):
        return None
    rx = RX_CLAUSE if kind == "clause" else RX_RULE
    xs = [round(r.x0, 1)
          for _, rows in pages_of_schedule for r in rows
          if r.x0 <= C.SECTION_MAX_X0 and rx.match(r.text)]
    return Counter(xs).most_common(1)[0][0] if xs else None


def _bold_text_per_row(pz: PageZones, rows: list[Row]) -> list[str]:
    """Bold text of each row, aligned 1:1 with `rows`."""
    by_line: dict[int, list[Span]] = {}
    for s in pz.spans:
        if s.zone == BODY:
            by_line.setdefault(s.line_idx, []).append(s)
    out = []
    for r in rows:
        parts = []
        for g in by_line.values():
            y = min(s.y0 for s in g)
            if abs(y - r.y) <= 2.0:
                parts.extend(s.text for s in sorted(g, key=lambda s: s.x0)
                             if s.is_bold and s.text.strip())
        out.append("".join(parts))
    return out


_LEADING_MARKER = re.compile(r"^\s*(?:\d{0,3}\s*\[\s*)+")
# A bold run can end with a dangling footnote-marker digit ("Associates. - 3")
# or with the opening of the first sub-section ("... Property.-(1").  Neither
# belongs to the title.
_TRAILING_NOISE = re.compile(r"[\s.,;:\u2014\u2013-]+\(?\d{1,3}\)?\s*$")
# Amendment brackets appear inside titles too: section 155 prints
# "155. 4[Rent of immoveable] property".  The marker is metadata; the words
# between the brackets are part of the title.  (Canonical marker handling for
# body text happens in P0-d; this is the title-only equivalent.)
_INLINE_MARKER_OPEN = re.compile(r"\d{1,3}\s*\[")
_WHITESPACE = re.compile(r"\s+")


def _strip_inline_markers(text: str) -> str:
    text = _INLINE_MARKER_OPEN.sub("", text).replace("]", " ")
    text = _WHITESPACE.sub(" ", text)
    return re.sub(r"\s+([,;.])", r"\1", text).strip()


def _clean_title(bold_text: str, number: str) -> str:
    """Strip footnote markers and the unit's own number off its bold title.

    Order matters.  Stripping digits generically first turns "100D. Special
    provisions" into "D. Special provisions", because the generic strip eats
    "100" and leaves the "D" of the section number behind.  So the number is
    matched as a whole, optionally preceded by a footnote-marker run that the
    PDF sets in bold ("1181E." is footnote marker 1 followed by section 181E).
    """
    t = _LEADING_MARKER.sub("", bold_text.strip())

    for i in range(4):
        prefix = t[:i]
        if (i == 0 or prefix.isdigit()) and t[i:].startswith(number):
            t = t[i + len(number):]
            break
    else:
        if t.startswith(f"({number})"):
            t = t[len(number) + 2:]

    t = t.lstrip(". \u2014-\u2013\u2015").strip()
    # a marker can also sit *after* the number: "155. 4[Rent of immoveable]"
    t = _LEADING_MARKER.sub("", t).strip()
    t = _strip_inline_markers(t)
    t = _TRAILING_NOISE.sub("", t)
    return t.strip(" .,;:\u2014-\u2013\u2015").strip()


# ---------------------------------------------------------------------------
# region assignment + header conflict
# ---------------------------------------------------------------------------
def region_of_page(pdf_page: int) -> tuple[str, str]:
    """(region_kind, region_label) from the verified structure map."""
    for num, title, a, b in C.CHAPTER_RANGES:
        if a <= pdf_page <= b:
            return "chapter", f"Chapter {num} - {title}"
    for name, a, b in C.SCHEDULE_RANGES:
        if a <= pdf_page <= b:
            return "schedule", f"{name} Schedule"
    raise ValueError(f"page {pdf_page} is outside the structure map")


_HEADER_SPLIT = re.compile(r"[_\s]+$")
_ROMAN = r"(?:I|II|III|IV|V|VI|VII|VIII|IX|X|XI|XII|XIII)"


def header_label(header_raw: str) -> str:
    """The label the running header claims, stripped of its underscore rule."""
    return _HEADER_SPLIT.sub("", header_raw.replace("_", " ")).strip()


def header_conflicts(pages: list[PageZones]) -> list[dict]:
    """Pages where the running header contradicts the verified structure map.

    Detected live from the document rather than read from a constant, so that
    a change in the source cannot pass unnoticed.
    """
    out = []
    for pz in pages:
        kind, label = region_of_page(pz.pdf_page)
        claimed = header_label(pz.header_raw)
        if kind == "chapter":
            m = re.match(rf"^Chapter\s+({_ROMAN})\b", claimed, re.I)
            claimed_key = m.group(1).upper() if m else None
            actual_key = label.split()[1]
        else:
            m = re.match(rf"^({_ORDINALS})\s+Schedule\b", claimed, re.I)
            claimed_key = m.group(1).capitalize() if m else None
            actual_key = label.split()[0]
        if claimed_key is not None and claimed_key != actual_key:
            out.append({
                "pdf_page": pz.pdf_page,
                "header_says": claimed,
                "structure_map_says": label,
            })
    return out


# ---------------------------------------------------------------------------
# document-level build
# ---------------------------------------------------------------------------
@dataclass
class Structure:
    headings: list[Heading] = field(default_factory=list)
    units: list[Unit] = field(default_factory=list)
    header_conflict_pages: list[dict] = field(default_factory=list)
    schedule_marker_indent: dict = field(default_factory=dict)
    demoted_units: list[dict] = field(default_factory=list)

    def units_of_kind(self, kind: str) -> list[Unit]:
        return [u for u in self.units if u.kind == kind]

    def headings_of_kind(self, kind: str) -> list[Heading]:
        return [h for h in self.headings if h.kind == kind]


def build_structure(pages: list[PageZones]) -> Structure:
    st = Structure()
    rows_by_page: dict[int, list[Row]] = {}
    for pz in pages:
        rows = visual_rows(pz)
        rows_by_page[pz.pdf_page] = rows
        st.headings.extend(detect_headings(rows))

    for _num, _title, a, b in C.CHAPTER_RANGES:
        label = region_of_page(a)[1]
        for pdf_page in range(a, b + 1):
            pz = pages[pdf_page - 1]
            st.units.extend(detect_sections(pz, rows_by_page[pdf_page], label))

    for name, a, b in C.SCHEDULE_RANGES:
        block = [(pages[p - 1], rows_by_page[p]) for p in range(a, b + 1)]
        st.units.extend(detect_schedule_units(block, name))
        st.schedule_marker_indent[name] = schedule_marker_indent(block, name)

    st.units.sort(key=lambda u: (u.pdf_page, u.y))
    _assign_part_division(st)
    _demote_out_of_sequence_units(st)
    _close_unit_spans(st.units, pages)
    st.header_conflict_pages = header_conflicts(pages)
    return st



def _demote_out_of_sequence_units(st: Structure) -> None:
    """Drop Schedule "units" whose number runs backwards inside their Part.

    Clause and rule numbering ascends within a Part, so a candidate that would
    move the sequence backwards is a *sub*-clause that happens to sit at the
    same left indent as its parent - e.g. "(3) If during service, a judge
    dies..." on page 564, which is sub-clause (3) of clause (56) of Part I of
    the Second Schedule, not clause (3).  Geometry cannot separate the two;
    the sequence can.

    Demotions are recorded on the Structure, never dropped silently.
    """
    keep: list[Unit] = []
    last: dict[tuple[str, str | None], tuple[tuple[int, str], str]] = {}
    for u in st.units:
        if u.kind == "section":
            keep.append(u)
            continue
        group = (u.region, u.part)
        key = _section_sort_key(u.number)
        previous = last.get(group)
        if previous is not None and key <= previous[0]:
            st.demoted_units.append({
                "region": u.region, "part": u.part, "number": u.number,
                "pdf_page": u.pdf_page, "after": previous[1],
                "reason": "number does not ascend within its Part; "
                          "treated as a nested sub-unit",
                "raw": u.raw[:90],
            })
            continue
        last[group] = (key, u.number)
        keep.append(u)
    st.units = keep


def _assign_part_division(st: Structure) -> None:
    """Walk the document in reading order and attach the Part / Division each
    unit sits under.

    Part and Division numbering restarts inside every Chapter and every
    Schedule, so both are reset whenever the region changes; Division is reset
    whenever a new Part begins.  Nothing is inherited across a boundary.
    (Audit bug pattern #2: a derived field must be recomputed, never carried.)
    """
    events: list[tuple[int, float, int, object]] = []
    for h in st.headings:
        if h.kind in ("part", "division", "chapter", "schedule"):
            events.append((h.pdf_page, h.y, 0, h))
    for u in st.units:
        events.append((u.pdf_page, u.y, 1, u))
    events.sort(key=lambda e: (e[0], e[1], e[2]))

    current_region: str | None = None
    part: str | None = None
    division: str | None = None
    for page, _y, order, obj in events:
        region = region_of_page(page)[1]
        if region != current_region:
            current_region, part, division = region, None, None
        if order == 0:
            if obj.kind in ("chapter", "schedule"):
                part = division = None
            elif obj.kind == "part":
                part, division = obj.number, None
            elif obj.kind == "division":
                division = obj.number
        else:
            obj.part, obj.division = part, division


def _close_unit_spans(units: list[Unit], pages: list[PageZones]) -> None:
    """Give each unit an end position: the start of the next unit in the same
    region, or the last page of that region."""
    for i, u in enumerate(units):
        nxt = units[i + 1] if i + 1 < len(units) else None
        if nxt is not None and nxt.region == u.region:
            u.end_page, u.end_y = nxt.pdf_page, nxt.y
        else:
            _, _, region_end = _region_bounds(u.region)
            u.end_page, u.end_y = region_end, None


def _region_bounds(region: str) -> tuple[str, int, int]:
    for num, title, a, b in C.CHAPTER_RANGES:
        if region == f"Chapter {num} - {title}":
            return region, a, b
    for name, a, b in C.SCHEDULE_RANGES:
        if region == f"{name} Schedule":
            return region, a, b
    raise ValueError(f"unknown region {region!r}")


# ---------------------------------------------------------------------------
# Tier-2 structural validation
# ---------------------------------------------------------------------------
def _section_sort_key(number: str) -> tuple[int, str]:
    m = re.match(r"(\d+)([A-Z]*)", number)
    return int(m.group(1)), m.group(2)


def validate_structure(st: Structure, pages: list[PageZones]) -> dict:
    sections = st.units_of_kind("section")
    numbers = [u.number for u in sections]

    duplicates = sorted({n for n in numbers if numbers.count(n) > 1})

    out_of_order = []
    prev = None
    for u in sections:
        key = _section_sort_key(u.number)
        if prev is not None and key < prev[0]:
            out_of_order.append({"previous": prev[1], "current": u.number,
                                 "pdf_page": u.pdf_page})
        prev = (key, u.number)

    omitted_present = sorted(set(numbers) & set(C.VERIFIED_OMITTED_SECTIONS))

    sections_outside_body = [u.number for u in sections
                             if u.pdf_page > C.CHAPTER_BODY_LAST_PAGE]

    chapters = {h.number for h in st.headings_of_kind("chapter")}
    chapter_pages = {h.number: h.pdf_page for h in st.headings_of_kind("chapter")}
    expected_chapters = {num for num, _, _, _ in C.CHAPTER_RANGES}
    chapter_page_mismatch = {
        num: (chapter_pages.get(num), a)
        for num, _, a, _ in C.CHAPTER_RANGES if chapter_pages.get(num) != a
    }

    schedules = {h.number for h in st.headings_of_kind("schedule")}
    schedule_pages = {h.number: h.pdf_page for h in st.headings_of_kind("schedule")}
    expected_schedules = {name for name, _, _ in C.SCHEDULE_RANGES}
    schedule_page_mismatch = {
        name: (schedule_pages.get(name), a)
        for name, a, _ in C.SCHEDULE_RANGES if schedule_pages.get(name) != a
    }

    # every chapter-body page must be covered by exactly one section span,
    # except page 1 before section 1 (the Ordinance preamble).
    covered: set[int] = set()
    for u in sections:
        end = u.end_page if u.end_page else u.pdf_page
        covered.update(range(u.pdf_page, min(end, C.CHAPTER_BODY_LAST_PAGE) + 1))
    uncovered = sorted(set(range(1, C.CHAPTER_BODY_LAST_PAGE + 1)) - covered)

    per_region: dict[str, int] = {}
    for u in st.units:
        per_region[u.region] = per_region.get(u.region, 0) + 1

    # Within one Part of one region, unit numbers must ascend.  A descent means
    # a wrapped line was mistaken for a unit marker.
    groups: dict[tuple[str, str | None], list[Unit]] = {}
    for u in st.units:
        if u.kind == "section":
            continue
        groups.setdefault((u.region, u.part), []).append(u)
    non_ascending = []
    for (region, part), members in groups.items():
        prev_key = None
        for u in members:
            key = _section_sort_key(u.number)
            if prev_key is not None and key < prev_key[0]:
                non_ascending.append({"region": region, "part": part,
                                      "previous": prev_key[1],
                                      "current": u.number,
                                      "pdf_page": u.pdf_page})
            prev_key = (key, u.number)

    checks = {
        "sections_detected": len(sections),
        "duplicate_section_numbers": duplicates,
        "sections_out_of_order": out_of_order,
        "verified_omitted_sections_wrongly_present": omitted_present,
        "sections_outside_chapter_body": sections_outside_body,
        "chapters_found": len(chapters),
        "chapters_missing": sorted(expected_chapters - chapters),
        "chapter_start_page_mismatch": chapter_page_mismatch,
        "schedules_found": len(schedules),
        "schedules_missing": sorted(expected_schedules - schedules),
        "schedule_start_page_mismatch": schedule_page_mismatch,
        "parts_found": len(st.headings_of_kind("part")),
        "divisions_found": len(st.headings_of_kind("division")),
        "chapter_body_pages_without_a_section": uncovered,
        "units_per_region": per_region,
        "schedule_units_non_ascending": non_ascending,
        "units_demoted_as_nested": len(st.demoted_units),
        "header_conflict_pages": len(st.header_conflict_pages),
    }
    checks["passed"] = (
        not duplicates
        and not out_of_order
        and not omitted_present
        and not sections_outside_body
        and not checks["chapters_missing"]
        and not checks["chapter_start_page_mismatch"]
        and not checks["schedules_missing"]
        and not checks["schedule_start_page_mismatch"]
        and not non_ascending
        and len(sections) == C.BASELINE_STRUCTURE["sections"]
        and not uncovered
    )
    return checks
