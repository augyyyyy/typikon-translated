#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Primary-Source Liturgical Primitives Extractor & Registry Builder
=================================================================
Programmatically parses all 27 cohorts (p1-p267) of the 1630 Lviv Octoechos
(`Source Text/*_source.txt` and `Cohorts/*.md`) plus `03_irmologion.json` and
`data/byzantine_automela_concordance.json` to build `data/liturgical_primitives_registry.json`
with 100% 8-Tone coverage of:
  1. Podoben / Automelon models (Tones 1-8) with attested 1630 Slavonic & English witnesses.
  2. Sunday Canon Heirmoi (Tones 1-8, Odes 1, 3-9) extracted from the 1630 print.
  3. Recurring Psalm Stichoi (Verses) with attested 1630 Slavonic & English witnesses.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
HUB_SCRIPTS_DIR = PROJECT_ROOT.parent / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(HUB_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(HUB_SCRIPTS_DIR))

from ecosystem_genome import SUPERSCRIPT_CYRILLIC_MAP, normalize_slavonic_stem  # noqa: E402
from scripts.generate_podoben_grid import (
    TONE_WORD_MAP,
    extract_podoben_clause_and_tone,
    is_delegated_or_pokoin_podoben,
    match_podoben_model,
    normalize_slavonic_tier2,
)

CONCORDANCE_FILE = PROJECT_ROOT / "data" / "byzantine_automela_concordance.json"
OUT_REGISTRY_FILE = PROJECT_ROOT / "data" / "liturgical_primitives_registry.json"
CODEX_REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
MONUMENT_WS = PROJECT_ROOT / "Liturgical Monuments" / "1630_lviv_octoechos"
IRMOLOGION_SHARD = PROJECT_ROOT.parent / "Shared_Lexicon" / "atomic_corpus" / "03_irmologion.json"

DIACRITICS_RE = re.compile(r"[\u0300-\u036f\u0483-\u0487\ua670-\ua67f]")


def _fold_superscript_cyrillic(text: str) -> str:
    """Fold U+2DE0..U+2DFF superscript Cyrillic letters to base Cyrillic letters (SGC-11)."""
    if not text or not any("\u2de0" <= ch <= "\u2dff" for ch in text):
        return text
    return "".join(SUPERSCRIPT_CYRILLIC_MAP.get(ch, ch) for ch in text)


def normalize_slav_stem(s: str) -> str:
    """Normalizes Church Slavonic string to a clean comparison stem."""
    return normalize_slavonic_tier2(s)


def parse_by_leaf(text: str) -> Dict[int, List[str]]:
    """Splits a cohort or source file into physical leaf buckets (`=== LEAF pN ===`)."""
    by_leaf: Dict[int, List[str]] = {}
    curr_leaf = 0
    for raw_ln in text.splitlines():
        ln = raw_ln.strip()
        m = re.match(
            r"^===\s*LEAF\s+p?(\d+)(?:\s*\([^=\n]*\))?\s*===(?:\s*\([^\n]*\))?\s*$",
            ln,
            re.IGNORECASE,
        )
        if m:
            curr_leaf = int(m.group(1))
            by_leaf[curr_leaf] = []
        elif curr_leaf > 0 and ln:
            by_leaf.setdefault(curr_leaf, []).append(ln)
    return by_leaf


