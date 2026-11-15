#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression Tests for Canonical POD.T<1..8>.* Diachronic Alias Resolution,
Titlo & Orthographic Stemming, Exapostilarion Modal-Tone Unification, and
Stateful 'The same' (тойже) Back-Reference Resolution.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from scripts.generate_podoben_grid import (
    canonicalize_podoben_id,
    extract_podoben_clause_and_tone,
    is_delegated_or_pokoin_podoben,
    match_podoben_model,
    normalize_slavonic_tier2,
    resolve_stateful_same_antecedent,
)
from scripts.universal_corpus_extractor import load_primitives_data


def test_slavonic_tier2_preserves_word_initial_po_and_expands_titla() -> None:
    """Verifies ^по word-boundary protection and sacred titlo expansion."""
    assert normalize_slavonic_tier2("Поста́вивше три́е") == "поставивше трие"
    assert normalize_slavonic_tier2("Положи́ша тя во гро́бѣ") == "положиша тя во гробе"
    assert normalize_slavonic_tier2("Посѣти́лъ ны́ е́сть свы́ше") == "посетил ни ест свише"

    # Explicit 'Подобенъ:' and 'По:' rubric labels are stripped without eating hymn words
    assert normalize_slavonic_tier2("Подо́бенъ: Поста́вивше три́е") == "поставивше трие"
    assert normalize_slavonic_tier2("По: Гро́бъ тво́й Сп҃се") == "гроб твой спасе"

    # Titlo contractions and радосте/радование doublet folding
    assert normalize_slavonic_tier2("Нб҃ныхъ чинѡ́въ ра́досте") == "небесних чинов радование"
    assert normalize_slavonic_tier2("Дх҃омъ во ст҃и́лищи") == "духом во святилищи"
    assert normalize_slavonic_tier2("А҆́гг҃льскїя предъиди́те си́лы") == "ангельския предъидите сили"


def test_5_stratum_diachronic_alias_matching() -> None:
    """Verifies English, Slavonic, Ukrainian, and Greek witnesses converge to canonical POD.T<1..8>.* IDs."""
    pod_catalog, _ = load_primitives_data()

    # Tone 1: Joy of the Ranks of Heaven across English, Slavonic titlo, Ukrainian, and Greek
    for rubric, slav in (
        ('*Tone 1, Podoben: "Joy of the Ranks of Heaven" (Небе́сныхъ чинѡ́въ ра́дованїе):*', "Небе́сныхъ чинѡ́въ ра́дованїе"),
        ('*Tone 1, Podoben: "Of the celestial orders, the joy" (Нб҃ныхъ чинѡ́въ ра́досте):*', "Нб҃ныхъ чинѡ́въ ра́досте"),
        ('*Tone 1, Podoben: "Joy of the heavenly hosts" (Небесних чинів радість):*', "Небесних чинів радість"),
        ('*Tone 1, Prosomoion: "Τῶν οὐρανίων ταγμάτων":*', ""),
    ):
        mid, _, _ = match_podoben_model(rubric, slav, 1, pod_catalog)
        assert mid == "POD.T1.NEBESNYKH_CHINOV", f"Failed on {rubric}"

    # Tone 3 & Tone 6 word-initial ^по models: Postavisha tridesyate & Pomilui nas Gospodi
    mid3, _, _ = match_podoben_model(
        '*Tone 3, Podoben: "They weighed thirty pieces of silver" (Поста́виша три́десѧте):*',
        "Поста́виша три́десѧте",
        3,
        pod_catalog,
    )
    assert mid3 == "POD.T3.POSTAVISHA_TRIDESYATE"

    mid6, _, _ = match_podoben_model(
        '*Tone 6, Podoben: "Have mercy on us, O Lord, have mercy on us" (Поми́лꙋй на́съ, Гдⷭ҇и, поми́лꙋй на́съ):*',
        "Поми́лꙋй на́съ, Гдⷭ҇и, поми́лꙋй на́съ",
        6,
        pod_catalog,
    )
    assert mid6 == "POD.T6.POMILUI_NAS_GOSPODI"


