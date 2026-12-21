#!/usr/bin/env python3
"""
Anti-Fanciful Slop Language, Style & SGC-13 Sub-Gate 6I OCR/UTF-8 Hygiene Linter
================================================================================
Enforces MTS-1 stylistic rigor and SGC-13 Sub-Gate 6I blocking OCR/UTF-8 hygiene
across English liturgical translation drafts and data corpora:
1. Rejects pseudo-archaic AI fantasy vocabulary (verily, betwixt, twas, peradventure, forsooth, haply, etc.).
2. Rejects AI conversational clichés and filler phrases (testament to, delve into, etc.).
3. Rejects gratuitous rubrical 'shall'-bombing in ceremonial actions (active present indicative required).
4. Rejects 3rd-person singular '-eth' verb drift across body and footnotes (unified 120+ verb detector).
5. Blocks SGC-13 Sub-Gate 6I OCR/UTF-8 defects (can_fail=True): mojibake, encoding_drift,
   border_noise (with hex ^[0-9a-fA-F]{6,}$ FP exclusion), stray_ocr_I, broken_word, and
   non-markdown raw_pipe_table_leak (with HTML/XML <tag>word FP exclusion for Cyrillic-as-Latin OCR).

Usage:
    python scripts/lint_liturgical_slop.py --target "path/to/draft.md"
    python scripts/lint_liturgical_slop.py --target "path/to/draft.md" --json
    python scripts/lint_liturgical_slop.py --target "data" --ocr-only --json
"""

import sys
import re
import json
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

SGC13_OCR_HYGIENE_CAN_FAIL = True
SGC13_GATE_ID = "SGC-13/Sub-Gate-6I"

HTML_XML_TAG_REGEX = re.compile(r"</?[A-Za-z][A-Za-z0-9_-]*(?:\s+[^<>]*)?>")
PURE_HEX_TOKEN_REGEX = re.compile(r"^(?:0[xX])?[0-9a-fA-F]{6,}$")
C0_CONTROL_CHAR_REGEX = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

MOJIBAKE_PATTERNS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("replacement_char", re.compile(r"\ufffd")),
    ("utf8_latin1_mojibake", re.compile(r"(?:Ã[\x80-\xbf]|â€[™œ “”–—]|Ð[\x80-\xbf]|Ñ[\x80-\xbf])")),
    ("cyrillic_as_latin_ocr", re.compile(r"\b(?:Bo>KecTBCHHa|Jliiypria|[A-Za-z]+>[A-Za-z]{4,})\b")),
)

BORDER_NOISE_REGEX = re.compile(
    r"(?:\b[A-Za-z0-9]{1,3}(?:5[A-Za-z]){3,}[A-Za-z0-9]*\b|\bDHHS[A-Za-z0-9]{4,}\b|\b([A-Za-z0-9]{1,2})\1{5,}\b)"
)

STRAY_OCR_I_REGEX = re.compile(
    r"\b(?:and|the|of|to|in|for|with|from|at|by)\s+I\s+(?:his|her|their|the|our|your|lord|god|christ|spirit|church|people|mercy|peace|blessing|name|servants?)\b"
)

BROKEN_WORD_REGEX = re.compile(
    r"(?:\b[a-z]{2,}\s*§\s*[a-z]{2,}\b|\bre\s+fuge\b|\batten\s*§\s*tive\b)",
    re.IGNORECASE,
)

RAW_PIPE_LEAK_REGEX = re.compile(r"\|\s*\n\s*\||<br\s*/?>", re.IGNORECASE)

OCR_SCAN_EXTENSIONS = {".md", ".txt", ".json"}

NON_VERB_ETH_TOKENS = {
    "beth", "seth", "nazareth", "elizabeth", "elisabeth", "gennesaret", "gennesareth",
    "shibboleth", "shibboleths", "kenneth", "teeth", "beneath", "underneath",
    "twentieth", "thirtieth", "fortieth", "fiftieth", "sixtieth", "seventieth",
    "eightieth", "ninetieth", "hundredth", "thousandth", "aseneth", "japheth",
    "mephibosheth", "ishbosheth", "gath", "sabbath", "tebeth", "meth", "lambeth",
    "macbeth", "ashtoreth", "hath", "doth",
}

