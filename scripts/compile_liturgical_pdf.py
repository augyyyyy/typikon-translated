#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/compile_liturgical_pdf.py

Publication-Grade Liturgical Vector PDF Compiler (Playwright Chromium + pypdf).
Features:
  - Series Cover Page & Diplomatic Title Page on dedicated opening sheets.
  - Deep Navy (#1a365d) H1, Slate (#2c5282) H2 (H1 & H2 Only per Rule 14),
    Cinnabar (#9b111e) italic rubrics & dialogue blockquotes.
  - Muted superscript [fol. Nr] / [p. N] foliar badges (.folio-badge).
  - Crisp centered 300 DPI facsimile plate figures with page-break protection.
  - Hierarchical H1 -> H2 PDF sidebar outline bookmarks via pypdf.PdfWriter.
  - §4 SHA-256 archive-then-promote into archive/historical_artifacts/derivative_pdfs_v1/.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import html as html_lib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

try:
    import markdown
except ImportError:
    markdown = None

try:
    import pypdf
except ImportError:
    pypdf = None

try:
    from playwright.async_api import async_playwright
except ImportError:
    async_playwright = None

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
ARCHIVE_PDF_DIR = PROJECT_ROOT / "archive" / "historical_artifacts" / "derivative_pdfs_v1"

LITURGICAL_CSS = """
@page {
    size: letter portrait;
    margin: 0.85in 0.78in 0.85in 0.78in;
}

@page :first {
    margin: 0.75in;
}

body {
    font-family: 'Gentium Plus', 'EB Garamond', 'Georgia', 'Times New Roman', 'DejaVu Serif', serif;
    font-size: 10.5pt;
    line-height: 1.5;
    color: #1a202c;
    background-color: #ffffff;
}

.cover-page {
    page-break-after: always;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    min-height: 8.6in;
    text-align: center;
    border: 2pt double #1a365d;
    padding: 0.7in 0.6in;
    box-sizing: border-box;
}

.cover-series {
    font-size: 10pt;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #9b111e;
    margin-bottom: 18pt;
    font-weight: bold;
}

.cover-title {
    font-size: 22pt;
    line-height: 1.3;
    color: #1a365d;
    margin: 12pt 0 18pt 0;
    font-weight: bold;
}

.cover-rule {
    width: 2.2in;
    border: none;
    border-top: 1.5pt solid #9b111e;
    margin: 14pt auto;
}

.cover-meta {
    font-size: 10pt;
    color: #4a5568;
    line-height: 1.65;
    margin-top: 12pt;
}

h1 {
    font-size: 16.5pt;
    color: #1a365d;
    text-align: center;
    border-bottom: 1.5pt solid #2b6cb0;
    padding-bottom: 6pt;
    margin-top: 14pt;
    margin-bottom: 12pt;
    page-break-before: always;
    page-break-after: avoid;
}

h2 {
    font-size: 12.5pt;
    color: #2c5282;
    border-bottom: 0.75pt solid #cbd5e0;
    padding-bottom: 3pt;
    margin-top: 16pt;
    margin-bottom: 8pt;
    page-break-after: avoid;
}

p {
    margin-top: 0;
    margin-bottom: 7pt;
    text-align: justify;
}

em {
    color: #9b111e;
}

blockquote {
    border-left: 2.5pt solid #9b111e;
    margin: 8pt 0 8pt 4pt;
    padding: 3pt 0 3pt 10pt;
    color: #2d3748;
    background-color: #fffaf9;
}

blockquote em {
    color: #9b111e;
}

sup.folio-badge {
    font-size: 7pt;
    color: #718096;
    font-weight: normal;
    margin-right: 3pt;
    vertical-align: super;
}

a {
    color: #2b6cb0;
    text-decoration: none;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin: 10pt 0;
    font-size: 8.8pt;
    page-break-inside: auto;
}

tr {
    page-break-inside: avoid;
}

th, td {
    border: 0.5pt solid #cbd5e0;
    padding: 4pt 6pt;
    text-align: left;
    vertical-align: top;
}

th {
    background-color: #f7fafc;
    color: #1a365d;
    font-weight: bold;
}

img {
    display: block;
    margin: 12pt auto 6pt auto;
    max-width: 92%;
    max-height: 6.2in;
    border: 0.75pt solid #cbd5e0;
    padding: 3pt;
    background: #ffffff;
    page-break-inside: avoid;
}

.footnote {
    font-size: 8.8pt;
    line-height: 1.4;
    color: #2d3748;
}

hr {
    border: none;
    border-top: 0.5pt solid #e2e8f0;
    margin: 12pt 0;
}
"""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _archive_existing_derivative_pdf(out_pdf: Path, candidate_pdf: Path, monument_id: str) -> None:
    """§4 SHA-256 archive-then-promote before replacing an existing derivative PDF."""
    if not out_pdf.is_file():
        return
    old_sha = _sha256_file(out_pdf)
    new_sha = _sha256_file(candidate_pdf)
    if old_sha == new_sha:
        return
    ARCHIVE_PDF_DIR.mkdir(parents=True, exist_ok=True)
    arch_name = f"{monument_id}__{old_sha[:8]}__{out_pdf.name}"
    arch_dest = ARCHIVE_PDF_DIR / arch_name
    if not arch_dest.exists():
        shutil.copy2(out_pdf, arch_dest)


def _strip_inline_badges_for_toc(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r'<sup[^>]*>.*?</sup>', "", text)).strip()


def _normalize_heading_match_key(text: str) -> str:
    s = re.sub(r"\[\^[A-Za-z0-9_-]+\]", "", text)
    s = re.sub(r"[\(\*].*?[\*\)]", "", s)
    s = re.sub(r"[^A-Za-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _attach_pdf_bookmarks(
    writer: Any,
    reader: Any,
    headings: List[Dict[str, Any]],
    has_cover: bool = True,
) -> int:
    """Attaches hierarchical H1 -> H2 sidebar outline bookmarks by matching heading text to rendered pages."""
    if not headings or not reader.pages:
        return 0
    page_texts = [(pg.extract_text() or "").lower() for pg in reader.pages]
    n_pages = len(page_texts)
    start_search_page = 1 if (has_cover and n_pages > 1) else 0
    cursor_page = start_search_page
    last_h1 = None
    added = 0

    for h in headings:
        lvl = int(h.get("level", 1))
        raw_txt = _strip_inline_badges_for_toc(str(h.get("text") or ""))
        if not raw_txt:
            continue
        probe = _normalize_heading_match_key(raw_txt)
        probe_short = probe[:42].strip()
        found_page = cursor_page
        if probe_short and len(probe_short) >= 4:
            for p_idx in range(cursor_page, n_pages):
                pg_norm = re.sub(r"[^a-z0-9\s]", " ", page_texts[p_idx])
                pg_norm = re.sub(r"\s+", " ", pg_norm)
                if probe_short in pg_norm:
                    found_page = p_idx
                    cursor_page = p_idx
                    break

        label = raw_txt[:110]
        if lvl <= 1:
            last_h1 = writer.add_outline_item(label, found_page)
            added += 1
        else:
            parent = last_h1
            writer.add_outline_item(label, found_page, parent=parent)
            added += 1
    return added


def _load_monument_metadata(monument_id: Optional[str], md_path: Path) -> Dict[str, Any]:
    meta = {
        "monument_id": monument_id or md_path.stem.replace("_complete", ""),
        "title": md_path.stem.replace("_complete", "").replace("_", " ").title(),
        "short_title": md_path.stem.replace("_complete", ""),
        "year": "",
        "compass": "KYIVAN_CORE",
        "stratum": "Byzantine-Ruthenian Liturgical Monument",
        "total_pages": "",
    }
    if REGISTRY_FILE.is_file():
        reg = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        m_id = meta["monument_id"]
        entry = reg.get("monuments", {}).get(m_id)
        if not entry:
            for k, v in reg.get("monuments", {}).items():
                if k in md_path.stem:
                    entry = v
                    m_id = k
                    break
        if entry:
            meta["monument_id"] = m_id
            meta["title"] = entry.get("title", meta["title"])
            meta["short_title"] = entry.get("short_title", meta["short_title"])
            meta["year"] = str(entry.get("edition_imprint_year") or "")
            meta["compass"] = ", ".join(entry.get("compass_traditions") or ["KYIVAN_CORE"])
            meta["stratum"] = str(entry.get("recension_family") or meta["stratum"])
            meta["total_pages"] = str(entry.get("total_physical_pages") or "")
    return meta


async def _render_playwright_pdf(
    html_str: str,
    temp_html_path: Path,
    tmp_pdf_path: Path,
    running_header: str,
) -> List[Dict[str, Any]]:
    temp_html_path.write_text(html_str, encoding="utf-8")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(temp_html_path.as_uri(), wait_until="networkidle")
        headings = await page.evaluate(
            """() => {
                return Array.from(document.querySelectorAll('h1, h2')).map(el => ({
                    level: parseInt(el.tagName.substring(1), 10),
                    text: (el.innerText || el.textContent || '').trim()
                }));
            }"""
        )
        header_tpl = (
            "<div style='font-family:Georgia,serif;font-size:7.5pt;color:#718096;"
            "width:100%;text-align:center;border-bottom:0.5pt solid #cbd5e0;"
            "padding-bottom:2pt;margin:0 0.75in;'>"
            f"{html_lib.escape(running_header)}</div>"
        )
        footer_tpl = (
            "<div style='font-family:Georgia,serif;font-size:8pt;color:#4a5568;"
            "width:100%;text-align:center;margin:0 0.75in;'>"
            "Page <span class='pageNumber'></span> of <span class='totalPages'></span></div>"
        )
        await page.pdf(
            path=str(tmp_pdf_path),
            format="Letter",
            landscape=False,
            print_background=True,
            display_header_footer=True,
            header_template=header_tpl,
            footer_template=footer_tpl,
            margin={"top": "0.85in", "bottom": "0.85in", "left": "0.78in", "right": "0.78in"},
        )
        await browser.close()
    return headings


def compile_markdown_to_pdf(
    md_path: Path,
    output_pdf_path: Optional[Path] = None,
    monument_id: Optional[str] = None,
) -> Path:
    if markdown is None:
        raise RuntimeError("The 'markdown' package is required.")
    if pypdf is None:
        raise RuntimeError("The 'pypdf' package is required.")
    if async_playwright is None:
        raise RuntimeError("The 'playwright' package is required.")

    md_path = Path(md_path).resolve()
    if not md_path.exists():
        raise FileNotFoundError(f"Markdown file not found: {md_path}")

    out_path = (output_pdf_path or md_path.with_suffix(".pdf")).resolve()
    meta = _load_monument_metadata(monument_id, md_path)

    md_text = md_path.read_text(encoding="utf-8")
    # Convert Markdown while preserving local image relative resolution from md_path.parent
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "footnotes", "sane_lists"],
    )
    html_body = re.sub(
        r'(?<!class="folio-badge">)\[(?:f\.|fol\.)\s*\d+[rvABab]*\]',
        r'<sup class="folio-badge">\g<0></sup>',
        html_body,
    )

    cover_html = (
        "<div class='cover-page'>"
        "<div class='cover-series'>Byzantine-Ruthenian Liturgical Monuments — Critical Translation Series</div>"
        f"<div class='cover-title'>{html_lib.escape(meta['title'])}</div>"
        "<hr class='cover-rule'/>"
        "<div class='cover-meta'>"
        f"<strong>Monument ID:</strong> <code>{html_lib.escape(meta['monument_id'])}</code><br/>"
        f"<strong>Compass Traditions:</strong> {html_lib.escape(meta['compass'])}<br/>"
        f"<strong>Recension Witness:</strong> {html_lib.escape(meta['stratum'])}<br/>"
        f"<strong>Physical Leaves Conserved:</strong> {html_lib.escape(meta['total_pages'] or 'Complete')}<br/>"
        "<strong>Standard:</strong> MTS-1 Hieratic Register &amp; SGC-06a/b Epigraphic Edition"
        "</div>"
        "</div>"
    )

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html_lib.escape(meta['short_title'])}</title>
<style>{LITURGICAL_CSS}</style>
</head>
<body>
{cover_html}
{html_body}
</body>
</html>"""

    # Stage temporary HTML inside md_path.parent so relative `media/plates/...` image links resolve cleanly
    temp_html_path = md_path.with_name(f"._{md_path.stem}_pdf_render.html")
    tmp_pdf_path = out_path.with_suffix(".pdf.tmp")
    stamped_pdf_path = out_path.with_suffix(".pdf.stamped")

    try:
        headings = asyncio.run(
            _render_playwright_pdf(
                html_str=full_html,
                temp_html_path=temp_html_path,
                tmp_pdf_path=tmp_pdf_path,
                running_header=meta["short_title"],
            )
        )
        reader = pypdf.PdfReader(str(tmp_pdf_path))
        writer = pypdf.PdfWriter()
        for pg in reader.pages:
            writer.add_page(pg)
        bm_count = _attach_pdf_bookmarks(writer, reader, headings, has_cover=True)
        writer.add_metadata(
            {
                "/Title": meta["title"],
                "/Author": "Translation Spoke (Tryzub Prong 2)",
                "/Subject": f"{meta['monument_id']} ({meta['compass']})",
            }
        )
        with open(stamped_pdf_path, "wb") as pf:
            writer.write(pf)

        _archive_existing_derivative_pdf(out_path, stamped_pdf_path, meta["monument_id"])
        stamped_pdf_path.replace(out_path)
        print(
            f"[OK] Compiled Vector PDF ({len(reader.pages)} pp., {out_path.stat().st_size:,} B, "
            f"bookmarks={bm_count}): {out_path.name}"
        )
        return out_path
    finally:
        for tmp_f in (temp_html_path, tmp_pdf_path, stamped_pdf_path):
            if tmp_f.exists():
                try:
                    tmp_f.unlink()
                except OSError:
                    pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Compile publication-grade liturgical Vector PDF via Playwright + pypdf")
    parser.add_argument("--input", required=True, help="Path to input markdown file")
    parser.add_argument("--output", help="Optional output PDF path")
    parser.add_argument("--monument", help="Optional monument_id override for metadata")
    args = parser.parse_args()

    out = compile_markdown_to_pdf(
        Path(args.input),
        Path(args.output) if args.output else None,
        monument_id=args.monument,
    )
    print(f"[SUCCESS] Compiled Vector PDF: {out}")


if __name__ == "__main__":
    main()
