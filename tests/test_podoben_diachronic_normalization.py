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


def test_unseen_greek_and_cyrillic_hapaxes_mint_distinct_transliterated_ext_ids() -> None:
    """Verifies unseen Greek/Cyrillic hapax rubrics mint distinct transliterated POD.T*.EXT_* IDs instead of .SAME or colliding buckets."""
    pod_catalog, _ = load_primitives_data()

    # 1. Parenthetical polytonic Greek unseen hapax (relevant to #41 1895_dmitrievsky_vol1)
    mid_grk_paren, title_grk_paren, _ = match_podoben_model(
        "*Tone 4, Prosomoion: (Ἀστραπαῖς τῶν θαυμάτων):*",
        "Ἀστραπαῖς τῶν θαυμάτων",
        4,
        pod_catalog,
    )
    assert mid_grk_paren == "POD.T4.EXT_ASTRAPAIS_TON_THAUMATON"
    assert title_grk_paren == "Ἀστραπαῖς τῶν θαυμάτων"

    # 2. Quoted polytonic Greek unseen hapax
    mid_grk_q, title_grk_q, _ = match_podoben_model(
        '*Tone 4, Prosomoion: "Ἀστραπαῖς τῶν θαυμάτων":*',
        "",
        4,
        pod_catalog,
    )
    assert mid_grk_q == "POD.T4.EXT_ASTRAPAIS_TON_THAUMATON"
    assert title_grk_q == "Ἀστραπαῖς τῶν θαυμάτων"

    # 3. Greek explicit 'Τὸ αὐτό' back-reference resolves cleanly to POD.T4.SAME
    mid_grk_same, _, _ = match_podoben_model(
        "*Tone 4, Prosomoion: (Τὸ αὐτό):*",
        "Τὸ αὐτό",
        4,
        pod_catalog,
    )
    assert mid_grk_same == "POD.T4.SAME"

    # 4. Parenthetical Cyrillic unseen hapax mints distinct transliterated slug rather than colliding POD.T4.EXT_SLAV
    mid_cyr, title_cyr, _ = match_podoben_model(
        "*Tone 4, Podoben: (Неведомая песнь второго типа):*",
        "Неведомая песнь второго типа",
        4,
        pod_catalog,
    )
    assert mid_cyr == "POD.T4.EXT_NEVEDOMAYA_PESN_VTOROGO_TIPA"
    assert title_cyr == "Неведомая песнь второго типа"


def test_multiword_slavonic_hapax_not_hijacked_by_first_word_stem() -> None:
    """Verifies multi-word unseen Slavonic hapaxes do not get hijacked by single-word abbreviated stem fallback."""
    pod_catalog, _ = load_primitives_data()

    # Unseen multi-word hapax sharing first 5 chars ('небес') with POD.T1.NEBESNYKH_CHINOV must mint EXT_
    mid_hapax, _, _ = match_podoben_model(
        '*Tone 1, Podoben: "O heavenly beauty of the choir" (Небе́сная красота̀ ли́ка):*',
        "Небе́сная красота̀ ли́ка",
        1,
        pod_catalog,
    )
    assert mid_hapax == "POD.T1.EXT_O_HEAVENLY_BEAUTY_OF_THE"

    # Genuine single-word scribal abbreviation without contradicting English still resolves to canonical model
    mid_abbr, _, _ = match_podoben_model(
        "*Tone 1, Podoben: (Всехва́льнїи):*",
        "Всехва́льнїи",
        1,
        pod_catalog,
    )
    assert mid_abbr == "POD.T1.VSEKHVALNII_MUCHENITSY"


def test_hymnographic_normalizer_resets_state_on_h1_and_h2() -> None:
    """Verifies HymnographicNormalizer resets office antecedents on H2 and both office+part antecedents on H1."""
    from scripts.hymnographic_gold_normalizer import HymnographicNormalizer

    norm = HymnographicNormalizer()
    norm.normalize_podoben_line(
        '*Tone 1, Podoben: "O all-lauded Martyrs" (Всехва́льнїи мч҃ницы):*',
        ["Всехва́льнїи мч҃ницы"],
        1,
        1,
        1,
    )
    assert 1 in norm.office_last_by_tone
    assert 1 in norm.part_last_by_tone

    # H2 boundary resets office-level state while preserving part-level continuation
    norm.reset_office_state(reset_part=False)
    assert norm.office_last_by_tone == {}
    assert norm.office_last_active is None
    assert 1 in norm.part_last_by_tone

    # H1 boundary resets both office-level and part-level state
    norm.reset_office_state(reset_part=True)
    assert norm.part_last_by_tone == {}
    assert norm.part_last_active is None


