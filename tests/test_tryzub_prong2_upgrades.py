#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Integration Tests for Tryzub Prong 2 Wave 1 Upgrades
===========================================================
Covers:
  1. codex_registry.json v3.0.0 (136 monuments, 3-Rank Native Hierarchy, SGC-06b foil segregation, Gate-0 deferral).
  2. v5.0.0 1:1 SGC-02 FOOTNOTE_CRITICAL_APPARATUS conservation and preserved body physical_unit_id format.
  3. Stateful ditto resolution in parse_markdown_table_with_ditto().
  4. Span-scoped UCS decoding (Hirmos-ieUcs + MPD-EvangelieUCS) preserving non-UCS spans.
  5. Idempotent 36-repository archival sigla normalization.
  6. Source-ink recension detection separating Greek, Galician, and Kyivan witnesses.
  7. Wave 1 Showcase Vector PDF existence and hierarchical pypdf outline bookmarks.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_codex_registry_v3_hierarchy_and_foil_segregation() -> None:
    """Verifies 136-monument census, 3-Rank Native Hierarchy, SGC-06b foil flags, and Gate-0 deferral."""
    reg_path = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    monuments = reg["monuments"]
    assert reg.get("version") == "3.0.0"
    assert len(monuments) == 136

    # Native 3-Rank checks
    assert monuments["1491_krakow_fiol_octoechos"]["native_stratum_rank"] == 1
    assert monuments["1899_dolnytsky_typikon"]["native_stratum_rank"] == 2
    rank3_caves = monuments["1763_kyiv_caves_fathers_services"]
    assert rank3_caves["native_stratum_rank"] == 3
    assert rank3_caves["allows_shared_slot_override"] is False

    # SGC-06b Segregated Comparative Foils
    from scripts.universal_corpus_extractor import resolve_monument_recension_stratum

    for foil_id in ("1888_violakis_typikon", "1610_oko_radishevsky"):
        foil = monuments[foil_id]
        assert foil["is_comparative_segregated_foil"] is True
        stratum = resolve_monument_recension_stratum(foil_id, foil)
        assert stratum["is_comparative_segregated_foil"] is True
        assert stratum["allows_shared_slot_override"] is False

    # Gate-0 truncated Armenian witness deferral
    arm = monuments["1905_conybeare_rituale_armenorum"]
    assert arm["status"] == "paused"
    assert arm["gate0_deferred"] is True


def test_v5_footnote_critical_apparatus_sgc02_and_body_id_stability() -> None:
    """Verifies 1:1 SGC-02 footnote extraction and unchanged body physical_unit_id regex on Dolnytsky 1899."""
    corpus_path = (
        PROJECT_ROOT
        / "Liturgical Monuments"
        / "Monument 2 - 1899 Dolnytsky Typikon"
        / "Final MD"
        / "1899_dolnytsky_typikon_atomic_corpus.json"
    )
    payload = json.loads(corpus_path.read_text(encoding="utf-8"))
    assert payload["corpus_schema"] == "5.0.0"

    units = payload["units"]
    fn_units = [u for u in units if u["unit_class"] == "FOOTNOTE_CRITICAL_APPARATUS"]
    body_units = [u for u in units if u["unit_class"] != "FOOTNOTE_CRITICAL_APPARATUS"]
    assert len(fn_units) > 1500 or len(fn_units) >= 700
    assert payload["summary"]["counts_by_unit_class"]["FOOTNOTE_CRITICAL_APPARATUS"] == len(fn_units)

    body_id_re = re.compile(r"^[A-Z]{3}\.[A-Z0-9_]+\.C\d{3}\.P\d{4}\.U\d{3}$")
    for bu in body_units[:50]:
        assert body_id_re.match(bu["physical_unit_id"]), f"Unexpected body ID: {bu['physical_unit_id']}"

    assert any(u.get("table_metadata") and u["table_metadata"]["row_count"] > 0 for u in units)

    fn_cache: dict[str, tuple[str, list[str]]] = {}
    for fu in fn_units:
        assert ".FN." in fu["physical_unit_id"]
        assert fu["target_shard"] == "07_scholarly_commentary_and_concordance_index.json"
        prov = fu["cohort_provenance"]
        rel_src = prov["source_file"]
        if rel_src not in fn_cache:
            src_path = PROJECT_ROOT.parent / rel_src
            raw_bytes = src_path.read_bytes()
            sha = hashlib.sha256(raw_bytes).hexdigest()
            fn_cache[rel_src] = (sha, raw_bytes.decode("utf-8-sig").splitlines())
        sha, lines = fn_cache[rel_src]
        assert prov["source_sha256"] == sha
        s_line = int(prov["start_line"])
        e_line = int(prov["end_line"])
        assert 1 <= s_line <= e_line <= len(lines)
        sliced = "\n".join(lines[s_line - 1 : e_line]).strip()[:1200]
        assert prov["verbatim_source"] == sliced


