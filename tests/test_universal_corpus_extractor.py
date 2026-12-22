#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Integration Tests for Universal Atomic Liturgical Corpus Extractor
and 1-Up / 2-Up Podoben Grid Coordinate Resolution.
"""

from __future__ import annotations

import json
from pathlib import Path

from scripts.generate_podoben_grid import extract_podoben_grid_data, match_podoben_model
from scripts.hymnographic_gold_normalizer import generate_propers_corpus
from scripts.universal_corpus_extractor import (
    VALID_UNIT_CLASSES,
    align_bilingual_leaf_blocks,
    classify_attestation_mode,
    detect_office_slug_from_text,
    detect_section_slug_from_text,
    extract_monument_atomic_corpus,
    is_pure_italic_rubric,
    load_primitives_data,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_podoben_grid_zero_p1_clamping_and_zero_unknowns() -> None:
    """Verifies that 1-up and 2-up Octoechoi resolve multi-leaf coordinates and zero UNKNOWN models."""
    for mon_id, min_leaves in (
        ("1895_lviv_octoechos", 100),
        ("1491_krakow_fiol_octoechos", 30),
        ("1600s_prykarpattia_ms_octoechos", 10),
        ("1630_lviv_octoechos", 80),
    ):
        invocations, summary, _, _ = extract_podoben_grid_data(mon_id)
        assert len(invocations) >= 20
        unique_leaves = {inv["leaf"] for inv in invocations}
        assert len(unique_leaves) >= min_leaves, f"{mon_id} clamped to {len(unique_leaves)} leaves"
        unknowns = [inv for inv in invocations if "UNKNOWN" in inv["model_id"]]
        assert not unknowns, f"{mon_id} produced UNKNOWN models: {unknowns[:3]}"
        assert len(summary["tones_represented"]) >= 5
        for inv in invocations[:10]:
            assert "byzantine_greek_automelon" not in inv


def test_match_podoben_model_aliases_slavonic_and_dynamic_minting() -> None:
    """Verifies English alias matching, Slavonic Tier-2 stem matching, and dynamic EXT_ minting."""
    pod_catalog, _ = load_primitives_data()

    # English alias + abbreviated Slavonic witness
    m_id, title, _ = match_podoben_model(
        '*Tone 1, Podoben: "Thy tomb, O Savior" (Гро́бъ тво́й Сп҃се):*',
        "Гро́бъ тво́й Сп҃се",
        1,
        pod_catalog,
    )
    assert m_id == "POD.T1.GROB_TVOI_SPASE"
    assert title == "While the soldiers were guarding Thy tomb"

    # Extended Pan-Byzantine Automelon ('Joseph was amazed' / 'Удивися Иосиф')
    m_id2, title2, _ = match_podoben_model(
        '*Theotokion, Tone 4, Podoben: "Joseph marveled" (Удивися Иосиф):*',
        "Удивися Иосиф",
        4,
        pod_catalog,
    )
    assert m_id2 == "POD.T4.UDIVISYA_IOSIF"
    assert title2 == "Joseph was amazed"

    # Dynamic minting reserved strictly for unseen future hapax rubrics
    m_id3, title3, _ = match_podoben_model(
        '*Tone 6, Podoben: "O unseen synthetic melody of testing" (Неведомая песнь тестовая):*',
        "Неведомая песнь тестовая",
        6,
        pod_catalog,
    )
    assert m_id3.startswith("POD.T6.EXT_")
    assert title3 == "O unseen synthetic melody of testing"


def test_t1_anchor_synchronized_bilingual_leaf_aligner() -> None:
    """Verifies T-1: English editorial notes or rubrics do not shift Slavonic hymn blocks, and unmatched blocks get None."""
    eng_blocks = [
        {"text": '*On "Lord, I have cried", Stichera, Tone 1, Podoben: "O all-lauded Martyrs":*'},
        {"text": "[Editorial Note: Missing initial capital in folio]"},
        {"text": "*Another rubric inserted in translation only.*"},
        {"text": "Accept our evening prayers, O holy Lord, and grant us remission of sins."},
        {"text": "**Glory... Both now...** *Theotokion:*"},
        {"text": "Let us hymn the Virgin Mary, the glory of the whole world."},
        {"text": "Trailing unmatched English block on leaf boundary."},
    ]
    slav_blocks = [
        {"text": "На Гд҃и воззва́хъ поста́вимъ стїхѡ́въ ѕ҃, гла́съ а҃. Подо́бенъ: Всехва́льнїи мч҃ницы:"},
        {"text": "Вече́рняя на́ша мл҃твы прїими́, ст҃ы́й Гд҃и, и пода́ждь на́мъ ѡставле́нїе грѣхѡ́въ."},
        {"text": "Сла́ва, и ны́нѣ, Бг҃оро́диченъ: Всемї́рную сла́ву, ѿ человѣ́къ прозя́бшую."},
    ]
    aligned = align_bilingual_leaf_blocks(slav_blocks, eng_blocks)
    assert len(aligned) == len(eng_blocks)
    # Rubric aligns to Slavonic rubric
    assert aligned[0] is not None and "На Гд҃и воззва́хъ" in aligned[0]["text"]
    # Editorial note and translation-only rubric do NOT consume Slavonic hymn stanzas
    assert aligned[1] is None
    assert aligned[2] is None
    # First hymn stanza aligns to "Вечерняя наша молитвы"
    assert aligned[3] is not None and "Вече́рняя на́ша" in aligned[3]["text"]
    # Doxology / Theotokion aligns to "Слава, и ныне"
    assert (aligned[4] is not None and "Сла́ва" in aligned[4]["text"]) or (
        aligned[5] is not None and "Всемї́рную сла́ву" in aligned[5]["text"]
    )
    # Unmatched trailing block gets None instead of repeating s_list[-1]
    assert aligned[6] is None


def test_t2_and_t4_procedural_detectors_and_italic_rubric_filtering() -> None:
    """Verifies T-2 inline italic office/section detection and T-4 safe multi-line italic rubric filtering."""
    assert detect_office_slug_from_text("*At Great Vespers*") == "vespers"
    assert detect_office_slug_from_text("*On Saturday Evening at Little Vespers*") == "sat_vespers"
    assert detect_office_slug_from_text("*On Sunday Morning, at Matins*") == "sun_matins"
    assert detect_office_slug_from_text("**AT GREAT VESPERS**") == "vespers"
    assert detect_section_slug_from_text('*On "Lord, I have cried", we insert 6 Stichera:*')[0] == "stichera_lord_i_call"
    assert detect_section_slug_from_text('*At "Lord, I call:" Stichera of the Resurrection, Tone 3:*')[0] == "stichera_lord_i_call"
    assert detect_section_slug_from_text("*Resurrectional Stichera. Tone 1:*")[0] == "stichera_lord_i_call"
    assert detect_section_slug_from_text("*At the Litiya, Stichera:*")[0] == "stichera_litiya"
    assert detect_section_slug_from_text("*At the Aposticha, Stichera of the Resurrection:*")[0] == "stichera_aposticha"
    assert detect_section_slug_from_text("*At the Praises, 4 Stichera:*")[0] == "stichera_praises"
    assert detect_section_slug_from_text("*Ode 3. Heirmos:*") == ("canon_ode_3", "Canon — Ode 3", 3)
    assert detect_section_slug_from_text("*Sessional Hymn, Tone 4:*")[0] == "sessionals"
    assert detect_section_slug_from_text("*Kontakion, Tone 2:*")[0] == "kontakion_ikos"

    # T-4: Multi-line italic rubric with trailing footnote or continuation -> True
    assert is_pure_italic_rubric(
        "*If the Nativity of the Forerunner falls on Sunday,\nwe sing the Resurrectional Stichera first, and then those of the Forerunner.* [^12]"
    )
    assert is_pure_italic_rubric(
        "*Wait for the Priest to exclaim:* (cont. on fol. 2r)"
    )
    # T-4: Two-span italic role + italic hymn body -> False (must remain PROPER_HYMN)
    assert not is_pure_italic_rubric(
        "*Theotokion:* *O pure Mother of God, forsake us not in our afflictions, but intercede for our souls.*"
    )
    assert not is_pure_italic_rubric(
        "*Ode 1. Heirmos:* *Having passed through the water as upon dry land, Israel escaped the malice of Egypt.*"
    )
    # T-4: Plain hymn text with trailing italic refrain -> False
    assert not is_pure_italic_rubric(
        "Come, O faithful, let us worship the life-creating Cross of the Lord. *Twice.*"
    )

    # Attestation mode classification (T-6)
    assert classify_attestation_mode('**"God is the Lord"** *and the Troparion.*') == "INCIPIT_ONLY_POINTER"
    assert classify_attestation_mode("See above on the first Sunday of Lent.") == "DELEGATED_TO_COMMON"
    assert classify_attestation_mode("Accept our evening prayers, O holy Lord, and grant us remission of sins.") == "ATTESTED_FULL"


def test_universal_extractor_horologion_and_liturgikon_5_classes() -> None:
    """Verifies 6-class extraction, 6-shard routing, v5.0.0 schema, and SGC-02 dual provenance."""
    hor_payload = extract_monument_atomic_corpus("1491_krakow_fiol_horologion", sync_hub=False, write_outputs=False)
    assert hor_payload["corpus_schema"] == "5.1.0"
    assert hor_payload["google_model_epoch"]["epoch_stratum"] == "DR1_PRE_HYDROGEN_BOOKEND"
    hor_units = hor_payload["units"]
    assert len(hor_units) > 500
    hor_classes = hor_payload["summary"]["counts_by_unit_class"]
    assert hor_classes["PROPER_HYMN"] > 100
    assert hor_classes["RUBRIC_OR_STATUTE"] > 100

    lit_payload = extract_monument_atomic_corpus("1604_striatyn_balaban_liturgikon", sync_hub=False, write_outputs=False)
    assert lit_payload["corpus_schema"] == "5.1.0"
    assert lit_payload["google_model_epoch"]["epoch_stratum"] == "DR1_PRE_HYDROGEN_BOOKEND"
    lit_units = lit_payload["units"]
    assert len(lit_units) > 500
    lit_classes = lit_payload["summary"]["counts_by_unit_class"]
    assert lit_classes["SACERDOTAL_PRAYER"] >= 50
    assert lit_classes["LITANY_OR_DIALOGUE"] >= 200
    assert lit_classes["RUBRIC_OR_STATUTE"] >= 200

    valid_shards = {
        "01_ordinarium_primitives.json",
        "02_sticherarion.json",
        "03_irmologion.json",
        "04_kanonnik.json",
        "05_typikon_and_statutes.json",
        "07_scholarly_commentary_and_concordance_index.json",
    }
    valid_att = {"ATTESTED_FULL", "INCIPIT_ONLY_POINTER", "DELEGATED_TO_COMMON"}
    for u in lit_units[:50] + hor_units[:50]:
        assert u["unit_class"] in VALID_UNIT_CLASSES
        assert u["target_shard"] in valid_shards
        assert u["physical_unit_id"] == u["corpus_id"]
        assert "internal_coordinates" in u
        assert u["attestation_mode"] in valid_att
        assert "structural_id" not in u
        assert "greek_incipit" not in u
        prov = u["cohort_provenance"]
        assert len(prov["source_sha256"]) == 64
        assert prov["source_format"] == "TEXT_LINES"
        assert prov["start_line"] >= 1
        assert prov["end_line"] >= prov["start_line"]
        assert len(prov["verbatim_source"]) > 0
        if u.get("slavonic_diplomatic"):
            s_prov = u["slavonic_provenance"]
            assert s_prov is not None
            assert len(s_prov["source_sha256"]) == 64
            assert s_prov["source_format"] == "TEXT_LINES"
            assert s_prov["start_line"] >= 1
            assert s_prov["end_line"] >= s_prov["start_line"]
            assert len(s_prov["verbatim_source"]) > 0


def test_t3_t5_t9_octoechos_and_typikon_tabula_rasa_purity() -> None:
    """Verifies T-3 Octoechos overwrite, T-4 Typikon zero propers, and T-5..T-9 front-matter exclusion & SGC-06 purity."""
    # T-4: Typikon produces zero PROPER_HYMN units
    typ_payload = extract_monument_atomic_corpus("1899_dolnytsky_typikon", sync_hub=False, write_outputs=False)
    assert typ_payload["summary"]["counts_by_unit_class"]["PROPER_HYMN"] == 0

    # T-3 + T-5..T-9: 1630 Lviv Octoechos propers regeneration via normalizer convergence
    propers_payload = generate_propers_corpus("1630_lviv_octoechos", write_outputs=False)
    assert propers_payload["corpus_schema"] == "5.1.0"
    items = propers_payload["items"]
    assert len(items) > 1000
    p7_items = [it for it in items if it["leaf"] == "p7"]
    # Leaf p7 has 7 Stichera on Lord I have cried (3 Resurrectional + 4 Anatolian), each 100% aligned to Slavonic
    assert len(p7_items) == 7, f"Expected 7 Stichera on p7 of 1630_lviv_octoechos, got {len(p7_items)}"
    assert all(it["slavonic_diplomatic"] for it in p7_items)
    assert "Вече" in p7_items[0]["slavonic_diplomatic"]
    for it in items:
        # T-8: Zero front-matter leaves p1..p6 in 1630 Lviv Octoechos propers
        leaf_num = int(str(it["leaf"]).lstrip("p"))
        assert leaf_num >= 7, f"Front-matter paratext leaked on leaf {it['leaf']}: {it['physical_unit_id']}"
        assert it["physical_unit_id"].startswith("OCT.1630_LVIV_OCTOECHOS.")
        assert "internal_coordinates" in it
        assert str(it["internal_coordinates"]["local_slot_suffix"]).startswith("_")
        assert it["attestation_mode"] in ("ATTESTED_FULL", "INCIPIT_ONLY_POINTER", "DELEGATED_TO_COMMON")
        assert "cohort_provenance" in it
        assert "structural_id" not in it
        assert "greek_incipit" not in it

    # Level A (same-column uppercase-initial separation) & Level B (Option 2B 1:2 sub-slicing) on p9
    by_id = {it["physical_unit_id"]: it for it in items}
    u12 = by_id["OCT.1630_LVIV_OCTOECHOS.C001.P0009.U012"]
    u13 = by_id["OCT.1630_LVIV_OCTOECHOS.C001.P0009.U013"]
    assert "Заченши" in u12["slavonic_diplomatic"]
    assert "Ты бѡ еси" in u13["slavonic_diplomatic"]
    assert u12["slavonic_provenance"]["start_line"] == u13["slavonic_provenance"]["start_line"]
    assert u12["slavonic_provenance"]["end_line"] == u13["slavonic_provenance"]["end_line"]

    u18 = by_id["OCT.1630_LVIV_OCTOECHOS.C001.P0009.U018"]
    u19 = by_id["OCT.1630_LVIV_OCTOECHOS.C001.P0009.U019"]
    assert "Внегда скорбѣти ми" in u18["slavonic_diplomatic"]
    assert "Пустыннымъ непрестанно" in u19["slavonic_diplomatic"]
    assert u18["slavonic_provenance"]["start_line"] == 435
    assert u19["slavonic_provenance"]["start_line"] == 436


def test_option_2b_unit_sub_slicing_and_ready_metadata() -> None:
    """Verifies Option 2B punctuation-anchored 1:2 sub-slicing in align_bilingual_leaf_blocks() and resolve_monument_year()."""
    import scripts.universal_corpus_extractor as uce
    from scripts.universal_corpus_extractor import (
        CANONICAL_RECENSION_WITNESS_ID,
        resolve_monument_recension_stratum,
        resolve_monument_year,
    )

    assert resolve_monument_year("1630_lviv_octoechos", {"title": "Lviv Printed Octoechos (1630)"}) == 1630
    assert resolve_monument_year("1600s_prykarpattia_ms_octoechos", {"title": "Prykarpattia MS"}) == 1600

    s_1630 = resolve_monument_recension_stratum("1630_lviv_octoechos", {"title": "Lviv Printed Octoechos (1630)"})
    assert s_1630["canonical_recension_witness_id"] == "kyivan_ruthenian_critical"
    assert s_1630["historical_stratum"] == "PRE_NIKONIAN_KYIVAN_STAUROPEGION"
    assert s_1630["stratum_witness_id"] == "kyivan_prenikonian_critical"
    assert s_1630["stratum_primacy_rank"] == 1

    s_1761 = resolve_monument_recension_stratum("1761_pochayiv_menaion_september", {"title": "1761 Pochayiv Menaion"})
    assert s_1761["canonical_recension_witness_id"] == "kyivan_ruthenian_critical"
    assert s_1761["historical_stratum"] == "POST_ZAMOSC_POCHAIV_GALICIAN"
    assert s_1761["stratum_witness_id"] == "galician_synodal_critical"
    assert s_1761["stratum_primacy_rank"] == 2

    assert CANONICAL_RECENSION_WITNESS_ID == "kyivan_ruthenian_critical"
    assert not hasattr(uce, "CANONICAL_WITNESS_PRIORITY_ORDER")
    assert "canonical_witness_priority_rank" not in s_1630
    assert "canonical_witness_priority_rank" not in s_1761

    slav_blocks = [
        {
            "text": "Заченши Вл̃дки прїателище: избави насъ падшихъ лютѣ во пропасть ѿ неразумїя, и прегрѣшенїи и скорбеи. Ты бѡ еси грѣшникомъ Сп̃сенїе, и помощъ, и крѣпкая помощница: и спасаеши рабы твоя.",
            "start_line": 424,
            "end_line": 428,
            "verbatim_source": "Заченши Вл̃дки прїателище...",
            "source_file": "1630_lviv_octoechos_cohort1_source.txt",
            "source_sha256": "a" * 64,
        },
        {
            "text": "Слава, и нынѣ: Заступнице хрїстїаномъ непостыдная.",
            "start_line": 429,
            "end_line": 430,
            "verbatim_source": "Слава, и нынѣ...",
            "source_file": "1630_lviv_octoechos_cohort1_source.txt",
            "source_sha256": "a" * 64,
        },
    ]
    eng_blocks = [
        {
            "text": "*Theotokion:* Having conceived the Receptacle of the Master, deliver us who have fallen grievously into the abyss of ignorance, and of transgressions and sorrows."
        },
        {
            "text": "For Thou art the Salvation of sinners, and help, and a mighty helper, and Thou savest Thy servants."
        },
        {
            "text": "**Glory... Both now...** O unashamed Intercessor of Christians."
        },
    ]
    aligned = align_bilingual_leaf_blocks(slav_blocks, eng_blocks)
    assert aligned[0] is not None and aligned[0]["text"].startswith("Заченши")
    assert "Ты бѡ еси" not in aligned[0]["text"]
    assert aligned[1] is not None and aligned[1]["text"].startswith("Ты бѡ еси")
    assert aligned[0]["start_line"] == 424 and aligned[1]["start_line"] == 424
    assert aligned[0]["end_line"] == 428 and aligned[1]["end_line"] == 428
    assert aligned[2] is not None and "Заступнице" in aligned[2]["text"]


def test_step1_and_step2_generalized_subslicing_prefix_stripping_and_calendar_coords() -> None:
    """Verifies 1:K sub-slicing (K=3), strip_slavonic_leading_role_prefix(), and Fixed-Cycle calendar parsing."""
    from scripts.universal_corpus_extractor import (
        parse_fixed_calendar_month_day,
        strip_slavonic_leading_role_prefix,
    )

    # 1. Decision 2: strip_slavonic_leading_role_prefix strips chained/inline role & doxology headers
    raw_slav = "Бг҃оро́диченъ: Всемї́рную сла́ву, ѿ человѣ́къ прозя́бшую, и Влады́ку ро́ждшую."
    stripped = strip_slavonic_leading_role_prefix(raw_slav)
    assert stripped.startswith("Всемї́рную сла́ву")
    raw_ode = "Пѣ́снь г҃. І҆рмо́съ: Твоя́ пѣсносло́вцы, Бц҃е, живоно́сный исто́чниче."
    assert strip_slavonic_leading_role_prefix(raw_ode).startswith("Твоя́ пѣсносло́вцы")

    # 2. Decision 3: Generalized 1:3 sub-slicing with slice_index and slice_total in provenance
    slav_3 = [
        {
            "text": (
                "Прїиди́те вѣ́рнїи, животворя́щему Дре́ву поклони́мся, на не́мже Хрⷭ҇то́съ Ца́рь сла́вы во́лею ру́цѣ распросте́ръ. "
                "Вознесе́ ны на пе́рвое блаже́нство, я́же пре́жде вра́гъ сла́стїю укра́дъ, изгна́ны ѿ Бг҃а сотвори́. "
                "Прїиди́те вѣ́рнїи, Дре́ву поклони́мся, и́мже сподо́бихомся неви́димыхъ врагѡ́въ сокруша́ти главы́."
            ),
            "provenance": {
                "source_file": "cohort1_source.txt",
                "source_sha256": "b" * 64,
                "source_format": "TEXT_LINES",
                "start_line": 10,
                "end_line": 18,
                "verbatim_source": "Прїиди́те вѣ́рнїи...",
            },
        }
    ]
    eng_3 = [
        {"text": "Come, O faithful, let us worship the life-creating Tree, on which Christ the King of glory voluntarily stretched out His hands."},
        {"text": "He raised us up to the original blessedness, whom the enemy had previously robbed through pleasure and made exiles from God."},
        {"text": "Come, O faithful, let us worship the Tree, by which we have been counted worthy to crush the heads of the invisible enemies."},
    ]
    aligned_3 = align_bilingual_leaf_blocks(slav_3, eng_3)
    assert all(a is not None for a in aligned_3)
    for idx in range(3):
        assert aligned_3[idx]["alignment_method"] == "SUB_SLICED_1_TO_K"
        assert aligned_3[idx]["provenance"]["slice_index"] == idx + 1
        assert aligned_3[idx]["provenance"]["slice_total"] == 3
        assert aligned_3[idx]["provenance"]["start_line"] == 10
        assert aligned_3[idx]["provenance"]["end_line"] == 18

    # 3. Decision 1: Fixed-Cycle calendar date parsing without Podoben "On the third day" false positive
    m_num, m_name, d_num = parse_fixed_calendar_month_day(
        "*On the same month, the 2nd day: Of the holy Martyrs Akindynos, Pegasios, and those with them.*",
        11,
        "November",
    )
    assert (m_num, m_name, d_num) == (11, "November", 2)

    m_num2, m_name2, d_num2 = parse_fixed_calendar_month_day(
        '*Tone 1, Podoben: "On the third day" (Трїдне́венъ):*',
        11,
        "November",
    )
    assert (m_num2, m_name2, d_num2) == (11, "November", None)

    # 4. Plain-text weekday/service headers in 1630 Lviv Octoechos
    assert detect_office_slug_from_text('ON THURSDAY EVENING, AT "LORD, I HAVE CRIED"', "thursday", "octoechos") == "vespers"
    assert detect_section_slug_from_text('ON THURSDAY EVENING, AT "LORD, I HAVE CRIED"')[0] == "stichera_lord_i_call"
    assert detect_office_slug_from_text("ON FRIDAY, AT MATINS", "friday", "octoechos") == "matins"


def test_sme03_google_model_epoch_6_fields_and_immutable_historical_timestamp() -> None:
    """Verifies SME-03 6-key google_model_epoch schema on DR1/DR2 and immutable historical timestamp on 1905_lviv_nativity_theophany."""
    from scripts.universal_corpus_extractor import REGISTRY_FILE, resolve_monument_model_epoch

    required_sme03_keys = {
        "model_id",
        "thinking_tier",
        "routing_mode",
        "sub_batch_units",
        "calibration_bench_id",
        "extracted_at_utc",
    }
    reg = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))

    # 1. DR1 sealed monument without orchestrator_state.updated_at (1905_lviv_nativity_theophany)
    info_1905 = reg["monuments"]["1905_lviv_nativity_theophany"]
    ws_1905 = PROJECT_ROOT / info_1905["workspace_dir"]
    ep_1905 = resolve_monument_model_epoch("1905_lviv_nativity_theophany", ws_1905, info_1905)
    assert ep_1905["epoch_stratum"] == "DR1_PRE_HYDROGEN_BOOKEND"
    assert required_sme03_keys.issubset(ep_1905.keys())
    assert ep_1905["extracted_at_utc"].startswith("2026-10-27")

    # 2. DR3 Pure Gemini 4 Neon-pinned Monument #41 (1895_dmitrievsky_vol1)
    from scripts.orchestrator_state import resolve_monument_model_epoch as _resolve_with_override

    info_41 = reg["monuments"]["1895_dmitrievsky_vol1"]
    ws_41 = PROJECT_ROOT / info_41["workspace_dir"]
    ep_41 = resolve_monument_model_epoch("1895_dmitrievsky_vol1", ws_41, info_41)
    assert ep_41["epoch_stratum"] == "DR3_NEON_PINNED"
    assert required_sme03_keys.issubset(ep_41.keys())
    assert ep_41["model_id"] == "gemini-4-neon-medium"
    assert ep_41["sub_batch_units"] == 5
    assert ep_41["subagent_model_parameter"] == "inherit"

    # 3. Historical DR2 Hydrogen-pinned compatibility check via pin_override
    ep_41_dr2 = _resolve_with_override(
        "1895_dmitrievsky_vol1",
        ws_41,
        info_41,
        pin_override={"pinned_model_id": "gemini-4-hydrogen-medium", "thinking_tier": "medium", "subagent_model_parameter": "inherit"},
    )
    assert ep_41_dr2["epoch_stratum"] == "DR2_HYDROGEN_PINNED"
    assert ep_41_dr2["model_id"] == "gemini-4-hydrogen-medium"

    # 4. DR2 fallback default uses 'gemini-4-neon-medium' when pin_override omits pinned_model_id,
    #    while explicit orch_state pinned_model_id preserves historical DR2 lineage.
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        ws_dr2_fallback = td_path / "dr2_fallback"
        ws_dr2_fallback.mkdir(parents=True)
        (ws_dr2_fallback / "orchestrator_state.json").write_text(
            json.dumps({"epoch_stratum": "DR2_HYDROGEN_PINNED", "updated_at": "2026-11-14T12:00:00Z"}),
            encoding="utf-8",
        )
        ep_fallback = _resolve_with_override(
            "synthetic_dr2_fallback",
            ws_dr2_fallback,
            {"status": "completed", "default_cohort_size": 10},
            pin_override={},
        )
        assert ep_fallback["epoch_stratum"] == "DR2_HYDROGEN_PINNED"
        assert ep_fallback["model_id"] == "gemini-4-neon-medium"

        ws_dr2_hist = td_path / "dr2_hist"
        ws_dr2_hist.mkdir(parents=True)
        (ws_dr2_hist / "orchestrator_state.json").write_text(
            json.dumps({
                "epoch_stratum": "DR2_HYDROGEN_PINNED",
                "pinned_model_id": "gemini-4-hydrogen-high",
                "updated_at": "2026-11-14T12:00:00Z",
            }),
            encoding="utf-8",
        )
        ep_hist = _resolve_with_override(
            "synthetic_dr2_hist",
            ws_dr2_hist,
            {"status": "completed", "default_cohort_size": 10},
            pin_override={},
        )
        assert ep_hist["epoch_stratum"] == "DR2_HYDROGEN_PINNED"
        assert ep_hist["model_id"] == "gemini-4-hydrogen-high"


def test_sgc10d_dot_alias_rule_class_derivation_and_parity() -> None:
    """SGC-10d: Verifies rule-class 5-segment dot alias derivation, oxymoron rejection, and parity check."""
    from scripts.universal_corpus_extractor import (
        SGC10_DOT_5SEG_RE,
        derive_sgc10_dot_alias,
        is_liturgical_slot_oxymoron,
        resolve_sgc10_book_code,
        verify_dot_alias_parity,
    )

    assert resolve_sgc10_book_code("anthologion", "1761_pochaiv_minea_01_sep", "1761 Pochaiv Menaion") == "men"
    assert resolve_sgc10_book_code("anthologion", "1773_pochaiv_general_menaion", "General Menaion") == "gmen"
    assert resolve_sgc10_book_code("octoechos", "1630_lviv_octoechos") == "oct"
    assert resolve_sgc10_book_code("lenten_triodion", "1906_lviv_triodion_lenten") == "tri"
    assert resolve_sgc10_book_code("pentecostarion", "1907_lviv_pentecostarion") == "pen"
    assert resolve_sgc10_book_code("euchologion_liturgikon", "1604_striatyn_balaban_liturgikon") == "lit"
    assert resolve_sgc10_book_code("horologion", "1491_krakow_fiol_horologion") == "hor"
    assert resolve_sgc10_book_code("typikon", "1899_dolnytsky_typikon") == "typ"
    assert resolve_sgc10_book_code("lexicon_scholarly", "1910_skaballanovich_typikon") == "typ"

    # Menaion MMDD
    d_men, *_ = derive_sgc10_dot_alias(
        book="men",
        feast_or_tone_slug="month_09_day_01",
        office_slug="sat_vespers",
        section_slug="stichera_lord_i_call",
        unit_class="PROPER_HYMN",
        local_slot_suffix="_1",
    )
    assert d_men == "men.0901.sat_vespers.stichera_lord_i_call.1"

    # Octoechos Tone 1..8
    d_oct, *_ = derive_sgc10_dot_alias(
        book="oct",
        feast_or_tone_slug="tone_4",
        office_slug="sun_matins",
        section_slug="canon_ode_3",
        unit_class="PROPER_HYMN",
        local_slot_suffix="_c1_irmos",
        current_tone=4,
    )
    assert d_oct == "oct.t4.sun_matins.canon_ode_3.c1_irmos"

    # Triodion & Pentecostarion cross-season oxymoron prevention + office/section legality
    d_pen_oxy, *_ = derive_sgc10_dot_alias(
        book="pen",
        feast_or_tone_slug="great_friday",
        office_slug="liturgy",
        section_slug="stichera_lord_i_call",
        unit_class="RUBRIC_OR_STATUTE",
        slot_seq=2,
    )
    assert d_pen_oxy == "pen.paschal_cycle.liturgy.liturgy_ordinary.rubric_2"
    assert not is_liturgical_slot_oxymoron(d_pen_oxy)

    # Ordinary Liturgy & Horologion & 1899 Dolnytsky Typikon section anchors
    d_lit, *_ = derive_sgc10_dot_alias(
        book="lit",
        feast_or_tone_slug="euchologion_divine_liturgy",
        office_slug="liturgy",
        section_slug="anaphora",
        unit_class="SACERDOTAL_PRAYER",
        part_h1="PART I: ORDER OF THE DIVINE LITURGY OF ST. JOHN CHRYSOSTOM",
        slot_seq=3,
    )
    assert d_lit == "lit.chrysostom.liturgy.anaphora.prayer_3"

    d_hor, *_ = derive_sgc10_dot_alias(
        book="hor",
        feast_or_tone_slug="month_01_day_06",
        office_slug="matins",
        section_slug="troparia",
        unit_class="PROPER_HYMN",
        local_slot_suffix="_1",
    )
    assert d_hor == "hor.men_0106.matins.troparia.1"

    d_typ, *_ = derive_sgc10_dot_alias(
        book="typ",
        feast_or_tone_slug="liturgical_ordo_typikon",
        office_slug="general_office",
        section_slug="part_i_the_general_order_of_divine_worship",
        unit_class="RUBRIC_OR_STATUTE",
        part_h1="1899 Dolnytsky Typikon",
        office_h2="Part I. The General Order of Divine Worship",
        slot_seq=1,
    )
    assert d_typ == "typ.part_1.general_office.part_i_the_general_order_of_divine_worship.statute_1"

    for d_val in (d_men, d_oct, d_pen_oxy, d_lit, d_hor, d_typ):
        assert SGC10_DOT_5SEG_RE.match(d_val)

    # Parity verifier rejects bad dot_alias and accepts valid payload
    bad_res = verify_dot_alias_parity(
        {
            "units": [
                {"physical_unit_id": "BAD.1", "dot_alias": "pen.great_friday.liturgy.lord_i_call.1", "internal_coordinates": {"dot_alias": "pen.great_friday.liturgy.lord_i_call.1"}},
                {"physical_unit_id": "BAD.2", "dot_alias": "bad_3_seg.a.b", "internal_coordinates": {"dot_alias": "bad_3_seg.a.b"}},
            ]
        }
    )
    assert bad_res["verified"] is False
    assert bad_res["violations_count"] == 2

    good_res = verify_dot_alias_parity(
        {
            "units": [
                {"physical_unit_id": "OK.1", "dot_alias": d_men, "internal_coordinates": {"dot_alias": d_men}},
                {"physical_unit_id": "OK.2", "dot_alias": d_typ, "internal_coordinates": {"dot_alias": d_typ}},
            ]
        }
    )
    assert good_res["verified"] is True
    assert good_res["parity_pct"] == 100.0


def test_sgc10d_live_extraction_dot_alias_parity_across_books() -> None:
    """Verifies 100% 5-segment dot alias parity across Menaion, Octoechos, Triodion, Pentecostarion, Liturgy, Horologion, and Dolnytsky Typikon."""
    from scripts.universal_corpus_extractor import SGC10_DOT_5SEG_RE, is_liturgical_slot_oxymoron

    for mon_id, expected_book in (
        ("1761_pochaiv_minea_01_sep", "men"),
        ("1630_lviv_octoechos", "oct"),
        ("1906_lviv_triodion_lenten", "tri"),
        ("1907_lviv_pentecostarion", "pen"),
        ("1604_striatyn_balaban_liturgikon", "lit"),
        ("1491_krakow_fiol_horologion", "hor"),
        ("1899_dolnytsky_typikon", "typ"),
    ):
        payload = extract_monument_atomic_corpus(mon_id, sync_hub=False, write_outputs=False)
        parity = payload["summary"]["dot_alias_parity"]
        assert parity["verified"] is True, f"{mon_id}: {parity}"
        assert parity["parity_pct"] == 100.0
        assert parity["violations_count"] == 0
        units = payload["units"]
        assert len(units) > 100
        for u in units[:40]:
            d = u["dot_alias"]
            assert d.startswith(f"{expected_book}.")
            assert SGC10_DOT_5SEG_RE.match(d)
            assert not is_liturgical_slot_oxymoron(d)


def test_v11b_superscript_folding_and_new_5seg_domains() -> None:
    """v11B: U+2DE0..U+2DFF folds to base Cyrillic and men.1224 / paralit / irm.roznyky resolve cleanly."""
    from scripts.universal_corpus_extractor import (
        _infer_fixed_feast_mmdd_str,
        _strip_combining,
        derive_sgc10_dot_alias,
        is_valid_v11_dot,
    )

    folded = _strip_combining("г\u2de3си")
    assert folded == "гдси"

    assert _infer_fixed_feast_mmdd_str("Forefeast of the Nativity") == "1224"
    assert _infer_fixed_feast_mmdd_str("Nativity of Christ") == "1225"

    d_men1224, *_ = derive_sgc10_dot_alias(
        book="men",
        feast_or_tone_slug="month_12_day_24",
        office_slug="royal_hours",
        section_slug="troparia",
        unit_class="PROPER_HYMN",
        part_h1="DEC 24: Royal Hours of the Nativity",
        slot_seq=1,
    )
    assert d_men1224.startswith("men.1224.")
    assert is_valid_v11_dot(d_men1224)

    d_para, *_ = derive_sgc10_dot_alias(
        book="paralit",
        feast_or_tone_slug="general",
        office_slug="rubrics",
        section_slug="chants",
        unit_class="PROPER_HYMN",
        slot_seq=1,
    )
    assert d_para.startswith("paralit.")
    assert is_valid_v11_dot(d_para)

    d_roz, *_ = derive_sgc10_dot_alias(
        book="irm",
        feast_or_tone_slug="roznyky",
        office_slug="vespers_matins",
        section_slug="chants",
        unit_class="PROPER_HYMN",
        slot_seq=1,
    )
    assert d_roz.startswith("irm.roznyky.")
    assert is_valid_v11_dot(d_roz)


def test_mon0_v510_section_anchored_aligner_and_irmos_anchor() -> None:
    """Verifies Monument-0 v5.1.0 section-anchored aligner, irmos anchor, score_unit_alignment, and EDITORIAL_GLOSSARY."""
    from scripts.universal_corpus_extractor import (
        _extract_mon0_section_anchor,
        align_mon0_section_anchored,
        classify_alignment_anchor,
        compute_mon0_alignment_quality_summary,
        score_unit_alignment,
    )

    # UGCC 'irmos' and Ukrainian 'ірмос' anchor recognition
    assert classify_alignment_anchor("Irmos: I shall open my mouth", is_slavonic=False)["role_tag"] == "HEIRMOS"
    assert classify_alignment_anchor("The irmoi of the canon", is_slavonic=False)["role_tag"] == "HEIRMOS"
    assert classify_alignment_anchor("Ірмос: Відкрию уста мої", is_slavonic=True)["role_tag"] == "HEIRMOS"

    # Hard section anchors for Appendix (leaf 61) & Part 2 (leaf 21)
    assert _extract_mon0_section_anchor("12. Священик стає перед св. трапезою.", 61, True) == "ORDO_PARA:12"
    assert _extract_mon0_section_anchor("**§12.** The priest stands before the Holy Table.", 61, False) == "ORDO_PARA:12"
    assert _extract_mon0_section_anchor("СВЯТИЙ ПОЛІ ЄЛЕЙНИЙ В НЕДІЛЮ", 21, True) == "SEC:2.4"
    assert _extract_mon0_section_anchor("At Great Vespers", 21, False, "## 2.4 Saint with Polyeleos on a Sunday") == "SEC:2.4"

    # Section-anchored alignment keeps Appendix paragraphs locked 1:1
    s_blks = [
        {"leaf": 61, "text": "1. Вівтар мусить бути вищий принаймні на один ступінь.", "provenance": {"start_line": 1, "end_line": 1}},
        {"leaf": 61, "text": "2. На вечірні співаємо стихири і тропар.", "provenance": {"start_line": 2, "end_line": 2}},
    ]
    e_blks = [
        {"leaf": 61, "text": "**§1.** The sanctuary must be at least one step higher.", "mon0_preceding_headers": ""},
        {"leaf": 61, "text": "**§2.** At Vespers we sing the stichera and troparion.", "mon0_preceding_headers": ""},
    ]
    aligned = align_mon0_section_anchored(s_blks, e_blks, 61)
    assert len(aligned) == 2
    assert all(a is not None and a["alignment_method"] == "SECTION_ANCHORED_NW" for a in aligned)
    assert "Вівтар" in aligned[0]["text"] and "вечірні" in aligned[1]["text"]

    # score_unit_alignment catches mismatched anchors and passes valid pairs
    good_sc = score_unit_alignment("На вечірні співаємо 6 стихир і тропар.", "At Vespers we sing 6 stichera and the troparion.")
    assert not good_sc["suspicious"]
    bad_sc = score_unit_alignment("На утрені співаємо канон і катизму 3.", "At Vespers we sing the troparion and kontakion 9.")
    assert bad_sc["suspicious"]

    # Quality summary tracks EDITORIAL_GLOSSARY, APPARATUS_STANDALONE, and 0 UNALIGNED
    q_sum = compute_mon0_alignment_quality_summary([
        {"cohort": 61, "alignment_method": "SECTION_ANCHORED_NW", "verbatim_source_text": s_blks[1]["text"], "english_text": e_blks[1]["text"]},
        {"cohort": 71, "alignment_method": "EDITORIAL_GLOSSARY", "verbatim_source_text": "", "english_text": "Glossary entry."},
        {"cohort": 0, "alignment_method": "APPARATUS_STANDALONE", "verbatim_source_text": "", "english_text": "[^1]: Note."},
    ])
    assert q_sum["body_unaligned_count"] == 0
    assert q_sum["editorial_glossary_count"] == 1
    assert q_sum["apparatus_standalone_count"] == 1
    assert q_sum["s4_contiguous_runs_ge3"] == 0


def test_mon0_v510_gate9_and_migration_map_on_disk() -> None:
    """Verifies on-disk Monument-0 v5.1.0 corpus schema, alignment quality, and 02l migration map."""
    mon0_dir = PROJECT_ROOT / "Liturgical Monuments" / "2010_lviv_typikon" / "Final MD"
    ac_path = mon0_dir / "2010_lviv_typikon_atomic_corpus.json"
    mig_path = mon0_dir / "unit_id_migration_map.json"
    assert ac_path.is_file(), "Missing 2010_lviv_typikon_atomic_corpus.json"
    assert mig_path.is_file(), "Missing unit_id_migration_map.json"

    ac = json.loads(ac_path.read_text(encoding="utf-8"))
    assert ac.get("corpus_schema") == "5.1.0"
    assert ac.get("alignment_engine") == "mon0_section_anchored_v2"
    q_sum = ac.get("summary", {}).get("alignment_quality_summary", {})
    assert q_sum.get("body_unaligned_count") == 0
    assert q_sum.get("paired_suspicious_misaligned_pct", 100.0) < 2.0
    assert q_sum.get("s4_contiguous_runs_ge3") == 0

    mig = json.loads(mig_path.read_text(encoding="utf-8"))
    assert mig.get("schema_version") == "5.1.0"
    assert mig.get("ceremonial_02l_ids_mapped", 0) == mig.get("ceremonial_02l_ids_total", 0)


def test_v510_5lang_classify_alignment_anchor() -> None:
    """Verifies 5-language (cu, uk, ru, grc, la) + English Irmos/Irmoi anchor classification."""
    from scripts.universal_corpus_extractor import classify_alignment_anchor

    # Church Slavonic (cu)
    cu = classify_alignment_anchor("Пѣснь А. Гласъ В. Їрмосъ:", is_slavonic=True, source_language="cu")
    assert cu["ode_num"] == 1 and cu["tone_num"] == 2 and cu["role_tag"] == "HEIRMOS"

    # Ukrainian (uk)
    uk = classify_alignment_anchor("Пісня 3. Глас 4. Ірмос: Слава і нині.", is_slavonic=True, source_language="uk")
    assert uk["ode_num"] == 3 and uk["tone_num"] == 4 and uk["role_tag"] == "HEIRMOS"

    # Russian (ru)
    ru = classify_alignment_anchor("Песнь 6. Глас 8. Кондак и Икос.", is_slavonic=True, source_language="ru")
    assert ru["ode_num"] == 6 and ru["tone_num"] == 8 and ru["role_tag"] == "KONTAKION"

    # Polytonic Greek (grc)
    grc = classify_alignment_anchor("ᾨδὴ αʹ. Ἦχος δʹ. Εἱρμὸς:", is_slavonic=True, source_language="grc")
    assert grc["ode_num"] == 1 and grc["tone_num"] == 4 and grc["role_tag"] == "HEIRMOS"

    # Ecclesiastical Latin (la)
    la = classify_alignment_anchor("Caput III. De Liturgia et Sacrificio.", is_slavonic=True, source_language="la")
    assert la["kind"] == "RUBRIC"

    # English canonical Irmos/Irmoi parity
    eng = classify_alignment_anchor("*Ode 1, Tone 4. Irmos:*", is_slavonic=False)
    assert eng["ode_num"] == 1 and eng["tone_num"] == 4 and eng["role_tag"] == "HEIRMOS"


def test_v510_section_barrier_and_s4_shift_repair() -> None:
    """Verifies section barriers prevent ±3 paragraph slip and S4 local repair eliminates shifted runs >= 3."""
    from scripts.universal_corpus_extractor import align_section_anchored_v51
    from scripts.universal_v51_aligner import compute_alignment_quality_summary, repair_s4_adjacent_shifts

    s_blks = [
        {"leaf": 1, "text": "Пѣснь А. Їрмосъ: Твоя побѣдительная десница.", "provenance": {"start_line": 1, "end_line": 1}},
        {"leaf": 1, "text": "Тропарь первый на Вечерни.", "provenance": {"start_line": 2, "end_line": 2}},
        {"leaf": 1, "text": "Пѣснь Г. Їрмосъ: Утвердися сердце мое.", "provenance": {"start_line": 3, "end_line": 3}},
        {"leaf": 1, "text": "Богородиченъ: Радуйся Пресвятая Богородице.", "provenance": {"start_line": 4, "end_line": 4}},
    ]
    e_blks = [
        {"leaf": 1, "text": "*Ode 1. Irmos:* Thy triumphant right hand.", "preceding_headers": ""},
        {"leaf": 1, "text": "*Troparion:* First troparion at Vespers.", "preceding_headers": ""},
        {"leaf": 1, "text": "*(Extra explanatory paragraph A in Ode 1)*", "preceding_headers": ""},
        {"leaf": 1, "text": "*Ode 3. Irmos:* My heart is established.", "preceding_headers": ""},
        {"leaf": 1, "text": "*Theotokion:* Rejoice, O Most Holy Mother of God.", "preceding_headers": ""},
    ]
    aligned = align_section_anchored_v51(s_blks, e_blks, leaf_num=1, source_language="cu")
    assert aligned[3] is not None and "Пѣснь Г" in aligned[3]["text"]
    assert aligned[4] is not None and "Богородиченъ" in aligned[4]["text"]

    # Synthetic S4 contiguous shifted run of length 4 -> repair must drive s4_contiguous_runs_ge3 == 0
    e_shift = [
        {"leaf": 2, "text": "At Vespers Psalm 103 is read."},
        {"leaf": 2, "text": "At Matins the Gospel is read."},
        {"leaf": 2, "text": "At Liturgy the Epistle is chanted."},
        {"leaf": 2, "text": "At Compline the Dismissal is said."},
    ]
    s_shifted = [
        {"leaf": 2, "text": "На Утрени читается Евангелие.", "alignment_method": "NW_DIRECT", "provenance": None},
        {"leaf": 2, "text": "На Литургии поется Апостол.", "alignment_method": "NW_DIRECT", "provenance": None},
        {"leaf": 2, "text": "На Повечерии глаголет Отпуст.", "alignment_method": "NW_DIRECT", "provenance": None},
        {"leaf": 2, "text": "На Вечерни читается Псалом 103.", "alignment_method": "NW_DIRECT", "provenance": None},
    ]
    repaired = repair_s4_adjacent_shifts(e_shift, s_shifted, source_language="ru")
    units = [
        {
            "physical_unit_id": f"TYP.TEST.C001.P0002.U{i:03d}",
            "alignment_method": sb["alignment_method"],
            "verbatim_source_text": sb["text"],
            "english_text": eb["text"],
        }
        for i, (eb, sb) in enumerate(zip(e_shift, repaired), start=1)
        if sb is not None
    ]
    q_sum = compute_alignment_quality_summary(units, source_language="ru")
    assert q_sum["s4_contiguous_runs_ge3"] == 0


def test_v510_violakis_facing_page_and_doskovsky_footnotes() -> None:
    """Verifies 1888 Violakis Greek facing-page calibration and 1852 Doskovsky footnote segregation."""
    from scripts.universal_corpus_extractor import _is_greek_dominant_block
    from scripts.universal_v51_aligner import calibrate_greek_facing_page_map, segregate_inline_footnote_blocks

    # Violakis facing page: Greek on leaf 19, English on leaf 20 (where Source Text leaf 20 has English)
    eng_by_lf = {20: [{"leaf": 20, "text": "At Vespers we chant the Troparion and read the Gospel."}]}
    src_by_lf = {
        19: [{"leaf": 19, "text": "Ἐν τῷ Ἑσπερινῷ ψάλλομεν τὸ Τροπάριον καὶ ἀναγινώσκομεν τὸ Εὐαγγέλιον."}],
        20: [{"leaf": 20, "text": "[English Facing Translation] At Vespers we chant the Troparion."}],
    }
    cal = calibrate_greek_facing_page_map(eng_by_lf, src_by_lf, {}, _is_greek_dominant_block)
    assert "Ἑσπερινῷ" in cal[20][0]["text"]

    # Doskovsky inline footnote segregation
    dosk_s = [
        {"leaf": 5, "text": "На Вечерни иерей кадит храм."},
        {"leaf": 5, "text": "*) Смотри примечание в конце главы."},
        {"leaf": 5, "text": "Хор поет стихиры на Господи воззвах."},
    ]
    main_s, fn_s = segregate_inline_footnote_blocks(dosk_s)
    assert len(main_s) == 2 and len(fn_s) == 1 and fn_s[0]["text"].startswith("*)")


def test_v510_universal_migration_map_and_ugcc_normalizer(tmp_path: Path) -> None:
    """Verifies universal unit_id_migration_map.json builder and Q3 UGCC normalizer safeguards."""
    from scripts.normalize_ugcc_terminology import scan_non_excluded_ugcc_hits, scan_or_normalize_text
    from scripts.universal_v51_aligner import build_universal_unit_id_migration_map

    # 1. Q3 UGCC normalizer case preservation + [sic] & Greek gloss safeguards
    sample = (
        "*Ode 1. Heirmos:* We sing the heirmoi from the HEIRMOLOGION.\n"
        "Chant the Tropar, Kondak, and Prokimenon on Good Friday at Lauds in the UCC.\n"
        "Note: the word comes from Greek *heirmos* (εἱρμός) and quotes Heirmos [sic].\n"
        "The sacred host rests in the tabernacle for adoration and benediction.\n"
    )
    norm, applied, skipped = scan_or_normalize_text(sample, is_footnote_file=False)
    assert "*Ode 1. Irmos:*" in norm
    assert "irmoi from the IRMOLOGION" in norm
    assert "Troparion, Kontakion, and Prokeimenon on Great Friday at Praises in the UGCC." in norm
    # Preserved scholarly glosses and [sic]
    assert "Greek *heirmos*" in norm
    assert "Heirmos [sic]" in norm
    assert len(skipped) == 2
    # Contextual words untouched
    assert "sacred host rests in the tabernacle for adoration and benediction" in norm
    # Gate-9 scanner reports 0 non-excluded violations after normalization
    assert scan_non_excluded_ugcc_hits(norm) == {}

    # 2. Universal unit_id_migration_map builder
    prior = {
        "units": [
            {"physical_unit_id": "TYP.TEST_MON.C001.P0001.U001", "cohort": 1, "leaf": "p1", "english_text": "At Vespers chant the troparion."},
        ]
    }
    new_units = [
        {"physical_unit_id": "TYP.TEST_MON.C001.P0001.U001_V51", "cohort": 1, "leaf": "p1", "english_text": "At Vespers chant the troparion."},
    ]
    mig = build_universal_unit_id_migration_map(
        monument_id="test_mon",
        book_prefix="TYP",
        ws_dir=tmp_path,
        project_root=PROJECT_ROOT,
        new_units=new_units,
        prior_corpus_data=prior,
    )
    assert mig["schema_version"] == "5.1.0"
    assert mig["legacy_to_v51_map"]["TYP.TEST_MON.C001.P0001.U001"] == "TYP.TEST_MON.C001.P0001.U001_V51"
    assert new_units[0]["legacy_v50_unit_ids"] == ["TYP.TEST_MON.C001.P0001.U001"]








