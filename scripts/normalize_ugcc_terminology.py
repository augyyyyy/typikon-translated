#!/usr/bin/env python3
"""
Deterministic UGCC Terminology Normalizer (`Q3` Permanent Lock).

Enforces canonical UGCC / MTS-1 liturgical terminology across English translation
artifacts (`Final MD/*.md`, `Final/*.txt`, `Draft/*_raw_draft.md`, `Cohorts/*cohort*.md`,
excluding `Source Text/`, `archive/`, and `*_slavonic_complete.md`):
  - Heirmos / Heirmoi / Heirmologion -> Irmos / Irmoi / Irmologion
  - Tropar -> Troparion
  - Kondak -> Kontakion
  - Prokimenon / Prokimena -> Prokeimenon / Prokeimena
  - Good Friday -> Great Friday
  - Lauds -> Praises
  - UCC -> UGCC (exact uppercase acronym)

Scholarly Safeguards (skipped and logged to JSON audit receipt):
  - Explicit `[sic]` / `[sic.]` editorial annotations
  - Explicit Greek etymology / transliteration glosses (e.g. `(Gr. *heirmos*)`,
    `Greek *heirmos*`, `εἱρμὸς / heirmos`, `lit. ...`)
  - Verbatim bibliographic book/article titles in footnotes or quoted citations

Leaves contextual words (`host`, `tabernacle`, `adoration`, `benediction`, `dalmatic`) untouched.
Writes a SHA-256 pre/post receipt to `reports/ugcc_irmos_normalization_receipt.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
DEFAULT_RECEIPT = PROJECT_ROOT / "reports" / "ugcc_irmos_normalization_receipt.json"

# (rule_id, compiled_regex, replacement_canonical_title_form, exact_case_match)
UGCC_Q3_RULES: List[Tuple[str, re.Pattern[str], str, bool]] = [
    ("heirmologion", re.compile(r"\bheirmologion\b", re.IGNORECASE), "Irmologion", False),
    ("heirmoi", re.compile(r"\bheirmoi\b", re.IGNORECASE), "Irmoi", False),
    ("heirmos", re.compile(r"\bheirmos\b", re.IGNORECASE), "Irmos", False),
    ("tropar", re.compile(r"\btropar\b", re.IGNORECASE), "Troparion", False),
    ("kondak", re.compile(r"\bkondak\b", re.IGNORECASE), "Kontakion", False),
    ("prokimena", re.compile(r"\bprokimena\b", re.IGNORECASE), "Prokeimena", False),
    ("prokimenon", re.compile(r"\bprokimenon\b", re.IGNORECASE), "Prokeimenon", False),
    ("good_friday", re.compile(r"\bgood\s+friday\b", re.IGNORECASE), "Great Friday", False),
    ("lauds", re.compile(r"\blauds\b", re.IGNORECASE), "Praises", False),
    ("ucc", re.compile(r"\bUCC\b"), "UGCC", True),
]

RE_GREEK_GLOSS_CONTEXT = re.compile(
    r"(?:"
    r"\b(?:gr\.?|greek|gk\.?|byzantine\s+greek|etym\.?|from\s+greek|from\s+the\s+greek)\b[^.\n]{0,45}$"
    r"|\btranslit(?:erated|eration)?\b[^.\n]{0,30}$"
    r"|[\u0370-\u03FF\u1F00-\u1FFF][^.\n]{0,30}$"
    r"|\blit\.?\s*[\"'\u201c]?[^.\n]{0,20}$"
    r")",
    re.IGNORECASE,
)

RE_GREEK_AFTER_CONTEXT = re.compile(
    r"^[^.\n]{0,25}(?:[\u0370-\u03FF\u1F00-\u1FFF]|\(\s*(?:gr\.?|greek|gk\.?)\b)",
    re.IGNORECASE,
)

RE_SIC_CONTEXT = re.compile(r"^\s*\*?\[sic\.?\]\*?", re.IGNORECASE)

RE_BIBLIO_YEAR_OR_PUB = re.compile(
    r"(?:\b(?:1[5-9]\d{2}|20[0-2]\d)\b|\b(?:Press|University|Verlag|Ed\.|ed\.|eds\.|vol\.|pp\.|p\.|ISBN|ISSN|Oxford|Cambridge|Rome|Roma|Lviv|Kyiv|Moscow|St\.?\s*Petersburg|New\s+York|London|Paris)\b)",
)


def _preserve_case(original: str, canonical: str, exact_case: bool = False) -> str:
    if exact_case:
        return canonical
    if original.isupper():
        return canonical.upper()
    if original.islower():
        return canonical.lower()
    if " " in canonical:
        # Multi-word phrase like "Good Friday" -> "Great Friday" / "Good friday" -> "Great friday"
        orig_parts = original.split()
        can_parts = canonical.split()
        if len(orig_parts) == len(can_parts):
            return " ".join(_preserve_case(op, cp, False) for op, cp in zip(orig_parts, can_parts))
    if original[0].isupper():
        return canonical[0].upper() + canonical[1:]
    return canonical.lower()


def _is_inside_quoted_title(line: str, start: int, end: int) -> bool:
    """Checks if match sits inside double/curly quotes or italicized title in a bibliographic reference."""
    before = line[:start]
    after = line[end:]
    # Check straight quotes "..." or curly quotes “...”
    for oq, cq in (('"', '"'), ("\u201c", "\u201d")):
        if oq == cq:
            if before.count(oq) % 2 == 1 and cq in after:
                if RE_BIBLIO_YEAR_OR_PUB.search(line):
                    return True
        else:
            last_o = before.rfind(oq)
            last_c = before.rfind(cq)
            if last_o > last_c and cq in after:
                if RE_BIBLIO_YEAR_OR_PUB.search(line):
                    return True
    return False


def is_excluded_ugcc_hit(line: str, start: int, end: int, is_footnote_context: bool = False) -> Optional[str]:
    """
    Returns an exclusion reason string if a Q3 match must be preserved verbatim:
      - `SIC_ANNOTATION`
      - `GREEK_ETYMOLOGY_GLOSS`
      - `VERBATIM_BIBLIOGRAPHIC_CITATION`
      - `TRANSLITERATED_INCIPIT`
    Returns None if the hit should be normalized to canonical UGCC terminology.
    """
    before = line[:start]
    after = line[end:]

    if RE_SIC_CONTEXT.search(after) or "[sic" in before[-20:].lower():
        return "SIC_ANNOTATION"

    # Inside (*...*) transliterated Slavonic/Greek incipit
    if "(*" in before and "*)" in after:
        last_open = before.rfind("(*")
        if "*)" not in before[last_open:]:
            return "TRANSLITERATED_INCIPIT"

    # Explicit Greek etymology or transliteration gloss
    if RE_GREEK_GLOSS_CONTEXT.search(before[-60:]) or RE_GREEK_AFTER_CONTEXT.search(after[:40]):
        return "GREEK_ETYMOLOGY_GLOSS"

    # Verbatim bibliographic citation (especially in footnotes or quoted scholarly references)
    if _is_inside_quoted_title(line, start, end):
        return "VERBATIM_BIBLIOGRAPHIC_CITATION"
    if is_footnote_context and RE_BIBLIO_YEAR_OR_PUB.search(line):
        # Italicized book/journal title containing the match inside a bibliographic footnote
        last_star_b = before.rfind("*")
        next_star_a = after.find("*")
        if last_star_b != -1 and next_star_a != -1 and before.count("*") % 2 == 1:
            return "VERBATIM_BIBLIOGRAPHIC_CITATION"

    return None


def scan_or_normalize_text(
    text: str,
    is_footnote_file: bool = False,
) -> Tuple[str, Dict[str, int], List[Dict[str, Any]]]:
    """
    Scans and normalizes `text` under Q3 rules.
    Returns `(normalized_text, applied_counts_by_rule, skipped_hits)`.
    """
    applied: Dict[str, int] = {}
    skipped: List[Dict[str, Any]] = []
    out_lines: List[str] = []
    in_code_fence = False

    for ln_no, line in enumerate(text.splitlines(keepends=True), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_fence = not in_code_fence
            out_lines.append(line)
            continue
        if in_code_fence:
            out_lines.append(line)
            continue

        is_fn_line = is_footnote_file or bool(re.match(r"^\[\^\d+\]:", stripped))
        cur_line = line
        for rule_id, pat, canonical, exact_case in UGCC_Q3_RULES:
            def _repl(m: re.Match, rid: str = rule_id, can: str = canonical, ex: bool = exact_case, ln_ref: str = cur_line) -> str:
                reason = is_excluded_ugcc_hit(ln_ref, m.start(), m.end(), is_footnote_context=is_fn_line)
                if reason is not None:
                    skipped.append({
                        "line": ln_no,
                        "rule": rid,
                        "matched": m.group(0),
                        "reason": reason,
                        "excerpt": ln_ref.strip()[:160],
                    })
                    return m.group(0)
                applied[rid] = applied.get(rid, 0) + 1
                return _preserve_case(m.group(0), can, ex)

            cur_line = pat.sub(_repl, cur_line)
        out_lines.append(cur_line)

    return "".join(out_lines), applied, skipped


def scan_non_excluded_ugcc_hits(text: str, is_footnote_file: bool = False) -> Dict[str, int]:
    """Gate-9 helper: counts non-excluded Q3 terminology violations in a Markdown file."""
    _, applied, _ = scan_or_normalize_text(text, is_footnote_file=is_footnote_file)
    return applied


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def collect_monument_english_files(ws_dir: Path, monument_id: str) -> List[Path]:
    """Collects eligible English files across Final MD/, Final/, Cohorts/, and Draft/ (excluding Source Text & archive)."""
    targets: List[Path] = []
    final_md = ws_dir / "Final MD"
    if final_md.is_dir():
        for p in sorted(final_md.glob("*.md")):
            if p.name.endswith("_slavonic_complete.md"):
                continue
            targets.append(p)
    final_dir = ws_dir / "Final"
    if final_dir.is_dir():
        for p in sorted(final_dir.glob("*.txt")):
            if "slavonic" in p.name.lower() and "english" not in p.name.lower():
                continue
            targets.append(p)
    cohorts_dir = ws_dir / "Cohorts"
    if cohorts_dir.is_dir():
        for p in sorted(cohorts_dir.glob("*cohort*.md")):
            targets.append(p)
    draft_dir = ws_dir / "Draft"
    if draft_dir.is_dir():
        for p in sorted(draft_dir.glob("*_raw_draft.md")):
            targets.append(p)
        for p in sorted(draft_dir.glob("*_footnotes.txt")):
            targets.append(p)
    return targets


def normalize_monument_ugcc(
    monument_id: str,
    apply: bool = False,
) -> Dict[str, Any]:
    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    mon_info = registry.get("monuments", {}).get(monument_id)
    if not mon_info:
        raise KeyError(f"Unknown monument_id '{monument_id}'")
    ws_dir = PROJECT_ROOT / mon_info.get("workspace_dir", f"Liturgical Monuments/{monument_id}")
    files = collect_monument_english_files(ws_dir, monument_id)

    total_applied: Dict[str, int] = {}
    file_receipts: List[Dict[str, Any]] = []
    skipped_log: List[Dict[str, Any]] = []
    files_modified = 0

    for fp in files:
        raw_bytes = fp.read_bytes()
        pre_sha = sha256_bytes(raw_bytes)
        text = raw_bytes.decode("utf-8-sig", errors="strict") if raw_bytes.startswith(b"\xef\xbb\xbf") else raw_bytes.decode("utf-8")
        is_fn = "footnote" in fp.name.lower()
        new_text, applied, skipped = scan_or_normalize_text(text, is_footnote_file=is_fn)

        for k, v in applied.items():
            total_applied[k] = total_applied.get(k, 0) + v
        for sk in skipped:
            skipped_log.append({"file": fp.relative_to(PROJECT_ROOT).as_posix(), **sk})

        if new_text != text:
            files_modified += 1
            new_bytes = new_text.encode("utf-8")
            post_sha = sha256_bytes(new_bytes)
            if apply:
                fp.write_bytes(new_bytes)
            file_receipts.append({
                "file": fp.relative_to(PROJECT_ROOT).as_posix(),
                "pre_sha256": pre_sha,
                "post_sha256": post_sha,
                "applied_counts": applied,
            })

    return {
        "monument_id": monument_id,
        "mode": "APPLY" if apply else "DRY_RUN",
        "files_scanned": len(files),
        "files_modified": files_modified,
        "total_replacements": sum(total_applied.values()),
        "replacements_by_rule": dict(sorted(total_applied.items())),
        "skipped_count": len(skipped_log),
        "skipped_sample": skipped_log[:50],
        "modified_files": file_receipts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic UGCC Terminology Normalizer (Q3 Lock)")
    parser.add_argument("--monument", action="append", help="Monument ID (may be repeated)")
    parser.add_argument("--monuments-file", help="Text/JSON file listing monument IDs")
    parser.add_argument("--dry-run", action="store_true", help="Report changes without modifying disk")
    parser.add_argument("--apply", action="store_true", help="Apply deterministic replacements on disk")
    parser.add_argument("--receipt", default=str(DEFAULT_RECEIPT), help="Path to write JSON audit receipt")
    args = parser.parse_args()

    mon_ids: List[str] = list(args.monument or [])
    if args.monuments_file:
        mf = Path(args.monuments_file)
        raw = mf.read_text(encoding="utf-8").strip()
        if raw.startswith("["):
            mon_ids.extend(json.loads(raw))
        else:
            mon_ids.extend([ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith("#")])

    if not mon_ids:
        parser.error("Provide --monument <ID> or --monuments-file <path>")

    do_apply = bool(args.apply) and not bool(args.dry_run)
    results = [normalize_monument_ugcc(mid, apply=do_apply) for mid in mon_ids]

    agg_rules: Dict[str, int] = {}
    for r in results:
        for k, v in r["replacements_by_rule"].items():
            agg_rules[k] = agg_rules.get(k, 0) + v

    receipt = {
        "schema_version": "1.0.0",
        "policy_ref": "TR-2026-12-22-CROSS-MONUMENT-V51-Q1-Q6-LOCK (Q3)",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "APPLY" if do_apply else "DRY_RUN",
        "monuments_count": len(results),
        "total_files_scanned": sum(r["files_scanned"] for r in results),
        "total_files_modified": sum(r["files_modified"] for r in results),
        "total_replacements": sum(r["total_replacements"] for r in results),
        "total_skipped": sum(r["skipped_count"] for r in results),
        "replacements_by_rule": dict(sorted(agg_rules.items())),
        "monuments": results,
    }

    receipt_path = Path(args.receipt)
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "mode": receipt["mode"],
        "monuments_count": receipt["monuments_count"],
        "files_modified": receipt["total_files_modified"],
        "total_replacements": receipt["total_replacements"],
        "total_skipped": receipt["total_skipped"],
        "replacements_by_rule": receipt["replacements_by_rule"],
        "receipt": str(receipt_path),
    }))


if __name__ == "__main__":
    main()