def test_exapostilaria_and_kontakia_unified_modal_tone_ids() -> None:
    """Decision 2: 100% of Exapostilaria and Kontakia Prooimia use strict POD.T<1..8>.* IDs."""
    pod_catalog, _ = load_primitives_data()

    for cid, entry in pod_catalog.items():
        assert cid.startswith(tuple(f"POD.T{t}." for t in range(1, 9))), f"Non-canonical ID in registry: {cid}"
        assert entry.get("subtype") in (
            "automelon",
            "exapostilarion",
            "kontakion_prooimion",
            "local_idiomelon_model",
        ), f"Missing or invalid subtype on {cid}"

    # Legacy POD.EXAP.ZHENY_USLYSHITE maps deterministically to POD.T2.ZHENY_USLYSHITE
    assert canonicalize_podoben_id("POD.EXAP.ZHENY_USLYSHITE", pod_catalog) == "POD.T2.ZHENY_USLYSHITE"
    assert "POD.EXAP.ZHENY_USLYSHITE" in pod_catalog["POD.T2.ZHENY_USLYSHITE"].get("legacy_id_aliases", [])
    assert pod_catalog["POD.T2.ZHENY_USLYSHITE"]["subtype"] == "exapostilarion"

    # Cross-tone fallback: Exapostilarion invoked under governing Canon Tone 8 still resolves to true Tone 2 ID
    mid_ex1, _, _ = match_podoben_model(
        '*Exapostilarion, Podoben: "Hearken, O ye women" (Жены̀ услы́шите):*',
        "Жены̀ услы́шите",
        8,
        pod_catalog,
    )
    assert mid_ex1 == "POD.T2.ZHENY_USLYSHITE"

    mid_ex2, _, _ = match_podoben_model(
        '*Exapostilarion, Podoben: "Heaven with stars" (Не́бо звѣзда́ми):*',
        "Не́бо звѣзда́ми",
        4,
        pod_catalog,
    )
    assert mid_ex2 == "POD.T2.NEBO_ZVEZDAMI"

    mid_ex3, _, _ = match_podoben_model(
        '*Exapostilarion, Podoben: "The Dayspring from on high hath visited us" (Посѣти́лъ ны́ е́сть):*',
        "Посѣти́лъ ны́ е́сть",
        1,
        pod_catalog,
    )
    assert mid_ex3 == "POD.T3.POSETIL_NY_EST"

    mid_kon, _, _ = match_podoben_model(
        '*Kontakion, Tone 8, Podoben: "To thee, the Champion Leader" (Возбра́нной Воево́дѣ):*',
        "Возбра́нной Воево́дѣ",
        8,
        pod_catalog,
    )
    assert mid_kon == "POD.T8.VOZBRANNOI_VOEVODE"
    assert pod_catalog["POD.T8.VOZBRANNOI_VOEVODE"]["subtype"] == "kontakion_prooimion"


def test_clause_scoping_prevents_in_the_same_tone_false_same_and_delegated_hijack() -> None:
    """Verifies 'in the same Tone' before Podoben does not trigger SAME and local Tone N wins."""
    pod_catalog, _ = load_primitives_data()

    line_canon = '*Another Canon, in the same Tone; Ode 1, Tone 4, Podoben: "Thou hast given a sign" (Да́лъ е҆сѝ зна́меніе):*'
    _, local_tone, ext_eng = extract_podoben_clause_and_tone(line_canon, 8)
    assert local_tone == 4
    assert ext_eng == "Thou hast given a sign"
    mid, _, _ = match_podoben_model(line_canon, "Да́лъ е҆сѝ зна́меніе", local_tone, pod_catalog)
    assert mid == "POD.T4.DALS_ESI_ZNAMENIE"

    # Multi-tone line picks Tone closest to Podoben:
    line_multi = '*After Tone 8 Kathisma, Sessional Hymn, Tone 4, Podoben: "As one valiant" (Я́ко до́бля):*'
    _, local_tone2, _ = extract_podoben_clause_and_tone(line_multi, 8)
    assert local_tone2 == 4
    mid2, _, _ = match_podoben_model(line_multi, "Я́ко до́бля", local_tone2, pod_catalog)
    assert mid2 == "POD.T4.YAKO_DOBLYA"

    # Delegated, bare, and Pokoin rubrics are ignored as melodic models, while 'same model:*' is preserved for SAME resolution
    assert is_delegated_or_pokoin_podoben("*For the Departed: Podoben:*") is True
    assert is_delegated_or_pokoin_podoben("*Sessional Hymn, Tone 1. Podoben:*") is True
    assert is_delegated_or_pokoin_podoben("*Podoben: (see on the 8th day of September)*") is True
    assert is_delegated_or_pokoin_podoben("*Now and ever, Theotokion, same model:*") is False
    assert is_delegated_or_pokoin_podoben('*Tone 1, Podoben: "O marvelous wonder":*') is False


def test_stateful_same_backref_resolution_and_boundary_reset() -> None:
    """Verifies two-level stateful 'The same' (тойже) resolution and H1/H2 boundary reset."""
    office_by_tone: Dict[int, Tuple[str, str, str]] = {
        1: ("POD.T1.VSEKHVALNII_MUCHENITSY", "O all-lauded Martyrs", "Всехва́льнїи мч҃ницы")
    }
    office_active: Optional[Tuple[str, str, str]] = (
        "POD.T1.VSEKHVALNII_MUCHENITSY",
        "O all-lauded Martyrs",
        "Всехва́льнїи мч҃ницы",
    )
    part_by_tone = dict(office_by_tone)
    part_active = office_active

    # Same-tone resolution within office (including after Glory / Both now)
    ant = resolve_stateful_same_antecedent(1, office_by_tone, office_active, part_by_tone, part_active)
    assert ant is not None
    assert ant[0] == "POD.T1.VSEKHVALNII_MUCHENITSY"

    # After H2 office reset, part-level fallback still resolves codex-internal continuation
    office_by_tone.clear()
    office_active = None
    ant_part = resolve_stateful_same_antecedent(1, office_by_tone, office_active, part_by_tone, part_active)
    assert ant_part is not None
    assert ant_part[0] == "POD.T1.VSEKHVALNII_MUCHENITSY"

    # After H1 part reset, no antecedent remains
    part_by_tone.clear()
    part_active = None
    assert resolve_stateful_same_antecedent(1, office_by_tone, office_active, part_by_tone, part_active) is None
