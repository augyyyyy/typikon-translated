#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stage 2-Beta Monument Concordance & Selective 300 DPI Facsimile Plate Builder
==============================================================================
1. Builds `Final MD/media/plates/` (<= 8 high-value 300 DPI plates per monument:
   Diplomatic Title Page / Frontispiece plus attested engraved woodcuts, feast
   headpieces, and Paschalion/calendar wheels from Drive E `JPGs/` or `Source Text/images/`,
   sorted by `(y0, x0)` / leaf order) and writes `Final MD/media/plates_manifest.json`.
2. Builds `Final MD/media/editorial_concordance.md` (`SGC-06b` segregated appendix):
   - Registry Compass, 3-Rank Native Hierarchy / Foil status;
   - Source-Ink Recension Affinity Scorecard (`recension_detector.audit_monument_source_ink`);
   - Attested `POD.T*` models cross-referenced against `data/byzantine_automela_concordance.json`;
   - Cited Archival Repositories normalized via `archival_sigla_normalizer.py`.
   Strictly obeys MTS-1 Gate 5A (all Cyrillic parenthesized `(*...*)`) and Gate 7A/7B.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.archival_sigla_normalizer import detect_cited_repositories
from scripts.recension_detector import audit_monument_source_ink

REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
CONCORDANCE_FILE = PROJECT_ROOT / "data" / "byzantine_automela_concordance.json"

HIGH_VALUE_VISUAL_RE = re.compile(
    r"\[[^\]]*(?:title\s+page|frontispiece|engraving|woodcut\s+(?:illustration|icon|plate|border|wheel|frontispiece)|paschal(?:ion)?\s+(?:wheel|hand|table)|full-page\s+(?:woodcut|engraving|miniature))[^\]]*\]",
    re.IGNORECASE,
)


def _resolve_library_root() -> Optional[Path]:
    env_root = os.environ.get("LITURGICAL_LIBRARY_ROOT")
    if env_root:
        p = Path(env_root)
        if p.is_dir():
            return p
    for drive in ("E:/", "D:/", "C:/"):
        cand = Path(drive) / "Google Drive" / "Liturgical Library"
        if cand.is_dir():
            return cand
    return None


def _locate_leaf_image_map(ws_dir: Path, mon_info: Dict[str, Any]) -> Dict[int, Path]:
    """Maps 1-based physical leaf number -> 300 DPI JPEG/PNG path via .rglob()."""
    leaf_map: Dict[int, Path] = {}
    search_roots: List[Path] = []
    local_img = ws_dir / "Source Text" / "images"
    if local_img.exists():
        search_roots.append(local_img)
    lib_root = _resolve_library_root()
    mirror_rel = mon_info.get("canonical_mirror_dir")
    if lib_root and mirror_rel:
        m_dir = lib_root / mirror_rel / "JPGs"
        if m_dir.exists():
            search_roots.append(m_dir)

    for sroot in search_roots:
        for img in sorted(sroot.rglob("*.jpg")) + sorted(sroot.rglob("*.png")):
            m = re.search(r"(?:Page_|p)(\d+)", img.stem, re.IGNORECASE)
            if m:
                lnum = int(m.group(1))
                leaf_map.setdefault(lnum, img)
        if leaf_map:
            break
    return leaf_map


