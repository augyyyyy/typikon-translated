#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prong 2 Phase-0 Registry Enrichment & Drive E Parity Engine
=============================================================
Upgrades `Liturgical Monuments/codex_registry.json` to schema v3.0.0:
  1. Repairs the 3 stale V4 `relative_pdf_path` entries on Drive E.
  2. Registers 4 missing historical prints on Drive E (132 -> 136 codices).
  3. Stamps `compass_traditions[]`, `recension_family`, `epistemic_role`,
     `is_comparative_segregated_foil`, `native_stratum_rank`, `source_language`,
     `opening_geometry`, `work_family_id`, and `work_family_role`.
  4. Triages `1905_conybeare_rituale_armenorum` (Gate 0 defer),
     `1944_ordo_celebrationis` (re-points to clean 1996 English PDF),
     `2004_galadza_sheptytsky`, `1617_pidruchnyj_basilian_legislation`,
     and `1610` / `1646` WORK_FAMILY pairs.
  5. Writes `Audit_Reports/PRIMARY_WITNESS_DOWNLOAD_QUEUE.md`.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from concurrency_lock import atomic_update_registry

REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
DOWNLOAD_QUEUE_MD = PROJECT_ROOT / "Audit_Reports" / "PRIMARY_WITNESS_DOWNLOAD_QUEUE.md"


def resolve_library_root() -> Optional[Path]:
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


REPAIRED_V4_PATHS: Dict[str, str] = {
    "1610_oko_radishevsky": (
        "2. Historical Liturgical Texts/Pre-Nikonian_Typika/"
        "1610_Typikon_Onisim_Radishevsky_Facsimile_Scan/PDFs/"
        "1610-Typikon-Onisim-Radishevsky-Oko-Tserkovnoe-Facsimile-Scan.pdf"
    ),
    "1632_mohyla_archieratikon": (
        "2. Historical Liturgical Texts/Kyivan_Recension/Liturgika_and_Euchologia/"
        "Kyiv_1632_Petro_Mohyla_Trebnyk/PDFs/"
        "Kyiv_1632_Petro_Mohyla_Archieratikon_Sluzhebnyk_Trebnyk.pdf"
    ),
    "1617_basilian_rules": (
        "2. Historical Liturgical Texts/Kyivan_Recension/Monastic_Legislation/"
        "1617-1636-Basilian-General-Chapters-Acts-and-Rules-Analecta-OSBM-Vol55/PDFs/"
        "1617-1636-Basilian-General-Chapters-Acts-and-Rules-Analecta-OSBM-Vol55.pdf"
    ),
    "1944_ordo_celebrationis": (
        "3. Modern Service Books and Typikons/03. Modern Typikons & Liturgical Ordines/"
        "02. Ordines Celebrationis & Rubric Handbooks/"
        "Ordo Celebrationis 1996 (Rome Ruthenian Editio Typica).pdf"
    ),
}