BANNED_ETH_VERBS = (
    "abideth|agreeth|assuageth|battleth|becometh|begetteth|beginneth|beguileth|behooveth|"
    "believeth|blotteth|boweth|causeth|ceaseth|celebrateth|censeth|cleanseth|cleaveth|"
    "cometh|commiteth|committeth|compelleth|createth|crieth|cutteth|danceth|decreeth|"
    "defileth|denieth|describeth|desireth|dieth|dispelleth|doeth|donateth|draggeth|"
    "drieth|drinketh|driveth|droppeth|dryeth|dwelleth|eateth|edifieth|emptieth|endureth|"
    "entereth|enticeth|envieth|excelleth|expelleth|fadeth|fleeth|flieth|forbiddeth|"
    "forgetteth|forgiveth|freeth|freezeth|getteth|giveth|glorifieth|goeth|hateth|"
    "hearkeneth|hopeth|illumineth|inclineth|intercedeth|inundateth|issueth|judgeth|"
    "justifieth|kisseth|knitteth|letteth|lieth|liveth|looseth|loveth|magnifieth|maketh|"
    "marvelleth|moveth|multiplieth|partaketh|permitteth|pitieth|praiseth|prepareth|"
    "preserveth|proclaimeth|procureth|prophesieth|provoketh|purifieth|putteth|rageth|"
    "raiseth|readeth|rebuketh|receiveth|rejoiceth|removeth|repelleth|rideth|riseth|"
    "ruleth|runneth|saith|sanctifieth|satisfieth|saveth|sayeth|schemeth|seeth|setteth|"
    "shaketh|shareth|shippeth|shineth|shunneth|shutteth|signifieth|singeth|sinneth|"
    "sitteth|slippeth|sprinkleth|standeth|steppeth|stirreth|stoppeth|striketh|strippeth|"
    "submitteth|taketh|tasteth|testifieth|trampleth|trembleth|trieth|troubleth|turneth|"
    "undergoeth|vesteth|waketh|warreth|wasteth|winneth|worshippeth|writeth"
)

PROHIBITED_CATEGORIES: Dict[str, List[str]] = {
    "pseudo_archaic_slop": [
        r"\bverily\b",
        r"\btwas\b",
        r"\bbetwixt\b",
        r"\bmethinks\b",
        r"\bhearken\b",
        r"\bwherefore\b",
        r"\bperadventure\b",
        r"\bforsooth\b",
        r"\bhaply\b",
        r"\beffulgent\b",
        r"\bresplendent\b",
        r"\bbeholden\b",
        r"\blo and behold\b",
        r"\bwondrous\b(?!\s+(?:is\s+God|art\s+Thou))"
    ],
    "ai_cliches_and_filler": [
        r"\btestament to\b",
        r"\bbeacon of\b",
        r"\bdelve into\b",
        r"\btapestry of\b",
        r"\brich history\b",
        r"\bserves as a reminder\b",
        r"\binextricably linked\b",
        r"\bpivotal moment\b",
        r"\bpoignant\b",
        r"\bneedless to say\b",
        r"\bit is important to remember\b"
    ],
    "rubrical_shall_bombing": [
        r"\b(?:the priest|the deacon|the bishop|the choir|the reader)\s+shall\s+(?:bow|enter|take|cense|kiss|bless|proclaim|say|chant|vest)\b"
    ],
    "archaic_rubrical_verb_drift": [
        r"\b(?:the priest|the deacon|the bishop|the choir|the reader|the chanter|the celebrant)\s+([a-z]+eth)\b",
        rf"\b(?:{BANNED_ETH_VERBS})\b"
    ]
}


def _strip_html_xml_tags(text: str) -> str:
    """Strip valid HTML/XML tags before checking Cyrillic-as-Latin OCR corruption."""
    return HTML_XML_TAG_REGEX.sub(" ", text)


def _is_pure_hex_token(token: str) -> bool:
    """Return True if token is a pure hexadecimal literal (optional 0x prefix, >=6 hex digits)."""
    return bool(PURE_HEX_TOKEN_REGEX.fullmatch(token))


