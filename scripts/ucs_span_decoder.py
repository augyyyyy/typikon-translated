#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Span-Scoped Multi-Dialect UCS Church Slavonic Decoder
======================================================
Decodes legacy 8-bit Church Slavonic PDF font spans (Hirmos-ieUcs, Irmologion UCS,
Old-Believer MPD-EvangelieUCS) strictly per `span["font"]` inside PyMuPDF
`page.get_text("dict")`, sorting blocks visually by `(y0, x0)` and leaving
non-UCS spans (ArialMT, Georgia, TimesNewRoman, Arabic numerals) 100% untouched.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_CHARMAPS_PATH = PROJECT_ROOT / "data" / "dictionaries" / "ucs_dialect_charmaps.json"


def load_ucs_charmaps(path: Optional[Path] = None) -> Dict[str, Any]:
    target = path or DEFAULT_CHARMAPS_PATH
    if not target.is_file():
        return {"version": "2.0", "dialects": {}}
    return json.loads(target.read_text(encoding="utf-8"))


def match_ucs_dialect(font_name: str, charmaps: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Returns dialect key iff `font_name` matches a registered UCS font pattern."""
    if not font_name:
        return None
    cfg = charmaps if charmaps is not None else load_ucs_charmaps()
    fn_low = font_name.lower()
    for dialect_key, d_cfg in cfg.get("dialects", {}).items():
        for pat in d_cfg.get("font_name_patterns", []):
            if pat.lower() in fn_low:
                return dialect_key
    return None


def decode_ucs_span_text(text: str, dialect_key: str, charmaps: Optional[Dict[str, Any]] = None) -> str:
    """Decodes a single span string belonging to `dialect_key`."""
    if not text:
        return ""
    cfg = charmaps if charmaps is not None else load_ucs_charmaps()
    d_cfg = cfg.get("dialects", {}).get(dialect_key)
    if not d_cfg:
        return text
    cmap: Dict[str, str] = d_cfg.get("charmap", {})
    out = "".join(cmap.get(ch, ch) for ch in text)
    for src, dst in d_cfg.get("post_fixes", []):
        out = out.replace(src, dst)
    # Collapse multi-space padding occasionally inserted in justified MPD spans
    out = re.sub(r"[ \t]{2,}", " ", out)
    return out


def decode_page_dict_ucs_spans(page_dict: Dict[str, Any], charmaps: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Sorts blocks visually by `(round(y0, 1), round(x0, 1))`, decodes ONLY spans whose
    `span["font"]` matches a registered UCS dialect, and returns decoded text + telemetry.
    """
    cfg = charmaps if charmaps is not None else load_ucs_charmaps()
    raw_blocks = [b for b in page_dict.get("blocks", []) if b.get("type", 0) == 0 and b.get("lines")]
    sorted_blocks = sorted(
        raw_blocks,
        key=lambda b: (
            round(float((b.get("bbox") or (0, 0, 0, 0))[1]), 1),
            round(float((b.get("bbox") or (0, 0, 0, 0))[0]), 1),
        ),
    )

    out_lines: List[str] = []
    dialects_seen: set[str] = set()
    ucs_spans = 0
    passthrough_spans = 0

    for blk in sorted_blocks:
        blk_lines = sorted(
            blk.get("lines", []),
            key=lambda ln: (
                round(float((ln.get("bbox") or (0, 0, 0, 0))[1]), 1),
                round(float((ln.get("bbox") or (0, 0, 0, 0))[0]), 1),
            ),
        )
        for ln in blk_lines:
            spans = sorted(
                ln.get("spans", []),
                key=lambda sp: round(float((sp.get("bbox") or (0, 0, 0, 0))[0]), 1),
            )
            parts: List[str] = []
            for sp in spans:
                txt = str(sp.get("text") or "")
                fn = str(sp.get("font") or "")
                dialect = match_ucs_dialect(fn, cfg)
                if dialect:
                    dialects_seen.add(dialect)
                    ucs_spans += 1
                    parts.append(decode_ucs_span_text(txt, dialect, cfg))
                else:
                    passthrough_spans += 1
                    parts.append(txt)
            joined = "".join(parts).strip()
            if joined:
                out_lines.append(joined)

    return {
        "text": "\n".join(out_lines),
        "dialects_seen": sorted(dialects_seen),
        "ucs_spans_decoded": ucs_spans,
        "passthrough_spans": passthrough_spans,
    }


def decode_pdf_pages(pdf_path: Path, page_numbers: List[int], charmaps: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Extracts and span-decodes 1-based `page_numbers` from a PDF via PyMuPDF."""
    import fitz  # PyMuPDF

    cfg = charmaps if charmaps is not None else load_ucs_charmaps()
    doc = fitz.open(pdf_path)
    results: List[Dict[str, Any]] = []
    try:
        for pno in page_numbers:
            if 1 <= pno <= len(doc):
                pdict = doc[pno - 1].get_text("dict")
                res = decode_page_dict_ucs_spans(pdict, cfg)
                res["pdf_page"] = pno
                results.append(res)
    finally:
        doc.close()
    return results
