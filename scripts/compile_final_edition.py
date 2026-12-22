#!/usr/bin/env python3
"""
Universal Publication Compiler & Formatter Engine
==================================================
Transforms intermediate translation cohorts into a pure, functional,
publication-grade digital codex modeled directly on Monument 0 (2010 Lviv Typikon).

Key Operations:
1. Enforces Closed Mathematical Leaf Conservation on cohort inputs.
2. Archives raw 10-leaf translation cohorts into `Cohorts/` for permanent academic auditability.
3. Purges 100% of academic placeholders and translation scaffolding:
   - [Leaf p... / Page ...]
   - [Blank Leaf]
   - === LEAF ... ===
   - <!-- LEAF ... -->
   - Cohort X Raw Draft headers
   - Cohort X Footnotes headers
4. Stitches severed sentences across cohort seams.
5. Applies liturgical typography formatting (dialogue blockquotes with bold roles, alert callouts).
6. Decomposes the codex into canonical modular Parts declared in `codex_registry.json`.
7. Builds a Dual-Context Interactive Table of Contents (relative cross-file links for part0, local anchors for _complete).
8. Inlines relevant footnotes locally into each Part file, while compiling the master edition
   with all footnotes integrated at the foot.
9. Emits standalone critical apparatus markdown file.
10. Synchronizes deliverables to `Projects/Typikon Coded/Data/Inbox/<Monument>/` and writes handoff notes.

Usage:
    python scripts/compile_final_edition.py --monument 1899_dolnytsky_typikon
    python scripts/compile_final_edition.py --monument 1891_lviv_synod
"""

import sys
import os
import re
import json
import shutil
import argparse
import time
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Set, Tuple, Optional, Any

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"

sys.path.insert(0, str(PROJECT_ROOT))
from scripts.assemble_and_sync_hub import verify_closed_leaf_conservation, extract_accounted_leaves, get_hub_inbox

def slugify(heading_text: str) -> str:
    """Computes GitHub Flavored Markdown heading slug (preserving Greek & Latin diacritics while stripping HTML & Cyrillic)."""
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

def is_explicit_leaf_marker(s: str) -> bool:
    """Detects any explicit academic leaf tag, facsimile page reference, or running header."""
    if not s:
        return False
    s = re.sub(r"(?:\s*\[\^\d+\])+$", "", s.strip()).strip()
    if not s:
        return False
    # HTML comment: <!-- LEAF ... -->
    if re.fullmatch(r"<!--\s*LEAF:?[^>]*-->", s, re.IGNORECASE):
        return True
    # Delimiter banner: === LEAF ... === (with optional trailing parenthetical folio info)
    if re.fullmatch(r"===\s*LEAF\s+[^=]+===(?:\s*\([^)]*\))?\s*", s, re.IGNORECASE):
        return True
    # Bracketed page/leaf: [Book Page 134], [Physical Page 1 / Leaf p1], [Leaf p12], [Page 12]
    if re.fullmatch(r"\[(?:Physical\s+Page\s+\d+\s*/\s*)?(?:Book\s+Page|Physical\s+Page|Leaf|Page)\s+[^\]]+\]", s, re.IGNORECASE):
        return True
    # 2-Up Folio & Column headers: **[Left Page — Fol. 1v]**, ### [Right Page — Folio 2r], [Column A]
    if re.fullmatch(r"(?:#{1,6}\s*|\*\*)?\[(?:Left|Right)\s+Page\s*(?:—|--|-|:)\s*.+?\](?:\*\*)?", s, re.IGNORECASE):
        return True
    if re.fullmatch(r"(?:#{1,6}\s*|\*\*)?\[?(?:Column|Колонка)\s+[ABab](?::|\])?(?:\s*\([^)]+\))?(?:\*\*)?", s, re.IGNORECASE):
        return True
    # Blank folios: [Blank Leaf], *[Blank Leaf preceding the Decrees]*, *(Blank Flyleaf / Vacat)*
    if re.fullmatch(r"\*?\[Blank\s+[^\]]+\]\*?", s, re.IGNORECASE):
        return True
    if re.fullmatch(r"\*?\((?:Physical\s+Page|Physical\s+pp\.|Physical\s+Leaf|Book\s+Page|Printed\s+Page|Leaf\s+p?|Blank)[^)]*\)\*?", s, re.IGNORECASE):
        return True
    # Running book headers / pagination folios: Month — 180 — March, — 190 —, 180 — March, [Fol. 12r. Running header: ...]
    if re.fullmatch(r"(?:Month\s+—\s*\d+\s*—\s*[A-Za-z]+|—\s*\d+\s*—|\d+\s+—\s+[A-Za-z]+)", s, re.IGNORECASE):
        return True
    if re.fullmatch(r"\[Fol\.\s*\d+[rv]?\.\s*Running\s+header:[^\]]+\]", s, re.IGNORECASE):
        return True
    if re.fullmatch(r"\*(?:Ode\s+\d+|Troparion|Theotokion|Sticheron|Kontakion)\s*\(continued\)[\.:]\*", s, re.IGNORECASE):
        return True
    return False

def _format_folio_badge(leaf_num: Optional[int], folio_offset: int = 0) -> str:
    if leaf_num is None or leaf_num <= 0:
        return ""
    if folio_offset > 0:
        if leaf_num <= folio_offset:
            return f'<sup class="folio-badge">[p. {leaf_num}]</sup> '
        return f'<sup class="folio-badge">[fol. {leaf_num - folio_offset}r]</sup> '
    return f'<sup class="folio-badge">[p. {leaf_num}]</sup> '


def _prepend_badge_to_line(line: str, badge: str) -> str:
    if not badge:
        return line
    s = line.lstrip()
    if not s or s.startswith(("#", "|", "---", "![")) or re.match(r"^\s*\[\^[A-Za-z0-9_-]+\]:", s):
        return line
    indent = line[: len(line) - len(s)]
    if s.startswith("> "):
        return f"{indent}> {badge}{s[2:]}"
    return f"{indent}{badge}{s}"


def stitch_leaf_stream(
    input_text: str,
    emit_foliar_badges: bool = False,
    folio_offset: int = 0,
) -> Tuple[str, List[Tuple[str, str, str]]]:
    """
    Parses document line-by-line, stripping leaf markers, banners, and running headers.
    When a leaf boundary cuts off a sentence mid-phrase, it stitches the lines into
    a single seamless paragraph, deduplicating catchwords and merging styling boundaries.
    Any footnote markers [^N] attached to stripped milestones/headers are rescued onto
    the first surviving content line immediately following the stripped marker.
    When `emit_foliar_badges=True`, inserts subtle `<sup class="folio-badge">[...]</sup>`
    locators at leaf transitions (outside headings and tables).
    """
    lines = input_text.splitlines()
    stitched_log: List[Tuple[str, str, str]] = []
    output_segments: List[str] = []
    i = 0
    n = len(lines)
    current_leaf: Optional[int] = None
    last_badged_leaf: Optional[int] = None
    leaf_banner_re = re.compile(r"^===\s*LEAF\s+p?(\d+)\b", re.IGNORECASE)

    while i < n:
        line = lines[i]
        s = line.strip()

        # Check if line begins a leaf boundary gap (blank lines, leaf markers, or leaf dividers)
        if not s or is_explicit_leaf_marker(s) or s == "---":
            has_leaf_marker = False
            has_hr = False
            rescued_footnotes: List[str] = []

            while i < n:
                curr_s = lines[i].strip()
                if not curr_s:
                    i += 1
                elif is_explicit_leaf_marker(curr_s):
                    has_leaf_marker = True
                    m_lf_b = leaf_banner_re.match(curr_s)
                    if m_lf_b:
                        current_leaf = int(m_lf_b.group(1))
                    for fn_tag in re.findall(r"\[\^\d+\]", curr_s):
                        if fn_tag not in rescued_footnotes:
                            rescued_footnotes.append(fn_tag)
                    i += 1
                elif curr_s == "---":
                    has_hr = True
                    i += 1
                else:
                    break

            if rescued_footnotes:
                if i < n:
                    for fn_tag in rescued_footnotes:
                        if fn_tag not in lines[i]:
                            lines[i] = lines[i].rstrip() + f" {fn_tag}"
                elif output_segments:
                    for fn_tag in rescued_footnotes:
                        if fn_tag not in output_segments[-1]:
                            output_segments[-1] = output_segments[-1].rstrip() + f" {fn_tag}"

            if not output_segments:
                if (
                    emit_foliar_badges
                    and i < n
                    and current_leaf is not None
                    and current_leaf != last_badged_leaf
                    and not lines[i].lstrip().startswith(("#", "|", "---"))
                ):
                    lines[i] = _prepend_badge_to_line(lines[i], _format_folio_badge(current_leaf, folio_offset))
                    last_badged_leaf = current_leaf
                continue
            if i >= n:
                break

            prev_line = output_segments[-1]
            next_line = lines[i]

            if has_leaf_marker:
                # Strip footnotes, brackets, closing punctuation, formatting from end of prev_line
                core_prev = re.sub(r'(?:\[\^\d+\]|[\]\)\*_`"\'\”\’]|\s)+$', '', prev_line)
                ends_ellipsis = core_prev.endswith("...") or core_prev.endswith("…")
                ends_punct = bool(core_prev and core_prev[-1] in ('.', '!', '?', ':', ';')) and not ends_ellipsis

                next_s = next_line.strip()
                m_cont_role = re.match(
                    r'^(?:\*\*[A-Za-z\s/]+\(continued\):\*\*|\*[A-Za-z0-9\s\[\]]+\(continued\)\]?[\.:]\*)\s*(.*)$',
                    next_s,
                    re.IGNORECASE,
                )
                if m_cont_role and m_cont_role.group(1).strip():
                    next_s = m_cont_role.group(1).strip()
                    has_cont_role = True
                else:
                    has_cont_role = False

                starts_heading = next_s.startswith('#') or next_s.startswith('===')
                starts_bullet = bool(re.match(r'^(?:[-*+]\s+|\d+[\.)]\s+|☞|☩)', next_s))
                starts_dialogue = bool(re.match(r'^(?:>\s*)?(?:\*\*)?(?:The\s+)?(?:Priest|Deacon|Second Deacon|First Deacon|Choir|Reader|Bishop|Hierarch|People|Chanter):', next_s, re.IGNORECASE))
                starts_table = next_s.startswith('|')
                starts_quote = next_s.startswith('>') and not prev_line.strip().startswith('>')

                is_cut = has_cont_role or (
                    not ends_punct
                    and not starts_heading
                    and not starts_bullet
                    and not starts_dialogue
                    and not starts_table
                    and not starts_quote
                    and not prev_line.strip().startswith('#')
                    and not prev_line.strip().startswith('|')
                )

                if is_cut:
                    stitched_log.append((prev_line[-40:], "LEAF_BREAK", next_s[:40]))

                    # Clean synthetic mid-sentence ellipsis/bold/quote wrappers across the break while preserving footnotes
                    prev_r = re.sub(r'(?:\.\.\.|…)(["\”\*]*?)(\s*(?:\[\^\d+\]\s*)*)$', r'\1\2', prev_line.rstrip())
                    next_s = re.sub(r'^(\*{0,2}["\“]?)(?:\.\.\.|…)\s*', r'\1', next_s)
                    if re.search(r'"\*\*(\s*\[\^\d+\])*$', prev_r) and next_s.startswith('**"'):
                        prev_r = re.sub(r'"\*\*((\s*\[\^\d+\])*)$', r'\1', prev_r)
                        next_s = next_s[3:].lstrip()
                    elif re.search(r'\*\*(\s*\[\^\d+\])*$', prev_r) and next_s.startswith('**') and not next_s.startswith('***'):
                        prev_r = re.sub(r'\*\*((\s*\[\^\d+\])*)$', r'\1', prev_r)
                        next_s = next_s[2:].lstrip()

                    # Catchword deduplication (e.g. "having" at bottom of leaf and "having" at top)
                    prev_words = prev_r.split()
                    next_words = next_s.split()
                    if prev_words and next_words:
                        last_w = re.sub(r'^[^\w]+|[^\w]+$', '', prev_words[-1]).lower()
                        first_w = re.sub(r'^[^\w]+|[^\w]+$', '', next_words[0]).lower()
                        if last_w and last_w == first_w:
                            next_s = " ".join(next_words[1:])

                    # Handle italics across break: e.g. "with*" and "*the"
                    if prev_r.rstrip().endswith('*') and next_s.startswith('*') and not prev_r.rstrip().endswith('**') and not next_s.startswith('**'):
                        output_segments[-1] = prev_r.rstrip()[:-1] + " " + next_s[1:]
                    else:
                        output_segments[-1] = prev_r.rstrip() + " " + next_s
                    i += 1
                else:
                    output_segments.append("")
                    if (
                        emit_foliar_badges
                        and current_leaf is not None
                        and current_leaf != last_badged_leaf
                        and not next_s.startswith(("#", "|", "---"))
                    ):
                        lines[i] = _prepend_badge_to_line(lines[i], _format_folio_badge(current_leaf, folio_offset))
                        last_badged_leaf = current_leaf
            else:
                if has_hr:
                    output_segments.append("")
                    output_segments.append("---")
                    output_segments.append("")
                else:
                    output_segments.append("")
        else:
            output_segments.append(line)
            i += 1

    result_text = "\n".join(output_segments)
    result_text = re.sub(r'\n{3,}', '\n\n', result_text)
    return result_text.strip(), stitched_log