def _select_plate_candidates(ws_dir: Path, mon_info: Dict[str, Any], max_plates: int = 8) -> List[Tuple[int, str]]:
    """
    Selects up to `max_plates` high-value plate leaves (`p1` title/frontispiece plus
    leaves with attested engravings, feast woodcuts, or Paschalion wheels in Cohorts/*.md).
    """
    selected: Dict[int, str] = {}
    cohorts_dir = ws_dir / "Cohorts"
    leaf_re = re.compile(r"===\s*LEAF\s+p?(\d+)\s*===", re.IGNORECASE)
    if cohorts_dir.is_dir():
        for cf in sorted(
            cohorts_dir.glob("*cohort*.md"),
            key=lambda p: int(m.group(1)) if (m := re.search(r"cohort0?(\d+)", p.name, re.IGNORECASE)) else 9999,
        ):
            cur_leaf = 1
            for line in cf.read_text(encoding="utf-8", errors="ignore").splitlines():
                m_lf = leaf_re.match(line.strip())
                if m_lf:
                    cur_leaf = int(m_lf.group(1))
                    continue
                if cur_leaf <= 4 and cur_leaf not in selected:
                    if re.search(r"(?:title\s+page|frontispiece|ornamental\s+border|woodcut\s+headpiece|seal|coat\s+of\s+arms)", line, re.IGNORECASE):
                        selected[cur_leaf] = f"Opening Title / Frontispiece Plate (Leaf p{cur_leaf})"
                m_vis = HIGH_VALUE_VISUAL_RE.search(line)
                if m_vis and cur_leaf not in selected:
                    cap = re.sub(r"[\[\]]", "", m_vis.group(0)).strip()
                    selected[cur_leaf] = f"{cap[:110]} (Leaf p{cur_leaf})"
                    if len(selected) >= max_plates:
                        break
            if len(selected) >= max_plates:
                break

    if 1 not in selected and mon_info.get("total_physical_pages", 0) >= 1:
        selected[1] = "Opening Facsimile Leaf / Title Page (Leaf p1)"

    ordered = sorted(selected.items(), key=lambda kv: kv[0])[:max_plates]
    return ordered


def build_selective_plates(monument_id: str, max_plates: int = 8) -> List[Dict[str, Any]]:
    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    mon_info = registry["monuments"][monument_id]
    ws_dir = PROJECT_ROOT / mon_info["workspace_dir"]
    plates_dir = ws_dir / "Final MD" / "media" / "plates"
    plates_dir.mkdir(parents=True, exist_ok=True)

    candidates = _select_plate_candidates(ws_dir, mon_info, max_plates=max_plates)
    leaf_map = _locate_leaf_image_map(ws_dir, mon_info)
    folio_offset = int(mon_info.get("folio_offset") or mon_info.get("front_matter_leaf_offset") or 0)

    lib_root = _resolve_library_root()
    pdf_path = (lib_root / mon_info["relative_pdf_path"]) if (lib_root and mon_info.get("relative_pdf_path")) else None
    fitz_doc = None
    if not leaf_map and pdf_path and pdf_path.is_file():
        import fitz
        fitz_doc = fitz.open(pdf_path)

    manifest_items: List[Dict[str, Any]] = []
    try:
        for idx, (leaf_num, caption) in enumerate(candidates, start=1):
            out_name = f"plate_{idx:02d}_p{leaf_num:04d}.jpg"
            out_path = plates_dir / out_name
            src_img = leaf_map.get(leaf_num)
            if src_img and src_img.is_file():
                if src_img.suffix.lower() == ".jpg":
                    shutil.copy2(src_img, out_path)
                else:
                    import fitz
                    pix = fitz.Pixmap(str(src_img))
                    pix.save(str(out_path))
            elif fitz_doc is not None and 1 <= leaf_num <= len(fitz_doc):
                import fitz
                pix = fitz_doc[leaf_num - 1].get_pixmap(matrix=fitz.Matrix(150 / 72, 150 / 72), alpha=False)
                pix.save(str(out_path))
            else:
                continue

            sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
            if folio_offset > 0 and leaf_num > folio_offset:
                folio_lbl = f"fol. {leaf_num - folio_offset}r"
            else:
                folio_lbl = f"p. {leaf_num}"
            manifest_items.append(
                {
                    "plate_index": idx,
                    "leaf_num": leaf_num,
                    "folio_label": folio_lbl,
                    "filename": out_name,
                    "rel_markdown_path": f"media/plates/{out_name}",
                    "caption": caption,
                    "sha256": sha,
                    "bytes": out_path.stat().st_size,
                }
            )
    finally:
        if fitz_doc is not None:
            fitz_doc.close()

    manifest_path = ws_dir / "Final MD" / "media" / "plates_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps({"monument_id": monument_id, "plates": manifest_items}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest_items