NEW_HISTORICAL_MONUMENTS: Dict[str, Dict[str, Any]] = {
    "1574_lviv_fedorov_apostolos": {
        "monument_id": "1574_lviv_fedorov_apostolos",
        "title": "1574 Lviv Apostolos of Ivan Fedorov (Апостол, Львів: Друкарня Івана Федорова, 1574)",
        "short_title": "1574 Lviv Fedorov Apostolos",
        "relative_pdf_path": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Apostolos/"
            "Lviv_1574_Ivan_Fedorov_Apostolos/PDFs/Lviv_1574_Ivan_Fedorov_Apostolos.pdf"
        ),
        "canonical_mirror_dir": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Apostolos/"
            "Lviv_1574_Ivan_Fedorov_Apostolos"
        ),
        "total_physical_pages": 556,
        "default_cohort_size": 10,
        "genre_register": "hymnographic",
        "workspace_dir": "Liturgical Monuments/Monument - 1574_lviv_fedorov_apostolos",
        "active": False,
        "status": "queued",
        "monument_type": "euchologion_liturgikon",
        "queue_tier": "standard_service_book",
    },
    "1665_lviv_slozka_liturgical_gospel": {
        "monument_id": "1665_lviv_slozka_liturgical_gospel",
        "title": "1665 Lviv Liturgical Gospel of Mykhailo Slozka (Євангеліє, Львів: Друкарня Михайла Сльозки, 1665)",
        "short_title": "1665 Lviv Slozka Liturgical Gospel",
        "relative_pdf_path": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Bibles/"
            "Lviv_1665_Slozka_Liturgical_Gospel/PDFs/Lviv_1665_Slozka_Liturgical_Gospel.pdf"
        ),
        "canonical_mirror_dir": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Bibles/"
            "Lviv_1665_Slozka_Liturgical_Gospel"
        ),
        "total_physical_pages": 853,
        "default_cohort_size": 10,
        "genre_register": "rubrical",
        "workspace_dir": "Liturgical Monuments/Monument - 1665_lviv_slozka_liturgical_gospel",
        "active": False,
        "status": "queued",
        "monument_type": "euchologion_liturgikon",
        "queue_tier": "standard_service_book",
    },
    "1692_kyiv_lavra_psalter_nt": {
        "monument_id": "1692_kyiv_lavra_psalter_nt",
        "title": "1692 Kyiv-Pechersk Lavra Psalter with New Testament (Псалтир з Новим Завітом, Київ: Друкарня Лаври, 1692)",
        "short_title": "1692 Kyiv Lavra Psalter & NT",
        "relative_pdf_path": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Psalter/"
            "Kyiv_1692_Lavra_Psalter_with_New_Testament/PDFs/Kyiv_1692_Lavra_Psalter_with_New_Testament.pdf"
        ),
        "canonical_mirror_dir": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Psalter/"
            "Kyiv_1692_Lavra_Psalter_with_New_Testament"
        ),
        "total_physical_pages": 564,
        "default_cohort_size": 10,
        "genre_register": "hymnographic",
        "workspace_dir": "Liturgical Monuments/Monument - 1692_kyiv_lavra_psalter_nt",
        "active": False,
        "status": "queued",
        "monument_type": "psalter",
        "queue_tier": "standard_service_book",
    },
    "1581_ostroh_bible": {
        "monument_id": "1581_ostroh_bible",
        "title": "1581 Ostroh Bible of Ivan Fedorov (Острозька Біблія, Острог: Друкарня Івана Федорова, 1581)",
        "short_title": "1581 Ostroh Bible",
        "relative_pdf_path": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Bibles/"
            "Ostroh_1581_Ivan_Fedorov_Ostroh_Bible/PDFs/Ostroh_1581_Ivan_Fedorov_Ostroh_Bible.pdf"
        ),
        "canonical_mirror_dir": (
            "2. Historical Liturgical Texts/Kyivan_Recension/Bibles/"
            "Ostroh_1581_Ivan_Fedorov_Ostroh_Bible"
        ),
        "total_physical_pages": 1232,
        "default_cohort_size": 10,
        "genre_register": "scholarly",
        "workspace_dir": "Liturgical Monuments/Monument - 1581_ostroh_bible",
        "active": False,
        "status": "queued",
        "monument_type": "lexicon_scholarly",
        "queue_tier": "low_priority_scriptural_reference",
    },
}


def _infer_year(mon_id: str, mon_info: Dict[str, Any]) -> int:
    m = re.match(r"^(\d{4})", mon_id)
    if m:
        return int(m.group(1))
    m_t = re.search(r"\b(1[4-9]\d{2}|20\d{2})\b", str(mon_info.get("title", "")))
    if m_t:
        return int(m_t.group(1))
    return 1900