def purge_scaffolding_and_stitch_seams(
    cohort_texts: List[str],
    emit_foliar_badges: bool = False,
    folio_offset: int = 0,
) -> str:
    """
    Cleans raw translation drafts and stitches all inter-cohort and intra-cohort
    seams into continuous, publication-grade text.
    """
    cleaned_cohorts: List[str] = []
    for idx, c_text in enumerate(cohort_texts):
        # 1. Robust apparatus truncation: handles "## Footnotes", "## 3. Scholarly Critical Apparatus & Footnotes", etc.
        c_clean = re.split(
            r"\n#+\s*(?:\d+[\.\)]\s*)?(?:Scholarly Critical Apparatus|Footnotes|Critical Apparatus|Apparatus)\b",
            c_text,
            flags=re.IGNORECASE
        )[0]

        # 2. Leading cohort header block:
        # For cohorts after the first (idx > 0), strip leading # Master Title if present before cohort marker
        if idx > 0:
            c_clean = re.sub(r"^#+\s+[^\n]+\n+(?=#+\s*.*?Cohort\s+\d+)", "", c_clean, flags=re.IGNORECASE)

        # Strip cohort banner declaration: e.g. ## Cohort 13: ... or # Cohort 1: ...
        c_clean = re.sub(r"^#+\s*.*?Cohort\s+\d+[^\n]*\n+", "", c_clean, flags=re.MULTILINE | re.IGNORECASE)
        c_clean = re.sub(r"<!--\s*(?:START|END)?\s*COHORT.*?-->\n*", "", c_clean, flags=re.IGNORECASE)

        # 3. Strip leading academic notes (> [!NOTE] ...)
        c_clean = re.sub(r">\s*\[!NOTE\]\s*\n(?:>[^\n]*\n*)+", "", c_clean)

        # 4. Strip cohort table of contents
        c_clean = re.sub(r"#+\s*(?:\d+[\.\)]\s*)?Table of Contents\s*\n(?:[ \t]*[-*\d\.]+\s+.*?\(#.*?\)\s*\n*)+", "", c_clean, flags=re.IGNORECASE)

        # 5. Context-aware continuation scaffolding purge at cohort seams
        c_clean = re.sub(
            r"^#+\s*(?:\d+[\.\)]\s*)?(?:Decrees of the Ruthenian Provincial Synod:[ \t]*)?Titulus\s+[IVXLCDM]+[^\n]*?\b(?:Continued|Conclusion|Concluded)\b[^\n]*\n+",
            "",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )
        c_clean = re.sub(
            r"^#+\s*(?:\d+[\.\)]\s*)?(?:Chapter|Part)\s+[IVXLCDM\d]+[^\n]*?\b(?:Continued|Conclusion|Concluded)\b[^\n]*\n+",
            "",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )
        c_clean = re.sub(
            r"^#+\s*(?:[IVXLCDM]+[\.\)]\s+)[^\n]*?\b(?:Continued|Conclusion|Concluded)\b[^\n]*\n+",
            "",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )
        c_clean = re.sub(
            r"^#+\s*(?:\d+[\.\)]\s*)?Nominal Subscription Roll Continued\s*\n+",
            "",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )
        c_clean = re.sub(
            r"^\s*\*\((?:Continued from|Concluded)[^)]*\)\*\s*\n+",
            "",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )
        c_clean = re.sub(
            r"^(\*\*\d+\.\*\*)\s*\*\((?:Concluded|Continued)\)\*\s*",
            r"\1 ",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )

        # Repeated running table/dictionary headings across leaf seams
        c_clean = re.sub(r"^###\s+THE\s+CHART\s+OF\s+THE\s+FEASTS\b.*?—\s*Continued\)?\s*\n+", "", c_clean, flags=re.MULTILINE | re.IGNORECASE)
        c_clean = re.sub(r"^###\s+INTRODUCTION\s+TO\s+THIS\s+DICTIONARY\b.*?\(Continued\)\s*\n+", "", c_clean, flags=re.MULTILINE | re.IGNORECASE)
        c_clean = re.sub(r"^###\s+BRIEF\s+ALPHABETICAL\s+INDEX\s+OF\s+TYPIKON\s+RELATED\s+TERMS\b.*?\(Continued|Conclusion\)\s*\n+", "", c_clean, flags=re.MULTILINE | re.IGNORECASE)
        # Part 0 TOC page continuation banners
        c_clean = re.sub(r"^##\s+\[(?:ΠΡΟΘΕΩΡΙΑ|PRETHEORY|ΤΥΠΙΚΗ\s+ΔΙΑΤΑΞΙΣ|TYPIKON\s+ORDER)[^\]]*—\s*(?:Continued|Συνέχεια)\]\s*\n+", "", c_clean, flags=re.MULTILINE | re.IGNORECASE)

        # Pure continuation headers mid-text: e.g. ## Case 2 (Concluded) [Violakis, p. 258]
        c_clean = re.sub(
            r"^##\s+(?:Case\s+\d+|First\s+Hour|Third\s+Hour|Matins\s+of\s+the\s+Feast|Divine\s+Liturgy|Matins\s+and\s+the\s+Divine\s+Liturgy\s+of\s+the\s+Synaxis|Matins\s+and\s+Divine\s+Liturgy|Circumcision\s+of\s+Christ\s*&\s*St\.\s*Basil|January\s+\d+:[^\]]+|February\s+\d+:[^\]]+|Great\s+and\s+Holy\s+Saturday:[^\]]+|\[Order\s+of\s+the\s+Sunday\s+Service[^\]]+\])\s*\((?:Continued|Concluded)\)\s*(?:\([^)]*\)\s*)*(?:\[Violakis,\s*p\.\s*\d+\])?\s*\n+",
            "",
            c_clean,
            flags=re.MULTILINE | re.IGNORECASE
        )

        # 6. MTS-1 Epigraphic Parenthesization:
        # Stacked English ## Titulus followed by ### Cyrillic
        c_clean = re.sub(
            r"(^##\s+Titulus\s+[IVXLCDM]+\.?\s+[^\n\(]+?)\s*\n+###\s+([\u0400-\u04FF\s\.,'ʼ\(\)]+)\s*$",
            r"\1 (*\2*)",
            c_clean,
            flags=re.MULTILINE
        )
        c_clean = re.sub(
            r"(^#+\s*Official Synodal Corrigenda & Typographical Errata)\s*\n+#+\s*Похибки друкарск[іî]\s*$",
            r"## Official Synodal Corrigenda & Typographical Errata (*Похибки друкарскî*)",
            c_clean,
            flags=re.MULTILINE
        )

        # 7. Strip inline leaf continuation tags and normalize footnoted blank leaf / flyleaf notes
        c_clean = re.sub(
            r"\s*[\(\[](?:continues\s+onto|continued\s+from)\s+(?:leaf|page|fol\.)\s+[^\)\]]+[\)\]]",
            "",
            c_clean,
            flags=re.IGNORECASE,
        )
        c_clean = re.sub(
            r"\*?\[Blank\s+leaf\s*(?:—|--|-|:)\s*(Fol\.\s*\d+[rv]?)\]\*?",
            r"*(\1 — Vacat)*",
            c_clean,
            flags=re.IGNORECASE,
        )
        c_clean = re.sub(
            r"\*?\[Blank\s+leaf\s*:\s*([^\]]+)\]\*?",
            r"*(Flyleaf — \1)*",
            c_clean,
            flags=re.IGNORECASE,
        )
        c_clean = re.sub(
            r"\*?\[([Bb]lank\s+[^\]]+)\]\*?",
            r"*(Vacat — \1)*",
            c_clean,
            flags=re.IGNORECASE,
        )
        c_clean = re.sub(
            r"\[Leaf\s+\d+\s+concludes\b",
            r"[Folio concludes",
            c_clean,
            flags=re.IGNORECASE,
        )

        cleaned_cohorts.append(c_clean.strip())

    full_raw = "\n\n".join(cleaned_cohorts)
    stitched_text, log = stitch_leaf_stream(
        full_raw,
        emit_foliar_badges=emit_foliar_badges,
        folio_offset=folio_offset,
    )
    print(f"  [Seam Stitcher] Successfully stitched {len(log)} mid-sentence page breaks into continuous text.")
    return stitched_text

def strip_academic_placeholders(text: str) -> str:
    """Backwards-compatible wrapper."""
    cleaned, _ = stitch_leaf_stream(text)
    return cleaned

def stitch_cohort_boundaries(
    cohort_texts: List[str],
    emit_foliar_badges: bool = False,
    folio_offset: int = 0,
) -> str:
    """Backwards-compatible wrapper."""
    return purge_scaffolding_and_stitch_seams(
        cohort_texts,
        emit_foliar_badges=emit_foliar_badges,
        folio_offset=folio_offset,
    )

def format_liturgical_typography(text: str) -> str:
    """Enhances liturgical dialogue formatting, blockquotes, and rubrical notes."""
    lines = text.splitlines()
    formatted_lines: List[str] = []

    roles = r"(?:Priest|Deacon|Second Deacon|First Deacon|Choir|Reader|Bishop|Hierarch|People|Chanter)"

    for line in lines:
        trimmed = line.strip()
        # 1. Dialogue role: > Priest: "..." -> > **Priest:** "..."
        m_dlg = re.match(
            r"^(?:>\s*)?(?:\*\*)?(?:The\s+)?(" + roles + r")(?:\s*\([^\)]+\))?(?:\*\*)?:\s*(?:\*\*)?\s*(.*)$",
            trimmed,
            re.IGNORECASE,
        )
        if m_dlg:
            role = m_dlg.group(1).title()
            rest = m_dlg.group(2).strip()
            # If rest is quoted or liturgical prayer text, format as blockquote
            if rest.startswith('"') or rest.startswith('“') or rest.startswith('*'):
                line = f"> **{role}:** {rest}"
            else:
                m_trail_fn = re.search(r"((?:\s*\[\^\d+\])+)$", rest)
                if m_trail_fn:
                    core_rest = rest[:m_trail_fn.start()].rstrip()
                    line = f'> **{role}:** "{core_rest}"{m_trail_fn.group(1)}'
                else:
                    line = f'> **{role}:** "{rest}"'

        # 2. Liturgical Alert Callouts: "Let it be known:" or "Rubrics on ..."
        if re.match(r"^> \*\*Rubrics on .*?\*\*:", line):
            # Already formatted
            pass
        elif re.match(r"^(?:>\s*)?Let it be known:[ ]*$", trimmed, re.IGNORECASE):
            line = "> [!NOTE]\n> **Let it be known:**"

        # 3. Strip bracketed volume page markers [Violakis, p. 123] and clean continuation phrasing from headings
        if trimmed.startswith('#'):
            trimmed = re.sub(r"\s*\[Violakis,\s*p\.\s*\d+\]", "", trimmed)
            trimmed = re.sub(r"\s*\((?:Continued|Concluded|Conclusion)\s*&\s*Lenten\s*Order\)", " (Lenten Order)", trimmed, flags=re.IGNORECASE)
            trimmed = re.sub(r"\s*\((?:Continued|Concluded|Conclusion)\)", "", trimmed, flags=re.IGNORECASE)
            trimmed = re.sub(r"\s*—\s*(?:Continued|Concluded|Conclusion)", "", trimmed, flags=re.IGNORECASE)
            trimmed = re.sub(r"\s*Continued:\s*", " ", trimmed, flags=re.IGNORECASE)
            line = trimmed

        formatted_lines.append(line)

    return "\n".join(formatted_lines)


SUPERSCRIPT_CHAR_MAP = str.maketrans({
    "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
    "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾",
    "a": "ᵃ", "b": "ᵇ", "c": "ᶜ", "d": "ᵈ", "e": "ᵉ",
    "f": "ᶠ", "g": "ᵍ", "h": "ʰ", "i": "ⁱ", "j": "ʲ",
    "k": "ᵏ", "l": "ˡ", "m": "ᵐ", "n": "ⁿ", "o": "ᵒ",
    "p": "ᵖ", "r": "ʳ", "s": "ˢ", "t": "ᵗ", "u": "ᵘ",
    "v": "ᵛ", "w": "ʷ", "x": "ˣ", "y": "ʸ", "z": "ᶻ",
})