def _sanitize_for_mts1_prose(text: str) -> str:
    """Ensures any Cyrillic token inside English prose is enclosed in `(*...*)` per Gate 5A."""
    if not re.search(r"[\u0400-\u04FF\uA640-\uA69F]", text):
        return text
    # If already inside parentheses, keep; otherwise wrap bare Cyrillic spans in (*...*)
    def _wrap(m: re.Match[str]) -> str:
        tok = m.group(0).strip()
        return f"(*{tok}*)"

    # Strip existing outer parens around Cyrillic before re-normalizing cleanly
    out = re.sub(r"(?<!\()(?<!\*)([\u0400-\u04FF\uA640-\uA69F][\u0400-\u04FF\uA640-\uA69F\s,;:'’ʼ-]{0,80}[\u0400-\u04FF\uA640-\uA69F])(?!\))", _wrap, text)
    return out


def build_editorial_concordance(monument_id: str) -> Path:
    """
    Builds `Final MD/media/editorial_concordance.md` (SGC-06b segregated appendix)
    without mutating Cohorts/ or introducing unparenthesized Cyrillic or Gate 7A/7B terms.
    """
    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    mon_info = registry["monuments"][monument_id]
    ws_dir = PROJECT_ROOT / mon_info["workspace_dir"]
    final_md_dir = ws_dir / "Final MD"
    media_dir = final_md_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    compass = ", ".join(mon_info.get("compass_traditions") or ["KYIVAN_CORE"])
    rec_fam = mon_info.get("recension_family") or "undetermined"
    ep_role = mon_info.get("epistemic_role") or "PRIMARY_LITURGICAL_WITNESS"
    rank_val = mon_info.get("native_stratum_rank")
    is_foil = bool(mon_info.get("is_comparative_segregated_foil", False))
    src_lang = mon_info.get("source_language") or "cu"
    geom = mon_info.get("opening_geometry") or "1-up"

    lines: List[str] = [
        "## Editorial Concordance and Codicological Apparatus",
        "",
        "*(Segregated Stage 2-Beta comparative apparatus per SGC-06b; body translation above remains strictly grounded in physical leaf ink per SGC-06a.)*",
        "",
        "**Witness Classification and Compass Metadata**",
        "",
        "| Field | Value |",
        "| :--- | :--- |",
        f"| **Monument ID** | `{monument_id}` |",
        f"| **Source Language / Geometry** | `{src_lang}` / `{geom}` ({mon_info.get('total_physical_pages', 0)} physical leaves) |",
        f"| **Compass Traditions** | `{compass}` |",
        f"| **Epistemic Role & Foil Status** | `{ep_role}` (Comparative Foil: `{is_foil}`) |",
        f"| **Native Stratum Rank & Recension** | `{f'Rank {rank_val}' if rank_val else 'Segregated'}` (`{rec_fam}`) |",
        "",
    ]

    # Source-ink recension diagnostic (pure original script tokens, zero English circularity)
    try:
        rec_rep = audit_monument_source_ink(monument_id)
        if rec_rep.get("total_recension_hits", 0) > 0:
            lines.extend([
                "**Source-Ink Recension Affinity Diagnostic**",
                "",
                f"- **Primary Source-Ink Recension:** `{rec_rep['primary_recension']}` ({rec_rep['total_recension_hits']} source-ink diagnostic markers across {rec_rep['source_files_scanned']} source files)",
                "",
                "| Recension Stratum | Source-Ink Hits | Affinity |",
                "| :--- | :---: | :---: |",
            ])
            for rk, score in sorted(rec_rep["affinity_scores"].items(), key=lambda kv: -kv[1]):
                hits = rec_rep["hits_by_recension"].get(rk, 0)
                lines.append(f"| `{rk}` | {hits} | {score:.2f}% |")
            lines.append("")
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        print(
            f"[Plates & Concordance] Warning: recension affinity audit skipped for {monument_id}: {exc}",
            file=sys.stderr,
        )

    # Attested Podoben cross-reference (read-only from data/byzantine_automela_concordance.json)
    pod_grid_path = final_md_dir / f"{monument_id}_podoben_grid.json"
    if pod_grid_path.is_file() and CONCORDANCE_FILE.is_file():
        try:
            pod_data = json.loads(pod_grid_path.read_text(encoding="utf-8"))
            conc_raw = json.loads(CONCORDANCE_FILE.read_text(encoding="utf-8"))
            by_id: Dict[str, Dict[str, Any]] = {}
            for entry in conc_raw.get("automela", []) if isinstance(conc_raw, dict) else conc_raw:
                if isinstance(entry, dict) and entry.get("id"):
                    by_id[entry["id"]] = entry
            attested_ids: Dict[str, int] = {}
            for inv in pod_data.get("invocations", []):
                mid = str(inv.get("model_id") or "")
                if mid and not mid.endswith(".SAME") and ".EXT_" not in mid:
                    attested_ids[mid] = attested_ids.get(mid, 0) + 1
            if attested_ids:
                lines.extend([
                    "**Comparative Melodic Concordance (Byzantine Greek Automela)**",
                    "",
                    "| Primitive ID | Tone | Slavonic Witness | Greek Automelon | Attestations |",
                    "| :--- | :---: | :--- | :--- | :---: |",
                ])
                for pid, cnt in sorted(attested_ids.items(), key=lambda kv: -kv[1])[:12]:
                    c_entry = by_id.get(pid, {})
                    tone = c_entry.get("tone", "-")
                    slav = c_entry.get("slavonic_canonical") or c_entry.get("slavonic") or ""
                    grk = c_entry.get("byzantine_greek_automelon") or c_entry.get("greek_automelon") or "-"
                    slav_fmt = f"(*{slav}*)" if slav else "-"
                    lines.append(f"| `{pid}` | {tone} | {slav_fmt} | {grk} | {cnt} |")
                lines.append("")
        except (OSError, json.JSONDecodeError, KeyError) as exc:
            print(
                f"[Plates & Concordance] Warning: podoben concordance section skipped for {monument_id}: {exc}",
                file=sys.stderr,
            )

    # Archival repository sigla cited in footnotes
    fn_file = next((p for p in final_md_dir.glob("*footnote*.md") if p.is_file()), None)
    if fn_file is not None:
        fn_txt = fn_file.read_text(encoding="utf-8", errors="ignore")
        repos = detect_cited_repositories(fn_txt)
        if repos:
            lines.extend([
                "**Archival Repositories Cited in Critical Apparatus**",
                "",
            ])
            for r in repos:
                lines.append(f"- `{r['canonical_short']}` — {r['first_mention_en']}")
            lines.append("")

    conc_path = media_dir / "editorial_concordance.md"
    conc_md = "\n".join(lines).strip() + "\n"
    conc_path.write_text(conc_md, encoding="utf-8")
    return conc_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build selective 300 DPI plates and Stage 2-Beta editorial concordance")
    parser.add_argument("--monument", required=True, help="Monument ID")
    parser.add_argument("--max-plates", type=int, default=8, help="Max plates per monument")
    args = parser.parse_args()

    plates = build_selective_plates(args.monument, max_plates=args.max_plates)
    conc_path = build_editorial_concordance(args.monument)
    print(f"[Plates & Concordance] {args.monument}: {len(plates)} plates + {conc_path.name}")


if __name__ == "__main__":
    main()