def _classify_metadata(mon_id: str, mon_info: Dict[str, Any]) -> Dict[str, Any]:
    yr = _infer_year(mon_id, mon_info)
    low_id = mon_id.lower()
    low_title = str(mon_info.get("title", "")).lower()

    # Source language
    if mon_id == "1888_violakis_typikon":
        src_lang = "grc"
    elif mon_id in ("1891_lviv_synod",):
        src_lang = "la"
    elif mon_id in ("1902_armenian_jamagirk",):
        src_lang = "hy"
    elif mon_id in ("2004_galadza_sheptytsky", "1905_conybeare_rituale_armenorum", "1944_ordo_celebrationis"):
        src_lang = "en"
    elif mon_id in ("2010_lviv_typikon", "1617_pidruchnyj_basilian_legislation", "1988_ugcc_liturgikon"):
        src_lang = "uk"
    elif mon_id in ("1910_skaballanovich_typikon",):
        src_lang = "ru"
    elif "dmitrievsky" in low_id:
        src_lang = "grc+cu+ru"
    elif mon_id in ("1617_basilian_rules", "1720_zamoysky_fedoriv"):
        src_lang = "la+uk"
    else:
        src_lang = "cu"

    # Epistemic role & foil classification
    if mon_id in (
        "1910_skaballanovich_typikon",
        "2004_galadza_sheptytsky",
        "1617_pidruchnyj_basilian_legislation",
        "1905_conybeare_rituale_armenorum",
    ):
        return {
            "source_language": src_lang,
            "epistemic_role": "SECONDARY_SCHOLARLY_COMMENTARY",
            "is_comparative_segregated_foil": True,
            "native_stratum_rank": None,
            "compass_traditions": (
                ["KYIVAN_CORE", "WEST"] if ("galadza" in low_id or "pidruchnyj" in low_id)
                else (["EAST", "SOUTH"] if "skaballanovich" in low_id else ["SOUTH", "EAST"])
            ),
            "recension_family": "scholarly_secondary_commentary",
            "witness_composition_century": f"{(yr // 100) + 1}th c.",
            "edition_imprint_year": yr,
            "target_shard_override": "07_scholarly_commentary_and_concordance_index.json",
        }

    if "dmitrievsky" in low_id:
        return {
            "source_language": src_lang,
            "epistemic_role": "HYBRID_CRITICAL_EDITION",
            "is_comparative_segregated_foil": True,
            "native_stratum_rank": None,
            "compass_traditions": ["SOUTH", "EAST"],
            "recension_family": "byzantine_greek_and_slavonic_ms_edition",
            "witness_composition_century": "9th-16th c.",
            "edition_imprint_year": yr,
            "apparatus_target_shard": "07_scholarly_commentary_and_concordance_index.json",
        }

    if mon_id == "1888_violakis_typikon":
        return {
            "source_language": src_lang,
            "epistemic_role": "PRIMARY_LITURGICAL_WITNESS",
            "is_comparative_segregated_foil": True,
            "native_stratum_rank": None,
            "compass_traditions": ["SOUTH"],
            "recension_family": "neo_sabbaitic_greek_patriarchal",
            "witness_composition_century": "19th c.",
            "edition_imprint_year": 1888,
        }

    if mon_id in ("1610_oko_radishevsky", "1610_oko_radishevsky_digital", "1633_oko_philaret", "1641_oko_prenikonian"):
        role = "SECONDARY_DIGITAL_CONCORDANCE" if mon_id.endswith("_digital") else "PRIMARY_LITURGICAL_WITNESS"
        return {
            "source_language": src_lang,
            "epistemic_role": role,
            "is_comparative_segregated_foil": True,
            "native_stratum_rank": None,
            "compass_traditions": ["EAST"],
            "recension_family": "muscovite_prenikonian",
            "witness_composition_century": "17th c.",
            "edition_imprint_year": yr,
        }

    if mon_id in ("great_sabbas_synodal", "1978_moscow_synodal_akafistnik"):
        return {
            "source_language": src_lang,
            "epistemic_role": "PRIMARY_LITURGICAL_WITNESS",
            "is_comparative_segregated_foil": True,
            "native_stratum_rank": None,
            "compass_traditions": ["EAST"],
            "recension_family": "muscovite_synodal",
            "witness_composition_century": "19th-20th c." if "sabbas" in low_id else "20th c.",
            "edition_imprint_year": yr if yr != 1900 else 1907,
        }

    if mon_id == "1902_armenian_jamagirk":
        return {
            "source_language": src_lang,
            "epistemic_role": "PRIMARY_LITURGICAL_WITNESS",
            "is_comparative_segregated_foil": True,
            "native_stratum_rank": None,
            "compass_traditions": ["SOUTH", "EAST"],
            "recension_family": "armenian_jamagirk",
            "witness_composition_century": "20th c.",
            "edition_imprint_year": 1902,
        }

    # Native 3-Rank Kyivan-Galician Hierarchy
    # Rank 3: Post-1721 Synodal-censored Kyiv-Pechersk Lavra & Chernihiv Hetmanate prints
    if yr >= 1721 and any(k in low_id for k in ("_kyiv_", "_chernihiv_")):
        return {
            "source_language": src_lang,
            "epistemic_role": "PRIMARY_LITURGICAL_WITNESS",
            "is_comparative_segregated_foil": False,
            "native_stratum_rank": 3,
            "allows_shared_slot_override": False,
            "compass_traditions": ["KYIVAN_CORE", "EAST"],
            "recension_family": "kyivan_synodal_period_witness",
            "witness_composition_century": f"{(yr // 100) + 1}th c.",
            "edition_imprint_year": yr,
        }

    # Compass geography for Ranks 1 & 2
    compass: List[str] = ["KYIVAN_CORE"]
    if any(k in low_id or k in low_title for k in ("vilnius", "kuteino", "suprasl", "hrodna", "білорус")):
        compass.append("NORTH")
    if any(
        k in low_id or k in low_title
        for k in ("lviv", "pochaiv", "pochayiv", "univ", "striatyn", "krakow", "ostroh", "prykarpattia", "mikita", "doskovsky", "peremyshl", "zhovkva", "zamoysky", "rome", "ordo_celebrationis", "ugcc")
    ):
        compass.append("WEST")

    if yr < 1720:
        return {
            "source_language": src_lang,
            "epistemic_role": "PRIMARY_LITURGICAL_WITNESS",
            "is_comparative_segregated_foil": False,
            "native_stratum_rank": 1,
            "allows_shared_slot_override": True,
            "compass_traditions": compass,
            "recension_family": "kyivan_prenikonian_critical",
            "witness_composition_century": f"{(yr // 100) + 1}th c.",
            "edition_imprint_year": yr,
        }

    return {
        "source_language": src_lang,
        "epistemic_role": "PRIMARY_LITURGICAL_WITNESS",
        "is_comparative_segregated_foil": False,
        "native_stratum_rank": 2,
        "allows_shared_slot_override": True,
        "compass_traditions": compass,
        "recension_family": "galician_synodal_critical",
        "witness_composition_century": f"{(yr // 100) + 1}th c.",
        "edition_imprint_year": yr,
    }