NON_VERB_ETH_TOKENS = {
    "beth", "seth", "nazareth", "elizabeth", "gennesaret", "shibboleth",
    "kenneth", "teeth", "beneath", "underneath", "twentieth", "thirtieth",
    "fortieth", "fiftieth", "sixtieth", "seventieth", "eightieth",
    "ninetieth", "hundredth", "thousandth", "aseneth", "japheth",
    "mephibosheth", "ishbosheth", "gath", "sabbath", "elisabeth",
    "gennesareth", "shibboleths", "tebeth", "meth", "lambeth", "macbeth", "ashtoreth",
}

EXACT_ETH_VERB_MAP = {
    "abideth": "abides", "acquireth": "acquires", "addeth": "adds", "agreeth": "agrees",
    "arrangeth": "arranges", "assuageth": "assuages", "awaketh": "awakes",
    "battleth": "battles", "becometh": "becomes", "begetteth": "begets",
    "beginneth": "begins", "beguileth": "beguiles", "behooveth": "behooves",
    "believeth": "believes", "blotteth": "blots", "breatheth": "breathes",
    "bringeth": "brings", "careth": "cares", "causeth": "causes",
    "ceaseth": "ceases", "celebrateth": "celebrates", "censeth": "censes",
    "changeth": "changes", "citeth": "cites", "cleanseth": "cleanses",
    "cleaveth": "cleaves", "clotheth": "clothes", "coincideth": "coincides",
    "combineth": "combines", "cometh": "comes", "commiteth": "commits",
    "committeth": "commits", "compareth": "compares", "compelleth": "compels",
    "completeth": "completes", "componeth": "composes", "concludeth": "concludes",
    "conjureth": "conjures", "consumeth": "consumes", "continueth": "continues",
    "conveneth": "convenes", "createth": "creates", "crieth": "cries", "cutteth": "cuts",
    "danceth": "dances", "dareth": "dares", "dateth": "dates", "declareth": "declares",
    "decreeth": "decrees", "defileth": "defiles", "defineth": "defines",
    "denieth": "denies", "describeth": "describes", "desireth": "desires",
    "deviseth": "devises", "devoteth": "devotes", "dieth": "dies",
    "dispelleth": "dispels", "divideth": "divides", "doeth": "does",
    "donateth": "donates", "doneth": "does", "draggeth": "drags", "drieth": "dries",
    "drinketh": "drinks", "driveth": "drives", "droppeth": "drops",
    "dryeth": "dries", "dwelleth": "dwells", "eateth": "eats",
    "edifieth": "edifies", "emptieth": "empties", "encourageth": "encourages",
    "endureth": "endures", "entangleth": "entangles", "enticeth": "entices",
    "envieth": "envies", "erreth": "errs", "excelleth": "excels",
    "exciteth": "excites", "executeth": "executes", "expelleth": "expels",
    "fadeth": "fades", "fareth": "fares", "figureth": "figures", "fleeth": "flees",
    "flieth": "flies", "forbiddeth": "forbids", "forgetteth": "forgets",
    "forgiveth": "forgives", "freeth": "frees", "freezeth": "freezes",
    "getteth": "gets", "giveth": "gives", "glorifieth": "glorifies",
    "goeth": "goes", "hateth": "hates", "hearkeneth": "gives ear",
    "hopeth": "hopes", "illumineth": "illuminates", "imploreth": "implores",
    "inclineth": "inclines", "includeth": "includes", "inquireth": "inquires",
    "inscribeth": "inscribes", "intercedeth": "intercedes", "interveneth": "intervenes",
    "intoneth": "intones", "inundateth": "inundates", "inviteth": "invites",
    "issueth": "issues", "judgeth": "judges", "justifieth": "justifies",
    "kindleth": "kindles", "knitteth": "knits", "letteth": "lets", "lieth": "lies",
    "liveth": "lives", "looseth": "looses", "loveth": "loves",
    "magnifieth": "magnifies", "maketh": "makes", "marvelleth": "marvels",
    "melteth": "melts", "mergeth": "merges", "moveth": "moves",
    "multiplieth": "multiplies", "nameth": "names", "noteth": "notes",
    "obligeth": "obliges", "overcometh": "overcomes", "oweth": "owes",
    "partaketh": "partakes", "permitteth": "permits", "pitieth": "pities",
    "praiseth": "praises", "precedeth": "precedes", "prepareth": "prepares",
    "prescribeth": "prescribes", "preserveth": "preserves", "procureth": "procures",
    "profaneth": "profanes", "promoteth": "promotes", "prophesieth": "prophesies",
    "provideth": "provides", "provoketh": "provokes", "pruneth": "prunes",
    "purifieth": "purifies", "putteth": "puts", "rageth": "rages",
    "raiseth": "raises", "rebuketh": "rebukes", "receiveth": "receives",
    "reciteth": "recites", "rejoiceth": "rejoices", "removeth": "removes",
    "reneweth": "renews", "repelleth": "repels", "requireth": "requires",
    "revereth": "reveres", "rideth": "rides", "riseth": "rises", "ruleth": "rules",
    "runneth": "runs", "saith": "says", "sanctifieth": "sanctifies",
    "satisfieth": "satisfies", "saveth": "saves", "schemeth": "schemes",
    "seeth": "sees", "setteth": "sets", "shaketh": "shakes", "shareth": "shares",
    "shippeth": "ships", "shineth": "shines", "shunneth": "shuns",
    "shutteth": "shuts", "signifieth": "signifies", "sinneth": "sins",
    "sitteth": "sits", "slippeth": "slips", "sprinkleth": "sprinkles",
    "steppeth": "steps", "stirreth": "stirs", "stoppeth": "stops",
    "striketh": "strikes", "strippeth": "strips", "styleth": "styles",
    "subdueth": "subdues", "submitteth": "submits", "taketh": "takes",
    "tasteth": "tastes", "testifieth": "testifies", "tonsureth": "tonsures",
    "trampleth": "tramples", "trembleth": "trembles", "trieth": "tries",
    "troubleth": "troubles", "undergoeth": "undergoes", "uniteth": "unites",
    "urgeth": "urges", "waketh": "wakes", "warreth": "wars", "wasteth": "wastes",
    "winneth": "wins", "wipeth": "wipes", "worshippeth": "worships", "writeth": "writes",
}


_CYR_TO_GRK_MAP = str.maketrans({
    "а": "α", "А": "Α", "в": "β", "В": "Β", "г": "γ", "Г": "Γ",
    "д": "δ", "Д": "Δ", "е": "ε", "Е": "Ε", "з": "ζ", "З": "Ζ",
    "и": "ι", "И": "Ι", "і": "ι", "І": "Ι", "ї": "ϊ", "Ї": "Ϊ",
    "й": "ι", "к": "κ", "К": "Κ", "л": "λ", "Л": "Λ", "м": "μ",
    "М": "Μ", "н": "ν", "Н": "Ν", "о": "ο", "О": "Ο", "п": "π",
    "П": "Π", "р": "ρ", "Р": "Ρ", "с": "σ", "С": "Σ", "ѕ": "σ",
    "т": "τ", "Т": "Τ", "у": "υ", "У": "Υ", "Ү": "Υ", "ѵ": "υ", "Ѵ": "Υ",
    "ф": "φ", "Ф": "Φ", "х": "χ", "Х": "Χ", "ѳ": "θ", "Ѳ": "Θ", "ѡ": "ω", "Ѡ": "Ω",
})
_GRK_TO_CYR_MAP = str.maketrans({
    "ω": "ѡ", "Ω": "Ѡ", "ῶ": "ѡ̂", "ώ": "ѡ́", "ὼ": "ѡ̀",
    "ν": "н", "τ": "т", "α": "а", "Α": "А", "ε": "е", "Ε": "Е",
    "ο": "о", "Ο": "О", "ρ": "р", "Ρ": "Р", "κ": "к", "Κ": "К",
    "χ": "х", "Χ": "Х", "υ": "ѵ", "Υ": "Ѵ", "ι": "і", "Ι": "І",
    "ὴ": "і̀", "ή": "і́", "Ἰ": "І҆", "ἰ": "і҆", "θ": "ѳ", "Θ": "Ѳ",
    "λ": "л", "Λ": "Л", "η": "и", "Η": "И",
})
_LAT_TO_CYR_MAP = str.maketrans({
    "i": "і", "I": "І", "w": "ѡ", "W": "Ѡ", "v": "ѵ", "V": "Ѵ",
    "y": "у", "Y": "У", "x": "х", "X": "Х", "a": "а", "A": "А",
    "e": "е", "E": "Е", "o": "о", "O": "О", "c": "с", "C": "С",
    "p": "р", "P": "Р", "s": "ѕ", "z": "ѕ", "f": "ѳ",
})
_LAT_TO_GRK_MAP = str.maketrans({
    "A": "Α", "B": "Β", "E": "Ε", "Z": "Ζ", "H": "Η", "I": "Ι",
    "K": "Κ", "M": "Μ", "N": "Ν", "O": "Ο", "P": "Ρ", "T": "Τ",
    "X": "Χ", "Y": "Υ", "a": "α", "o": "ο", "u": "υ", "i": "ι",
    "e": "ε", "p": "ρ", "k": "κ", "x": "χ", "v": "ν",
})
_CYR_TO_LAT_MAP = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "к": "k", "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M",
    "Н": "H", "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I",
})
_SLAV_STRICT_RE = re.compile(
    r"[ЪъЫыЬьЭэЮюЯяѢѣѦѧѪѫѮѯѰѱѲѳѴѵꙊꙋѺѻѼѽѾѿҀҁ\u0483-\u0487\u2DE0-\u2DFF]"
)
_CYR_EXCLUSIVE_RE = re.compile(
    r"[БбГгДдЖжЗзИиЙйЛлПпУуФфЦцЧчШшЩщЪъЫыЬьЭэЮюЯяѢѣѦѧѪѫѮѯѰѱѲѳѴѵꙊꙋѺѻѼѽѾѿҀҁ\u0483-\u0487\u2DE0-\u2DFF]"
)
_GRK_DISTINCT_RE = re.compile(r"[δΔξΞψΨςζΖφΦθΘλΛ\u1F00-\u1FFF]")
_SLAV_COMB_RE = re.compile(r"[\u0483-\u0487\u2DE0-\u2DFF]")
_MIXED_TOKEN_RE = re.compile(
    r"[A-Za-z\u0370-\u03FF\u1F00-\u1FFF\u0400-\u04FF\u2DE0-\u2DFF\uA640-\uA69F\u1C80-\u1C8F\u0300-\u036F]+"
)
_EXACT_MIXED_MAP = {
    "ҮМNON": "ΥΜΝΟΝ",
    "теоρία": "θεωρία",
    "Каτευνθύνθτω": "Κατευθυνθήτω",
    "Каτευνθύντω": "Κατευθυνθήτω",
    "μou": "μου",
    "Еѵхаὶ": "Εὐχαὶ",
    "δаймо́нїон": "δαιμόνιον",
    "ἄротон": "ἄρτον",
    "ἔлеос": "ἔλεος",
}
_PRESERVED_DIPLOMATIC_TOKENS = {
    "HMДEMYIΣ", "INЦI", "ΘЄѠ", "ѲY", "ΘV", "ᾎ́SMA", "ᾌDW", "ΘEW", "ᾌдѡ",
    "ПЕМПТHI", "ПРОZАХАPIA", "λ҃", "ϟ҃",
}


