"""Compare a live P0-a run against the committed data/p0a_pages.jsonl.

The committed file was produced on Linux with PyMuPDF 1.28.2. Text extraction
is not guaranteed to be byte-identical across platform builds of the same
MuPDF version, so this script reports exactly where a local run differs -
which pages, by how much, and which characters.

Geometry (separator positions, page numbers, structure counts) is expected to
be identical everywhere; only the extracted character stream may drift.

Usage:  python scripts/check_reproducibility.py
Takes about 15 seconds. Nothing is written.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymupdf  # noqa: E402

from fbr_ingest import zones  # noqa: E402

PDF = "data/income_tax_ordinance_2001.pdf"
COMMITTED = Path("data/p0a_pages.jsonl")


def describe(chars: Counter) -> str:
    out = []
    for ch, n in chars.most_common(6):
        name = {"\n": "\\n", " ": "SPACE", "\t": "\\t", "\xa0": "NBSP"}.get(
            ch, repr(ch))
        out.append(f"{name}×{n}")
    return ", ".join(out)


def main() -> int:
    if not COMMITTED.exists():
        print(f"missing {COMMITTED} - run this from the repository root")
        return 2

    committed = {json.loads(line)["pdf_page"]: json.loads(line)
                 for line in COMMITTED.open(encoding="utf-8")}

    pages = zones.split_document(PDF)
    doc = pymupdf.open(PDF)

    live_raw = live_body = live_foot = 0
    ref_body = ref_foot = 0
    differing = []

    for pz in pages:
        ref = committed[pz.pdf_page]
        raw = zones.raw_page_text(doc[pz.pdf_page - 1])
        live_raw += len(raw)
        live_body += len(pz.body_text)
        live_foot += len(pz.footnote_text)
        ref_body += ref["body_chars"]
        ref_foot += ref["footnote_chars"]

        if (pz.body_text != ref["body_text"]
                or pz.footnote_text != ref["footnote_text"]):
            differing.append((pz, ref))

    doc.close()

    print("=" * 68)
    print(f"PyMuPDF {pymupdf.version[0]}   MuPDF {pymupdf.version[1]}   "
          f"{sys.platform}")
    print("=" * 68)
    print(f"{'':22} {'this machine':>14} {'committed':>14} {'delta':>9}")
    print(f"{'raw characters':22} {live_raw:>14,} {'-':>14} {'-':>9}")
    print(f"{'body characters':22} {live_body:>14,} {ref_body:>14,} "
          f"{live_body - ref_body:>+9,}")
    print(f"{'footnote characters':22} {live_foot:>14,} {ref_foot:>14,} "
          f"{live_foot - ref_foot:>+9,}")
    print()

    if not differing:
        print("Every page matches the committed run byte for byte.")
        return 0

    print(f"{len(differing)} of {len(pages)} pages differ.")
    print()
    print(f"{'page':>6} {'body Δ':>8} {'foot Δ':>8}  extra characters")
    print("-" * 68)
    for pz, ref in differing[:25]:
        db = len(pz.body_text) - ref["body_chars"]
        df = len(pz.footnote_text) - ref["footnote_chars"]
        extra = ((Counter(pz.body_text) - Counter(ref["body_text"]))
                 + (Counter(pz.footnote_text) - Counter(ref["footnote_text"])))
        missing = ((Counter(ref["body_text"]) - Counter(pz.body_text))
                   + (Counter(ref["footnote_text"]) - Counter(pz.footnote_text)))
        note = describe(extra) if extra else ""
        if missing:
            note += f"   [missing: {describe(missing)}]"
        print(f"{pz.pdf_page:>6} {db:>+8} {df:>+8}  {note}")
    if len(differing) > 25:
        print(f"... and {len(differing) - 25} more")

    print()
    print("First differing page, side by side (first mismatching line):")
    pz, ref = differing[0]
    live_lines = pz.body_text.split("\n")
    ref_lines = ref["body_text"].split("\n")
    for i in range(max(len(live_lines), len(ref_lines))):
        a = live_lines[i] if i < len(live_lines) else "<no line>"
        b = ref_lines[i] if i < len(ref_lines) else "<no line>"
        if a != b:
            print(f"  page {pz.pdf_page} line {i}")
            print(f"    this machine: {a!r}")
            print(f"    committed   : {b!r}")
            break
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