def _detect_pdf_geometry_and_pages(pdf_path: Path) -> Tuple[str, int]:
    doc = fitz.open(pdf_path)
    try:
        n = len(doc)
        sample_idxs = sorted({i for i in (min(9, n - 1), min(49, n - 1), n // 2) if 0 <= i < n})
        ratios = [doc[i].rect.width / max(1.0, doc[i].rect.height) for i in sample_idxs]
        is_2up = sum(r > 1.15 for r in ratios) >= max(1, (len(ratios) // 2) + (len(ratios) % 2))
        return ("2-up" if is_2up else "1-up"), n
    finally:
        doc.close()


def enrich_registry() -> Dict[str, Any]:
    lib_root = resolve_library_root()
    if lib_root is None:
        raise RuntimeError("Drive E Liturgical Library root could not be resolved.")

    summary: Dict[str, Any] = {
        "total_monuments": 0,
        "repaired_paths": [],
        "registered_new": [],
        "missing_pdfs": [],
        "two_up_count": 0,
        "rank_counts": {"1": 0, "2": 0, "3": 0, "foil_or_secondary": 0},
    }

    def _mutate(reg: Dict[str, Any]) -> None:
        reg["version"] = "3.0.0"
        monuments = reg.setdefault("monuments", {})

        for new_id, new_entry in NEW_HISTORICAL_MONUMENTS.items():
            if new_id not in monuments:
                monuments[new_id] = dict(new_entry)
                summary["registered_new"].append(new_id)

        for mid, entry in monuments.items():
            if mid in REPAIRED_V4_PATHS and entry.get("relative_pdf_path") != REPAIRED_V4_PATHS[mid]:
                entry["relative_pdf_path"] = REPAIRED_V4_PATHS[mid]
                summary["repaired_paths"].append(mid)

            # Triage specific anomalies
            if mid == "1905_conybeare_rituale_armenorum":
                entry["status"] = "paused"
                entry["active"] = False
                entry["gate0_deferred"] = True
                entry["deferral_reason"] = (
                    "Truncated 97-page excerpt (83% missing vs. 571-page 1905 Oxford print); "
                    "queued in Audit_Reports/PRIMARY_WITNESS_DOWNLOAD_QUEUE.md"
                )
            elif mid == "1944_ordo_celebrationis":
                entry["short_title"] = "Ordo Celebrationis (1996 English / 1944 Rome Slot)"
                entry["total_physical_pages"] = 184
                entry["bypass_translation_cohorts"] = True
                entry["coordinate_notes"] = (
                    "Re-pointed to clean 184-p. Ordo Celebrationis 1996 English PDF on Drive E; "
                    "authentic 1944 Rome Latin Editio Typica queued in PRIMARY_WITNESS_DOWNLOAD_QUEUE.md."
                )
            elif mid == "2004_galadza_sheptytsky":
                entry["bypass_translation_cohorts"] = True

            # WORK_FAMILY links
            if mid in ("1610_oko_radishevsky", "1610_oko_radishevsky_digital"):
                entry["work_family_id"] = "WF_1610_OKO_RADISHEVSKY"
                if mid.endswith("_digital"):
                    entry["work_family_role"] = "SECONDARY_DIGITAL_CONCORDANCE"
                    entry["bypass_translation_cohorts"] = True
                    entry["ucs_font_dialect"] = "MPD-EvangelieUCS"
                else:
                    entry["work_family_role"] = "PRIMARY_FACSIMILE_WITNESS"
            elif mid == "great_sabbas_synodal":
                entry["ucs_font_dialect"] = "Hirmos-ieUcs"
            elif mid in (
                "1646_kyiv_mohyla_great_trebnyk",
                "1646_kyiv_mohyla_trebnyk_part1",
                "1646_kyiv_mohyla_trebnyk_part2",
                "1646_kyiv_mohyla_trebnyk_part3",
            ):
                entry["work_family_id"] = "WF_1646_MOHYLA_GREAT_TREBNYK"
                if mid == "1646_kyiv_mohyla_great_trebnyk":
                    entry["work_family_role"] = "SECONDARY_PARTIAL_SPREAD_SCAN"
                    entry["bypass_translation_cohorts"] = True
                else:
                    entry["work_family_role"] = "PRIMARY_COMPLETE_MULTIPART"

            # Compass, epistemic role, and rank
            meta = _classify_metadata(mid, entry)
            entry.update(meta)

            # PDF resolution & opening_geometry check
            rel_pdf = entry.get("relative_pdf_path", "")
            pdf_path = lib_root / rel_pdf
            if not pdf_path.is_file():
                hits = list(lib_root.rglob(Path(rel_pdf).name))
                if hits:
                    pdf_path = hits[0]
                    entry["relative_pdf_path"] = pdf_path.relative_to(lib_root).as_posix()
                    summary["repaired_paths"].append(mid)
                else:
                    summary["missing_pdfs"].append(mid)
                    continue

            if not entry.get("opening_geometry"):
                geom, _ = _detect_pdf_geometry_and_pages(pdf_path)
                entry["opening_geometry"] = geom

            if entry.get("opening_geometry") == "2-up":
                summary["two_up_count"] += 1

            rk = entry.get("native_stratum_rank")
            if rk in (1, 2, 3):
                summary["rank_counts"][str(rk)] += 1
            else:
                summary["rank_counts"]["foil_or_secondary"] += 1

        summary["total_monuments"] = len(monuments)

    atomic_update_registry(_mutate, REGISTRY_FILE)

    dq_lines = [
        "# Primary Witness Acquisition & Download Queue (Gate 0 Deferrals & Missing Sources)",
        "",
        "Generated during Prong 2 Phase-0 Registry Enrichment. Paths are expressed relative to the logical Liturgical Library root.",
        "",
        "| Monument ID | Missing / Needed Primary Witness | Current Drive E State | Acquisition Action |",
        "| :--- | :--- | :--- | :--- |",
        "| `1905_conybeare_rituale_armenorum` | Complete 571-page 1905 Oxford print of F. C. Conybeare, *Rituale Armenorum* | `3. Modern Service Books and Typikons/07. Comparative & Historical Rites/Armenian_Rite/Conybeare - Rituale Armenorum.pdf` (`97` pp., `83%` truncated) | **Gate 0 Deferred (`paused`)** — acquire complete 571-page facsimile |",
        "| `1944_ordo_celebrationis` | Authentic 1944 Rome Latin *Ordo Celebrationis Vesperarum, Matutini et Divinae Liturgiae Iuxta Recensionem Ruthenam* (*Editio Typica*) | Registry re-pointed to clean 184-p. `Ordo Celebrationis 1996 (Rome Ruthenian Editio Typica).pdf`; `Ordo Celebrationis 1955` English scan has severe OCR corruption | **Acquire 1944 Rome Latin *Editio Typica*** (1996 English PDF stays indexed as clean comparative English text) |",
        "| `1646_kyiv_mohyla_great_trebnyk` | Collation verification of Part III (`436` pp.) coverage inside the `593`-spread single-volume scan vs. complete `part1..3` (`1,672` pp.) | `WF_1646_MOHYLA_GREAT_TREBNYK` marks `part1..3` as `PRIMARY_COMPLETE_MULTIPART` | Verify leaves `p585..p593` in Phase 0 Batch 2 before retiring single-volume entry |",
    ]
    DOWNLOAD_QUEUE_MD.parent.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_QUEUE_MD.write_text("\n".join(dq_lines) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = enrich_registry()
    print(json.dumps(res, indent=2, ensure_ascii=False))