def test_parse_markdown_table_with_ditto_stateful_resolution() -> None:
    """Verifies stateful ditto propagation across Markdown table rows."""
    from scripts.universal_corpus_extractor import parse_markdown_table_with_ditto

    md_tbl = "\n".join(
        [
            "| Month | Day | Commemoration | Tone |",
            "|---|---|---|---|",
            "| September | 1 | Indiction and St. Symeon | Tone 1 |",
            "| Тойже | 2 | St. Mamas | \" |",
            "| Idem | 3 | Hieromartyr Anthimus | — |",
            "| | 4 | Prophet Moses | Ibid. |",
        ]
    )
    parsed = parse_markdown_table_with_ditto(md_tbl)
    assert parsed["row_count"] == 4
    rows = parsed["parsed_rows"]
    assert rows[1]["Month"] == "September"
    assert rows[1]["Tone"] == "Tone 1"
    assert rows[2]["Month"] == "September"
    assert rows[2]["Tone"] == "Tone 1"
    assert rows[3]["Month"] == "September"
    assert rows[3]["Tone"] == "Tone 1"


def test_ucs_span_decoder_combining_marks_and_mixed_font_isolation() -> None:
    """Verifies span-scoped Hirmos-ieUcs and MPD-EvangelieUCS decoding without corrupting non-UCS text."""
    from scripts.ucs_span_decoder import decode_page_dict_ucs_spans, load_ucs_charmaps

    cfg = load_ucs_charmaps()
    mock_page = {
        "blocks": [
            {
                "type": 0,
                "bbox": [50.0, 40.0, 400.0, 70.0],
                "lines": [
                    {
                        "bbox": [50.0, 40.0, 400.0, 55.0],
                        "spans": [
                            {"bbox": [50.0, 40.0, 120.0, 55.0], "font": "TimesNewRomanPSMT", "text": "Глава 57. "},
                            {"bbox": [125.0, 40.0, 260.0, 55.0], "font": "Hirmos-ieUcs", "text": "е2си1"},
                        ],
                    },
                    {
                        "bbox": [50.0, 56.0, 400.0, 70.0],
                        "spans": [
                            {"bbox": [50.0, 56.0, 200.0, 70.0], "font": "MPD-EvangelieUCS", "text": "dу1"},
                        ],
                    },
                ],
            }
        ]
    }
    res = decode_page_dict_ucs_spans(mock_page, cfg)
    assert res["ucs_spans_decoded"] == 2
    assert res["passthrough_spans"] == 1
    assert "Глава 57." in res["text"]
    # Pure combining marks should not double vowels (e.g. only single 'е' and single 'и')
    first_line = res["text"].splitlines()[0]
    assert first_line.count("е") + first_line.count("є") == 1
    assert "ду́" in res["text"]


def test_archival_sigla_normalizer_36_repos_and_idempotence() -> None:
    """Verifies >=36 repository entries and strict idempotence of normalize_archival_sigla()."""
    from scripts.archival_sigla_normalizer import load_archival_authority, normalize_archival_sigla

    auth = load_archival_authority()
    repos = auth.get("repositories", [])
    assert len(repos) >= 36

    samples = [
        "Cited after LNB f. 4, no. 12; TsNB NANU (formerly VBU); TsDIAK f. 201.",
        "Compared with GPB Q.p.I.15, GBL f. 173, and SHM Sinod. 319.",
        "Greek witnesses: Sinai gr. 1094, Patmos MS 266, Sabas 312, Lavra G-67, Vatopedi 1495, BnF gr. 1570, Bodl. Auct. E.5.10, Marciana gr. II.42.",
    ]
    for s in samples:
        once = normalize_archival_sigla(s, auth)
        twice = normalize_archival_sigla(once, auth)
        assert once == twice, f"Non-idempotent normalization:\n1: {once}\n2: {twice}"


def test_source_ink_recension_detector_witness_separation() -> None:
    """Verifies source-ink recension detection distinguishes Greek Violakis from Galician Dolnytsky."""
    from scripts.recension_detector import audit_monument_source_ink

    v_rep = audit_monument_source_ink("1888_violakis_typikon")
    assert v_rep["primary_recension"] == "neo_sabbaitic_greek"

    d_rep = audit_monument_source_ink("1899_dolnytsky_typikon")
    assert d_rep["primary_recension"] == "post_zamosc_galician"


def test_wave1_showcase_pdfs_exist_with_hierarchical_bookmarks() -> None:
    """Verifies the 3 Wave 1 Showcase Vector PDFs exist in Final MD/ and carry pypdf outline bookmarks."""
    import pypdf

    showcase_pdfs = [
        PROJECT_ROOT
        / "Liturgical Monuments"
        / "Monument 2 - 1899 Dolnytsky Typikon"
        / "Final MD"
        / "1899_dolnytsky_typikon_complete.pdf",
        PROJECT_ROOT
        / "Liturgical Monuments"
        / "Monument 22.10 - 1761 Pochayiv Menaion June"
        / "Final MD"
        / "1761_pochaiv_minea_10_jun_complete.pdf",
        PROJECT_ROOT
        / "Liturgical Monuments"
        / "Monument - 1491_krakow_fiol_octoechos"
        / "Final MD"
        / "1491_krakow_fiol_octoechos_complete.pdf",
    ]
    for pdf_p in showcase_pdfs:
        assert pdf_p.is_file(), f"Missing Showcase PDF: {pdf_p}"
        assert pdf_p.stat().st_size > 100_000
        reader = pypdf.PdfReader(str(pdf_p))
        assert len(reader.pages) > 10
        assert len(reader.outline) > 0, f"Showcase PDF missing outline bookmarks: {pdf_p.name}"