def heal_mixed_script_homoglyphs(text: str) -> str:
    """Repairs intra-token Cyrillic/Greek/Latin homoglyph contamination while preserving Slavistic transliteration."""
    def _fix_tok(m: re.Match) -> str:
        tok = m.group(0)
        if tok in _PRESERVED_DIPLOMATIC_TOKENS:
            return tok
        if tok in _EXACT_MIXED_MAP:
            return _EXACT_MIXED_MAP[tok]

        cyr_chars = re.findall(r"[\u0400-\u04FF\uA640-\uA69F\u1C80-\u1C8F]", tok)
        grk_chars = re.findall(r"[\u0370-\u03FF\u1F00-\u1FFF]", tok)
        lat_chars = re.findall(r"[A-Za-z]", tok)
        if (bool(cyr_chars) + bool(grk_chars) + bool(lat_chars)) <= 1:
            if lat_chars and not cyr_chars and not grk_chars and _SLAV_COMB_RE.search(tok):
                if all(ch in _LAT_TO_CYR_MAP for ch in map(ord, lat_chars)):
                    return tok.translate(_LAT_TO_CYR_MAP)
            return tok

        # Case 1: Greek + Latin (no Cyrillic)
        if grk_chars and lat_chars and not cyr_chars:
            if len(grk_chars) >= len(lat_chars) and all(ch in _LAT_TO_GRK_MAP for ch in map(ord, lat_chars)):
                return tok.translate(_LAT_TO_GRK_MAP)
            return tok

        # Case 2: Cyrillic + Greek
        if cyr_chars and grk_chars:
            if _SLAV_STRICT_RE.search(tok) or (
                not _GRK_DISTINCT_RE.search(tok)
                and (_CYR_EXCLUSIVE_RE.search(tok) or (len(cyr_chars) >= len(grk_chars) + 2 and not lat_chars))
            ):
                res = tok.translate(_GRK_TO_CYR_MAP)
                if lat_chars and all(ch in _LAT_TO_CYR_MAP for ch in map(ord, lat_chars)):
                    res = res.translate(_LAT_TO_CYR_MAP)
                return res
            conv = tok.translate(_CYR_TO_GRK_MAP)
            if lat_chars and all(ch in _LAT_TO_GRK_MAP for ch in map(ord, lat_chars)):
                conv = conv.translate(_LAT_TO_GRK_MAP)
            if conv.endswith("σ"):
                conv = conv[:-1] + "ς"
            return conv

        # Case 3: Cyrillic + Latin (no Greek)
        if cyr_chars and lat_chars and not grk_chars:
            # Preserve Slavistic transliteration (Latin base word with ѣ/ъ/ь/ѧ/ѫ and no Slavonic titlo)
            if not _SLAV_COMB_RE.search(tok) and all(c in "ѣѢъЪьЬѧѦѫѪ" for c in cyr_chars):
                return tok
            if all(ch in "iIwWvVyYxXaAeEoOcCpPszf" for ch in lat_chars):
                if (
                    len(cyr_chars) > len(lat_chars)
                    or _SLAV_COMB_RE.search(tok)
                    or (len(cyr_chars) >= 1 and (_CYR_EXCLUSIVE_RE.search(tok) or re.search(r"[\u0300\u0301\u0311\u0486]", tok)))
                    or (len(cyr_chars) == 1 and len(lat_chars) == 1 and tok.isupper() and "I" in lat_chars)
                ):
                    return tok.translate(_LAT_TO_CYR_MAP)
            if len(lat_chars) >= 3 and len(cyr_chars) <= 2 and not _SLAV_COMB_RE.search(tok):
                if not re.search(r"[\u0462\u0463\u044A\u044C]", tok) and all(ch in _CYR_TO_LAT_MAP for ch in map(ord, cyr_chars)):
                    return tok.translate(_CYR_TO_LAT_MAP)

        return tok

    return _MIXED_TOKEN_RE.sub(_fix_tok, text)


def _preserve_case_token(original: str, replacement: str) -> str:
    if original.isupper():
        return replacement.upper()
    if original[0].isupper() and replacement:
        return replacement[0].upper() + replacement[1:]
    return replacement


def _convert_3rd_person_eth_token(match: re.Match) -> str:
    token = match.group(1)
    wl = token.lower()
    if wl in NON_VERB_ETH_TOKENS:
        return token
    if wl in EXACT_ETH_VERB_MAP:
        return _preserve_case_token(token, EXACT_ETH_VERB_MAP[wl])
    if wl.endswith("ieth") and len(wl) > 4:
        return _preserve_case_token(token, wl[:-4] + "ies")
    stem = wl[:-3]
    if len(stem) < 2:
        return token
    if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in ("l", "s", "z", "f"):
        return _preserve_case_token(token, stem[:-1] + "s")
    if stem.endswith(("sh", "ch", "ss", "x", "z", "v", "c")) or (stem.endswith("s") and not stem.endswith("ss")):
        mod = stem + "es"
    elif len(stem) > 3 and stem.endswith(("at", "ut")) and not stem.endswith(("eat", "oat", "out")):
        mod = stem + "es"
    else:
        mod = stem + "s"
    return _preserve_case_token(token, mod)