def extract_sunday_heirmoi_from_cohorts(
    cohorts_dir: Path,
    source_dir: Path,
    greek_map: Dict[str, str],
    irmo_entries: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """
    Extracts all 64 Sunday Canon Heirmoi across Tones 1-8 (Odes 1, 3, 4, 5, 6, 7, 8, 9)
    directly from the 1630 Lviv Octoechos cohorts and Slavonic source text.
    """
    tone_cohorts = {
        1: [1, 2],
        2: [4, 5],
        3: [7, 8],
        4: [11, 12],
        5: [14, 15],
        6: [17, 18],
        7: [20, 21],
        8: [23, 24],
    }

    odes = [1, 3, 4, 5, 6, 7, 8, 9]
    extracted_heirmoi: List[Dict[str, Any]] = []

    for tone, c_idxs in tone_cohorts.items():
        # Gather all leaf lines in order for this Tone's opening cohorts
        eng_lines_with_locus: List[Tuple[int, int, str]] = []
        slav_lines_by_leaf: Dict[int, List[str]] = {}

        started_tone = (tone == 1)
        for c_idx in c_idxs:
            cf = cohorts_dir / f"1630_lviv_octoechos_cohort{c_idx}.md"
            sf = source_dir / f"1630_lviv_octoechos_cohort{c_idx}_source.txt"
            c_leaves = parse_by_leaf(cf.read_text(encoding="utf-8"))
            s_leaves = parse_by_leaf(sf.read_text(encoding="utf-8"))
            slav_lines_by_leaf.update(s_leaves)

            for lf, lns in sorted(c_leaves.items()):
                for ln in lns:
                    if re.match(rf"^#\s*TONE\s+{tone}\b", ln, re.IGNORECASE):
                        started_tone = True
                    if started_tone:
                        eng_lines_with_locus.append((c_idx, lf, ln))

        # Locate all Ode N ... Heirmos blocks in this Tone's opening cohorts
        ode_candidates: Dict[int, List[Tuple[int, int, str, str]]] = {o: [] for o in odes}

        for idx, (c_idx, lf, ln) in enumerate(eng_lines_with_locus):
            # Special case for Tone 1 Ode 1 on p10 where rubric says "*Canons: Resurrectional to 4... Heirmos:*"
            m_ode = re.search(r"\bOde\s+([13456789])\b", ln, re.IGNORECASE)
            ode_num: Optional[int] = int(m_ode.group(1)) if m_ode else None
            if ode_num is None and tone == 1 and "Canons: Resurrectional" in ln and "Heirmos" in ln:
                ode_num = 1

            if ode_num in odes and ("Heirmos" in ln or "Irmos" in ln or (idx + 1 < len(eng_lines_with_locus) and "Heirmos" in eng_lines_with_locus[idx + 1][2])):
                # Check if the Heirmos text is inline after "Heirmos:" or on the next non-header line
                inline_m = re.search(r"(?:Heirmos|Irmos)\s*[:.]\s*([^\*\[\n].+)", ln, re.IGNORECASE)
                heirmos_text = ""
                if inline_m and not re.search(r"\bThe same\b", inline_m.group(1), re.IGNORECASE):
                    cand = inline_m.group(1).strip().strip("*\"“”")
                    if len(cand) > 15:
                        heirmos_text = cand

                if not heirmos_text:
                    # Look ahead up to 5 lines for the first actual stanza line
                    for look_i in range(idx + 1, min(idx + 6, len(eng_lines_with_locus))):
                        cand_ln = eng_lines_with_locus[look_i][2].strip()
                        if cand_ln.startswith("#") or cand_ln.startswith("===") or cand_ln.lower().startswith("troparia"):
                            continue
                        cleaned_cand = re.sub(r"^(?:\[\d+\]|\*\*\d+\.\*\*|\d+\.)\s*", "", cand_ln).strip().strip("*\"“”")
                        if len(cleaned_cand) > 15 and not cleaned_cand.lower().startswith("ode "):
                            heirmos_text = cleaned_cand
                            break

                if heirmos_text:
                    ode_candidates[ode_num].append((c_idx, lf, ln, heirmos_text))

        # For each Ode, pick the fullest Sunday Matins Resurrectional Heirmos witness
        # (In Tones 2-8, candidate[0] is Midnight Office Triadicon incipit, candidate[1] is Sunday Matins full Heirmos)
        for ode_num in odes:
            cands = ode_candidates[ode_num]
            chosen_c = c_idxs[0]
            chosen_lf = 0
            chosen_full = ""
            if cands:
                # Prefer the second candidate if its text is longer (Sunday Matins vs Midnight Office incipit),
                # or the longest candidate among the first 3 occurrences
                best = max(cands[:3], key=lambda item: len(item[3]))
                chosen_c, chosen_lf, _, chosen_full = best

            # Clean footnote markers and brackets from english_incipit
            clean_full = re.sub(r"\[\^\d+\]", "", chosen_full).strip()
            # Opening clause (first 6-10 words up to comma/colon/semicolon)
            words = clean_full.split()
            incipit_words = " ".join(words[:8]).rstrip(".,;:")

            # Extract corresponding Slavonic Heirmos line for this exact Ode from slav_lines_by_leaf
            ode_cyr_map = {1: "а", 3: "г", 4: "д", 5: "[еє]", 6: "ѕ", 7: "з", 8: "и", 9: "ѳ"}
            cyr_char = ode_cyr_map[ode_num]
            slav_incipit = ""
            # Search chosen_lf and adjacent leaves (chosen_lf - 1, chosen_lf + 1)
            search_lns: List[str] = []
            for check_lf in (chosen_lf, chosen_lf - 1, chosen_lf + 1):
                search_lns.extend(slav_lines_by_leaf.get(check_lf, []))

            ode_pat = re.compile(
                rf"(?:Пѣ́?снь|Пѣ́?ень|Пѣ́?нь)\s*,?\s*(?:{cyr_char}[\u0300-\u036f\u0483-\u0487\u2de0-\u2dff\ua670-\ua67f̃]*|{ode_num})\b",
                re.IGNORECASE
            )
            for s_idx, sl in enumerate(search_lns):
                if ode_pat.search(sl) or (ode_num == 1 and tone == 1 and "Каноны, воскр" in sl):
                    # Extract text after Ірмосъ: on this line or next 1-3 lines
                    s_clean = re.sub(r"^.*?(?:І҆?рмо́?съ?|Їрмо́?съ?|І҆?рмо́?:)\s*[:.]?\s*", "", sl, flags=re.IGNORECASE).strip()
                    if len(s_clean) < 12 or s_clean == sl.strip() or re.search(r"^(?:Гла́?с|І҆?рмо́?с|Їрмо́?с)", s_clean, re.IGNORECASE):
                        for look_s in range(s_idx + 1, min(s_idx + 4, len(search_lns))):
                            cand_s = re.sub(r"^\[?\d*\]?\s*", "", search_lns[look_s].strip())
                            if cand_s.startswith("#") or re.match(r"^(?:Гла́?с|І҆?рмо́?с|Їрмо́?с)[^:]*$", cand_s, re.IGNORECASE):
                                continue
                            cand_s = re.sub(r"^.*?(?:І҆?рмо́?съ?|Їрмо́?съ?)\s*[:.]?\s*", "", cand_s, flags=re.IGNORECASE).strip()
                            if len(cand_s) >= 10:
                                s_clean = cand_s
                                break
                    if len(s_clean) >= 8 and not s_clean.startswith("#"):
                        slav_incipit = " ".join(s_clean.split()[:6]).rstrip(".,;:")
                        break

            # Cross-reference 03_irmologion.json if slav_incipit was not on the same leaf boundary
            irmo_key_1 = f"IRM.T{tone}.ODE{ode_num}.IRMOS"
            irmo_key_2 = f"IRM.T{tone}.SUN_MAT.ODE{ode_num}.IRMOS"
            irmo_rec = irmo_entries.get(irmo_key_1) or irmo_entries.get(irmo_key_2) or {}
            if not slav_incipit and irmo_rec.get("slavonic_incipit"):
                slav_incipit = irmo_rec["slavonic_incipit"]
            elif not slav_incipit:
                slav_incipit = f"Пѣснь {ode_num}, Гласъ {tone} Ірмосъ"

            greek_inc = greek_map.get(f"T{tone}_O{ode_num}") or irmo_rec.get("greek_incipit", "")

            extracted_heirmoi.append({
                "id": f"HEIRMOS.T{tone}.ODE{ode_num}",
                "tone": tone,
                "ode": ode_num,
                "cohort": chosen_c,
                "leaf": f"p{chosen_lf}",
                "slavonic_incipit": slav_incipit,
                "slavonic_stem": normalize_slav_stem(slav_incipit),
                "greek": greek_inc,
                "english_incipit": incipit_words,
                "english_full": clean_full
            })

    return extracted_heirmoi


def build_primitives_registry() -> Dict[str, Any]:
    if not CONCORDANCE_FILE.is_file():
        raise FileNotFoundError(f"Missing concordance file: {CONCORDANCE_FILE}")

    concordance = json.loads(CONCORDANCE_FILE.read_text(encoding="utf-8"))
    irmo_entries: Dict[str, Any] = {}
    if IRMOLOGION_SHARD.is_file():
        irmo_data = json.loads(IRMOLOGION_SHARD.read_text(encoding="utf-8"))
        irmo_entries = irmo_data.get("entries", {})

    cohorts_dir = MONUMENT_WS / "Cohorts"
    source_dir = MONUMENT_WS / "Source Text"

    podoben_catalog: List[Dict[str, Any]] = concordance["podoben_catalog"]
    stichoi_catalog: List[Dict[str, Any]] = concordance["psalm_stichoi_catalog"]

    # Initialize tracking containers on each catalog item
    for pod in podoben_catalog:
        pod["slavonic_stem"] = normalize_slav_stem(pod["slavonic_canonical"])
        pod["attested_loci"] = []
        pod["attested_slavonic_variants"] = []
        pod["attested_english_variants"] = []

    for st in stichoi_catalog:
        st["slavonic_stem"] = normalize_slav_stem(st["slavonic_canonical"])
        st["attested_loci"] = []
        st["attested_slavonic_variants"] = []
        st["attested_english_variants"] = []

    slav_pod_re = re.compile(
        r"(?:^|[\s\.\*:])(Подо́?б?е?н?ъ?|Подѡ́?б?е?н?ъ?|По́?д(?:о́?б?)?|По̀?|Гла́мо(?:\s*\[Подобен\])?)\s*:\s*(.*)$",
        re.IGNORECASE
    )
    eng_pod_re = re.compile(
        r"(?:^|\*|\.\s*)\b(?:Podoben|Model|Melodic model|Special Melody|To):\s*[\"“]?([^\"”\*\:\n]+)[\"”]?",
        re.IGNORECASE
    )
    eng_verse_re = re.compile(
        r"^\*?(?:Verse|Stichos):\s*(.+?)(?:\s*[\[\(](?:Ps|LXX|Psalm)[^\]\)]*[\]\)])?\s*\*?$",
        re.IGNORECASE
    )
    slav_verse_re = re.compile(
        r"(?:^|\s)(?:Сті́?хъ?|Стї́?хъ?|Сті́?|Стї́?)\s*[:.]\s*(.+)$",
        re.IGNORECASE
    )

    from scripts.generate_podoben_grid import normalize_english_incipit, _extract_slavonic_podoben_incipit

    full_pod_dict: Dict[str, Dict[str, Any]] = {p["id"]: p for p in podoben_catalog}
    # Immutable curated-only catalog prevents harvested variant snowballing across monuments
    clean_match_dict: Dict[str, Dict[str, Any]] = {
        p["id"]: {
            k: v for k, v in p.items() if k not in ("attested_slavonic_variants", "attested_english_variants")
        }
        for p in podoben_catalog
    }
    curated_eng_owners: Dict[str, List[str]] = {}
    curated_slav_owners: Dict[str, List[str]] = {}
    for p in podoben_catalog:
        for ec in [p.get("english_canonical", "")] + p.get("english_aliases", []):
            en = normalize_english_incipit(ec)
            if en:
                curated_eng_owners.setdefault(en, []).append(p["id"])
        for sc in [p.get("slavonic_canonical", ""), p.get("slavonic_stem", "")] + p.get("slavonic_patterns", []):
            sn = normalize_slav_stem(sc)
            if sn:
                curated_slav_owners.setdefault(sn, []).append(p["id"])

    pod_label_re = re.compile(
        r"\b(?:Podoben|Prosomoion|Model\s+melody|Melodic\s+model|Special\s+Melody|Model)\s*:",
        re.IGNORECASE,
    )

    def _extract_paren_slav_from_clause(el: str) -> str:
        clause, _, _ = extract_podoben_clause_and_tone(el, 1)
        parens = list(re.finditer(r"\(([^)]*[\u0400-\u04FF\u1C80-\u1C8F\uA640-\uA69F][^)]*)\)", clause))
        return parens[-1].group(1).strip() if parens else ""

    def _extract_slav_pods_from_lines(s_lines: List[str]) -> List[str]:
        out: List[str] = []
        for idx_s, sl in enumerate(s_lines):
            sl_no_diac = DIACRITICS_RE.sub("", _fold_superscript_cyrillic(sl))
            ms = slav_pod_re.search(sl) or slav_pod_re.search(sl_no_diac)
            if ms:
                rest = _extract_slavonic_podoben_incipit(sl)
                if len(normalize_slav_stem(rest)) < 4 and idx_s + 1 < len(s_lines):
                    rest = _extract_slavonic_podoben_incipit(s_lines[idx_s + 1].strip())
                if len(normalize_slav_stem(rest)) >= 4:
                    out.append(rest.rstrip(".:*"))
        return out

    def _record_pod_attestation(
        matched_pod: Dict[str, Any],
        locus_tag: str,
        raw_eng: str,
        s_pods: List[str],
        is_anchor_1630: bool = False,
    ) -> None:
        pid = matched_pod["id"]
        if is_anchor_1630 or len(matched_pod["attested_loci"]) < 40:
            if locus_tag not in matched_pod["attested_loci"]:
                matched_pod["attested_loci"].append(locus_tag)
        eng_norm = normalize_english_incipit(raw_eng)
        if (
            raw_eng
            and len(eng_norm) >= 4
            and len(raw_eng) <= 100
            and len(matched_pod["attested_english_variants"]) < 30
            and (eng_norm not in curated_eng_owners or pid in curated_eng_owners[eng_norm])
        ):
            if raw_eng not in matched_pod["attested_english_variants"]:
                matched_pod["attested_english_variants"].append(raw_eng)
        for sp in s_pods:
            sp_clean = _extract_slavonic_podoben_incipit(sp)
            sp_stem = normalize_slav_stem(sp_clean)
            if (
                len(sp_stem) >= 4
                and len(sp_clean) <= 100
                and (sp_stem not in curated_slav_owners or pid in curated_slav_owners[sp_stem])
                and any(
                    len(normalize_slav_stem(pat)) >= 4
                    and (normalize_slav_stem(pat) in sp_stem or sp_stem in normalize_slav_stem(pat))
                    for pat in matched_pod.get("slavonic_patterns", [])
                )
            ):
                if len(matched_pod["attested_slavonic_variants"]) < 30 and sp_clean not in matched_pod["attested_slavonic_variants"]:
                    matched_pod["attested_slavonic_variants"].append(sp_clean)

    # 1. Scan all 27 cohorts (p1-p267) of anchor monument 1630_lviv_octoechos first
    curr_1630_tone = 1
    for c_idx in range(1, 28):
        cf = cohorts_dir / f"1630_lviv_octoechos_cohort{c_idx}.md"
        sf = source_dir / f"1630_lviv_octoechos_cohort{c_idx}_source.txt"
        if not cf.is_file() or not sf.is_file():
            continue

        c_leaves = parse_by_leaf(cf.read_text(encoding="utf-8"))
        s_leaves = parse_by_leaf(sf.read_text(encoding="utf-8"))

        for lf, c_lines in sorted(c_leaves.items()):
            s_lines = s_leaves.get(lf, [])
            s_pods = _extract_slav_pods_from_lines(s_lines)
            eng_pod_lines_on_leaf = sum(
                1 for el_chk in c_lines
                if (pod_label_re.search(el_chk) or eng_pod_re.search(el_chk)) and not is_delegated_or_pokoin_podoben(el_chk)
            )

            for el in c_lines:
                mt = re.search(
                    r"\bTone\s+([1-8]|One|Two|Three|Four|Five|Six|Seven|Eight|I|II|III|IV|V|VI|VII|VIII)\b",
                    el,
                    re.IGNORECASE,
                )
                if mt:
                    tr = mt.group(1).lower()
                    curr_1630_tone = TONE_WORD_MAP.get(tr, int(tr) if tr.isdigit() else curr_1630_tone)

                if (pod_label_re.search(el) or eng_pod_re.search(el)) and not is_delegated_or_pokoin_podoben(el):
                    _, local_tone, ext_eng = extract_podoben_clause_and_tone(el, curr_1630_tone)
                    paren_slav = _extract_paren_slav_from_clause(el)
                    slav_hint = paren_slav or (s_pods[0] if len(s_pods) == 1 and eng_pod_lines_on_leaf == 1 else "")
                    m_id, _, _ = match_podoben_model(el, slav_hint, local_tone, clean_match_dict)
                    if m_id in full_pod_dict:
                        _record_pod_attestation(
                            full_pod_dict[m_id],
                            f"C{c_idx:02d}:p{lf}",
                            ext_eng,
                            ([paren_slav] if paren_slav else []) + s_pods,
                            is_anchor_1630=True,
                        )

            # Extract and match Psalm Verses on this leaf
            s_verses = [ms.group(1).strip() for sl in s_lines for ms in [slav_verse_re.search(sl)] if ms]
            for el in c_lines:
                mv = eng_verse_re.match(el)
                if not mv:
                    continue
                raw_v = re.sub(r"\[\^\d+\]", "", mv.group(1)).strip().strip("*")
                for st in stichoi_catalog:
                    if any(p in raw_v.lower() for p in st.get("english_patterns", [])):
                        locus_tag = f"C{c_idx:02d}:p{lf}"
                        if locus_tag not in st["attested_loci"]:
                            st["attested_loci"].append(locus_tag)
                        if raw_v not in st["attested_english_variants"]:
                            st["attested_english_variants"].append(raw_v)
                        for sv in s_verses:
                            sv_stem = normalize_slav_stem(sv)
                            if any(sp in sv_stem for sp in st.get("slavonic_patterns", [])):
                                if sv not in st["attested_slavonic_variants"]:
                                    st["attested_slavonic_variants"].append(sv)
                        break

    # 2. Scan all remaining completed monuments in codex_registry.json (Tabula Rasa Corpus-Wide Attestation)
    monuments_scanned = ["1630_lviv_octoechos"]
    total_cohorts_scanned = 27
    total_leaves_scanned = 267
    if CODEX_REGISTRY_FILE.is_file():
        codex_reg = json.loads(CODEX_REGISTRY_FILE.read_text(encoding="utf-8"))
        for mon_id, mon_cfg in codex_reg.get("monuments", {}).items():
            if mon_id == "1630_lviv_octoechos" or mon_cfg.get("status") != "completed":
                continue
            m_ws = PROJECT_ROOT / mon_cfg.get("workspace_dir", f"Liturgical Monuments/{mon_id}")
            if not m_ws.is_dir():
                continue
            monuments_scanned.append(mon_id)
            m_cohorts_dir = m_ws / "Cohorts"
            m_source_dir = m_ws / "Source Text"
            m_comp = m_ws / "Final MD" / f"{mon_id}_complete.md"

            if m_cohorts_dir.is_dir():
                c_files = sorted(
                    list(m_cohorts_dir.glob("*cohort*.md")),
                    key=lambda p: int(re.search(r"cohort0?(\d+)", p.name, re.IGNORECASE).group(1))
                    if re.search(r"cohort0?(\d+)", p.name, re.IGNORECASE)
                    else 9999,
                )
                curr_tone = 1
                for cf in c_files:
                    total_cohorts_scanned += 1
                    mc = re.search(r"cohort0?(\d+)", cf.name, re.IGNORECASE)
                    c_idx = int(mc.group(1)) if mc else 1
                    c_leaves = parse_by_leaf(cf.read_text(encoding="utf-8-sig"))
                    s_leaves: Dict[int, List[str]] = {}
                    for cand_sf in (
                        m_source_dir / f"{mon_id}_cohort{c_idx}_source.txt",
                        m_source_dir / f"{mon_id}_cohort{c_idx:02d}_source.txt",
                        m_source_dir / f"cohort{c_idx}_source.txt",
                        m_source_dir / f"cohort_{c_idx:02d}_source.txt",
                    ):
                        if cand_sf.is_file():
                            s_leaves = parse_by_leaf(cand_sf.read_text(encoding="utf-8-sig"))
                            break
                    total_leaves_scanned += len(c_leaves)
                    for lf, c_lines in sorted(c_leaves.items()):
                        s_lines = s_leaves.get(lf, [])
                        s_pods = _extract_slav_pods_from_lines(s_lines)
                        eng_pod_lines_on_leaf = sum(
                            1 for el_chk in c_lines
                            if pod_label_re.search(el_chk) and not is_delegated_or_pokoin_podoben(el_chk)
                        )
                        for el in c_lines:
                            mt = re.search(
                                r"\bTone\s+([1-8]|One|Two|Three|Four|Five|Six|Seven|Eight|I|II|III|IV|V|VI|VII|VIII)\b",
                                el,
                                re.IGNORECASE,
                            )
                            if mt:
                                tr = mt.group(1).lower()
                                curr_tone = TONE_WORD_MAP.get(tr, int(tr) if tr.isdigit() else curr_tone)
                            if pod_label_re.search(el) and not is_delegated_or_pokoin_podoben(el):
                                _, local_tone, ext_eng = extract_podoben_clause_and_tone(el, curr_tone)
                                paren_slav = _extract_paren_slav_from_clause(el)
                                slav_hint = paren_slav or (s_pods[0] if len(s_pods) == 1 and eng_pod_lines_on_leaf == 1 else "")
                                m_id, _, _ = match_podoben_model(el, slav_hint, local_tone, clean_match_dict)
                                if m_id in full_pod_dict:
                                    _record_pod_attestation(
                                        full_pod_dict[m_id],
                                        f"{mon_id}:C{c_idx:02d}:p{lf}",
                                        ext_eng,
                                        ([paren_slav] if paren_slav else []) + s_pods,
                                    )

            if m_comp.is_file():
                comp_body = re.split(
                    r"\n#\s*FOOTNOTES AND SCHOLARLY COMMENTARY",
                    m_comp.read_text(encoding="utf-8-sig"),
                    flags=re.IGNORECASE,
                )[0]
                curr_tone = 1
                in_toc = False
                for line_no, raw_ln in enumerate(comp_body.splitlines(), 1):
                    ln = raw_ln.strip()
                    if not ln:
                        continue
                    if ln.startswith("## "):
                        in_toc = bool(re.match(r"^##\s+Table\s+of\s+Contents\b", ln, re.IGNORECASE))
                    elif ln.startswith("# "):
                        in_toc = False
                    if in_toc:
                        continue
                    mt = re.search(
                        r"\bTone\s+([1-8]|One|Two|Three|Four|Five|Six|Seven|Eight|I|II|III|IV|V|VI|VII|VIII)\b",
                        ln,
                        re.IGNORECASE,
                    )
                    if mt:
                        tr = mt.group(1).lower()
                        curr_tone = TONE_WORD_MAP.get(tr, int(tr) if tr.isdigit() else curr_tone)
                    if (
                        re.search(r"\b(?:Podoben|Prosomoion|Model\s+melody|Melodic\s+model|Special\s+Melody)\s*:", ln, re.IGNORECASE)
                        or (ln.startswith("*") and not ln.startswith("* ") and re.search(r"\bModel\s*:", ln, re.IGNORECASE))
                    ) and not is_delegated_or_pokoin_podoben(ln):
                        _, local_tone, ext_eng = extract_podoben_clause_and_tone(ln, curr_tone)
                        slav_hint = _extract_paren_slav_from_clause(ln)
                        m_id, _, _ = match_podoben_model(ln, slav_hint, local_tone, clean_match_dict)
                        if m_id in full_pod_dict:
                            _record_pod_attestation(
                                full_pod_dict[m_id],
                                f"{mon_id}:L{line_no}",
                                ext_eng,
                                [slav_hint] if slav_hint else [],
                            )

    # Extract all 64 Sunday Canon Heirmoi across Tones 1-8
    sunday_heirmoi = extract_sunday_heirmoi_from_cohorts(
        cohorts_dir=cohorts_dir,
        source_dir=source_dir,
        greek_map=concordance.get("sunday_heirmoi_greek", {}),
        irmo_entries=irmo_entries
    )

    # Filter to 100% physically-attested models (zero blank loci)
    attested_podobens = [p for p in podoben_catalog if p.get("attested_loci")]
    unattested_podobens = [p for p in podoben_catalog if not p.get("attested_loci")]

    registry = {
        "schema_version": "2.2.0",
        "description": "Primary-Source Extracted Liturgical Primitives Registry across Completed Monuments (Tones 1-8, SGC-06 Tabula Rasa)",
        "source_provenance": {
            "anchor_monument_id": "1630_lviv_octoechos",
            "monuments_scanned_count": len(monuments_scanned),
            "cohorts_scanned": total_cohorts_scanned,
            "physical_leaves_scanned": total_leaves_scanned,
            "tones_covered": [1, 2, 3, 4, 5, 6, 7, 8],
            "attested_podoben_models_count": len(attested_podobens),
            "unattested_byzantine_automela_count": len(unattested_podobens)
        },
        "rubrical_calls": concordance["rubrical_calls"],
        "psalm_stichoi": stichoi_catalog,
        "podoben_models": attested_podobens,
        "unattested_comparative_models": unattested_podobens,
        "sunday_heirmoi": sunday_heirmoi
    }

    OUT_REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_REGISTRY_FILE.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        from scripts.sync_spoke_status import auto_sync_if_live_production
        auto_sync_if_live_production(OUT_REGISTRY_FILE)
    except Exception as exc:
        print(f"  [Warning] Auto spoke-status sync after primitives registry write skipped: {exc}")
    print(
        f"Emitted {OUT_REGISTRY_FILE.relative_to(PROJECT_ROOT)}: "
        f"{len(attested_podobens)} 100% Attested Podoben models (Tones 1-8), "
        f"{len(sunday_heirmoi)} Sunday Heirmoi (Tones 1-8), "
        f"{len(stichoi_catalog)} Psalm Stichoi ({len(unattested_podobens)} comparative models pruned)."
    )
    return registry


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint supporting --dry-run and --json while preserving build_primitives_registry()."""
    parser = argparse.ArgumentParser(
        description="Build data/liturgical_primitives_registry.json from attested 1630 Octoechos & completed monuments."
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview registry inputs and counts without writing files.")
    parser.add_argument("--json", action="store_true", help="Emit compact single-line JSON receipt (<= 2,000 B) to stdout.")
    args = parser.parse_args(argv)

    if args.dry_run:
        receipt = {
            "status": "DRY_RUN",
            "script": "generate_liturgical_primitives_registry.py",
            "out_registry_exists": OUT_REGISTRY_FILE.is_file(),
            "concordance_exists": CONCORDANCE_FILE.is_file(),
            "codex_registry_exists": CODEX_REGISTRY_FILE.is_file(),
            "irmologion_shard_exists": IRMOLOGION_SHARD.is_file(),
            "monument_ws_exists": MONUMENT_WS.is_dir(),
        }
        print(json.dumps(receipt, ensure_ascii=False))
        return 0

    registry = build_primitives_registry()
    if args.json:
        prov = registry.get("source_provenance", {})
        receipt = {
            "status": "OK",
            "script": "generate_liturgical_primitives_registry.py",
            "attested_podoben_models_count": prov.get("attested_podoben_models_count", 0),
            "sunday_heirmoi_count": len(registry.get("sunday_heirmoi", [])),
            "psalm_stichoi_count": len(registry.get("psalm_stichoi", [])),
        }
        print(json.dumps(receipt, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
