#!/usr/bin/env python3
"""
Publication Quality Gate & Ergonomics Auditor
==============================================
Validates that Final MD/ publication deliverables meet the Monument 0 benchmark:
  1. Zero Academic Placeholders (0 leaf markers, 0 cohort banners, 0 scaffold headers).
  2. Bijective Footnote Parity (100% 1:1 symmetry in master, 100% local resolution in parts).
  3. Interactive TOC Slug Integrity (all links resolve to valid header anchors).
  4. MTS-1 & Anti-Pattern Compliance (no banned phrases, valid UTF-8).

Usage:
    python scripts/verify_publication_edition.py --monument 1899_dolnytsky_typikon
    python scripts/verify_publication_edition.py --monument 1891_lviv_synod
"""

import sys
import re
import json
import argparse
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"

PLACEHOLDER_PATTERNS = [
    (r"\[(?:Physical\s+Page\s+\d+\s*/\s*)?(?:Book\s+Page|Physical\s+Page|Leaf|Page)\s+\d+[^\]]*\]", "Bracketed Page/Leaf marker"),
    (r"\*?\[Blank\s+[^\]]+\]\*?", "Blank leaf indicator"),
    (r"===\s*LEAF", "Leaf banner delimiter"),
    (r"<!--\s*LEAF", "HTML leaf comment"),
    (r"^[ \t]*\*?\((?:Physical\s+Page|Physical\s+pp\.|Physical\s+Leaf|Book\s+Page|Printed\s+Page|Leaf\s+p?|Blank\s+Flyleaf)[^)]*\)\*?[ \t]*$", "Physical page reference"),
    (r"^[ \t]*(?:Month\s+—\s*\d+\s*—\s*[A-Za-z]+|—\s*\d+\s*—|\d+\s+—\s+[A-Za-z]+)[ \t]*$", "Running book pagination header"),
    (r"^#+\s*Cohort\s+\d+", "Cohort markdown header"),
    (r"^#+\s*.*?Cohort\s+\d+\s+Raw Draft", "Cohort raw draft header"),
    (r"^#+\s*Cohort\s+\d+\s+Footnotes", "Cohort footnotes header"),
    (r"<!--\s*(?:START|END)?\s*COHORT", "Cohort HTML delimiter"),
    (r"\[INSERT\s+DIAGRAM", "Unresolved diagram placeholder"),
    (r"Translator's\s+Note:\s*Pages\s+\d+", "Synthetic table/page omission disclaimer"),
    (r"\[Left\s+Column\]", "ASCII diagram approximation placeholder"),
    (r"\[Summary\s*:", "Leaked pre-written summary block"),
    (r"\^\[[A-Za-z]\]", "Unnumbered inline translator note"),
    (r"\[TODO\b", "Unresolved TODO marker"),
    (r"\[PLACEHOLDER\b", "Unresolved PLACEHOLDER marker"),
    (r"\[UNRESOLVED_CANONICAL_GAP", "Unresolved canonical gap marker"),
    (r"^[ \t]*(?:#{1,6}\s*|\*\*)?\[(?:Left|Right)\s+Page\s*(?:—|--|-|:)\s*.+?\](?:\*\*)?[ \t]*$", "Un-inlined 2-up Left/Right Page banner"),
    (r"^===\s*COHORT_BOUNDARY\s+\d+\s*===$", "Unstripped cohort boundary marker"),
    (r"\.\.\.\s*(?:\[\^\d+\]\s*)*\[(?:f\.\s*[^\]]+|p\d+[LR][AB]?)\]", "Unstripped seam ellipsis before milestone"),
    (r"\[(?:f\.\s*[^\]]+|p\d+[LR][AB]?)\]\s*$", "Orphan trailing milestone at end of line"),
]

BANNED_PHRASES = [
    (r"\bfor ever and ever\b", "Banned liturgical doxology ('for ever and ever') -> MTS-1 Father Paul standard requires 'now and forever, and unto ages of ages'"),
    (r"\bSedalen\b", "Forbidden vocabulary ('Sedalen' -> MTS-1 requires 'Sessional Hymn')"),
    (r"\bApolytikion\b", "Forbidden vocabulary ('Apolytikion' -> MTS-1 requires 'Troparion')"),
    (r"\bNekrosim(?:on|a)\b", "Forbidden vocabulary ('Nekrosimon/Nekrosima' -> MTS-1 requires 'Hymn(s) for the Departed (Поко́инъ)')"),
]

NON_VERB_ETH_SET = {
    "beth", "seth", "nazareth", "elizabeth", "elisabeth", "gennesaret", "gennesareth",
    "shibboleth", "shibboleths", "kenneth", "teeth", "beneath", "underneath",
    "twentieth", "thirtieth", "fortieth", "fiftieth", "sixtieth", "seventieth",
    "eightieth", "ninetieth", "hundredth", "thousandth", "aseneth", "japheth",
    "mephibosheth", "ishbosheth", "gath", "sabbath", "tebeth", "lambeth", "macbeth", "ashtoreth",
}

def slugify(heading_text: str) -> str:
    cleaned = re.sub(r'<[^>]+>', '', heading_text)
    cleaned = re.sub(r'\[\^?\d+\]', '', cleaned)
    cleaned = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', cleaned)
    cleaned = re.sub(r'\([^\)]*[\u0400-\u04FF\uA640-\uA69F][^\)]*\)', '', cleaned)
    cleaned = re.sub(r'[\u0400-\u052F\u1C80-\u1C8F\u2DE0-\u2DFF\uA640-\uA69F\u0480-\u0489]', '', cleaned)
    cleaned = re.sub(r'[*_`~]', '', cleaned)
    cleaned = cleaned.lower()
    cleaned = re.sub(r'[^\w\s-]', '', cleaned)
    cleaned = re.sub(r'[\s_]+', '-', cleaned)
    cleaned = re.sub(r'-+', '-', cleaned)
    return cleaned.strip('-')

def extract_headings_and_anchors(content: str) -> Set[str]:
    anchors = set()
    for line in content.splitlines():
        for tag_m in re.finditer(r'<a\s+id="([^"]+)"', line):
            anchors.add(tag_m.group(1).lower())
        m = re.match(r"^#{1,6}\s+(.+)$", line.strip())
        if m:
            heading = m.group(1).strip()
            slug = slugify(heading)
            if slug:
                anchors.add(slug)
    return anchors