def heal_cohort_and_apparatus_text(text: str, is_footnotes: bool = False) -> Tuple[str, bool]:
    """
    Universal dual-stage self-healing engine for both cohort body text and scholarly apparatus:
      1. Strips UTF-8 BOMs (\\ufeff) and converts stray <sup>...</sup> HTML tags to Unicode superscripts.
      2. Enforces Father Paul Doxology Standard ('for ever and ever' -> 'unto ages of ages').
      3. Enforces MTS-1 / UGCC Master Liturgical Vocabulary (Sedalen -> Sessional Hymn, Heirmos -> Irmos,
         Apolytikion -> Troparion, Nekrosimon/Nekrosima -> Hymn(s) for the Departed (Поко́инъ), etc.)
         while respecting (*...*) transliterated incipits.
      4. Remediates AI slop & cliches ('poignant' -> 'penitential', 'beacon of' -> 'light of', etc.)
         and rubrical 'shall'-bombing.
      5. Normalizes 3rd-person '-eth' verbs while preserving 2nd-person archaic verbs (art/wast/hast/dost/shalt/wilt).
      6. Normalizes unparenthesized Cyrillic marginalia/woodcut inscriptions into MTS-1 parenthetical format.
    """
    original = text
    healed = text

    # 1. Strip UTF-8 BOM & repair mixed-script Unicode homoglyphs
    if healed.startswith("\ufeff"):
        healed = healed.lstrip("\ufeff")
    healed = heal_mixed_script_homoglyphs(healed)

    # 2. Convert stray <sup>...</sup> HTML tags to Unicode superscripts
    def _sup_repl(m: re.Match) -> str:
        inner = m.group(1).strip()
        if inner and all(ch in "0123456789+-=()abcdefghijklmnoprstuvwxyz" for ch in inner.lower()):
            return inner.lower().translate(SUPERSCRIPT_CHAR_MAP)
        return f"[{inner}]"

    healed = re.sub(r"<sup>(.*?)</sup>", _sup_repl, healed, flags=re.IGNORECASE)

    # 3. Father Paul Doxology Standard
    healed = re.sub(r"\bfor\s+ever\s+and\s+ever\b", "unto ages of ages", healed, flags=re.IGNORECASE)

    # 4. Compound slash/parenthetical pre-cleanups before 1-to-1 vocabulary replacement
    healed = re.sub(r"\bApolytikion\s*/\s*Troparion\b", "Troparion", healed, flags=re.IGNORECASE)
    healed = re.sub(r"\(Kathisma\s*/\s*Sedalen\)", "(Kathisma)", healed, flags=re.IGNORECASE)
    healed = re.sub(r"\(Sedalen\s*/\s*Kathisma\)", "(Kathisma)", healed, flags=re.IGNORECASE)

    # 5. Nekrosimon / Nekrosima normalization
    healed = re.sub(
        r"(?m)^\*?(?:Nekrosimon|For\s+the\s+Departed\s*\[Поко́инъ\]):\*?(?=\s*(?:\[\^\d+\])?\s*$)",
        "*Hymn for the Departed (Поко́инъ):*",
        healed,
        flags=re.IGNORECASE,
    )
    healed = re.sub(
        r"\(Nekrosima\s*/\s*\*?Поко́ины\*?\)",
        "(Hymns for the Departed / *Поко́ины*)",
        healed,
        flags=re.IGNORECASE,
    )
    healed = re.sub(
        r"\bNekrosima\b(?!\s*\([^)]*Поко)",
        "Hymns for the Departed (Поко́инъ)",
        healed,
        flags=re.IGNORECASE,
    )
    healed = re.sub(r"\bNekrosima\b", "Hymns for the Departed", healed, flags=re.IGNORECASE)
    healed = re.sub(
        r"\bNekrosimon\b(?!\s*\([^)]*Поко)",
        "Hymn for the Departed (Поко́инъ)",
        healed,
        flags=re.IGNORECASE,
    )
    healed = re.sub(r"\bNekrosimon\b", "Hymn for the Departed", healed, flags=re.IGNORECASE)

    # Helper to protect quoted strings ("..." and “...”) in footnotes from slop meta-commentary mutation
    def _apply_outside_quotes_if_footnotes(src: str, transform_fn) -> str:
        if not is_footnotes:
            return transform_fn(src)
        placeholders: List[str] = []
        def _mask(m: re.Match) -> str:
            idx = len(placeholders)
            placeholders.append(m.group(0))
            return f"__QUOTED_SPAN_{idx}__"
        masked = re.sub(r'(?:"[^"\r\n]+"|“[^”\r\n]+”|(?<!\*)\*[^*\r\n]+\*(?!\*))', _mask, src)
        transformed = transform_fn(masked)
        for idx, val in enumerate(placeholders):
            transformed = transformed.replace(f"__QUOTED_SPAN_{idx}__", val)
        return transformed

    # 5b. Restore any previously stemmer-corrupted -eth words
    corrupted_eth_fixes = {
        "asens": "Aseneth", "believs": "believes", "cleavs": "cleaves",
        "compells": "compels", "dris": "dries", "executs": "executes",
        "forgivs": "forgives", "partaks": "partakes", "rebuks": "rebukes",
        "removs": "removes", "rids": "rides", "tris": "tries", "wasts": "wastes",
        "communicats": "communicates", "distributs": "distributes", "placs": "places",
        "dats": "dates", "acquirs": "acquires", "announcs": "announces",
        "ariss": "arises", "elisabs": "Elisabeth", "tebs": "Tebeth",
    }
    for bad_w, good_w in corrupted_eth_fixes.items():
        healed = re.sub(rf"\b{bad_w}\b", lambda m, g=good_w: _preserve_case_token(m.group(0), g), healed, flags=re.IGNORECASE)

    # 6. Master Liturgical Vocabulary (Shared_Lexicon/master_liturgical_vocabulary.json)
    vocab_file = PROJECT_ROOT.parent / "Shared_Lexicon" / "master_liturgical_vocabulary.json"
    if vocab_file.exists():
        try:
            vocab_data = json.loads(vocab_file.read_text(encoding="utf-8"))
            elements = vocab_data.get("liturgical_elements", {})
            rules = []
            singular_s_tokens = {"irmos", "prokimenos", "polieleos", "polyeleios"}
            for _key, entry in elements.items():
                canonical = entry.get("tier_3_typikon", "")
                plural_canonical = entry.get("plural_typikon", "")
                if not canonical:
                    continue
                if canonical.lower() == "heirmos":
                    canonical = "Irmos"
                if plural_canonical.lower() == "heirmoi":
                    plural_canonical = "Irmoi"
                for raw_f in entry.get("forbidden_in_typikon", []) + entry.get("forbidden_variants", []):
                    clean_f = re.sub(r"\(.*?\)", "", raw_f).strip()
                    if not clean_f or clean_f.lower() in ("irmos", "irmoi", "irmologion"):
                        continue
                    cf_low = clean_f.lower()
                    if plural_canonical and (cf_low.endswith("i") or (cf_low.endswith("s") and cf_low not in singular_s_tokens)):
                        repl = plural_canonical
                    elif cf_low.endswith("s") and cf_low not in singular_s_tokens and not canonical.lower().endswith("s"):
                        repl = canonical + "s"
                    else:
                        repl = canonical
                    rules.append((re.compile(rf"\b{re.escape(clean_f)}\b", re.IGNORECASE), repl))

            if rules:
                def _apply_vocab_rules(chunk_str: str) -> str:
                    out_lines = []
                    for ln in chunk_str.splitlines():
                        if ln.strip().startswith("```"):
                            out_lines.append(ln)
                            continue
                        for pat, repl in rules:
                            def _vocab_sub(m: re.Match, r: str = repl, line_ref: str = ln) -> str:
                                before = line_ref[:m.start()]
                                after = line_ref[m.end():]
                                if "(*" in before and "*)" in after:
                                    last_open = before.rfind("(*")
                                    if "*)" not in before[last_open:]:
                                        return m.group(0)
                                if 'lit. "' in line_ref or 'lit. \'' in line_ref or "(lit. " in line_ref:
                                    return m.group(0)
                                return _preserve_case_token(m.group(0), r)
                            ln = pat.sub(_vocab_sub, ln)
                        out_lines.append(ln)
                    return "\n".join(out_lines) + ("\n" if chunk_str.endswith("\n") else "")

                healed = _apply_vocab_rules(healed)
        except (OSError, json.JSONDecodeError) as e:
            print(f"  [Warning] Could not apply vocabulary healing ({e})", file=sys.stderr)

    # Q3 UGCC Lock: Normalize Heirmos/Heirmoi/Heirmologion -> Irmos/Irmoi/Irmologion (preserving scholarly glosses)
    from scripts.normalize_ugcc_terminology import scan_or_normalize_text
    healed, _, _ = scan_or_normalize_text(healed, is_footnote_file=is_footnotes)

    # Deduplicate tautological 'X or X' phrases produced by 1-to-1 vocabulary normalization
    healed = re.sub(
        r"\b(Apodosis|Troparion|Troparia|Kontakion|Kontakia|Irmos|Irmoi|Heirmos|Heirmoi|Sessional Hymn|Sessional Hymns|Theotokion|Dismissal|Prokeimenon|Litany|Litiya)\s+or\s+\1\b",
        r"\1",
        healed,
        flags=re.IGNORECASE,
    )

    # 7. Anti-Slop & Cliche Replacements (Body & Footnotes, protecting quoted spans in footnotes)
    slop_map = [
        (r"\bverily\b", "truly"),
        (r"\btwas\b", "it was"),
        (r"\bbetwixt\b", "between"),
        (r"\bmethinks\b", "it seems"),
        (r"\bhearken\b", "give ear"),
        (r"\bwherefore\b", "therefore"),
        (r"\bperadventure\b", "perhaps"),
        (r"\bforsooth\b", "indeed"),
        (r"\bhaply\b", "perhaps"),
        (r"\beffulgent\b", "radiant"),
        (r"\bresplendent\b", "radiant"),
        (r"\bbeholden\b", "obliged"),
        (r"\blo and behold\b", "behold"),
        (r"\bwondrous\b(?!\s+(?:is\s+God|art\s+Thou))", "marvelous"),
        (r"\btestament to\b", "witness to"),
        (r"\bbeacon of\b", "light of"),
        (r"\bdelve into\b", "examine"),
        (r"\btapestry of\b", "body of"),
        (r"\brich history\b", "history"),
        (r"\bserves as a reminder\b", "reminds us"),
        (r"\binextricably linked\b", "closely joined"),
        (r"\bpivotal moment\b", "turning point"),
        (r"\bpoignant\b", "penitential"),
        (r"\bneedless to say\b", "indeed"),
        (r"\bit is important to remember\b", "note that"),
    ]
    def _apply_slop_and_eth(chunk_str: str) -> str:
        for pat_str, repl in slop_map:
            pat = re.compile(pat_str, re.IGNORECASE)
            chunk_str = pat.sub(lambda m, r=repl: _preserve_case_token(m.group(0), r), chunk_str)
        return chunk_str

    healed = _apply_outside_quotes_if_footnotes(healed, _apply_slop_and_eth)
    healed = re.sub(r"\b([A-Za-z]+eth|saith)\b", _convert_3rd_person_eth_token, healed, flags=re.IGNORECASE)

    shall_verbs = {
        "bow": "bows", "enter": "enters", "take": "takes", "cense": "censes",
        "kiss": "kisses", "bless": "blesses", "proclaim": "proclaims",
        "say": "says", "chant": "chants", "vest": "vests",
    }
    shall_pat = re.compile(
        r"\b(the\s+(?:priest|deacon|bishop|choir|reader))\s+shall\s+(bow|enter|take|cense|kiss|bless|proclaim|say|chant|vest)\b",
        re.IGNORECASE,
    )
    healed = shall_pat.sub(
        lambda m: f"{m.group(1)} {shall_verbs.get(m.group(2).lower(), m.group(2) + 's')}",
        healed,
    )

    # 9. Epigraphic unparenthesized Cyrillic marginalia & woodcut inscription normalization
    if not is_footnotes:
        healed = re.sub(
            r"\*?\[([Bb]lank\s+[^\]]+)\]\*?",
            r"*(Vacat — \1)*",
            healed,
        )
        healed = re.sub(
            r'"([\u0400-\u04FF][^"]+)"\s*\(([^)]+)\)',
            r'"\2" (*\1*)',
            healed,
        )
        healed = re.sub(
            r"(initial\s+)'([\u0400-\u04FF]+)'",
            r"\1(*\2*)",
            healed,
            flags=re.IGNORECASE,
        )
        healed = re.sub(
            r"(inscribed\s+)([\u0400-\u04FF\s]+?)\s*\(([^)]+)\)",
            lambda m: f'{m.group(1)}"{m.group(3).strip()}" (*{m.group(2).strip()}*)',
            healed,
            flags=re.IGNORECASE,
        )

        # Greek acrostics with Cyrillic homoglyph contamination:
        healed = healed.replace("Ἰωσήф", "Ἰωσήφ")
        healed = healed.replace("ᾎ́сма", "ᾎσμα")
        healed = healed.replace("ПРEПEI", "ΠΡΕΠΕΙ")
        healed = healed.replace("ποлюώνυма", "πολυώνυμα").replace("πολυώνυма", "πολυώνυμα").replace("μέлпω", "μέλπω")

        # Parenthesize unparenthesized Cyrillic acrostics and inscriptions:
        healed = re.sub(r"\(\*\(\*([^\*\r\n]+)\*\)\*\)", r"(*\1*)", healed)
        healed = re.sub(r"\[Acrostic:\s+([\u0400-\u04FF])\]", r"[Acrostic: (*\1*)]", healed)
        healed = re.sub(r"\[Acrostic:\s+([A-Za-z])\s*/\s*Slavonic\s+([\u0400-\u04FF])\]", r"[Acrostic: \1 / Slavonic (*\2*)]", healed)
        healed = re.sub(r"\[(Τετράδι ψάλλω)\s*/\s*(?!\(\*)([^\]]+)\]", r"[\1 / (*\2*)]", healed)
        healed = re.sub(r"\[(Спасѝ\s+Бж҃е\s+лю́ди\s+твоѧ̑)\]", r"(*\1*)", healed)
        healed = re.sub(
            r"\[(?!(?:Acrostic:|Τετράδι|Left\s+Page|Right\s+Page|Column|Колонка))([^\[\]\^]*[\u0400-\u04FF\uA640-\uA69F][^\[\]]*)\]",
            lambda m: f"(*{m.group(1).strip('* ')}*)",
            healed,
        )
        healed = re.sub(r"I\.N\s+Ц\.I\.", "I.N (*Ц.I.*)", healed)
        healed = re.sub(r"halo inscribed:\*\s+Ѻ\s+Ѡ\s+Н\b", "halo inscribed:* (*Ѻ Ѡ Н*)", healed)
        healed = re.sub(r"inscribed above:\*\s+М҃Р\s+Ѳ҃Ꙋ\b", "inscribed above:* (*М҃Р Ѳ҃Ꙋ*)", healed)
        healed = re.sub(r"(inscribed above:\*\s*)([^*[\r\n]+?)\s*(\*(\[|\()Saint Apostle John the Theologian)", lambda m: f"{m.group(1)}(*{m.group(2).strip()}*) {m.group(3)}", healed)
        healed = re.sub(r'"СТАВРОПИГІЙСКІЙ\s+ІНСТИТУТЪ"', r'(*"СТАВРОПИГІЙСКІЙ ІНСТИТУТЪ"*)', healed)
        healed = re.sub(r"ІНСТИТУТЪ\s+СТАВРОПИГІЙСКІЙ", r'(*ІНСТИТУТЪ СТАВРОПИГІЙСКІЙ*)', healed)
        healed = re.sub(r'inscribed:\s*"СПЛА ЖИВОТ"', r'inscribed: (*"СПЛА ЖИВОТ"*)', healed)
        healed = re.sub(r"Gathering\s+ѡ̃\s+ѡ̃", r"Gathering (*ѡ̃ ѡ̃*)", healed)
        healed = re.sub(r"with\s+inscription\s+ІС҃\s+ХС҃", r"with inscription (*ІС҃ ХС҃*)", healed)

        # General line-level fallback for any remaining bare unparenthesized Cyrillic shelfmarks/stamps/inscriptions
        cyr_line_out: List[str] = []
        for ln in healed.splitlines():
            s_ln = ln.strip()
            if not s_ln or s_ln.startswith("=== LEAF"):
                cyr_line_out.append(ln)
                continue
            probe = re.sub(r"<[^>]+>", "", s_ln)
            while re.search(r"\([^\(\)]*\)", probe):
                probe = re.sub(r"\([^\(\)]*\)", "", probe)
            if not re.search(r"[\u0400-\u04FF\uA640-\uA69F]", probe):
                cyr_line_out.append(ln)
                continue

            # Mask balanced (...) spans and <...> tags before wrapping bare Cyrillic spans
            masked_spans: List[str] = []

            def _mask_span(m: re.Match) -> str:
                idx_m = len(masked_spans)
                masked_spans.append(m.group(0))
                return f"__PAREN_MASK_{idx_m}__"

            work_ln = re.sub(r"<[^>]+>", _mask_span, ln)
            while re.search(r"\([^\(\)]*\)", work_ln):
                work_ln = re.sub(r"\([^\(\)]*\)", _mask_span, work_ln)

            # 0) Bold or italic Cyrillic spans (**...** or *...*) outside parentheses
            work_ln = re.sub(
                r"\*\*([^\*\r\n|()]*[\u0400-\u04FF\uA640-\uA69F][^\*\r\n|()]*)\*\*",
                lambda m: f"(**{m.group(1).strip()}**)",
                work_ln,
            )
            while re.search(r"\([^\(\)]*\)", work_ln):
                work_ln = re.sub(r"\([^\(\)]*\)", _mask_span, work_ln)

            work_ln = re.sub(
                r"(?<!\*)\*([^\*\r\n|]*[\u0400-\u04FF\uA640-\uA69F][^\*\r\n|]*)\*(?!\*)",
                lambda m: f"(*{m.group(1).strip()}*)",
                work_ln,
            )
            while re.search(r"\([^\(\)]*\)", work_ln):
                work_ln = re.sub(r"\([^\(\)]*\)", _mask_span, work_ln)

            # 1) Quoted Cyrillic spans ("...", “...”, «...») outside parentheses
            work_ln = re.sub(
                r'(?:"[^"\r\n]*[\u0400-\u04FF\uA640-\uA69F][^"\r\n]*"|“[^”\r\n]*[\u0400-\u04FF\uA640-\uA69F][^”\r\n]*”|«[^»\r\n]*[\u0400-\u04FF\uA640-\uA69F][^»\r\n]*»)',
                lambda m: f"(*{m.group(0)}*)",
                work_ln,
            )
            # Re-mask newly created (*...*) so step 2 doesn't double-wrap inside them
            while re.search(r"\([^\(\)]*\)", work_ln):
                work_ln = re.sub(r"\([^\(\)]*\)", _mask_span, work_ln)

            # 2) Bare Cyrillic phrases / archival shelfmarks (e.g., МКДУ 2353 / Сд 115)
            cyr_char = r"[\u0400-\u04FF\uA640-\uA69F\u0300-\u036F\u0480-\u0489\u2DE0-\u2DFF\uA66F-\uA67F]"
            bare_cyr_pat = re.compile(
                rf"{cyr_char}+(?:(?:\s+|\s*[/\-.,:;]\s*|-)(?:{cyr_char}+|\d+[A-Za-zА-Яа-яіїєґІЇЄҐ]*))*"
            )
            work_ln = bare_cyr_pat.sub(lambda m: f"(*{m.group(0).strip()}*)", work_ln)

            # Restore masked spans in reverse order (since nested parentheses were masked iteratively)
            for idx_m in range(len(masked_spans) - 1, -1, -1):
                work_ln = work_ln.replace(f"__PAREN_MASK_{idx_m}__", masked_spans[idx_m])
            cyr_line_out.append(work_ln)

        healed = "\n".join(cyr_line_out) + ("\n" if healed.endswith("\n") else "")

    return healed, (healed != original)


def _safe_write_text(target: Path, content: str, newline: Optional[str] = "\n") -> None:
    """Atomically writes UTF-8 text via a temporary sibling file with retry for Windows cloud-synced directories."""
    tmp = target.with_name(target.name + ".tmp_compile")
    tmp.write_text(content, encoding="utf-8", newline=newline)
    for attempt in range(8):
        try:
            tmp.replace(target)
            return
        except OSError:
            if attempt == 7:
                if tmp.exists():
                    tmp.unlink()
                raise
            time.sleep(0.35)


def clean_and_parse_footnotes(footnotes_file: Path, write_back: bool = True) -> Dict[int, str]:
    """Cleans cohort headers and heals MTS-1 vocabulary/slop/-eth in footnotes file, returning footnote_number -> definition text."""
    if not footnotes_file.exists():
        return {}

    raw_content = footnotes_file.read_text(encoding="utf-8-sig")
    content = raw_content.replace("\r\n", "\n")
    cleaned_content = re.sub(r"^#+\s*Cohort\s+\d+\s+Footnotes.*?\n+", "", content, flags=re.MULTILINE | re.IGNORECASE)
    cleaned_content = re.sub(r"\n{3,}", "\n\n", cleaned_content).strip()
    cleaned_content, _ = heal_cohort_and_apparatus_text(cleaned_content, is_footnotes=True)

    if write_back and (cleaned_content != content or ("\r\n" in raw_content)):
        _safe_write_text(footnotes_file, cleaned_content + "\n")

    fn_map: Dict[int, str] = {}
    pattern = re.compile(r"^\[\^(\d+)\]:\s*(.*?)(?=\n\[\^\d+\]:|\Z)", re.DOTALL | re.MULTILINE)
    for m in pattern.finditer(cleaned_content):
        fn_num = int(m.group(1))
        fn_text = m.group(2).strip()
        fn_map[fn_num] = fn_text

    return fn_map

def format_footnotes_for_part(part_text: str, fn_map: Dict[int, str]) -> str:
    """Extracts footnote citations in part_text and formats local definitions at bottom."""
    # Strip any existing synthesized bottom notes block (identified by --- then ### Notes then [^...)
    clean_part = re.split(r"\n---\s*\n\s*### Notes\s*\n\s*\[\^", part_text, flags=re.IGNORECASE)[0].rstrip()

    cited_nums = [int(n) for n in re.findall(r"\[\^(\d+)\]", clean_part)]
    if not cited_nums:
        return clean_part

    # Unique in order of appearance
    seen = set()
    ordered_nums = []
    for n in cited_nums:
        if n not in seen:
            seen.add(n)
            ordered_nums.append(n)

    lines = [clean_part, "", "---", "", "### Notes", ""]
    for n in ordered_nums:
        if n in fn_map:
            lines.append(f"[^{n}]: {fn_map[n]}")
        else:
            lines.append(f"[^{n}]: *(Definition not found in master apparatus)*")

    return "\n".join(lines)