def test_accented_slavonic_podoben_and_same_model_clause_do_not_mint_ext_ben() -> None:
    """Verifies accented 'подо́бенъ' is never split mid-word into '́бенъ' (EXT_BEN) and 'Same model:*' resolves to SAME."""
    from scripts.universal_corpus_extractor import extract_podoben_slavonic_incipit

    pod_catalog, _ = load_primitives_data()
    assert extract_podoben_slavonic_incipit("*Now and ever, Theotokion. Same model:*", "И҆ ны́нѣ, Бг҃оро́диченъ, подо́бенъ.") is None
    assert (
        extract_podoben_slavonic_incipit("*Glory... Another Sessional Hymn, the same model:*", "Сла́ва, и҆́нъ сѣда́ленъ, подо́бенъ: то́йже.")
        == "то́йже"
    )
    mid_same, _, _ = match_podoben_model("*Glory, the same. Now and ever, Theotokion. Same model:*", "", 1, pod_catalog)
    assert mid_same == "POD.T1.SAME"


def test_primitives_review_digest_zero_pod_same_and_cross_tone_backref() -> None:
    """Verifies Father Paul primitives digests emit 0 POD.SAME.TOIZHE/.SAME/.EXT_/POD.EXAP. and preserve inline stanzas."""
    from pathlib import Path
    from scripts.hymnographic_gold_normalizer import (
        HymnographicNormalizer,
        generate_father_paul_digest,
        load_monument_metadata,
    )

    norm = HymnographicNormalizer()

    # 1. Inline hymn prose following ':*' or '.*' containing 'Rejoice' and footnotes must preserve prose & all [^N] markers
    inline_line = (
        '*Tone 8, Podoben: "Having secretly received the command" (Повеленное тайно):*[^10] '
        "Having received the secret command into his mind, I cry unto thee: Rejoice, unwedded Bride![^11]"
    )
    norm_inline, ev_inline = norm.normalize_podoben_line(inline_line, [], current_tone=8, c_idx=30, leaf_num=293)
    assert ev_inline is not None
    assert ev_inline["primitive_id"] == "POD.T8.POVELENNOE_TAINSTVENNO"
    assert "Rejoice, unwedded Bride![^11]" in norm_inline
    assert "[^10]" in norm_inline

    dot_close_line = (
        '*Tone 4, Podoben: "Thou hast given a sign" (Да́лъ є҆сѝ зна́менїе).* '
        "Zealous for the Passions of Christ, the Lover of mankind![^12]"
    )
    norm_dot, ev_dot = norm.normalize_podoben_line(dot_close_line, [], current_tone=4, c_idx=49, leaf_num=488)
    assert ev_dot is not None
    assert ev_dot["primitive_id"] == "POD.T4.DALS_ESI_ZNAMENIE"
    assert "Zealous for the Passions of Christ, the Lover of mankind![^12]" in norm_dot

    # 1b. Tone 5 abbreviated Slavonic '(Ра́дꙋйсѧ)' with multi-word English must not be hijacked by cross-tone POD.T7.RADUISYA
    _, ev_t5_rad = norm.normalize_podoben_line(
        '*Tone 5, Podoben: "Rejoice, O container of ascetics" (Ра́дꙋйсѧ):*',
        [],
        current_tone=5,
        c_idx=60,
        leaf_num=594,
    )
    assert ev_t5_rad is not None
    assert ev_t5_rad["primitive_id"] == "POD.T5.RADUISYA_POSTNIKOV"

    # 1c. Precomposed Cyrillic grave vowels (ѐ/ѝ) and leading 'По г҃. стїхолосїи:' prefixes resolve cleanly in grid matcher
    pod_catalog, _ = load_primitives_data()
    assert match_podoben_model(
        '*Tone 4, Podoben: "Thou hast given a sign" (Да́лъ є҆сѝ зна́менїе):*',
        "Да́лъ є҆сѝ зна́менїе",
        4,
        pod_catalog,
    )[0] == "POD.T4.DALS_ESI_ZNAMENIE"
    assert match_podoben_model(
        '*Tone 6, Podoben: "Having laid up all hope" (Всѐ оу҆пова́нїе):*',
        "Всѐ оу҆пова́нїе",
        6,
        pod_catalog,
    )[0] == "POD.T6.VSE_OTLOZHSHE"
    assert match_podoben_model(
        '*Podoben: "Being the wellspring of loving-kindness" (г҃. стїхолосїи: Гла́с, в҃. По: Милосе́рдїа сꙋ́щи):*',
        "г҃. стїхолосїи: Гла́с, в҃. По: Милосе́рдїа сꙋ́щи",
        2,
        pod_catalog,
    )[0] == "POD.T2.MILOSERDIA_SUSHCHI"

    # 2. Cross-tone borrowed model under governing Tone 8 updates Tone 8 stateful antecedent for subsequent 'the same'
    _, ev_borrowed = norm.normalize_podoben_line(
        '*Tone 8, Podoben: "When from the Tree" (Егда ѿ древа):*',
        ["Егда ѿ древа"],
        current_tone=8,
        c_idx=16,
        leaf_num=157,
    )
    assert ev_borrowed is not None
    assert ev_borrowed["primitive_id"] == "POD.T2.EGDA_OT_DREVA"

    _, ev_same_after_borrowed = norm.normalize_podoben_line(
        "*Other Stichera, Tone and Podoben the same:*",
        [],
        current_tone=8,
        c_idx=16,
        leaf_num=157,
    )
    assert ev_same_after_borrowed is not None
    assert ev_same_after_borrowed["primitive_id"] == "POD.T2.EGDA_OT_DREVA"
    assert ev_same_after_borrowed["resolved_via_backref"] is True

    # 3. Synthetic digest generation emits 0 POD.SAME.TOIZHE and folds back-refs into canonical POD.T<1..8>.* row
    digest_md = generate_father_paul_digest(
        monument_id="1630_lviv_octoechos",
        mon_meta=load_monument_metadata("1630_lviv_octoechos"),
        normalizer=norm,
        events=[ev_borrowed, ev_same_after_borrowed],
        corpus_items=[],
        stitched_cohorts=['*Podoben: "When from the Tree" (Егда ѿ древа):*\n*Podoben: "The same Tone and Podoben" (Гла́съ и҆ подо́бенъ то́йже):*'],
    )
    assert "POD.SAME" not in digest_md
    assert ".SAME" not in digest_md
    assert ".EXT_" not in digest_md
    assert "POD.EXAP." not in digest_md
    assert "`POD.T2.EGDA_OT_DREVA`" in digest_md
    assert "(2x)" in digest_md

    # 4. Live companion _primitives_review.md files across all Octoechoi contain 0 pseudo-IDs and 100% table-sum parity
    import re
    project_root = Path(__file__).resolve().parent.parent
    review_files = sorted((project_root / "Liturgical Monuments").rglob("*_primitives_review.md"))
    assert len(review_files) >= 6
    for rf in review_files:
        txt = rf.read_text(encoding="utf-8")
        assert "POD.SAME" not in txt, f"Stale POD.SAME in {rf.name}"
        assert ".SAME" not in txt, f"Stale .SAME in {rf.name}"
        assert ".EXT_" not in txt, f"Stale .EXT_ in {rf.name}"
        assert "POD.EXAP." not in txt, f"Stale POD.EXAP. in {rf.name}"
        m_inv = re.search(r"invoked\s+`(\d+)`\s+times", txt)
        assert m_inv is not None, f"Missing invocation header in {rf.name}"
        sec2 = txt.split("## 2. Model Hymns")[1].split("## 3.")[0]
        row_sum = sum(int(x) for x in re.findall(r"\((\d+)x\)\s*\|", sec2))
        assert row_sum == int(m_inv.group(1)), f"Table sum {row_sum} != header {m_inv.group(1)} in {rf.name}"