def scan_text_for_ocr_hygiene(text: str, *, is_markdown: bool = True) -> List[Dict[str, Any]]:
    """Scan decoded text for SGC-13 Sub-Gate 6I OCR/UTF-8 defects with FP exclusions."""
    defects: List[Dict[str, Any]] = []
    lines = text.splitlines()

    for line_num, line in enumerate(lines, 1):
        snippet = line.strip()[:120]

        m_ctrl = C0_CONTROL_CHAR_REGEX.search(line)
        if m_ctrl:
            defects.append({
                "defect_class": "encoding_drift",
                "subtype": "c0_control_char",
                "line": line_num,
                "matched_text": repr(m_ctrl.group(0)),
                "line_snippet": repr(snippet)[:120],
            })

        tag_stripped = _strip_html_xml_tags(line)
        for subtype, pat in MOJIBAKE_PATTERNS:
            target_line = tag_stripped if subtype == "cyrillic_as_latin_ocr" else line
            m = pat.search(target_line)
            if m:
                defects.append({
                    "defect_class": "mojibake",
                    "subtype": subtype,
                    "line": line_num,
                    "matched_text": m.group(0)[:80],
                    "line_snippet": snippet,
                })

        for m_border in BORDER_NOISE_REGEX.finditer(line):
            tok = m_border.group(0)
            if _is_pure_hex_token(tok):
                continue
            defects.append({
                "defect_class": "border_noise",
                "subtype": "border_noise",
                "line": line_num,
                "matched_text": tok[:80],
                "line_snippet": snippet,
            })
            break

        m_stray = STRAY_OCR_I_REGEX.search(line)
        if m_stray:
            defects.append({
                "defect_class": "stray_ocr_I",
                "subtype": "stray_ocr_I",
                "line": line_num,
                "matched_text": m_stray.group(0)[:80],
                "line_snippet": snippet,
            })

        m_broken = BROKEN_WORD_REGEX.search(line)
        if m_broken:
            defects.append({
                "defect_class": "broken_word",
                "subtype": "broken_word",
                "line": line_num,
                "matched_text": m_broken.group(0)[:80],
                "line_snippet": snippet,
            })

    if not is_markdown:
        for m_pipe in RAW_PIPE_LEAK_REGEX.finditer(text):
            line_num = text.count("\n", 0, m_pipe.start()) + 1
            line_text = lines[line_num - 1].strip()[:120] if 0 < line_num <= len(lines) else m_pipe.group(0)[:120]
            defects.append({
                "defect_class": "raw_pipe_table_leak",
                "subtype": "raw_pipe_table_leak",
                "line": line_num,
                "matched_text": m_pipe.group(0).replace("\n", "\\n")[:80],
                "line_snippet": line_text,
            })

    return defects


def audit_ocr_utf8_file(filepath: Path, *, is_markdown: Optional[bool] = None) -> List[Dict[str, Any]]:
    """Read raw bytes first to detect encoding_drift cleanly, then scan text for OCR hygiene defects."""
    if not filepath.exists():
        raise FileNotFoundError(f"Target file not found: {filepath}")

    raw_bytes = filepath.read_bytes()
    defects: List[Dict[str, Any]] = []

    if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
        bom_hex = raw_bytes[:2].hex()
        defects.append({
            "defect_class": "encoding_drift",
            "subtype": "utf16_bom",
            "line": 1,
            "matched_text": f"0x{bom_hex}",
            "line_snippet": f"UTF-16 BOM detected (0x{bom_hex})",
        })

    if b"\x00" in raw_bytes:
        nul_pos = raw_bytes.index(b"\x00")
        nul_line = raw_bytes.count(b"\n", 0, nul_pos) + 1
        defects.append({
            "defect_class": "encoding_drift",
            "subtype": "embedded_nul_bytes",
            "line": nul_line,
            "matched_text": "\\x00",
            "line_snippet": f"Embedded NUL byte at offset {nul_pos}",
        })

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        err_line = raw_bytes.count(b"\n", 0, exc.start) + 1
        defects.append({
            "defect_class": "encoding_drift",
            "subtype": "utf8_decode_error",
            "line": err_line,
            "matched_text": str(exc)[:80],
            "line_snippet": f"Strict UTF-8 decode failure at byte {exc.start}: {exc.reason}"[:120],
        })
        text = raw_bytes.decode("utf-8", errors="replace")

    suffix = filepath.suffix.lower()
    effective_is_markdown = (suffix in {".md", ".markdown"}) if is_markdown is None else is_markdown

    if suffix == ".json":
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            defects.extend(scan_text_for_ocr_hygiene(text, is_markdown=False))
        else:
            def _walk_json(obj: Any, path_str: str) -> None:
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        _walk_json(v, f"{path_str}.{k}" if path_str else str(k))
                elif isinstance(obj, list):
                    for idx, item in enumerate(obj):
                        _walk_json(item, f"{path_str}[{idx}]")
                elif isinstance(obj, str) and obj:
                    for d in scan_text_for_ocr_hygiene(obj, is_markdown=False):
                        d["json_path"] = path_str
                        defects.append(d)

            _walk_json(payload, "")
    else:
        defects.extend(scan_text_for_ocr_hygiene(text, is_markdown=effective_is_markdown))

    return defects