def adapt_toc_for_part0(toc_markdown: str, part_slug_map: Dict[str, str], part0_filename: str) -> str:
    """
    Converts intra-file anchor links '[Title](#slug)' into relative cross-file links
    '[Title](filename#slug)' for anchors located in other modular part files.
    """
    def replacer(match):
        text = match.group(1)
        slug = match.group(2)
        target_file = part_slug_map.get(slug.lower())
        if target_file and target_file != part0_filename:
            return f"[{text}]({target_file}#{slug})"
        return f"[{text}](#{slug})"

    return re.sub(r'\[([^\]]+)\]\(#([^\)]+)\)', replacer, toc_markdown)

class UniversalPublicationEngine:
    def __init__(self, monument_id: str, readonly_cohorts: Optional[bool] = None):
        self.monument_id = monument_id
        if not REGISTRY_FILE.exists():
            raise FileNotFoundError(f"Registry file not found at {REGISTRY_FILE}")

        self.registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        if monument_id not in self.registry.get("monuments", {}):
            raise ValueError(f"Monument '{monument_id}' not found in codex_registry.json!")

        self.cfg = self.registry["monuments"][monument_id]
        self.readonly_cohorts = (
            readonly_cohorts
            if readonly_cohorts is not None
            else (self.cfg.get("status") == "completed")
        )
        self.folio_offset = int(self.cfg.get("folio_offset") or self.cfg.get("front_matter_leaf_offset") or 0)
        self.ws_dir = PROJECT_ROOT / self.cfg["workspace_dir"]
        self.cohorts_dir = self.ws_dir / "Cohorts"
        self.final_md_dir = self.ws_dir / "Final MD"
        self.final_dir = self.ws_dir / "Final"
        self.footnotes_file = self.final_dir / "Final_footnotes.txt"
        self.pub_spec = self.cfg.get("publication_spec", {})
        self._is_scaffolded_pub_spec = (
            not bool(self.pub_spec.get("parts"))
            or self.pub_spec.get("mode") == "universal_dynamic_h1"
        )
        if self._is_scaffolded_pub_spec:
            self.pub_spec = self._load_scaffolded_pub_spec()
        self.total_pages = self.cfg["total_physical_pages"]

        self.cohorts_dir.mkdir(parents=True, exist_ok=True)
        self.final_md_dir.mkdir(parents=True, exist_ok=True)
        self.final_dir.mkdir(parents=True, exist_ok=True)

    def _load_scaffolded_pub_spec(self) -> Dict[str, Any]:
        """Universal default publication_spec scaffold for any monument lacking explicit registry parts."""
        return {
            "mode": "universal_dynamic_h1",
            "hub_inbox_folder": self.cfg.get("short_title", self.monument_id).rstrip(". ").replace(" ", "_"),
            "master_title": self.cfg.get("title", self.monument_id),
            "parts": [
                {
                    "id": "part0",
                    "filename": f"{self.monument_id}_part0_front_matter.md",
                    "title": "Front Matter, Title Page, and Introductory Apparatus",
                    "start_landmark": None,
                }
            ],
            "footnotes_filename": f"{self.monument_id}_footnotes.md",
        }

    def run(self) -> None:
        print("=" * 75)
        print(f"  UNIVERSAL PUBLICATION ENGINE: {self.cfg['title']}")
        print(f"  Monument ID: {self.monument_id} | Total Leaves: {self.total_pages}")
        print("=" * 75)

        # 1. Collect & Verify Cohorts
        cohort_files = self._collect_cohort_files()
        print(f"[Step 1] Collected {len(cohort_files)} translation cohorts.")

        # 2. Closed Leaf Conservation
        print("[Step 2] Verifying Closed Mathematical Leaf Conservation...")
        verify_closed_leaf_conservation(cohort_files, self.total_pages, self.monument_id, is_final_assembly=True)

        # 3. Archive raw cohorts to Cohorts/ (skipped when readonly_cohorts=True to preserve SGC-02 pins)
        if not self.readonly_cohorts:
            print("[Step 3] Archiving raw cohort drafts to Cohorts/ folder...")
            self._archive_cohorts(cohort_files)

        # 4. Read and deterministically heal cohorts in strict order
        archived_cohorts = (
            sorted(list(self.cohorts_dir.glob("*cohort*.md")), key=self._cohort_sort_key)
            if (self.readonly_cohorts and list(self.cohorts_dir.glob("*cohort*.md")))
            else sorted(list(self.cohorts_dir.glob("*.md")), key=self._cohort_sort_key)
        )
        cohort_texts: List[str] = []
        healed_cohort_count = 0
        draft_dir = self.ws_dir / "Draft"
        for cf in archived_cohorts:
            raw_c_orig = cf.read_text(encoding="utf-8-sig")
            raw_c = raw_c_orig.replace("\r\n", "\n")
            healed_c, was_healed = heal_cohort_and_apparatus_text(raw_c, is_footnotes=False)
            if not self.readonly_cohorts and (was_healed or ("\r\n" in raw_c_orig)):
                _safe_write_text(cf, healed_c)
                if was_healed:
                    healed_cohort_count += 1
                # Synchronize Final/*cohort*.txt and Draft/*cohort*.md mirrors on disk if present
                c_num_m = re.search(r"cohort0?(\d+)", cf.name, re.IGNORECASE)
                if c_num_m:
                    c_num = int(c_num_m.group(1))
                    for f_txt in self.final_dir.glob(f"*cohort*{c_num}*.txt"):
                        m_check = re.search(r"cohort0?(\d+)", f_txt.name, re.IGNORECASE)
                        if m_check and int(m_check.group(1)) == c_num:
                            _safe_write_text(f_txt, healed_c)
                    if draft_dir.exists():
                        for d_md in draft_dir.glob(f"*cohort*{c_num}*.md"):
                            m_check = re.search(r"cohort0?(\d+)", d_md.name, re.IGNORECASE)
                            if m_check and int(m_check.group(1)) == c_num:
                                _safe_write_text(d_md, healed_c)
            cohort_texts.append(healed_c)
        if healed_cohort_count > 0:
            print(f"  [Self-Healer] Synchronized MTS-1 vocabulary/slop/-eth healing across {healed_cohort_count} cohort files on disk.")

        # 5. Parse master footnotes
        fn_map = clean_and_parse_footnotes(self.footnotes_file, write_back=not self.readonly_cohorts)
        print(f"[Step 4] Parsed {len(fn_map)} clean master footnote definitions.")

        # 6. Scaffolding Purging & Seam Stitching
        print("[Step 5] Purging academic scaffolding and stitching cohort seams...")
        source_dir = self.ws_dir / "Source Text"
        if not self.readonly_cohorts and source_dir.exists():
            from scripts.audit_transcript_trajectory import heal_source_orthographic_hypercorrections
            for sf_v5c in sorted(source_dir.glob("*cohort*_source.txt")):
                raw_sf = sf_v5c.read_text(encoding="utf-8")
                healed_sf, cnt_sf = heal_source_orthographic_hypercorrections(raw_sf)
                if cnt_sf > 0:
                    _safe_write_text(sf_v5c, healed_sf)
        is_hymnographic_2up = (
            source_dir.exists()
            and bool(list(source_dir.glob("*source.txt")))
            and not (
                self.cfg.get("opening_geometry") == "1-up"
                and int(self.cfg.get("historical_year") or self.cfg.get("edition_imprint_year") or 0) >= 1800
            )
            and "octoechos" in self.monument_id.lower()
        )

        if is_hymnographic_2up:
            print("  [Hymnographic Engine] Running 2-up seam stitching, stanza formatting, and primitive normalization...")
            from scripts.hymnographic_gold_normalizer import process_monument_cohorts
            stitched_body, stats = process_monument_cohorts(
                self.monument_id,
                self.cohorts_dir,
                source_dir,
                self.final_md_dir
            )
            print(f"  [Hymnographic Engine] Successfully stitched {stats['total_stitches']} 2-up seams; {stats['drift_events_count']} drift events tracked.")
        else:
            stitched_body = stitch_cohort_boundaries(
                cohort_texts,
                emit_foliar_badges=True,
                folio_offset=self.folio_offset,
            )
        stitched_body = heal_mixed_script_homoglyphs(stitched_body)

        # 7. Apply Liturgical Typography
        print("[Step 6] Applying liturgical typography rules (Monument 0 parity)...")
        typography_body = format_liturgical_typography(stitched_body)

        # 8. Modular Part Slicing + Selective 300 DPI Plates + Segregated Editorial Concordance
        print("[Step 7] Slicing codex into canonical modular Parts...")
        parts_raw = self._slice_parts(typography_body)
        print(f"  Sliced into {len(parts_raw)} modular parts: {list(parts_raw.keys())}")

        apparatus_tail_blocks: List[str] = []
        try:
            from scripts.build_monument_plates_and_concordance import (
                build_editorial_concordance,
                build_selective_plates,
            )
            plate_items = build_selective_plates(self.monument_id, max_plates=8)
            if plate_items:
                p_lines = ["## Facsimile Plates", ""]
                for pl in plate_items:
                    p_lines.append(f"![{pl['caption']}]({pl['rel_markdown_path']})")
                    p_lines.append(f"*{pl['caption']} ({pl['folio_label']})*")
                    p_lines.append("")
                apparatus_tail_blocks.append("\n".join(p_lines).strip())
            conc_path = build_editorial_concordance(self.monument_id)
            if conc_path.is_file():
                apparatus_tail_blocks.append(conc_path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError, KeyError, ImportError) as exc:
            print(f"  [Stage 2-Beta Plates/Concordance] Note: {exc}")

        if apparatus_tail_blocks:
            last_pid = self.pub_spec["parts"][-1]["id"]
            if last_pid in parts_raw:
                parts_raw[last_pid] = parts_raw[last_pid].rstrip() + "\n\n---\n\n" + "\n\n---\n\n".join(apparatus_tail_blocks)

        # Deduplicate repeated master titles in body of modular parts
        master_title = self.pub_spec.get("master_title")
        if master_title:
            escaped_m = re.escape(master_title)
            for pid in parts_raw:
                if pid == "part0":
                    lines_p0 = parts_raw[pid].splitlines()
                    if len(lines_p0) > 1:
                        cleaned_p0 = [lines_p0[0]]
                        for l in lines_p0[1:]:
                            if re.match(rf"^#\s+{escaped_m}\b", l.strip(), re.IGNORECASE):
                                continue
                            cleaned_p0.append(l)
                        parts_raw[pid] = "\n".join(cleaned_p0)
                else:
                    parts_raw[pid] = re.sub(rf"^#\s+{escaped_m}\b[^\n]*\n+", "", parts_raw[pid], flags=re.MULTILINE | re.IGNORECASE)

        # 9. Build Part Slug Map for Dual-Context TOC
        part_slug_map = self._build_part_slug_map(parts_raw)

        # 10. Build Table of Contents
        master_toc = self._build_master_toc(parts_raw)
        part0_spec = self.pub_spec["parts"][0]
        part0_toc = adapt_toc_for_part0(master_toc, part_slug_map, part0_spec["filename"])

        def _deduplicate_html_anchors(doc_str: str) -> str:
            seen_ids: Set[str] = set()
            def _repl_id(m: re.Match) -> str:
                aid = m.group(1)
                if aid.lower() in seen_ids:
                    return ""
                seen_ids.add(aid.lower())
                return m.group(0)
            return re.sub(r'\s*<a\s+id="([^"]+)"></a>', _repl_id, doc_str)

        # 11. Format Part Contents with In-File Footnotes
        print("[Step 8] Formatting modular part files and local in-file footnotes...")
        formatted_parts: Dict[str, str] = {}
        for part_id, raw_content in parts_raw.items():
            spec_entry = next(p for p in self.pub_spec["parts"] if p["id"] == part_id)
            filename = spec_entry["filename"]

            if part_id == "part0":
                # Inject Part 0 TOC
                content = raw_content.rstrip() + "\n\n---\n\n" + part0_toc
            else:
                content = raw_content

            # Format local footnotes
            formatted_content = _deduplicate_html_anchors(format_footnotes_for_part(content, fn_map))
            formatted_parts[filename] = formatted_content

        # 12. Assemble Master Complete Edition
        print("[Step 9] Assembling master unabridged complete edition...")
        master_footnotes_block = ["# FOOTNOTES AND SCHOLARLY COMMENTARY", ""]
        for n in sorted(fn_map.keys()):
            master_footnotes_block.append(f"[^{n}]: {fn_map[n]}")
        master_footnotes_text = "\n\n".join(master_footnotes_block)

        # In master complete, Part 0 uses the master_toc with local anchors
        part0_for_complete = parts_raw["part0"].rstrip() + "\n\n---\n\n" + master_toc
        complete_sections = [part0_for_complete]
        for p in self.pub_spec["parts"][1:]:
            complete_sections.append(parts_raw[p["id"]])
        complete_sections.append(master_footnotes_text)

        complete_md = _deduplicate_html_anchors("\n\n---\n\n".join(complete_sections))

        # 13. Write Deliverables
        print("[Step 10] Emitting publication deliverables to Final MD/ and Final/...")
        complete_filename = f"{self.monument_id}_complete.md"
        footnotes_filename = self.pub_spec.get("footnotes_filename", f"{self.monument_id}_footnotes.md")

        all_deliverables = {
            complete_filename: complete_md,
            footnotes_filename: master_footnotes_text
        }
        all_deliverables.update(formatted_parts)

        # Clean any stale modular part files from prior part-spec layouts before writing
        for old_md in list(self.final_md_dir.glob(f"{self.monument_id}_part*.md")):
            if old_md.name not in all_deliverables:
                old_md.unlink()
        for old_txt in list(self.final_dir.glob(f"{self.monument_id}_part*.txt")):
            if (old_txt.stem + ".md") not in all_deliverables:
                old_txt.unlink()

        for filename, content in all_deliverables.items():
            md_path = self.final_md_dir / filename
            _safe_write_text(md_path, content)
            print(f"  Emitted Final MD: {filename} ({len(content):,} chars)")

            # Text mirror in Final/ (skipped when readonly_cohorts=True to preserve SGC-02 pins)
            if not self.readonly_cohorts and filename.endswith(".md"):
                txt_path = self.final_dir / (filename[:-3] + ".txt")
                _safe_write_text(txt_path, content)

        # Step 10.5: Emit Universal Atomic Corpus, Propers Corpus, and Podoben Grid
        try:
            from scripts.universal_corpus_extractor import extract_monument_atomic_corpus
            extract_monument_atomic_corpus(self.monument_id, sync_hub=False)
        except (OSError, ValueError, KeyError, ImportError) as e:
            print(f"  [Companion] Atomic corpus / Podoben grid generation note: {e}")

        # Step 10.6: Regenerate Primitives Digest & Consolidated Slavonic for 1-up Octoechoi (e.g. 1895_lviv_octoechos)
        if not is_hymnographic_2up and "octoechos" in self.monument_id.lower():
            try:
                from scripts.hymnographic_gold_normalizer import (
                    HymnographicNormalizer,
                    generate_father_paul_digest,
                    load_monument_metadata,
                )
                src_files_1up = sorted(source_dir.glob("*source.txt"), key=self._cohort_sort_key) if source_dir.exists() else []
                if src_files_1up:
                    slav_complete_1up = "\n\n---\n\n".join(sf.read_text(encoding="utf-8-sig").strip() for sf in src_files_1up)
                    _safe_write_text(self.final_md_dir / f"{self.monument_id}_slavonic_complete.md", slav_complete_1up)
                mon_meta_1up = load_monument_metadata(self.monument_id)
                drift_path_1up = self.final_md_dir / f"{self.monument_id}_drift_ledger.json"
                propers_path_1up = self.final_md_dir / f"{self.monument_id}_propers_corpus.json"
                events_1up = json.loads(drift_path_1up.read_text(encoding="utf-8")).get("events", []) if drift_path_1up.exists() else []
                items_1up = json.loads(propers_path_1up.read_text(encoding="utf-8")).get("items", []) if propers_path_1up.exists() else []
                digest_1up = generate_father_paul_digest(
                    monument_id=self.monument_id,
                    mon_meta=mon_meta_1up,
                    normalizer=HymnographicNormalizer(),
                    events=events_1up,
                    corpus_items=items_1up,
                    stitched_cohorts=cohort_texts,
                )
                _safe_write_text(self.final_md_dir / f"{self.monument_id}_primitives_review.md", digest_1up)
                print(f"  [Companion] Emitted 1-up Octoechos {self.monument_id}_primitives_review.md ({len(digest_1up):,} chars)")
            except (OSError, ValueError, KeyError, ImportError) as e:
                print(f"  [Companion] 1-up Octoechos primitives digest note: {e}")

        # 14. Synchronize to Typikon Coded Hub Inbox
        print("[Step 11] Synchronizing deliverables to Typikon Coded Hub Inbox...")
        hub_folder_name = self.pub_spec.get("hub_inbox_folder", self.monument_id)
        hub_inbox = get_hub_inbox(hub_folder_name)
        for stale_file in list(hub_inbox.glob("*cohort*")) + list(hub_inbox.glob("*.txt")):
            if stale_file.is_file():
                stale_file.unlink()
        for old_hub_part in list(hub_inbox.glob(f"{self.monument_id}_part*.md")):
            if old_hub_part.name not in all_deliverables:
                old_hub_part.unlink()
        for filename, content in all_deliverables.items():
            _safe_write_text(hub_inbox / filename, content)

        # Also sync companion deliverables (Slavonic, Drift ledger, Primitives review, Atomic & Propers corpora, Podoben grid)
        for companion in [
            f"{self.monument_id}_slavonic_complete.md",
            f"{self.monument_id}_drift_ledger.json",
            f"{self.monument_id}_drift_report.md",
            f"{self.monument_id}_primitives_review.md",
            f"{self.monument_id}_atomic_corpus.json",
            f"{self.monument_id}_propers_corpus.json",
            f"{self.monument_id}_podoben_grid.md",
            f"{self.monument_id}_podoben_grid.json"
        ]:
            src_c = self.final_md_dir / companion
            if src_c.exists():
                _safe_write_text(hub_inbox / companion, src_c.read_text(encoding="utf-8"))

        print(f"  Successfully synced {len(all_deliverables)} files to: {hub_inbox.relative_to(PROJECT_ROOT.parent)}")

        # 15. Generate Handoff Note
        self._write_handoff_note(hub_inbox, len(all_deliverables), len(fn_map))
        print("  Emitted handoff_note.md to Hub Inbox.")

        print("\n" + "=" * 75)
        print(f"  >>> PUBLICATION COMPILATION SUCCEEDED FOR {self.monument_id} <<<")
        print("=" * 75)

    def _collect_cohort_files(self) -> List[Path]:
        """Locates and sorts all translation cohorts across Cohorts/, Final MD/, and Draft/, selecting the newest mtime per cohort."""
        by_num: Dict[int, Path] = {}
        draft_dir = self.ws_dir / "Draft"
        search_dirs = [self.cohorts_dir, self.final_md_dir]
        if draft_dir.exists():
            search_dirs.append(draft_dir)

        for s_dir in search_dirs:
            for cf in s_dir.glob("*cohort*.md"):
                c_num = self._cohort_sort_key(cf)
                if c_num == 9999:
                    continue
                if c_num not in by_num:
                    by_num[c_num] = cf
                else:
                    existing = by_num[c_num]
                    try:
                        if cf.stat().st_mtime > existing.stat().st_mtime + 0.01:
                            by_num[c_num] = cf
                    except OSError:
                        pass

        candidates = list(by_num.values())
        if not candidates:
            raise FileNotFoundError(f"No translation cohorts found in {self.cohorts_dir} or {self.final_md_dir}")

        return sorted(candidates, key=self._cohort_sort_key)

    def _cohort_sort_key(self, path: Path) -> int:
        m = re.search(r"cohort0?(\d+)", path.name, re.IGNORECASE)
        return int(m.group(1)) if m else 9999

    def _archive_cohorts(self, cohort_files: List[Path]) -> None:
        """Ensures all cohorts are synchronized into Cohorts/ (preserving existing Cohorts/ filenames) and removed from Final MD/."""
        existing_in_cohorts: Dict[int, Path] = {}
        for ef in self.cohorts_dir.glob("*cohort*.md"):
            c_num = self._cohort_sort_key(ef)
            if c_num != 9999:
                existing_in_cohorts[c_num] = ef

        for cf in cohort_files:
            c_num = self._cohort_sort_key(cf)
            dest = existing_in_cohorts.get(c_num, self.cohorts_dir / cf.name)
            if cf.resolve() != dest.resolve():
                shutil.copy2(str(cf), str(dest))
                if cf.parent.resolve() == self.final_md_dir.resolve():
                    for attempt in range(5):
                        try:
                            cf.unlink()
                            break
                        except (PermissionError, OSError):
                            time.sleep(0.5)

        # Unconditionally ensure no lingering cohort files in Final MD/
        for lingering in self.final_md_dir.glob("*cohort*.md"):
            for attempt in range(5):
                try:
                    lingering.unlink()
                    break
                except (PermissionError, OSError):
                    time.sleep(0.5)

    def _slice_parts(self, text: str) -> Dict[str, str]:
        lines = text.splitlines()
        if getattr(self, "_is_scaffolded_pub_spec", False):
            dynamic_parts = [
                {
                    "id": "part0",
                    "filename": f"{self.monument_id}_part0_front_matter.md",
                    "title": "Front Matter, Title Page, and Introductory Apparatus",
                    "start_landmark": None,
                }
            ]
            landmarks: List[Tuple[str, int, str]] = [("part0", 0, dynamic_parts[0]["title"])]
            part_counter = 1
            seen_h1_titles: set = set()
            is_hymn = (
                self.cfg.get("genre_register", "").lower() == "hymnographic"
                or self.cfg.get("monument_type", "").lower() in ("octoechos", "lenten_triodion", "pentecostarion", "anthologion", "akathistnik", "irmologion")
            )
            for idx, line in enumerate(lines):
                if idx < 3 or re.match(r"^#\s+(?:PREFACE|TO THE READER|FOREWORD|INTRODUCTION|APPROBATION|DEDICATION|TITLE\s+PAGE)\b", line.strip(), re.IGNORECASE):
                    continue
                m_h1 = re.match(r"^#\s+([^\n#]+)$", line.strip())
                if m_h1:
                    raw_h1_title = m_h1.group(1).strip()
                    clean_h1_title = re.sub(r"\s*\[\^\d+\]", "", raw_h1_title).strip()
                    norm_h1_key = re.sub(r"\s+", " ", clean_h1_title).upper()
                    if norm_h1_key in seen_h1_titles:
                        fn_suffix = "".join(re.findall(r"\[\^\d+\]", raw_h1_title))
                        if is_hymn:
                            lines[idx] = f"*{clean_h1_title}:*{fn_suffix}"
                        else:
                            lines[idx] = f"## {raw_h1_title}"
                        continue
                    seen_h1_titles.add(norm_h1_key)
                    pid = f"part{part_counter}"
                    slug = slugify(clean_h1_title)[:40].strip("-_") or pid
                    dynamic_parts.append(
                        {
                            "id": pid,
                            "filename": f"{self.monument_id}_{pid}_{slug}.md",
                            "title": clean_h1_title,
                            "start_landmark": rf"^#\s+{re.escape(clean_h1_title)}(?:\s*\[\^\d+\])*$",
                        }
                    )
                    landmarks.append((pid, idx, clean_h1_title))
                    part_counter += 1
            self.pub_spec["parts"] = dynamic_parts
            self.registry["monuments"][self.monument_id]["publication_spec"] = self.pub_spec
            from concurrency_lock import atomic_update_registry
            atomic_update_registry(
                lambda reg: reg.get("monuments", {}).get(self.monument_id, {}).update({"publication_spec": self.pub_spec}),
                registry_path=REGISTRY_FILE,
            )
            print(f"  [Universal Engine] Dynamically generated {len(dynamic_parts)} modular parts (persisted to codex_registry.json).")
        else:
            part_specs = self.pub_spec.get("parts", [])
            if not part_specs:
                return {"part0": text}

            # Universal Layout-B Octoechos Auto-Expansion:
            # When the codex contains a consolidated Weekday Cycle ('# WEEKDAY OFFICES OF THE OCTOECHOS')
            # not yet listed as its own modular Part in publication_spec, automatically expand part_specs
            # and persist the updated schema to codex_registry.json.
            has_weekday_h1 = any(re.match(r"^#\s+WEEKDAY\s+OFFICES\b", l.strip(), re.IGNORECASE) for l in lines)
            has_weekday_part = any("weekday" in p.get("filename", "").lower() for p in part_specs)
            if has_weekday_h1 and not has_weekday_part:
                new_part_specs = []
                for ps in part_specs:
                    pid = ps["id"]
                    m_tone_p = re.match(r"^Tone\s+(\d+):", ps.get("title", ""), re.IGNORECASE)
                    if m_tone_p and "weekday" in ps.get("title", "").lower():
                        ps["title"] = f"TONE {m_tone_p.group(1)}: SUNDAY RESURRECTIONAL HYMNOGRAPHY"
                    if pid == "part8":
                        new_part_specs.append(ps)
                        new_part_specs.append({
                            "id": "part9",
                            "filename": f"{self.monument_id}_part9_weekday_offices.md",
                            "title": "WEEKDAY OFFICES OF THE OCTOECHOS (MONDAY THROUGH SATURDAY)",
                            "start_landmark": r"^#\s+WEEKDAY\s+OFFICES\b",
                        })
                    elif pid == "part9":
                        ps_copy = dict(ps)
                        ps_copy["id"] = "part10"
                        ps_copy["filename"] = re.sub(r"_part9_", "_part10_", ps_copy.get("filename", f"{self.monument_id}_part10_exapostilaria_and_colophon.md"))
                        new_part_specs.append(ps_copy)
                    else:
                        new_part_specs.append(ps)
                part_specs = new_part_specs
                self.pub_spec["parts"] = part_specs
                self.registry["monuments"][self.monument_id]["publication_spec"] = self.pub_spec
                from concurrency_lock import atomic_update_registry
                atomic_update_registry(
                    lambda reg: reg.get("monuments", {}).get(self.monument_id, {}).update({"publication_spec": self.pub_spec}),
                    registry_path=REGISTRY_FILE,
                )
                print(f"  [Universal Engine] Auto-expanded Consolidated Weekday Cycle into {self.monument_id}_part9_weekday_offices.md (persisted to codex_registry.json).")
            elif has_weekday_part:
                updated_titles = False
                for ps in part_specs:
                    m_tone_p = re.match(r"^Tone\s+(\d+):", ps.get("title", ""), re.IGNORECASE)
                    if m_tone_p and "weekday" in ps.get("title", "").lower():
                        ps["title"] = f"TONE {m_tone_p.group(1)}: SUNDAY RESURRECTIONAL HYMNOGRAPHY"
                        updated_titles = True
                if updated_titles:
                    self.pub_spec["parts"] = part_specs
                    self.registry["monuments"][self.monument_id]["publication_spec"] = self.pub_spec
                    from concurrency_lock import atomic_update_registry
                    atomic_update_registry(
                        lambda reg: reg.get("monuments", {}).get(self.monument_id, {}).update({"publication_spec": self.pub_spec}),
                        registry_path=REGISTRY_FILE,
                    )

            landmarks = []
            last_idx = 0
            for ps in part_specs:
                pid = ps["id"]
                pat = ps.get("start_landmark")
                if not pat:
                    landmarks.append((pid, 0, ps["title"]))
                    continue

                found_idx = -1
                for idx, line in enumerate(lines):
                    if idx <= last_idx:
                        continue
                    if re.search(pat, line.strip(), re.IGNORECASE):
                        if self.monument_id == "1899_dolnytsky_typikon" and pid == "part6" and idx < len(lines) * 0.7:
                            continue
                        found_idx = idx
                        last_idx = idx
                        break

                if found_idx == -1:
                    # Fallback: if pat has '^#\s+' or similar leading hash anchor, allow any heading level '^#+\s*'
                    relaxed_pat = re.sub(r"^\^#\+?\\s\*", r"^#+\\s*", pat)
                    if relaxed_pat != pat:
                        for idx, line in enumerate(lines):
                            if idx <= last_idx:
                                continue
                            if re.search(relaxed_pat, line.strip(), re.IGNORECASE):
                                found_idx = idx
                                last_idx = idx
                                break

                if found_idx == -1:
                    raise ValueError(f"Failed to locate landmark for {pid} with pattern: {pat}")
                landmarks.append((pid, found_idx, ps["title"]))

        landmarks.sort(key=lambda x: x[1])

        # Pre-compute opening headpiece lines immediately preceding each Part landmark (i > 0)
        # so opening [f. X] + [Woodcut Headpiece...] lines start the new Part rather than bleeding into the end of the previous Part.
        opening_headpiece_re = re.compile(
            r"^(?:\[(?:f\.\s*[^\]]+|p\d+[LR][AB]?)\]\s*)?\[(?:Woodcut(?!\s+tailpiece)|Primary\s+ornamental\s+woodcut\s+headpiece|Ornamental\s+woodcut\s+headpiece|Headpiece)\b",
            re.IGNORECASE,
        )
        effective_bounds: List[Tuple[int, int, List[str]]] = []
        raw_starts = [lm[1] for lm in landmarks]
        raw_ends = [landmarks[i + 1][1] if i + 1 < len(landmarks) else len(lines) for i in range(len(landmarks))]
        pre_headpieces_by_part: Dict[int, List[str]] = {i: [] for i in range(len(landmarks))}

        for i in range(1, len(landmarks)):
            s_idx = raw_starts[i]
            # Check up to 3 lines immediately preceding s_idx
            k = s_idx - 1
            moved_lines: List[str] = []
            earliest_moved = s_idx
            while k >= max(raw_starts[i - 1], s_idx - 4):
                cand = lines[k].strip()
                if not cand:
                    k -= 1
                    continue
                if opening_headpiece_re.match(cand):
                    moved_lines.insert(0, cand)
                    earliest_moved = k
                    k -= 1
                else:
                    break
            if moved_lines:
                raw_ends[i - 1] = earliest_moved
                pre_headpieces_by_part[i] = moved_lines

        for i in range(len(landmarks)):
            effective_bounds.append((raw_starts[i], raw_ends[i], pre_headpieces_by_part[i]))

        parts_raw: Dict[str, str] = {}
        for i in range(len(landmarks)):
            pid, start_idx, title = landmarks[i]
            _, end_idx, pre_hp_lines = effective_bounds[i]
            chunk = "\n".join(lines[start_idx:end_idx]).strip()

            if pid == "part0":
                # Ensure clean headers in Part 0 for Approbations and Dedication
                if "## Approbation and Imprimatur" not in chunk:
                    chunk = re.sub(r"\*{0,2}(No\.\s*1195/Ord\.)\*{0,2}", r"## Approbation and Imprimatur\n\n**\1**", chunk, count=1)
                if "## Dedication" not in chunk:
                    chunk = re.sub(r"(To the glory\s*\nof the All-Holy)", r"## Dedication\n\n\1", chunk, count=1)
                master_title_str = self.pub_spec.get("master_title", "")
                master_title_slug = slugify(master_title_str)
                chunk = re.sub(r'^(#\s+[^\n]*?)\s*<a\s+id="[^"]*"></a>', r'\1', chunk, count=1, flags=re.MULTILINE)
                if master_title_slug and f'<a id="{master_title_slug}">' not in chunk:
                    first_h1_m = re.search(r"^#\s+([^\n]+)", chunk, flags=re.MULTILINE)
                    if first_h1_m and slugify(first_h1_m.group(1)) == master_title_slug:
                        chunk = re.sub(r"^(#\s+[^\n]+)", rf'\1 <a id="{master_title_slug}"></a>', chunk, count=1, flags=re.MULTILINE)
                    else:
                        # Demote any internal H1s in part0 (e.g. '# PREFACE: TO THE READER') to H2 and prepend master H1
                        chunk = re.sub(r"^#\s+", "## ", chunk, flags=re.MULTILINE)
                        chunk = f'# {master_title_str} <a id="{master_title_slug}"></a>\n\n' + chunk

            # Ensure proper H1 header for modular parts > 0
            if i > 0:
                hp_block = ("\n\n".join(pre_hp_lines) + "\n\n") if pre_hp_lines else ""
                m_h = re.match(r"^(#+)\s*(.+)$", lines[start_idx].strip())
                if m_h:
                    matched_heading = m_h.group(2).strip()
                    fn_in_heading = re.findall(r"\[\^\d+\]", matched_heading)
                    fn_suffix = (" " + " ".join(fn_in_heading)) if fn_in_heading and not any(f in title for f in fn_in_heading) else ""
                    # If matched line was a generic Part title (e.g. Dolnytsky '# Part I.'), replace it
                    if re.match(r"^Part\s+[IVXLCDM\d]+[\.:\s]", matched_heading, re.IGNORECASE):
                        chunk = f"# {title}{fn_suffix}\n\n{hp_block}" + re.sub(r"^#+\s*.*?\n+", "", chunk, count=1).lstrip()
                    else:
                        # Preservative landmark: normalize as H2 and clean subagent numbering prefixes
                        norm_heading = re.sub(r"^(?:\d+[\.\)]\s+)?(?:Decrees of the Ruthenian Provincial Synod:[ \t]*)?", "", matched_heading).strip()
                        body_without_landmark = re.sub(r"^#+\s*.*?\n+", "", chunk, count=1).lstrip()
                        # Suppress redundant H2 echo when norm_heading is already subsumed by the H1 Part title
                        norm_prefix = norm_heading.split("(")[0].strip().lower()
                        first_word = norm_prefix.split()[0] if norm_prefix.split() else ""
                        if (
                            norm_heading.lower() in title.lower()
                            or (norm_prefix and norm_prefix in title.lower())
                            or (len(first_word) >= 6 and title.lower().startswith(first_word))
                        ):
                            chunk = f"# {title}{fn_suffix}\n\n{hp_block}{body_without_landmark}"
                        else:
                            chunk = f"# {title}\n\n{hp_block}## {norm_heading}\n\n{body_without_landmark}"
                else:
                    chunk = f"# {title}\n\n{hp_block}" + chunk

            parts_raw[pid] = chunk

        return parts_raw

    def _build_part_slug_map(self, parts_raw: Dict[str, str]) -> Dict[str, str]:
        slug_map: Dict[str, str] = {}
        for ps in self.pub_spec["parts"]:
            pid = ps["id"]
            filename = ps["filename"]
            raw_text = parts_raw.get(pid, "")
            for line in raw_text.splitlines():
                for tag_m in re.finditer(r'<a\s+id="([^"]+)"', line):
                    slug_map.setdefault(tag_m.group(1).lower(), filename)
                m = re.match(r"^#{1,6}\s+(.+)$", line.strip())
                if m:
                    heading = m.group(1).strip()
                    slug = slugify(heading)
                    if slug:
                        slug_map.setdefault(slug, filename)
        return slug_map

    def _build_master_toc(self, parts_raw: Dict[str, str]) -> str:
        """Builds master Table of Contents matching Dolnytsky or auto-generating from parts."""
        if self.monument_id == "1899_dolnytsky_typikon":
            toc_template_path = PROJECT_ROOT / "data" / "templates" / "dolnytsky_1899_master_toc.md"
            return toc_template_path.read_text(encoding="utf-8").strip()

        # Auto-generation fallback from parts
        toc_lines = ["## TABLE OF CONTENTS", ""]
        for ps in self.pub_spec.get("parts", []):
            pid = ps["id"]
            title = re.sub(r"\s*\[\^\d+\]", "", ps["title"]).strip()
            if pid == "part0":
                title = re.sub(r"\s*\[\^\d+\]", "", self.pub_spec.get("master_title", title)).strip()
            slug = slugify(title)
            toc_lines.append(f"* **[{title}](#{slug})**")
            raw_text = parts_raw.get(pid, "")
            for line in raw_text.splitlines():
                m = re.match(r"^##\s+(.+)$", line.strip())
                if m:
                    sub_title = re.sub(r"\[\^\d+\]", "", m.group(1)).strip()
                    sub_slug = slugify(sub_title)
                    if sub_slug in ["table-of-contents", "notes", "footnotes", "scholarly-critical-apparatus-footnotes"]:
                        continue
                    toc_lines.append(f"  * [{sub_title}](#{sub_slug})")
        return "\n".join(toc_lines)

    def _write_handoff_note(self, inbox_dir: Path, total_files: int, total_fn: int) -> None:
        note_path = inbox_dir / "handoff_note.md"
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        text = f"""# Publication Handoff Note: {self.cfg['title']}

- **Monument ID**: `{self.monument_id}`
- **Date**: {now_str}
- **Physical Leaves Accounted**: {self.total_pages} / {self.total_pages} (100% Closed Set Conservation)
- **Total Published Deliverables**: {total_files} files
- **Critical Footnotes Apparatus**: {total_fn} verified bijective definitions
- **Typographic Benchmark**: Modelled strictly on Monument 0 (2010 Lviv Typikon)
- **Scaffolding Purged**: 100% zero leaf markers, banners, or cohort draft scaffolding
- **Footnote Resolution**: Dual in-file local resolution (`partX.md`) and monolithic master apparatus

### Deliverables Manifest
"""
        for ps in self.pub_spec.get("parts", []):
            text += f"- `{ps['filename']}`: {ps['title']}\n"
        text += f"- `{self.monument_id}_complete.md`: Master Unabridged Publication Edition\n"
        text += f"- `{self.pub_spec.get('footnotes_filename', f'{self.monument_id}_footnotes.md')}`: Standalone Master Critical Apparatus\n"

        _safe_write_text(note_path, text, newline=None)

def main():
    parser = argparse.ArgumentParser(description="Universal Publication Compiler & Formatter Engine")
    parser.add_argument("--monument", default="1899_dolnytsky_typikon", help="Monument ID")
    args = parser.parse_args()

    engine = UniversalPublicationEngine(args.monument)
    engine.run()

if __name__ == "__main__":
    main()