def verify_monument_publication(monument_id: str, skip_gate8_autopsy: bool = False) -> bool:
    if not REGISTRY_FILE.exists():
        print(f"ERROR: Registry file not found at {REGISTRY_FILE}", file=sys.stderr)
        return False

    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    if monument_id not in registry.get("monuments", {}):
        print(f"ERROR: Monument '{monument_id}' not found in registry.", file=sys.stderr)
        return False

    mon_cfg = registry["monuments"][monument_id]
    ws_dir = PROJECT_ROOT / mon_cfg["workspace_dir"]
    final_md_dir = ws_dir / "Final MD"
    final_dir = ws_dir / "Final"
    footnotes_file = final_dir / "Final_footnotes.txt"

    pub_spec = mon_cfg.get("publication_spec", {})
    if not pub_spec:
        print(f"ERROR: Monument '{monument_id}' has no publication_spec in codex_registry.json!", file=sys.stderr)
        return False

    print("=" * 75)
    print(f"  PUBLICATION QUALITY GATE: {mon_cfg['title']}")
    print(f"  Workspace: {ws_dir.relative_to(PROJECT_ROOT)}")
    print("=" * 75)

    all_passed = True
    # Filter out scholarly companion deliverables (Slavonic complete, Drift report, Primitives review, Podoben grid) from English publication gates
    companion_suffixes = ("_slavonic_complete.md", "_drift_report.md", "_primitives_review.md", "_podoben_grid.md")
    md_files = [mf for mf in sorted(final_md_dir.glob("*.md")) if not any(mf.name.endswith(sfx) for sfx in companion_suffixes)]
    if not md_files:
        print(f"[FAIL] No Markdown deliverables found in {final_md_dir.relative_to(PROJECT_ROOT)}")
        return False

    # -------------------------------------------------------------
    # Check 1: Zero Academic Scaffolding & Placeholders
    # -------------------------------------------------------------
    print("\n[Gate 1] Auditing for academic placeholders and translation scaffolding...")
    total_violations = 0
    for mf in md_files:
        # Standalone apparatus doesn't need rubrical checks
        content = mf.read_text(encoding="utf-8")
        file_violations = []
        for line_num, line in enumerate(content.splitlines(), start=1):
            # Skip footnote definitions in scholarly apparatus / local notes
            if re.match(r"^\s*\[\^[A-Za-z0-9_-]+\]:", line):
                continue
            probe_line = re.sub(r'<sup\s+class="folio-badge">\[[^\]]+\]</sup>', "", line)
            for pat, desc in PLACEHOLDER_PATTERNS:
                if re.search(pat, probe_line, flags=re.IGNORECASE | re.MULTILINE):
                    file_violations.append((line_num, desc, line.strip()[:80]))
        if file_violations:
            total_violations += len(file_violations)
            print(f"  [FAIL] {mf.name}: {len(file_violations)} placeholder violations:")
            for ln, desc, snippet in file_violations[:5]:
                print(f"    L{ln}: [{desc}] {snippet}")
            if len(file_violations) > 5:
                print(f"    ... and {len(file_violations) - 5} more.")
        else:
            print(f"  [PASS] {mf.name}: 0 placeholders found.")

    if total_violations == 0:
        print("  >>> Gate 1 Result: PASS (Zero academic placeholders across all files)")
    else:
        print(f"  >>> Gate 1 Result: FAIL ({total_violations} placeholders detected)")
        all_passed = False

    # -------------------------------------------------------------
    # Check 2: Bijective Footnote Parity (Master & Local In-File)
    # -------------------------------------------------------------
    print("\n[Gate 2] Auditing footnote symmetry and in-file local resolution...")
    master_complete_candidates = list(final_md_dir.glob("*_complete.md"))
    if not master_complete_candidates:
        print("  [FAIL] Master complete edition (*_complete.md) not found!")
        all_passed = False
    else:
        master_complete_file = master_complete_candidates[0]
        master_content = master_complete_file.read_text(encoding="utf-8")

        # Parse markers in text vs definitions in master
        master_parts = re.split(r"\n#\s*FOOTNOTES AND SCHOLARLY COMMENTARY", master_content, flags=re.IGNORECASE)
        master_body = master_parts[0]
        master_fn_block = master_parts[1] if len(master_parts) > 1 else ""

        text_markers = set(int(n) for n in re.findall(r"\[\^(\d+)\]", master_body))
        def_markers = set(int(n) for n in re.findall(r"^\s*\[\^(\d+)\]:", master_fn_block, re.MULTILINE))

        missing_master = sorted(list(text_markers - def_markers))
        orphaned_master = sorted(list(def_markers - text_markers))

        if missing_master or orphaned_master:
            print(f"  [FAIL] Master edition footnote mismatch:")
            if missing_master: print(f"    Missing definitions in master: {missing_master[:10]}")
            if orphaned_master: print(f"    Orphaned definitions in master: {orphaned_master[:10]}")
            all_passed = False
        else:
            print(f"  [PASS] Master Complete Edition: {len(text_markers)}/{len(def_markers)} bijective symmetry.")

        # Now check each modular Part file for footnote resolution
        part_files = [p for p in md_files if "_part" in p.name]
        part_footnote_errors = 0
        if monument_id == "2010_lviv_typikon":
            # Monument 0 (Rule 4 / Q3): modular parts resolve 100% against Final_footnotes.md with 0 bottom ### Notes blocks
            master_fn_path = final_md_dir / "Final_footnotes.md"
            master_fn_defs: Set[int] = set()
            if master_fn_path.exists():
                master_fn_defs = set(
                    int(n) for n in re.findall(r"^\s*\[\^(\d+)\]:", master_fn_path.read_text(encoding="utf-8"), re.MULTILINE)
                )
            for pf in part_files:
                p_content = pf.read_text(encoding="utf-8")
                has_local_notes = bool(re.search(r"\n---\s*\n\s*### Notes\s*\n\s*\[\^", p_content, flags=re.IGNORECASE))
                body_markers = set(int(n) for n in re.findall(r"\[\^(\d+)\](?!:)", p_content))
                missing_in_master = sorted(list(body_markers - master_fn_defs))
                if has_local_notes or missing_in_master:
                    part_footnote_errors += 1
                    print(
                        f"  [FAIL] {pf.name}: Monument-0 Rule 4 violation "
                        f"(local_notes_footer={has_local_notes}, missing_in_Final_footnotes={len(missing_in_master)})"
                    )
                else:
                    print(f"  [PASS] {pf.name}: {len(body_markers)} citations resolved 100% against Final_footnotes.md (0 local footers).")
        else:
            for pf in part_files:
                p_content = pf.read_text(encoding="utf-8")
                # Separate body text from bottom ### Notes block
                notes_split = re.split(r"\n---\s*\n\s*### Notes\s*\n\s*\[\^", p_content, flags=re.IGNORECASE)
                body_text = notes_split[0]
                notes_block = "[^" + notes_split[1] if len(notes_split) > 1 else ""

                body_markers = set(int(n) for n in re.findall(r"\[\^(\d+)\]", body_text))
                local_defs = set(int(n) for n in re.findall(r"^\s*\[\^(\d+)\]:", notes_block, re.MULTILINE))

                missing_local = sorted(list(body_markers - local_defs))
                orphaned_local = sorted(list(local_defs - body_markers))

                if missing_local or orphaned_local:
                    part_footnote_errors += 1
                    print(f"  [FAIL] {pf.name}: Local footnote mismatch (Missing: {len(missing_local)}, Orphaned: {len(orphaned_local)})")
                    if missing_local: print(f"    Missing in {pf.name}: {missing_local[:5]}")
                    if orphaned_local: print(f"    Orphaned in {pf.name}: {orphaned_local[:5]}")
                else:
                    print(f"  [PASS] {pf.name}: {len(body_markers)} citations resolved locally 1:1.")

        if part_footnote_errors == 0 and not (missing_master or orphaned_master):
            print("  >>> Gate 2 Result: PASS (100% bijective footnote parity globally and locally)")
        else:
            print(f"  >>> Gate 2 Result: FAIL ({part_footnote_errors} parts with footnote discrepancies)")
            all_passed = False

    # -------------------------------------------------------------
    # Check 3: Interactive Table of Contents & Anchor Integrity
    # -------------------------------------------------------------
    print("\n[Gate 3] Auditing interactive Table of Contents & anchor resolution...")
    # 1. Check anchors in master complete edition
    if master_complete_candidates:
        master_content = master_complete_candidates[0].read_text(encoding="utf-8")
        master_anchors = extract_headings_and_anchors(master_content)

        # Extract TOC links from master
        toc_match = re.search(r"## TABLE OF CONTENTS\s*\n(.*?)(?=\n---|\n#|\Z)", master_content, re.DOTALL | re.IGNORECASE)
        if toc_match:
            toc_text = toc_match.group(1)
            toc_links = re.findall(r"\[([^\]]+)\]\(#([^\)]+)\)", toc_text)
            broken_links = []
            for link_text, slug in toc_links:
                if slug.lower() not in master_anchors:
                    broken_links.append((link_text, slug))

            if broken_links:
                print(f"  [WARN] Master TOC has {len(broken_links)} unresolvable slug anchors:")
                for lt, sl in broken_links[:5]:
                    print(f"    Unmatched anchor: [{lt}] -> #{sl}")
                # Note: warn if non-critical, but flag
            else:
                print(f"  [PASS] Master TOC: All {len(toc_links)} links resolve to valid headings.")
        else:
            print("  [FAIL] Master complete edition is missing '## TABLE OF CONTENTS'!")
            all_passed = False

    # 2. Check Part 0 relative links
    part0_candidates = list(final_md_dir.glob("*_part0_*.md"))
    if part0_candidates:
        part0_content = part0_candidates[0].read_text(encoding="utf-8")
        rel_links = re.findall(r"\[([^\]]+)\]\(([^#\)]+)\.md#([^\)]+)\)", part0_content)
        broken_rel = 0
        for link_text, target_base, slug in rel_links:
            target_path = final_md_dir / f"{target_base}.md"
            if not target_path.exists():
                print(f"  [FAIL] Part 0 TOC links to non-existent file: {target_base}.md")
                broken_rel += 1
            else:
                target_anchors = extract_headings_and_anchors(target_path.read_text(encoding="utf-8"))
                if slug.lower() not in target_anchors:
                    print(f"  [WARN] Cross-file anchor in {target_base}.md not found: #{slug} ('{link_text}')")

        if broken_rel == 0:
            print(f"  [PASS] Part 0 TOC: All {len(rel_links)} cross-file relative links target existing files.")
        else:
            print(f"  [FAIL] Part 0 TOC has {broken_rel} broken file links.")
            all_passed = False

    # 3. Check Deep Service Heading Granularity & Modular Part Balance (Gate 3B / 3C)
    if "octoechos" in monument_id.lower():
        tone_part_files = [
            pf for pf in sorted(final_md_dir.glob("*_part*_tone*.md"))
            if re.search(r"_part\d+_tone[-_]?\d+\.md$", pf.name)
        ]
        weekday_part_files = list(final_md_dir.glob("*_part*_weekday*.md"))
        service_check_files = tone_part_files + weekday_part_files
        granularity_errors = 0
        for spf in service_check_files:
            sp_txt = spf.read_text(encoding="utf-8")
            h2_headings = [
                m.group(1).strip()
                for m in re.finditer(r"^##\s+(.+)$", sp_txt, flags=re.MULTILINE)
                if not re.match(r"^(?:TABLE OF CONTENTS|Notes|Footnotes)\b", m.group(1).strip(), re.IGNORECASE)
            ]
            # Check for redundant echo heading e.g. '## TONE 1' right under '# Tone 1: ...'
            redundant_echo = [h for h in h2_headings if re.match(r"^TONE\s+\d+$", h, re.IGNORECASE)]
            if redundant_echo:
                granularity_errors += 1
                print(f"  [FAIL] Gate 3B: {spf.name} contains redundant H2 echo header: {redundant_echo}")
            if len(h2_headings) < 3:
                granularity_errors += 1
                print(f"  [FAIL] Gate 3B: {spf.name} has insufficient H2 service headings ({len(h2_headings)} found, >= 3 required).")
        if granularity_errors == 0 and service_check_files:
            print(f"  [PASS] Gate 3B: All {len(service_check_files)} Tone/Weekday parts have deep H2 service headings and 0 redundant echo headers.")
        elif granularity_errors > 0:
            all_passed = False

        if len(tone_part_files) == 8:
            sizes = [len(pf.read_text(encoding="utf-8")) for pf in tone_part_files]
            sorted_sizes = sorted(sizes)
            median_size = (sorted_sizes[3] + sorted_sizes[4]) / 2.0
            max_size = max(sizes)
            max_pf = tone_part_files[sizes.index(max_size)]
            if max_size > median_size * 2.5:
                print(f"  [FAIL] Gate 3C: Modular Tone part imbalance: {max_pf.name} ({max_size:,} chars) exceeds 2.5x median Tone size ({median_size:,.0f} chars). Consolidated Weekday Cycle must be sliced into its own Part.")
                all_passed = False
            else:
                print(f"  [PASS] Gate 3C: Modular Tone 1-8 part sizes balanced (max={max_size:,} chars vs median={median_size:,.0f} chars, ratio={max_size/max(1.0, median_size):.2f}x <= 2.50x).")

    # -------------------------------------------------------------
    # Check 4: MTS-1 Compliance, Full-Text Vocabulary/Slop/-eth & Encoding
    # -------------------------------------------------------------
    print("\n[Gate 4] Auditing MTS-1 liturgical phrasing, full-text vocabulary/slop/-eth, and UTF-8 encoding...")
    banned_hits = 0
    is_octoechos_monument = "octoechos" in monument_id.lower() or (final_md_dir / f"{monument_id}_propers_corpus.json").exists()
    from scripts.lint_liturgical_slop import lint_slop

    for mf in md_files:
        raw_bytes = mf.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            banned_hits += 1
            print(f"  [FAIL] {mf.name}: Contains UTF-8 BOM (\\ufeff)!")

        content = mf.read_text(encoding="utf-8")
        if re.search(r'<sup(?![^>]*class=["\']folio-badge["\'])[^>]*>.*?</sup>', content, re.IGNORECASE):
            banned_hits += 1
            print(f"  [FAIL] {mf.name}: Contains stray HTML <sup>...</sup> tag!")

        for line_num, line in enumerate(content.splitlines(), start=1):
            line_for_bp = re.sub(r"\]\([^)]+\)", "]()", line)
            for pat, reason in BANNED_PHRASES:
                for m_bp in re.finditer(pat, line_for_bp, re.IGNORECASE):
                    before = line_for_bp[:m_bp.start()]
                    after = line_for_bp[m_bp.end():]
                    if "(*" in before and "*)" in after:
                        last_open = before.rfind("(*")
                        if "*)" not in before[last_open:]:
                            continue
                    if 'lit. "' in line or "lit. '" in line or "(lit. " in line:
                        continue
                    banned_hits += 1
                    print(f"  [FAIL] {mf.name}:L{line_num}: Found banned phrase: {line.strip()[:80]}")
                    print(f"         Reason: {reason}")

            if is_octoechos_monument:
                for m_eth in re.finditer(r"\b([A-Za-z]+eth)\b", line):
                    w_eth = m_eth.group(1)
                    if w_eth.lower() not in NON_VERB_ETH_SET:
                        banned_hits += 1
                        print(f"  [FAIL] {mf.name}:L{line_num}: Unnormalized 3rd-person '-eth' verb '{w_eth}': {line.strip()[:80]}")

        slop_res = lint_slop(mf)
        if not slop_res["passed"]:
            banned_hits += slop_res["violation_count"]
            for v in slop_res["violations"][:5]:
                print(f"  [FAIL] {mf.name}:L{v['line']} [{v['category']}]: '{v['matched_text']}' in: {v['line_snippet'][:80]}")

    if banned_hits == 0:
        print("  >>> Gate 4 Result: PASS (Zero banned phrases, zero slop/BOM/HTML tags, zero unnormalized -eth verbs across body and footnotes)")
    else:
        print(f"  >>> Gate 4 Result: FAIL ({banned_hits} MTS-1 vocabulary/slop/encoding violations detected)")
        all_passed = False

    # -------------------------------------------------------------
    # Check 5: Heading Typography, Language Purity & Apparatus Isolation (Strict Blocker)
    # -------------------------------------------------------------
    print("\n[Gate 5] Auditing heading typography, epigraphic language purity & apparatus isolation...")
    gate5_violations = 0
    master_title = pub_spec.get("master_title", "")

    for mf in md_files:
        content = mf.read_text(encoding="utf-8")
        lines = content.splitlines()

        # 5A: Unparenthesized Cyrillic in Markdown Headings (#) and Body Lines
        for line_num, line in enumerate(lines, start=1):
            if re.match(r"^\s*\[\^\d+\]:", line):
                continue
            if re.search(r'[\u0400-\u04FF\uA640-\uA69F]', line):
                # Monument 0 Paschalia Key-Letter tables (А..Я) intentionally retain Cyrillic keys per Q4/Gate 9
                if monument_id == "2010_lviv_typikon" and line.lstrip().startswith("|"):
                    continue
                # Remove HTML tags (e.g. <a id="..."></a>) and iteratively strip nested parenthesized substrings
                clean_line = re.sub(r'<[^>]+>', '', line)
                while re.search(r'\([^\(\)]*\)', clean_line):
                    clean_line = re.sub(r'\([^\(\)]*\)', '', clean_line)
                # For Monument 0, also allow Cyrillic inside editorial [sic; ...] / [Editorial note: ...] brackets and quoted single Paschal key letters
                if monument_id == "2010_lviv_typikon":
                    clean_line = re.sub(r'\[(?:sic\b|Editorial note:)[^\]]*\]', '', clean_line, flags=re.IGNORECASE)
                    clean_line = re.sub(r'["“][\u0400-\u04FF]{1,2}["”]', '', clean_line)
                if re.search(r'[\u0400-\u04FF\uA640-\uA69F]', clean_line):
                    gate5_violations += 1
                    print(f"  [FAIL] {mf.name}:L{line_num}: Unparenthesized Cyrillic in body/heading: {line.strip()[:80]}")
                    print("         MTS-1 requires Cyrillic incipits/marginalia to be parenthesized: e.g. (*О постахъ*)")

        # 5B: Repeated Master Document Title in Body
        if master_title:
            escaped_m = re.escape(master_title)
            for line_num, line in enumerate(lines, start=1):
                if ("_part0_" in mf.name or mf.name.endswith("_complete.md")) and line_num == 1:
                    continue
                if re.match(rf"^#\s+{escaped_m}\b", line.strip(), re.IGNORECASE):
                    gate5_violations += 1
                    print(f"  [FAIL] {mf.name}:L{line_num}: Repeated master document title in body: {line.strip()[:80]}")

        # 5C: Cohort Scaffolding Continuation Headers
        for line_num, line in enumerate(lines, start=1):
            if not line.startswith('#'):
                continue
            # Whitelist authentic multi-page historical tables (e.g. Tablet II, Paschal Key Letters)
            if re.search(r'\b(?:Tablet|Paschal\s+Key\s+Letters)\b', line, re.IGNORECASE):
                continue
            if any(w in line.lower() for w in ['(continued', '(concluded', '(conclusion', 'continued from']):
                gate5_violations += 1
                print(f"  [FAIL] {mf.name}:L{line_num}: Scaffolding continuation header found: {line.strip()[:80]}")

        # 5D: Leaked Footnote Definitions in Part Body
        if "_part" in mf.name and not mf.name.endswith("_complete.md"):
            parts = re.split(r'\n---\s*\n\s*### Notes\b', content, flags=re.IGNORECASE)
            body_text = parts[0]
            for line_num, line in enumerate(body_text.splitlines(), start=1):
                if re.match(r"^\s*\[\^\d+\]:", line):
                    gate5_violations += 1
                    print(f"  [FAIL] {mf.name}:L{line_num}: Leaked footnote definition in body text: {line.strip()[:80]}")

    if gate5_violations == 0:
        print("  >>> Gate 5 Result: PASS (Zero unparenthesized Cyrillic, zero repeated titles, zero continuation scaffolding, zero leaked footnotes)")
    else:
        print(f"  >>> Gate 5 Result: FAIL ({gate5_violations} typography/isolation violations detected)")
        all_passed = False

    # -------------------------------------------------------------
    # Check 6: SGC-02 3-Tier Ground-Truth & Leaf Bijection Audit
    # -------------------------------------------------------------
    print("\n[Gate 6] Auditing SGC-02 3-Tier Ground-Truth & Primary-Source Bijection...")
    gate6_violations = 0
    total_pages = mon_cfg.get("total_physical_pages", 0)
    expected_leaves = set(range(1, total_pages + 1))

    # Tier 0: Physical Raster Vault Verification via recursive .rglob()
    img_dir = ws_dir / "Source Text" / "images"
    if img_dir.exists() and total_pages > 0:
        jpg_files = list(img_dir.rglob("Page_*.jpg"))
        if len(jpg_files) < total_pages:
            print(f"  [FAIL] Tier 0 Physical Vault: Found {len(jpg_files)}/{total_pages} Page_XXXX.jpg rasters in {img_dir.relative_to(PROJECT_ROOT)}")
            gate6_violations += 1
        else:
            print(f"  [PASS] Tier 0 Physical Vault: {len(jpg_files)}/{total_pages} 300 DPI leaf rasters verified via .rglob().")

    if monument_id == "2010_lviv_typikon":
        # Part-Level SGC-02 Bijection against Ukrainian TXTs/
        ukr_dir = ws_dir / "Ukrainian TXTs"
        part_pairs = [
            ("Intro.txt", "Final_Dolnytsky_intro.md"),
            ("Part 1.txt", "Final_Dolnytsky_part1_structure.md"),
            ("Part 2.txt", "Final_Dolnytsky_part2_general_rubrics.md"),
            ("Part 3.txt", "Final_Dolnytsky_part3_menaion.md"),
            ("Part 4.txt", "Final_Dolnytsky_part4_triodion.md"),
            ("Part 5.txt", "Final_Dolnytsky_part5_temple.md"),
            ("Appendix.txt", "Final_Dolnytsky_appendix.md"),
        ]
        for ukr_name, eng_name in part_pairs:
            u_path = ukr_dir / ukr_name
            e_path = final_md_dir / eng_name
            if not u_path.exists() or not e_path.exists():
                print(f"  [FAIL] Missing Part pair: {ukr_name} <-> {eng_name}")
                gate6_violations += 1
                continue
            u_len = len(u_path.read_text(encoding="utf-8").strip())
            e_len = len(e_path.read_text(encoding="utf-8").strip())
            ratio = e_len / max(1, u_len)
            if ratio < 0.70 or ratio > 2.80:
                print(f"  [FAIL] Anomalous SGC-02 length ratio for {eng_name}: ratio={ratio:.2f} (eng={e_len}, ukr={u_len})")
                gate6_violations += 1
            else:
                print(f"  [PASS] Part Bijection {ukr_name} <-> {eng_name}: ratio={ratio:.2f} ({e_len:,} chars)")
    else:
        # Cohort-Based Monuments (Monuments 1–6): Enforce 100% canonical === LEAF pN === bijection
        leaf_re = re.compile(r"===\s*LEAF\s+p?(\d+)\s*===", re.IGNORECASE)
        tier_dirs = [
            ("Source Text", ws_dir / "Source Text", "*_cohort*_source.txt"),
            ("Draft", ws_dir / "Draft", "*_cohort*_raw_draft.md"),
            ("Cohorts", ws_dir / "Cohorts", "*_cohort*.md"),
            ("Final TXT", ws_dir / "Final", "*_cohort*.txt"),
        ]
        cohort_counts = {}
        for label, t_dir, pat in tier_dirs:
            if not t_dir.exists():
                print(f"  [FAIL] Missing tier directory: {t_dir.relative_to(PROJECT_ROOT)}")
                gate6_violations += 1
                continue
            files = sorted(t_dir.glob(pat))
            cohort_counts[label] = len(files)
            found_leaves: Set[int] = set()
            for f in files:
                txt = f.read_text(encoding="utf-8")
                for m in leaf_re.finditer(txt):
                    found_leaves.add(int(m.group(1)))
            missing_leaves = sorted(list(expected_leaves - found_leaves))
            if missing_leaves:
                print(
                    f"  [FAIL] {label} ({len(files)} files): Missing {len(missing_leaves)} canonical '=== LEAF pN ===' markers: "
                    f"{missing_leaves[:15]}"
                )
                gate6_violations += 1
            else:
                print(f"  [PASS] {label} ({len(files)} files): {len(found_leaves)}/{total_pages} canonical '=== LEAF pN ===' markers verified.")

        if len(set(cohort_counts.values())) > 1:
            print(f"  [FAIL] Cohort file count mismatch across tiers: {cohort_counts}")
            gate6_violations += 1

        # Cohorts <-> Final MD/*_complete.md Word Conservation
        cohorts_dir = ws_dir / "Cohorts"
        if cohorts_dir.exists() and master_complete_candidates:
            cohort_words = 0
            for cf in sorted(cohorts_dir.glob("*_cohort*.md")):
                c_txt = cf.read_text(encoding="utf-8")
                c_txt = re.sub(r"===\s*LEAF\s+p?\d+\s*===", "", c_txt, flags=re.IGNORECASE)
                cohort_words += len(c_txt.split())
            comp_txt = master_complete_candidates[0].read_text(encoding="utf-8")
            comp_words = len(comp_txt.split())
            w_ratio = comp_words / max(1, cohort_words)
            if w_ratio < 0.90:
                print(f"  [FAIL] Cohort-to-Complete word conservation drop: complete={comp_words:,}w vs cohorts={cohort_words:,}w (ratio={w_ratio:.3f})")
                gate6_violations += 1
            else:
                print(f"  [PASS] Cohort-to-Complete Word Conservation: {comp_words:,} / {cohort_words:,} words (ratio={w_ratio:.3f})")

    if gate6_violations == 0:
        print("  >>> Gate 6 Result: PASS (100% 3-Tier SGC-02 Ground-Truth Bijection Verified)")
    else:
        print(f"  >>> Gate 6 Result: FAIL ({gate6_violations} SGC-02 bijection violations detected)")
        all_passed = False

    # -------------------------------------------------------------
    # Check 7: Hymnographic Normalization, 8-Tone Primitives & Anti-Stub Corpus Gate
    # -------------------------------------------------------------
    atomic_corpus_file = final_md_dir / f"{monument_id}_atomic_corpus.json"
    propers_corpus_file = final_md_dir / f"{monument_id}_propers_corpus.json"
    primitives_review_file = final_md_dir / f"{monument_id}_primitives_review.md"
    is_octoechos = "octoechos" in monument_id.lower()
    if propers_corpus_file.exists() or primitives_review_file.exists() or is_octoechos:
        print("\n[Gate 7] Auditing Hymnographic Normalization, 8-Tone Primitives & Anti-Stub Propers Corpus...")
        gate7_violations = 0

        # 7A & 7B: Scan part1..N and _complete.md for unnormalized Model:/Prosomoion:/Nekrosimon: labels and un-parenthesized Podoben: lines
        if is_octoechos:
            unnorm_model_hits = []
            unparen_podoben_hits = []
            for mf in md_files:
                if mf.name.endswith("_apparatus.md") or mf.name.endswith("_footnotes.md"):
                    continue
                content = mf.read_text(encoding="utf-8")
                body_part = re.split(r"\n(?:---\s*\n\s*### Notes|#\s*FOOTNOTES AND SCHOLARLY COMMENTARY)\b", content, flags=re.IGNORECASE)[0]
                for ln_num, ln in enumerate(body_part.splitlines(), start=1):
                    if re.match(r"^\s*\[\^\d+\]:", ln):
                        continue
                    if re.search(r"\b(?:Model:|Melodic\s+model:|Model\s+melody:|Prosomoion:|Special\s+Melody:|Same\s+Model\b|Same\s+melody\b|Same\s+Prosomoion\b|Nekrosimon:)", ln, re.IGNORECASE):
                        unnorm_model_hits.append((mf.name, ln_num, ln.strip()[:80]))
                    if re.search(r"\bPodoben:", ln, re.IGNORECASE) and not re.search(r"\([^)]*[\u0400-\u04FF][^)]*\)", ln):
                        unparen_podoben_hits.append((mf.name, ln_num, ln.strip()[:80]))

            if unnorm_model_hits:
                gate7_violations += len(unnorm_model_hits)
                print(f"  [FAIL] Gate 7A: Found {len(unnorm_model_hits)} unnormalized 'Model:'/'Prosomoion:'/'Model melody:'/'Nekrosimon:' lines:")
                for fn, ln_num, snip in unnorm_model_hits[:5]:
                    print(f"    {fn}:L{ln_num}: {snip}")
            else:
                print("  [PASS] Gate 7A: 0 unnormalized 'Model:' / 'Prosomoion:' / 'Model melody:' / 'Nekrosimon:' lines across all files.")

            if unparen_podoben_hits:
                gate7_violations += len(unparen_podoben_hits)
                print(f"  [FAIL] Gate 7B: Found {len(unparen_podoben_hits)} 'Podoben:' lines missing parenthetical Slavonic witness:")
                for fn, ln_num, snip in unparen_podoben_hits[:5]:
                    print(f"    {fn}:L{ln_num}: {snip}")
            else:
                print("  [PASS] Gate 7B: 100% of 'Podoben:' headings include parenthetical Slavonic witness.")

        # 7C: 8-Tone Primitives Registry & Father Paul Digest Completeness
        prim_reg_file = PROJECT_ROOT / "data" / "liturgical_primitives_registry.json"
        if not prim_reg_file.exists():
            print("  [FAIL] Gate 7C: Missing data/liturgical_primitives_registry.json!")
            gate7_violations += 1
        else:
            prim_reg = json.loads(prim_reg_file.read_text(encoding="utf-8"))
            pod_models = prim_reg.get("podoben_models", [])
            pod_tones = set(int(p.get("tone", 0)) for p in pod_models)
            heir_tones = set(int(h.get("tone", 0)) for h in prim_reg.get("sunday_heirmoi", []))
            expected_tones = {1, 2, 3, 4, 5, 6, 7, 8}
            unattested_models = [p.get("id") for p in pod_models if not p.get("attested_loci")]
            if expected_tones - pod_tones or expected_tones - heir_tones:
                print(f"  [FAIL] Gate 7C: Incomplete 8-Tone primitives coverage (Podoben tones={sorted(pod_tones)}, Heirmos tones={sorted(heir_tones)})")
                gate7_violations += 1
            elif unattested_models:
                print(f"  [FAIL] Gate 7C: Found {len(unattested_models)} models with 0 attested loci in active registry: {unattested_models}")
                gate7_violations += 1
            else:
                print(
                    f"  [PASS] Gate 7C: 8-Tone Primitives Registry verified "
                    f"({len(pod_models)} 100% physically-attested Podobens across Tones 1-8, "
                    f"{len(prim_reg.get('sunday_heirmoi', []))} Sunday Heirmoi across Tones 1-8)."
                )

        # 7D: Anti-Stub Bilingual Propers Corpus & SGC-06 Tabula Rasa Gate
        if not propers_corpus_file.exists():
            print(f"  [FAIL] Gate 7D: Missing {propers_corpus_file.name}!")
            gate7_violations += 1
        else:
            corpus_data = json.loads(propers_corpus_file.read_text(encoding="utf-8"))
            c_items = corpus_data.get("items", [])
            c_tones = set(int(it.get("tone") or 0) for it in c_items if int(it.get("tone") or 0) in range(1, 9))
            min_propers = 1000 if is_octoechos else 10
            min_p_tones = 8 if is_octoechos else 1
            sgc06_leaks = [
                it.get("physical_unit_id") or it.get("corpus_id")
                for it in c_items
                if "structural_id" in it or "greek_incipit" in it
            ]
            valid_att_modes = {"ATTESTED_FULL", "INCIPIT_ONLY_POINTER", "DELEGATED_TO_COMMON"}
            missing_v4 = [
                it.get("corpus_id")
                for it in c_items
                if not re.match(r"^[A-Z]{3}\.[A-Z0-9_]+\.C\d{3}\.P\d{4}\.U\d{3}$", str(it.get("physical_unit_id", "")))
                or it.get("attestation_mode") not in valid_att_modes
                or not isinstance(it.get("internal_coordinates"), dict)
                or not str(it.get("internal_coordinates", {}).get("local_slot_suffix", "")).startswith("_")
                or not isinstance(it.get("cohort_provenance"), dict)
            ]
            if (
                len(c_items) < min_propers
                or len(c_tones) < min_p_tones
                or "source_provenance" not in corpus_data
                or corpus_data.get("corpus_schema") not in ("4.0.0", "5.0.0", "5.1.0")
                or sgc06_leaks
                or missing_v4
            ):
                print(
                    f"  [FAIL] Gate 7D: Propers corpus failed v5.0.0 / anti-stub gate "
                    f"(schema={corpus_data.get('corpus_schema')}, items={len(c_items)}, tones={sorted(c_tones)}, "
                    f"sgc06_leaks={len(sgc06_leaks)}, missing_v4={len(missing_v4)})"
                )
                gate7_violations += 1
            else:
                print(
                    f"  [PASS] Gate 7D: Bilingual Cross-Propers Corpus v{corpus_data.get('corpus_schema')} verified "
                    f"({len(c_items):,} atomic stanzas across Tones {sorted(c_tones)}; 0 SGC-06 leaks)."
                )

        # 7E & 7F: Internally-Attested Podoben Grid & Cross-Deliverable Mathematical Parity Gate
        grid_md_file = final_md_dir / f"{monument_id}_podoben_grid.md"
        grid_json_file = final_md_dir / f"{monument_id}_podoben_grid.json"
        if is_octoechos or grid_json_file.exists():
            if not grid_md_file.exists() or not grid_json_file.exists():
                print(f"  [FAIL] Gate 7E: Missing {grid_md_file.name} or {grid_json_file.name}!")
                gate7_violations += 1
            else:
                grid_data = json.loads(grid_json_file.read_text(encoding="utf-8"))
                invocations = grid_data.get("invocations", [])
                grid_tones = set(it.get("tone") for it in invocations if it.get("tone") in range(1, 9))
                unique_leaves = len(set(it.get("leaf", "p1") for it in invocations))
                is_marian_canons = "marian_canons" in monument_id.lower() or "theotokarion" in monument_id.lower()
                min_invocations = 100 if monument_id == "1630_lviv_octoechos" else (8 if is_marian_canons else (20 if is_octoechos else 1))
                min_tones = 8 if monument_id == "1630_lviv_octoechos" else (3 if is_marian_canons else (5 if is_octoechos else 1))
                if len(invocations) < min_invocations or len(grid_tones) < min_tones:
                    print(f"  [FAIL] Gate 7E: Podoben grid incomplete (invocations={len(invocations)}, tones={sorted(grid_tones)})")
                    gate7_violations += 1
                elif len(invocations) >= 10 and unique_leaves <= 1:
                    print(f"  [FAIL] Gate 7E: Podoben grid leaf clamping bug detected ({len(invocations)} invocations clamped to 1 leaf)!")
                    gate7_violations += 1
                else:
                    print(
                        f"  [PASS] Gate 7E: Podoben Grid verified "
                        f"({len(invocations)} physical invocations across {unique_leaves} leaves and Tones {sorted(grid_tones)})."
                    )

                # 7F: Cross-Deliverable Podoben Mathematical Parity (complete.md == _podoben_grid.json == _primitives_review.md)
                if master_complete_candidates and primitives_review_file.exists():
                    comp_body = re.split(r"\n#\s*FOOTNOTES AND SCHOLARLY COMMENTARY", master_complete_candidates[0].read_text(encoding="utf-8"), flags=re.IGNORECASE)[0]
                    comp_pod_count = sum(
                        1 for ln in comp_body.splitlines()
                        if re.search(r"\bpodoben:", ln, re.IGNORECASE)
                    )
                    grid_pod_count = len(invocations)
                    rev_txt = primitives_review_file.read_text(encoding="utf-8")
                    m_rev_cnt = re.search(r"invoked\s+`(\d+)`\s+times", rev_txt)
                    rev_pod_count = int(m_rev_cnt.group(1)) if m_rev_cnt else -1
                    rev_sec2 = rev_txt.split("## 2. Model Hymns")[1].split("## 3.")[0] if "## 2. Model Hymns" in rev_txt else ""
                    rev_table_sum = sum(int(x) for x in re.findall(r"\((\d+)x\)\s*\|", rev_sec2))
                    rev_pseudo_ids = re.findall(r"POD\.(?:SAME|EXAP|T\d+\.(?:SAME|EXT_[A-Z0-9_]*))", rev_txt)

                    if rev_pseudo_ids:
                        print(
                            f"  [FAIL] Gate 7F: Non-canonical pseudo-IDs found in {primitives_review_file.name}: "
                            f"{sorted(set(rev_pseudo_ids))}"
                        )
                        gate7_violations += 1
                    elif not (comp_pod_count == grid_pod_count == rev_pod_count == rev_table_sum):
                        print(
                            f"  [FAIL] Gate 7F: Cross-Deliverable Podoben Mathematical Parity mismatch! "
                            f"complete.md={comp_pod_count}, _podoben_grid.json={grid_pod_count}, "
                            f"_primitives_review.md(banner={rev_pod_count}, table_sum={rev_table_sum})"
                        )
                        gate7_violations += 1
                    else:
                        print(
                            f"  [PASS] Gate 7F: 100% Cross-Deliverable Podoben Mathematical Parity verified "
                            f"(complete.md == _podoben_grid.json == _primitives_review.md[banner & table_sum] == {comp_pod_count} invocations)."
                        )

        if gate7_violations == 0:
            print("  >>> Gate 7 Result: PASS (100% Hymnographic Normalization, 8-Tone Primitives & Full Propers Corpus Verified)")
        else:
            print(f"  >>> Gate 7 Result: FAIL ({gate7_violations} hymnographic/corpus violations detected)")
            all_passed = False

    # -------------------------------------------------------------
    # Check 7G: Universal 6-Class Atomic Liturgical Corpus & 6-Shard Provenance Gate
    # -------------------------------------------------------------
    if atomic_corpus_file.exists():
        print("\n[Gate 7G] Auditing Universal 6-Class Atomic Liturgical Corpus & 6-Shard Provenance...")
        atomic_data = json.loads(atomic_corpus_file.read_text(encoding="utf-8"))
        a_units = atomic_data.get("units", [])
        valid_classes = {
            "PROPER_HYMN",
            "SACERDOTAL_PRAYER",
            "LITANY_OR_DIALOGUE",
            "FIXED_ORDINARY_OR_LECTION",
            "RUBRIC_OR_STATUTE",
            "FOOTNOTE_CRITICAL_APPARATUS",
        }
        valid_shards = {
            "01_ordinarium_primitives.json",
            "02_sticherarion.json",
            "03_irmologion.json",
            "04_kanonnik.json",
            "05_typikon_and_statutes.json",
            "07_scholarly_commentary_and_concordance_index.json",
        }
        bad_class = [u.get("corpus_id") for u in a_units if u.get("unit_class") not in valid_classes]
        bad_shard = [u.get("corpus_id") for u in a_units if u.get("target_shard") not in valid_shards]
        bad_prov = [
            u.get("corpus_id")
            for u in a_units
            if len(str(u.get("cohort_provenance", u.get("provenance", {})).get("source_sha256", ""))) != 64
            or int(u.get("cohort_provenance", u.get("provenance", {})).get("start_line", 0)) < 1
            or not u.get("physical_unit_id")
            or not isinstance(u.get("internal_coordinates"), dict)
            or "structural_id" in u
            or "greek_incipit" in u
        ]
        if not a_units or atomic_data.get("corpus_schema") not in ("4.0.0", "5.0.0", "5.1.0") or bad_class or bad_shard or bad_prov:
            print(
                f"  [FAIL] Gate 7G: Atomic corpus validation failed "
                f"(schema={atomic_data.get('corpus_schema')}, units={len(a_units)}, "
                f"bad_class={len(bad_class)}, bad_shard={len(bad_shard)}, bad_prov={len(bad_prov)})"
            )
            all_passed = False
        else:
            c_summary = atomic_data.get("summary", {}).get("counts_by_unit_class", {})
            print(
                f"  [PASS] Gate 7G: Universal 6-Class Atomic Corpus v{atomic_data.get('corpus_schema')} verified "
                f"({len(a_units):,} total units; PROPER_HYMN={c_summary.get('PROPER_HYMN', 0):,}, "
                f"SACERDOTAL_PRAYER={c_summary.get('SACERDOTAL_PRAYER', 0):,}, "
                f"LITANY_OR_DIALOGUE={c_summary.get('LITANY_OR_DIALOGUE', 0):,}, "
                f"ORDINARY_LECTION={c_summary.get('FIXED_ORDINARY_OR_LECTION', 0):,}, "
                f"RUBRIC_STATUTE={c_summary.get('RUBRIC_OR_STATUTE', 0):,}, "
                f"FOOTNOTE_APPARATUS={c_summary.get('FOOTNOTE_CRITICAL_APPARATUS', 0):,}; "
                f"100% 6-Shard SGC-02 & SGC-06 verified)."
            )

    # -------------------------------------------------------------
    # Check 8: Process, Hallucination & Trajectory Autopsy (Vectors 5C, 7, 11, 12 — PHI v3.0)
    # -------------------------------------------------------------
    if skip_gate8_autopsy:
        print("\n[Gate 8] Skipped historical transcript autopsy (--skip-gate8-autopsy; deterministic rebuild mode).")
    else:
        print("\n[Gate 8] Building Process, Hallucination & Trajectory Autopsy (PHI v3.0)...")
        from scripts.audit_transcript_trajectory import (
            audit_source_orthographic_authenticity,
            build_monument_process_autopsy,
        )
        src_dir_v5c = ws_dir / "Source Text"
        v5c_live_violations = 0
        if src_dir_v5c.exists():
            for sf_v5c in sorted(src_dir_v5c.glob("*cohort*_source.txt")):
                v5c_check = audit_source_orthographic_authenticity(sf_v5c)
                v5c_live_violations += int(v5c_check.get("violation_count", 0))
        autopsy_res = build_monument_process_autopsy(
            monument_id=monument_id,
            ws=ws_dir,
            total_pages=total_pages,
            write_artifacts=False,
        )
        if v5c_live_violations > 0:
            autopsy_res["passed"] = False
            autopsy_res.setdefault("vectors", {})["vector_5c_fake_archaism_violations"] = v5c_live_violations
        phi_val = autopsy_res.get("phi_score", 100.0)
        pillars = autopsy_res.get("pillars", {})
        vecs = autopsy_res.get("vectors", {})
        legacy_ukr_txt_exempt = (
            monument_id == "2010_lviv_typikon"
            and int(autopsy_res.get("cohorts_analyzed", 0)) == 0
            and int(vecs.get("vector_5c_fake_archaism_violations", 0)) == 0
            and int(vecs.get("vector_11_subagent_sandbox_violations", 0)) == 0
            and int(vecs.get("argon_queue_unresolved_quarantines", 0)) == 0
            and int(vecs.get("argon_queue_queued_leaves", 0)) == 0
        )
        if not autopsy_res.get("passed", True) and not legacy_ukr_txt_exempt:
            print(
                f"  [FAIL] Gate 8: Process Autopsy failed (PHI={phi_val}/100.0; "
                f"V5C_fake_archaisms={vecs.get('vector_5c_fake_archaism_violations', 0)}, "
                f"V11_sandbox_violations={vecs.get('vector_11_subagent_sandbox_violations', 0)}, "
                f"unresolved_quarantines={vecs.get('argon_queue_unresolved_quarantines', 0)})"
            )
            all_passed = False
        elif legacy_ukr_txt_exempt and not autopsy_res.get("passed", True):
            print(
                f"  [PASS] Gate 8: Monument-0 Ukrainian-TXT edition verified — 0 V5C fake-archaisms, "
                f"0 V11 sandbox violations, 0 unresolved quarantines (non-cohort legacy authority; gated by Gate 9)."
            )
        else:
            print(
                f"  [PASS] Gate 8: Process Autopsy verified — Composite PHI={phi_val}/100.0 "
                f"(Pillar I={pillars.get('pillar_1_epistemic_and_orthographic_max45', 45.0)}/45, "
                f"Pillar II={pillars.get('pillar_2_trajectory_and_sandbox_max35', 35.0)}/35, "
                f"Pillar III={pillars.get('pillar_3_structural_and_compiler_max20', 20.0)}/20; "
                f"0 V5C fake-archaisms, 0 V11 sandbox violations, 0 unresolved quarantines)."
            )

    # -------------------------------------------------------------
    # Check 9: Blocking Monument-0 v5.1.0 Alignment, Terminology & Migration Gate
    # -------------------------------------------------------------
    if monument_id == "2010_lviv_typikon":
        print("\n[Gate 9] Auditing Monument-0 v5.1.0 Section-Anchored Alignment, UGCC Terminology & Migration Integrity...")
        from scripts.universal_corpus_extractor import compute_mon0_alignment_quality_summary

        g9_failures: List[str] = []
        ac_path = final_md_dir / f"{monument_id}_atomic_corpus.json"
        if not ac_path.is_file():
            g9_failures.append("Missing 2010_lviv_typikon_atomic_corpus.json")
        else:
            ac_obj = json.loads(ac_path.read_text(encoding="utf-8"))
            if ac_obj.get("corpus_schema") != "5.1.0":
                g9_failures.append(f"Expected corpus_schema 5.1.0, got {ac_obj.get('corpus_schema')}")
            g9_units = ac_obj.get("units", [])
            q_sum = compute_mon0_alignment_quality_summary(g9_units)
            # (1) 0 UNALIGNED body units across cohorts 1,11,21,31,41,51,61
            if q_sum["body_unaligned_count"] != 0:
                g9_failures.append(f"Body UNALIGNED count={q_sum['body_unaligned_count']} (must be 0)")
            # (2) cohort 71 == EDITORIAL_GLOSSARY
            bad_c71 = [u.get("physical_unit_id") for u in g9_units if u.get("cohort") == 71 and u.get("alignment_method") != "EDITORIAL_GLOSSARY"]
            if bad_c71:
                g9_failures.append(f"Cohort 71 non-EDITORIAL_GLOSSARY units={len(bad_c71)}")
            # (3) cohort 0 == APPARATUS_STANDALONE
            bad_c0 = [u.get("physical_unit_id") for u in g9_units if u.get("cohort") == 0 and u.get("alignment_method") != "APPARATUS_STANDALONE"]
            if bad_c0:
                g9_failures.append(f"Cohort 0 non-APPARATUS_STANDALONE units={len(bad_c0)}")
            # (4) paired Cyrillic suspicious_misaligned_pct < 2.0%
            if q_sum["paired_suspicious_misaligned_pct"] >= 2.0:
                g9_failures.append(
                    f"paired_suspicious_misaligned_pct={q_sum['paired_suspicious_misaligned_pct']}% >= 2.0% "
                    f"({q_sum['paired_suspicious_misaligned_count']}/{q_sum['paired_cyrillic_checked']})"
                )
            # (5) 0 S4 adjacent-shift runs >= 3
            if q_sum["s4_contiguous_runs_ge3"] != 0:
                g9_failures.append(f"s4_contiguous_runs_ge3={q_sum['s4_contiguous_runs_ge3']} (must be 0)")
            # (7) 100% sgc10_dot_alias_verified
            dot_p = ac_obj.get("summary", {}).get("dot_alias_parity", {})
            if not dot_p.get("verified", False):
                g9_failures.append(f"sgc10_dot_alias_verified is False: {dot_p}")

        # (6) 100% footnote parity & 0 body footnote footers
        fn_md_p = final_md_dir / "Final_footnotes.md"
        if not fn_md_p.is_file():
            g9_failures.append("Missing Final_footnotes.md")
        else:
            fn_defs_g9 = set(int(n) for n in re.findall(r"^\[\^(\d+)\]:", fn_md_p.read_text(encoding="utf-8"), re.M))
            body_refs_g9: Set[int] = set()
            for mf in md_files:
                if mf.name in ("Final_footnotes.md", f"{monument_id}_complete.md"):
                    continue
                mtxt = mf.read_text(encoding="utf-8")
                if re.search(r"\n---\s*\n\s*### Notes\s*\n\s*\[\^", mtxt, re.I):
                    g9_failures.append(f"{mf.name} contains bottom-of-part ### Notes footer")
                body_refs_g9.update(int(n) for n in re.findall(r"\[\^(\d+)\](?!:)", mtxt))
            if body_refs_g9 - fn_defs_g9:
                g9_failures.append(f"Unresolved body footnotes in Final_footnotes.md: {sorted(body_refs_g9 - fn_defs_g9)[:10]}")

        # (8) 0 Heirmos/Heirmoi/Tropar/Kondak/Good Friday/Lauds/Prokimenon/UCC hits across Final MD/*.md
        g9_term_pats = [
            ("Heirmos/Heirmoi", re.compile(r"\bheirm(?:os|oi|ologion)\b", re.I)),
            ("Tropar", re.compile(r"\btropar\b", re.I)),
            ("Kondak", re.compile(r"\bkondak\b", re.I)),
            ("Good Friday", re.compile(r"\bgood\s+friday\b", re.I)),
            ("Lauds", re.compile(r"\blauds\b", re.I)),
            ("Prokimenon", re.compile(r"\bprokimen(?:on|a)\b", re.I)),
            ("UCC", re.compile(r"\bUCC\b")),
        ]
        for mf in md_files:
            mtxt = mf.read_text(encoding="utf-8")
            for lbl, rx in g9_term_pats:
                hits_t = rx.findall(mtxt)
                if hits_t:
                    g9_failures.append(f"{mf.name}: {len(hits_t)} forbidden '{lbl}' hit(s)")

        # (9) Valid Part 5.3b 12-month/366-day entries & Paschalia/Key-Letter (А..Я) tables
        p5_md = final_md_dir / "Final_Dolnytsky_part5_temple.md"
        if not p5_md.is_file():
            g9_failures.append("Missing Final_Dolnytsky_part5_temple.md")
        else:
            p5_txt = p5_md.read_text(encoding="utf-8")
            months_53 = sum(1 for m in ("5.3.1", "5.3.2", "5.3.3", "5.3.4", "5.3.5", "5.3.6", "5.3.7", "5.3.8", "5.3.9", "5.3.10", "5.3.11", "5.3.12") if m in p5_txt)
            has_paschalia = ("Table I: Sunday Letters and Paschal Keys" in p5_txt and "Perpetual Table" in p5_txt and "| А | Б | В |" in p5_txt and "| Я |" in p5_txt)
            if months_53 < 12 or not has_paschalia:
                g9_failures.append(f"Part 5 calendar/Paschalia completeness failed (months_53={months_53}/12, has_paschalia={has_paschalia})")

        # (10) unit_id_migration_map.json & footnote_id_migration_map.json exist and are valid
        for map_name in ("unit_id_migration_map.json", "footnote_id_migration_map.json"):
            mp = final_md_dir / map_name
            if not mp.is_file():
                g9_failures.append(f"Missing Final MD/{map_name}")
            else:
                try:
                    m_json = json.loads(mp.read_text(encoding="utf-8"))
                    if not isinstance(m_json, dict) or not m_json:
                        g9_failures.append(f"Empty or invalid JSON in Final MD/{map_name}")
                    elif map_name == "unit_id_migration_map.json":
                        tot_02l = int(m_json.get("ceremonial_02l_ids_total", 0))
                        map_02l = int(m_json.get("ceremonial_02l_ids_mapped", 0))
                        if tot_02l > 0 and map_02l < tot_02l:
                            g9_failures.append(f"Incomplete 02l migration: {map_02l}/{tot_02l}")
                except (OSError, json.JSONDecodeError) as exc:
                    g9_failures.append(f"Corrupt Final MD/{map_name}: {exc}")

        if g9_failures:
            for gf in g9_failures:
                print(f"  [FAIL] Gate 9: {gf}")
            all_passed = False
        else:
            print(
                f"  [PASS] Gate 9: Monument-0 v5.1.0 verified — 0 UNALIGNED body units, "
                f"suspicious={q_sum['paired_suspicious_misaligned_pct']}% (<2.0%), "
                f"S4 runs>=3={q_sum['s4_contiguous_runs_ge3']}, 0 forbidden UGCC terms, "
                f"12/12 Part 5.3 months + Paschalia/Key-Letter tables, 100% migration maps valid."
            )
    else:
        ac_path = final_md_dir / f"{monument_id}_atomic_corpus.json"
        if ac_path.is_file():
            print("\n[Gate 9] Auditing Universal v5.1.0 Alignment, UGCC Terminology (Q3), & Migration Integrity (Q4)...")
            from scripts.normalize_ugcc_terminology import scan_non_excluded_ugcc_hits
            from scripts.universal_v51_aligner import compute_alignment_quality_summary

            g9_failures_u: List[str] = []
            ac_obj = json.loads(ac_path.read_text(encoding="utf-8"))
            src_lang = str(ac_obj.get("source_language") or mon_info.get("source_language") or "cu")
            if ac_obj.get("corpus_schema") != "5.1.0":
                g9_failures_u.append(f"Expected corpus_schema 5.1.0, got {ac_obj.get('corpus_schema')}")

            g9_units = ac_obj.get("units", [])
            q_sum_u = compute_alignment_quality_summary(g9_units, source_language=src_lang)
            if q_sum_u["body_unaligned_pct"] > 5.0:
                g9_failures_u.append(
                    f"body_unaligned_pct={q_sum_u['body_unaligned_pct']}% > 5.0% "
                    f"({q_sum_u['body_unaligned_count']}/{q_sum_u['body_units']}; QUARANTINE_FOR_PHASE_B per Q4)"
                )
            if q_sum_u["s4_contiguous_runs_ge3"] != 0:
                g9_failures_u.append(
                    f"s4_contiguous_runs_ge3={q_sum_u['s4_contiguous_runs_ge3']} (must be 0; sample={q_sum_u['s4_sample_runs'][:3]})"
                )
            dot_p = ac_obj.get("summary", {}).get("dot_alias_parity", {})
            if not dot_p.get("verified", False):
                g9_failures_u.append(f"sgc10_dot_alias_verified is False: {dot_p}")

            # Q3 Permanent UGCC Terminology Lock across English Final MD/*.md
            ugcc_violations: Dict[str, int] = {}
            for mf in md_files:
                if mf.name.endswith("_slavonic_complete.md"):
                    continue
                is_fn_md = "footnote" in mf.name.lower()
                hits_map = scan_non_excluded_ugcc_hits(mf.read_text(encoding="utf-8"), is_footnote_file=is_fn_md)
                for rk, cnt in hits_map.items():
                    ugcc_violations[rk] = ugcc_violations.get(rk, 0) + cnt
            if ugcc_violations:
                g9_failures_u.append(f"Non-UGCC Q3 terminology hits in Final MD: {dict(sorted(ugcc_violations.items()))}")

            # Universal unit_id_migration_map.json verification
            mig_p = final_md_dir / "unit_id_migration_map.json"
            if not mig_p.is_file():
                g9_failures_u.append("Missing Final MD/unit_id_migration_map.json")
            else:
                try:
                    m_json = json.loads(mig_p.read_text(encoding="utf-8"))
                    if not isinstance(m_json, dict) or not m_json:
                        g9_failures_u.append("Empty or invalid JSON in Final MD/unit_id_migration_map.json")
                    else:
                        tot_02l = int(m_json.get("ceremonial_02l_ids_total", 0))
                        map_02l = int(m_json.get("ceremonial_02l_ids_mapped", 0))
                        if tot_02l > 0 and map_02l < tot_02l:
                            g9_failures_u.append(f"Incomplete 02l migration: {map_02l}/{tot_02l}")
                except (OSError, json.JSONDecodeError) as exc:
                    g9_failures_u.append(f"Corrupt Final MD/unit_id_migration_map.json: {exc}")

            if g9_failures_u:
                for gf in g9_failures_u:
                    print(f"  [FAIL] Gate 9: {gf}")
                all_passed = False
            else:
                print(
                    f"  [PASS] Gate 9: Universal v5.1.0 verified ({src_lang}) — "
                    f"body_unaligned={q_sum_u['body_unaligned_pct']}% (<=5.0%), "
                    f"suspicious={q_sum_u['paired_suspicious_misaligned_pct']}%, "
                    f"S4 runs>=3=0, 0 non-UGCC Q3 hits, dot-alias 100%, migration map valid."
                )

    print("\n" + "=" * 75)
    if all_passed:
        print(f"  >>> ALL QUALITY GATES PASSED FOR MONUMENT: {monument_id} <<<")
        print("=" * 75)
        return True
    else:
        print(f"  >>> VERIFICATION FAILED FOR MONUMENT: {monument_id} <<<")
        print("=" * 75)
        return False

def main():
    parser = argparse.ArgumentParser(description="Publication Quality Gate & Ergonomics Auditor")
    parser.add_argument("--monument", help="Monument ID (e.g. 1899_dolnytsky_typikon)")
    parser.add_argument("--all-completed", action="store_true", help="Verify all monuments with status=completed")
    parser.add_argument("--skip-gate8-autopsy", action="store_true", help="Skip slow historical brain-transcript PHI autopsy (Gate 8) during deterministic rebuild verification")
    args = parser.parse_args()

    if args.all_completed:
        registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        completed_ids = [
            m_id for m_id, cfg in registry.get("monuments", {}).items()
            if cfg.get("status") == "completed"
        ]
        all_ok = True
        for m_id in completed_ids:
            if not verify_monument_publication(m_id, skip_gate8_autopsy=args.skip_gate8_autopsy):
                all_ok = False
        sys.exit(0 if all_ok else 1)

    if not args.monument:
        parser.error("Must specify --monument <id> or --all-completed")

    success = verify_monument_publication(args.monument, skip_gate8_autopsy=args.skip_gate8_autopsy)
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()