def lint_slop(filepath: Path, *, ocr_only: bool = False) -> Dict[str, Any]:
    if not filepath.exists():
        raise FileNotFoundError(f"Target file not found: {filepath}")

    ocr_defects = audit_ocr_utf8_file(filepath)
    violations: List[Dict[str, Any]] = []

    if not ocr_only:
        raw_bytes = filepath.read_bytes()
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("utf-8", errors="replace")
        lines = text.splitlines()

        for line_num, line in enumerate(lines, 1):
            s = line.strip()
            if not s or s.startswith("<!--"):
                continue

            is_footnote = s.startswith("[^")

            # Strip quoted strings inside footnotes or scripture quotations when checking archaic verb drift or meta-commentary
            unquoted = re.sub(r'\"[^\"]*\"|“[^”]*”|\*\*"[^\*"]*"\*\*', '', s)

            for category, patterns in PROHIBITED_CATEGORIES.items():
                check_text = unquoted if (category == "archaic_rubrical_verb_drift" or is_footnote) else s
                for pat in patterns:
                    if is_footnote and pat == r"\bwherefore\b":
                        continue
                    m = re.search(pat, check_text, re.IGNORECASE)
                    if m:
                        matched_tok = m.group(0)
                        if category == "archaic_rubrical_verb_drift" and matched_tok.lower() in NON_VERB_ETH_TOKENS:
                            continue
                        violations.append({
                            "line": line_num,
                            "category": category,
                            "pattern": pat,
                            "matched_text": matched_tok,
                            "line_snippet": s[:120]
                        })

    for d in ocr_defects:
        violations.append({
            "line": d["line"],
            "category": f"ocr_hygiene:{d['defect_class']}",
            "defect_class": d["defect_class"],
            "subtype": d.get("subtype", d["defect_class"]),
            "pattern": f"SGC-13/{d['defect_class']}",
            "matched_text": d["matched_text"],
            "line_snippet": d["line_snippet"],
        })

    passed = len(violations) == 0

    return {
        "file": filepath.name,
        "passed": passed,
        "can_fail": SGC13_OCR_HYGIENE_CAN_FAIL,
        "gate_id": SGC13_GATE_ID,
        "violation_count": len(violations),
        "violations": violations,
        "ocr_hygiene_defects": ocr_defects,
        "ocr_hygiene_defect_count": len(ocr_defects),
    }


def lint_target(target_path: Path, *, ocr_only: bool = False) -> Dict[str, Any]:
    """Lint a single file or recursively scan a directory (.md, .txt, .json)."""
    if not target_path.exists():
        raise FileNotFoundError(f"Target path not found: {target_path}")

    if target_path.is_file():
        return lint_slop(target_path, ocr_only=ocr_only)

    scanned_files: List[Path] = sorted(
        p for p in target_path.rglob("*")
        if p.is_file()
        and p.suffix.lower() in OCR_SCAN_EXTENSIONS
        and "__pycache__" not in p.parts
        and ".git" not in p.parts
    )

    all_violations: List[Dict[str, Any]] = []
    all_ocr_defects: List[Dict[str, Any]] = []
    failing_files: List[str] = []

    for fp in scanned_files:
        rel = str(fp.relative_to(target_path)).replace("\\", "/")
        res = lint_slop(fp, ocr_only=ocr_only)
        if not res["passed"]:
            failing_files.append(rel)
            for v in res["violations"]:
                v_copy = dict(v)
                v_copy["file"] = rel
                all_violations.append(v_copy)
        for d in res["ocr_hygiene_defects"]:
            d_copy = dict(d)
            d_copy["file"] = rel
            all_ocr_defects.append(d_copy)

    return {
        "file": str(target_path),
        "passed": len(all_violations) == 0,
        "can_fail": SGC13_OCR_HYGIENE_CAN_FAIL,
        "gate_id": SGC13_GATE_ID,
        "files_scanned": len(scanned_files),
        "failing_files": failing_files,
        "violation_count": len(all_violations),
        "violations": all_violations,
        "ocr_hygiene_defects": all_ocr_defects,
        "ocr_hygiene_defect_count": len(all_ocr_defects),
    }


def main():
    parser = argparse.ArgumentParser(description="Anti-Fanciful Slop Language & SGC-13 OCR/UTF-8 Hygiene Linter")
    parser.add_argument("--target", required=True, help="Path to markdown, text, JSON file, or directory")
    parser.add_argument("--json", action="store_true", help="Output JSON results")
    parser.add_argument("--ocr-only", action="store_true", help="Run only SGC-13 Sub-Gate 6I OCR/UTF-8 hygiene checks")
    args = parser.parse_args()

    target_path = Path(args.target)
    result = lint_target(target_path, ocr_only=args.ocr_only)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Slop Linter Report: {result['file']}")
        print(f"Status: {'PASSED' if result['passed'] else 'FAILED'}")
        print(f"Total Violations: {result['violation_count']}")
        if not result["passed"]:
            print("\nDetected Violations:")
            for v in result["violations"]:
                file_prefix = f"{v['file']}:" if "file" in v else ""
                print(f"  {file_prefix}Line {v['line']:4d} [{v['category']}]: '{v['matched_text']}' in: \"{v['line_snippet']}\"")

    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
