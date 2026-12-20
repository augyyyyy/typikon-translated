#!/usr/bin/env python3
"""
Unit & Integration Tests for the 3-Phase Bookend Hybrid Model Routing Architecture
==================================================================================
Verifies all 6 architectural invariants locked during /grill-me:
  1. Phase 0 (Argon) -> Phase 1 (Flash) Circuit Breaker & --unlock-flash-sprint
  2. Lean 'ephemeral_translator' worker subagent definition & strict Model='flash' lock
  3. 4-Signal Argon Review Queue Collector (Audit_Reports/argon_review_queue.json)
  4. 4-Part Deterministic Python Self-Healing (banners, inline footnotes, vocab/doxology, pronouns)
  5. Two-Tier Unattended Flash Resilience (1 Flash Retry -> Quarantine if === LEAF pN === present; Block if missing)
  6. Phase 2 Argon Deep Audit Batching (<=5 direct vs >5 batched <=8) & Unresolved Quarantine Publication Gate
"""

import sys
import json
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import orchestrator_state
import run_small_pause_gate
import autonomous_orchestrator


@pytest.fixture(autouse=True)
def _sandbox_epoch_pin(monkeypatch, tmp_path):
    fake_pin = tmp_path / "EPOCH_PIN.json"
    fake_pin.write_text(
        json.dumps(
            {
                "spoke": "Translation",
                "pinned_model_id": "gemini-4-hydrogen-high",
                "subagent_model_parameter": "inherit",
                "forbidden_subagent_models": ["flash", "flash_lite"],
                "enforce_pre_invocation_pin": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(orchestrator_state, "EPOCH_PIN_FILE", fake_pin)
    return fake_pin


def _sandbox_mon7_env(monkeypatch, tmp_path):
    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_mon_state = tmp_path / "mon7_ws" / "orchestrator_state.json"
    fake_reg_file = tmp_path / "codex_registry.json"
    fake_registry = {
        "monuments": {
            "1895_dmitrievsky_vol1": {
                "monument_id": "1895_dmitrievsky_vol1",
                "title": "Opisanie Liturgicheskikh Rukopisei Vol. 1: Typika (Aleksei Dmitrievsky, Kyiv, 1895)",
                "short_title": "1895 Dmitrievsky Opisanie Vol 1",
                "total_physical_pages": 1090,
                "default_cohort_size": 10,
                "status": "in_progress",
                "workspace_dir": str(tmp_path / "mon7_ws"),
            }
        }
    }
    fake_reg_file.write_text(json.dumps(fake_registry, indent=2), encoding="utf-8")
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(orchestrator_state, "get_state_file_path", lambda mid=None: fake_mon_state)


def test_phase_0_circuit_breaker_and_unlock(monkeypatch, tmp_path):
    """Decision 1 & 3: New monuments start in PHASE_0_ARGON_PLANNING_LOCKED (inherit) and toggle enforce_pre_invocation_pin on sprint unlock/pause."""
    _sandbox_mon7_env(monkeypatch, tmp_path)

    orchestrator_state.set_monument("1895_dmitrievsky_vol1")
    state = orchestrator_state.load_state("1895_dmitrievsky_vol1")
    assert state["monument_id"] == "1895_dmitrievsky_vol1"
    assert state["routing_phase"] == "PHASE_0_ARGON_PLANNING"
    assert state["small_pause_gate_status"] == "PHASE_0_ARGON_PLANNING_LOCKED"
    assert state["active_subagent_model"] == "inherit"
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is False

    # Attempting to prepare Cohort 1 while in Phase 0 must raise PermissionError
    with pytest.raises(PermissionError, match="PHASE_0_ARGON_PLANNING_LOCKED"):
        autonomous_orchestrator.prepare_cohort(monument_id="1895_dmitrievsky_vol1", cohort_num=1)

    # Unlocking Phase 1 transitions state to PHASE_1_FLASH_SPRINT (Hydrogen Model='inherit') and enables enforce_pre_invocation_pin
    unlock_res = autonomous_orchestrator.unlock_flash_sprint(monument_id="1895_dmitrievsky_vol1")
    assert unlock_res["status"] == "PHASE_1_FLASH_SPRINT_UNLOCKED"
    assert unlock_res["routing_phase"] == "PHASE_1_FLASH_SPRINT"
    assert unlock_res["active_subagent_model"] == "inherit"
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is True


def test_ephemeral_translator_and_strict_flash_lock(monkeypatch, tmp_path):
    """Decision 2 & SME-01: Worker subagent uses lean 'ephemeral_translator' and strict Model='inherit' under Hydrogen."""
    _sandbox_mon7_env(monkeypatch, tmp_path)

    orchestrator_state.set_monument("1895_dmitrievsky_vol1")
    autonomous_orchestrator.unlock_flash_sprint(monument_id="1895_dmitrievsky_vol1")

    monkeypatch.setattr(autonomous_orchestrator, "extract_leaves", lambda **kwargs: None)
    fake_wo = PROJECT_ROOT / "Liturgical Monuments" / "1895_dmitrievsky_vol1" / "Work_Orders" / "WO_Cohort_1.md"
    monkeypatch.setattr(autonomous_orchestrator, "generate_work_order", lambda **kwargs: fake_wo)

    manifest = autonomous_orchestrator.prepare_cohort(monument_id="1895_dmitrievsky_vol1", cohort_num=1)
    assert manifest["action"] == "INVOKE_SUBAGENT"
    assert manifest["subagent_type"] == "ephemeral_translator"
    assert manifest["model"] == "inherit"

    defn = manifest["define_subagent_if_missing"]
    assert defn["Name"] == "ephemeral_translator"
    assert defn["EnableWriteTools"] is True
    assert defn["EnableSubagentTools"] is False
    assert defn["EnableMCPTools"] is False


def test_argon_review_queue_4_signals(tmp_path):
    """Decision 3: Verifies all 4 leaf-level signals populate Audit_Reports/argon_review_queue.json."""
    ws = tmp_path / "monument_ws"
    (ws / "Source Text").mkdir(parents=True)
    (ws / "Draft").mkdir(parents=True)
    (ws / "Audit_Reports").mkdir(parents=True)

    source_file = ws / "Source Text" / "test_mon_cohort1_source.txt"
    draft_file = ws / "Draft" / "test_mon_cohort1_raw_draft.md"

    # Leaf 1: Clean leaf (normal ratio ~1.0, no markers, no heavy tables/footnotes)
    # Leaf 2: Signal 1 — Epigraphic uncertainty [?] and [illegible]
    # Leaf 3: Signal 2 — Borderline SGC-02 ratio (< 0.50 on >=120c source)
    # Leaf 4: Signal 3 — High-complexity table (>=5 rows) and >=5 footnotes
    # Leaf 5: Signal 4 — Quarantined override
    src_leaf_1 = "А Б В Г Д Е Ж З И Й К Л М Н О П Р С Т У Ф Х Ц Ч Ш Щ Ъ Ы Ь Э Ю Я " * 4
    drf_leaf_1 = "A B C D E F G H I J K L M N O P Q R S T U V W X Y Z a b c d e f " * 4

    src_leaf_2 = "Текст рукописи с повреждением [?] и утратой строки."
    drf_leaf_2 = "Manuscript text with damage [?] and [illegible] loss of line."

    src_leaf_3 = "Длинный исходный литургический текст устава на церковнославянском языке для проверки соотношения длины перевода и оригинала в системе контроля качества. " * 2
    drf_leaf_3 = "Short English summary text that sits at a 0.35 borderline length ratio for Argon review."

    src_leaf_4 = "Пасхальная таблица и критический аппарат с многочисленными примечаниями."
    drf_leaf_4 = (
        "| Col 1 | Col 2 |\n|---|---|\n"
        "| R1 | V1 [^1] [^2] |\n| R2 | V2 [^3] [^4] |\n| R3 | V3 [^5] [^6] |\n| R4 | V4 [^7] |\n| R5 | V5 [^8] |\n"
    )

    src_leaf_5 = "Обычный лист для проверки карантина после одной попытки."
    drf_leaf_5 = "Standard leaf for testing quarantine override after one retry."

    source_file.write_text(
        f"=== LEAF p1 ===\n{src_leaf_1}\n"
        f"=== LEAF p2 ===\n{src_leaf_2}\n"
        f"=== LEAF p3 ===\n{src_leaf_3}\n"
        f"=== LEAF p4 ===\n{src_leaf_4}\n"
        f"=== LEAF p5 ===\n{src_leaf_5}\n",
        encoding="utf-8",
    )
    draft_file.write_text(
        f"=== LEAF p1 ===\n{drf_leaf_1}\n"
        f"=== LEAF p2 ===\n{drf_leaf_2}\n"
        f"=== LEAF p3 ===\n{drf_leaf_3}\n"
        f"=== LEAF p4 ===\n{drf_leaf_4}\n"
        f"=== LEAF p5 ===\n{drf_leaf_5}\n",
        encoding="utf-8",
    )

    res = run_small_pause_gate.collect_argon_review_signals(
        monument_id="test_mon",
        cohort_num=1,
        ws=ws,
        target_text=draft_file,
        source_file=source_file,
        quarantine_reasons=["structural_sequence_failed"],
        quarantine_leaves=[5],
    )

    assert res["cohort_queued_leaves"] == [2, 3, 4, 5]
    assert res["total_queued_leaves"] == 4
    assert res["unresolved_quarantines"] == 1

    q_data = json.loads((ws / "data" / "redo_queue.json").read_text(encoding="utf-8"))
    items_map = {it["leaf_num"]: it for it in q_data["items"]}
    assert 1 not in items_map
    assert any("epigraphic_uncertainty_marker" in r for r in items_map[2]["reasons"])
    assert any("borderline_sgc02_ratio" in r for r in items_map[3]["reasons"])
    assert any("complex_multicolumn_table" in r for r in items_map[4]["reasons"])
    assert any("dense_polyglot_apparatus" in r for r in items_map[4]["reasons"])
    assert items_map[5]["status"] == "QUARANTINED_FOR_ARGON"


def test_4_part_deterministic_self_healing(tmp_path):
    """Decision 6: Verifies banner normalization, inline footnote migration, and vocab/doxology healing."""
    # 1. Leaf banner normalization
    raw_banners = "=== Leaf 1 ===\nText 1\n=== leaf p2 ===\nText 2\n"
    norm_txt, mod_b = autonomous_orchestrator._normalize_leaf_banners(raw_banners)
    assert mod_b is True
    assert "=== LEAF p1 ===" in norm_txt
    assert "=== LEAF p2 ===" in norm_txt

    # 2. Inline footnote migration
    fn_path = tmp_path / "cohort1_footnotes.txt"
    fn_path.write_text("[^1]: Existing note 1.\n", encoding="utf-8")
    draft_with_inline = (
        "=== LEAF p1 ===\nBody text with markers [^1] and [^2].\n\n"
        "### Notes\n"
        "[^2]: Migrated inline note 2.\n"
    )
    cleaned_draft, mod_fn = autonomous_orchestrator._migrate_inline_footnotes(draft_with_inline, fn_path)
    assert mod_fn is True
    assert "[^2]:" not in cleaned_draft
    assert "### Notes" not in cleaned_draft
    fn_contents = fn_path.read_text(encoding="utf-8")
    assert "[^1]: Existing note 1." in fn_contents
    assert "[^2]: Migrated inline note 2." in fn_contents

    # 3. Vocabulary & Doxology replacement
    raw_vocab = "We sing the Kondak and Irmos unto God for ever and ever.\n"
    healed_vocab, mod_v = autonomous_orchestrator._apply_vocabulary_and_doxology_healing(raw_vocab)
    assert mod_v is True
    assert "Kontakion" in healed_vocab
    assert "Heirmos" in healed_vocab
    assert "unto ages of ages" in healed_vocab


def test_two_tier_flash_resilience_boundary_check(tmp_path):
    """Decision 4: Quarantine is permitted only when all physical === LEAF pN === boundaries exist on disk."""
    ws = tmp_path / "ws"
    (ws / "Source Text").mkdir(parents=True)
    (ws / "Draft").mkdir(parents=True)

    src = ws / "Source Text" / "mon_cohort1_source.txt"
    drf = ws / "Draft" / "mon_cohort1_raw_draft.md"

    src.write_text("=== LEAF p1 ===\nSrc 1\n=== LEAF p2 ===\nSrc 2\n", encoding="utf-8")
    drf.write_text("=== LEAF p1 ===\nDrf 1\n=== LEAF p2 ===\nDrf 2\n", encoding="utf-8")

    ok, missing, _msg = autonomous_orchestrator.verify_physical_leaf_boundaries_on_disk(ws, "mon", 1, 1, 2)
    assert ok is True
    assert missing == []

    # Missing leaf p3 should fail the boundary check (triggering a hard-stop BLOCKED instead of quarantine)
    ok2, missing2, _msg2 = autonomous_orchestrator.verify_physical_leaf_boundaries_on_disk(ws, "mon", 1, 1, 3)
    assert ok2 is False
    assert missing2 == [3]


def test_phase_2_argon_audit_batching_and_quarantine_gate(monkeypatch, tmp_path):
    """Decision 5: Verifies <=5 direct vs >5 batched <=8 Argon dispatch and unresolved quarantine compilation block."""
    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_reg_file = tmp_path / "codex_registry.json"
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_reg_file)

    fake_ws = tmp_path / "mon7_ws"
    (fake_ws / "Audit_Reports").mkdir(parents=True)
    queue_file = fake_ws / "data" / "redo_queue.json"
    queue_file.parent.mkdir(parents=True, exist_ok=True)

    fake_registry = {
        "monuments": {
            "test_mon": {
                "monument_id": "test_mon",
                "title": "Test Monument",
                "short_title": "Test Mon",
                "total_physical_pages": 100,
                "default_cohort_size": 10,
                "workspace_dir": str(fake_ws),
            }
        }
    }
    monkeypatch.setattr(orchestrator_state, "load_registry", lambda: fake_registry)
    monkeypatch.setattr(autonomous_orchestrator, "load_registry", lambda: fake_registry)

    orchestrator_state.set_monument("test_mon")

    # Case A: 3 queued leaves (<=5 -> DIRECT_PARENT_ARGON) with 1 unresolved quarantine
    items_3 = [
        {"leaf_num": i, "cohort": 1, "status": "QUARANTINED_FOR_ARGON" if i == 1 else "QUEUED_FOR_ARGON", "reasons": ["test"]}
        for i in (1, 2, 3)
    ]
    queue_file.write_text(
        json.dumps({"monument_id": "test_mon", "total_queued_leaves": 3, "unresolved_quarantines": 1, "items": items_3}),
        encoding="utf-8",
    )

    audit_res = autonomous_orchestrator.run_argon_post_sprint_audit("test_mon")
    assert audit_res["strategy"] == "DIRECT_PARENT_ARGON"
    assert audit_res["batches_count"] == 1
    assert audit_res["batches"][0]["model"] == "inherit"

    # Attempting to compile publication while unresolved_quarantines == 1 must be blocked
    comp_blocked = autonomous_orchestrator.compile_final_publication("test_mon")
    assert comp_blocked["status"] == "QUARANTINES_UNRESOLVED"
    assert comp_blocked["unresolved_quarantines"] == 1

    # Case B: 10 queued leaves (>5 -> BATCHED_ARGON_SUBAGENTS_MAX_8: 2 batches of 8 and 2)
    items_10 = [
        {"leaf_num": i, "cohort": 1, "status": "QUEUED_FOR_ARGON", "reasons": ["test"]}
        for i in range(1, 11)
    ]
    queue_file.write_text(
        json.dumps({"monument_id": "test_mon", "total_queued_leaves": 10, "unresolved_quarantines": 0, "items": items_10}),
        encoding="utf-8",
    )
    audit_res_10 = autonomous_orchestrator.run_argon_post_sprint_audit("test_mon")
    assert audit_res_10["strategy"] == "BATCHED_ARGON_SUBAGENTS_MAX_8"
    assert audit_res_10["batches_count"] == 2
    assert len(audit_res_10["batches"][0]["leaves"]) == 8
    assert len(audit_res_10["batches"][1]["leaves"]) == 2


def test_phase_0_vision_budget_contract_and_preflight_brief(monkeypatch, tmp_path):
    """Verifies that run_preflight writes phase0_preflight_brief.json with the 8-leaf / 2-batch vision cap and Octoechos scaffold."""
    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_reg_file = tmp_path / "codex_registry.json"
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_reg_file)

    fake_ws = tmp_path / "1630_lviv_octoechos_ws"
    images_dir = fake_ws / "Source Text" / "images"
    images_dir.mkdir(parents=True)
    for p in (1, 2, 3, 4, 5, 558, 559, 560):
        (images_dir / f"Page_{p:04d}.jpg").write_bytes(b"fake_jpg")

    fake_registry = {
        "monuments": {
            "1630_lviv_octoechos": {
                "monument_id": "1630_lviv_octoechos",
                "title": "1630 Lviv Octoechos (Sheptytsky Foundation)",
                "short_title": "1630 Lviv Octoechos",
                "total_physical_pages": 560,
                "default_cohort_size": 10,
                "genre_register": "hymnographic_and_rubrical",
                "workspace_dir": str(fake_ws),
                "relative_pdf_path": "2. Historical Liturgical Texts/Octoechos/1630_Lviv_Octoechos.pdf",
            }
        }
    }
    monkeypatch.setattr(orchestrator_state, "load_registry", lambda: fake_registry)
    monkeypatch.setattr(autonomous_orchestrator, "load_registry", lambda: fake_registry)

    res = autonomous_orchestrator.run_preflight("1630_lviv_octoechos")
    assert res["status"] == "PHASE_0_PREFLIGHT_COMPLETE"
    vc = res["vision_budget_contract"]
    assert vc["max_total_leaves"] == 8
    assert vc["max_vision_batches"] == 2
    assert vc["forbid_internal_binary_search"] is True
    assert vc["allowed_front_leaves"] == ["p1", "p2", "p3", "p4", "p5"]
    assert vc["allowed_rear_leaves"] == ["p558", "p559", "p560"]

    pub_spec = res["recommended_publication_spec"]
    assert pub_spec["mode"] == "universal_dynamic_h1"

    brief_path = Path(res["preflight_brief_path"])
    assert brief_path.exists()
    brief_data = json.loads(brief_path.read_text(encoding="utf-8"))
    assert brief_data["vision_budget_contract"]["max_total_leaves"] == 8


def test_phase_0_onboarding_prompt_and_defer_monument(monkeypatch, tmp_path):
    """Verifies build_phase0_onboarding_prompt and defer_monument_to_back_of_queue."""
    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_registry_file = tmp_path / "codex_registry.json"
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(
        orchestrator_state,
        "get_state_file_path",
        lambda mid=None: tmp_path / f"{mid or 'default'}_state.json",
    )
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_registry_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_registry_file)

    fake_registry = {
        "monuments": {
            "1629_kyiv_octoechos": {
                "monument_id": "1629_kyiv_octoechos",
                "title": "1629 Kyiv Lava Octoechos",
                "short_title": "1629 Kyiv Octoechos",
                "status": "ready",
                "active": True,
                "wave": 2,
                "total_physical_pages": 63,
                "default_cohort_size": 10,
                "genre_register": "hymnographic_and_rubrical",
                "workspace_dir": str(tmp_path / "mon8"),
                "relative_pdf_path": "2. Historical Liturgical Texts/Octoechos/1629_Kyiv.pdf",
            },
            "1630_lviv_octoechos": {
                "monument_id": "1630_lviv_octoechos",
                "title": "1630 Lviv Octoechos (Sheptytsky Foundation)",
                "short_title": "1630 Lviv Octoechos",
                "status": "ready",
                "active": False,
                "wave": 2,
                "total_physical_pages": 560,
                "default_cohort_size": 10,
                "genre_register": "hymnographic_and_rubrical",
                "workspace_dir": str(tmp_path / "mon9"),
                "relative_pdf_path": "2. Historical Liturgical Texts/Octoechos/1630_Lviv.pdf",
            },
        }
    }
    fake_registry_file.write_text(json.dumps(fake_registry, indent=2), encoding="utf-8")
    orchestrator_state.set_monument("1629_kyiv_octoechos")

    defer_res = autonomous_orchestrator.defer_monument_to_back_of_queue(
        monument_id="1629_kyiv_octoechos",
        reason="1904 Titov preface anthology (63 pages), not full Octoechos codex",
    )
    assert defer_res["status"] == "DEFERRED_TO_BACK_OF_QUEUE"
    assert defer_res["deferred_monument_id"] == "1629_kyiv_octoechos"
    assert defer_res["next_monument_id"] == "1630_lviv_octoechos"
    assert defer_res["onboarding_prompt"].startswith(
        "Orient on and prepare the Phase 0 implementation plan for Monument "
    )
    assert "/plan" not in defer_res["onboarding_prompt"]
    assert "/grill-me" not in defer_res["onboarding_prompt"]
    assert "1630_lviv_octoechos" in defer_res["onboarding_prompt"]
    assert "implementation_plan.md" in defer_res["onboarding_prompt"]

    updated_reg = json.loads(fake_registry_file.read_text(encoding="utf-8"))
    keys = list(updated_reg["monuments"].keys())
    assert keys == ["1630_lviv_octoechos", "1629_kyiv_octoechos"]
    assert updated_reg["monuments"]["1629_kyiv_octoechos"]["status"] == "failed"
    assert updated_reg["monuments"]["1629_kyiv_octoechos"]["wave"] == 5


def test_anti_slop_and_footnote_bijectivity_deterministic_healers(tmp_path):
    """Verifies Gate 1B anti-slop healer and Gate 3 footnote bijectivity healer."""
    from lint_liturgical_slop import lint_slop

    raw_slop = (
        "Wherefore we cry unto Thee, O wondrous Savior, verily this is a testament to Thy mercy.\n"
        "The priest shall bow and the choir singeth the hymn while the deacon standeth.\n"
        "Wondrous is God in His saints.\n"
    )
    healed_txt, mod_slop = autonomous_orchestrator._apply_anti_slop_healing(raw_slop)
    assert mod_slop is True
    assert "Therefore we cry" in healed_txt
    assert "marvelous Savior" in healed_txt
    assert "truly this is a witness to" in healed_txt
    assert "The priest bows" in healed_txt
    assert "the choir sings" in healed_txt
    assert "the deacon stands" in healed_txt
    # Preserves canonical scriptural exception 'Wondrous is God'
    assert "Wondrous is God in His saints." in healed_txt

    slop_file = tmp_path / "healed_draft.md"
    slop_file.write_text(healed_txt, encoding="utf-8")
    slop_res = lint_slop(slop_file)
    assert slop_res["passed"] is True
    assert slop_res["violation_count"] == 0

    # Footnote bijectivity healer: missing caret [2] in draft, missing caret [3]: in fn,
    # orphaned [^99]: in fn, and missing definition for [^4]
    fn_file = tmp_path / "cohort_footnotes.txt"
    fn_file.write_text(
        "[^1]: First note.\n"
        "[^2]: Second note.\n"
        "[3]: Third note missing caret.\n"
        "[^99]: Orphaned note with no body marker.\n",
        encoding="utf-8",
    )
    draft_fn = "=== LEAF p1 ===\nText with [^1], bare [2], [^3], and unsupplied [^4].\n"
    healed_draft, mod_fn = autonomous_orchestrator._reconcile_footnote_bijectivity(draft_fn, fn_file)
    assert mod_fn is True
    assert "[^2]" in healed_draft
    healed_fn_txt = fn_file.read_text(encoding="utf-8")
    assert "[^3]: Third note missing caret." in healed_fn_txt
    assert "[^99]:" not in healed_fn_txt
    assert "[^4]:" in healed_fn_txt


def test_zero_switch_end_of_sprint_auto_progression(monkeypatch, tmp_path):
    """Verifies that when remaining_pages == 0 and 0 leaves are queued, verify_cohort_and_advance auto-compiles without halting for a UI switch."""
    import chronicle_manager as cm

    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_reg_file = tmp_path / "codex_registry.json"
    fake_chronicle = tmp_path / "CHRONICLE.md"
    fake_chronicle.write_text("# Fake Chronicle\n", encoding="utf-8")
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(cm, "CHRONICLE_PATH", fake_chronicle)
    monkeypatch.setattr(cm.ChronicleManager, "CHRONICLE_PATH", fake_chronicle)

    fake_ws = tmp_path / "zero_switch_ws"
    (fake_ws / "Audit_Reports").mkdir(parents=True)
    (fake_ws / "Draft").mkdir(parents=True)
    (fake_ws / "Source Text").mkdir(parents=True)

    fake_registry = {
        "monuments": {
            "test_zero_switch": {
                "monument_id": "test_zero_switch",
                "title": "Zero Switch Test Monument",
                "short_title": "Zero Switch Mon",
                "total_physical_pages": 10,
                "default_cohort_size": 10,
                "workspace_dir": str(fake_ws),
            }
        }
    }
    monkeypatch.setattr(orchestrator_state, "load_registry", lambda: fake_registry)
    monkeypatch.setattr(autonomous_orchestrator, "load_registry", lambda: fake_registry)

    orchestrator_state.set_monument("test_zero_switch")
    autonomous_orchestrator.unlock_flash_sprint("test_zero_switch")

    monkeypatch.setattr(autonomous_orchestrator, "run_gate", lambda **kwargs: 0)
    monkeypatch.setattr(autonomous_orchestrator, "ingest_and_sync", lambda **kwargs: None)
    monkeypatch.setattr(
        autonomous_orchestrator,
        "compile_final_publication",
        lambda mon_id=None: {"status": "GRAND_PAUSE", "monument_complete": True, "publication_edition_ready": True},
    )

    res = autonomous_orchestrator.verify_cohort_and_advance(monument_id="test_zero_switch", cohort_num=1)
    assert res["status"] == "AWAITING_ARGON_POST_SPRINT_AUDIT"
    assert res["queued_leaves"] == 0
    assert res["unresolved_quarantines"] == 0


def test_multi_monument_concurrency_sync_epoch_pre_invocation_pin(monkeypatch, tmp_path):
    """Verifies enforce_pre_invocation_pin tracks active PHASE_1_FLASH_SPRINT leases across concurrent monuments."""
    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_reg_file = tmp_path / "codex_registry.json"
    ws_a = tmp_path / "ws_a"
    ws_b = tmp_path / "ws_b"
    ws_c = tmp_path / "ws_c"
    for w in (ws_a, ws_b, ws_c):
        w.mkdir(parents=True)

    fake_registry = {
        "monuments": {
            "mon_a": {
                "monument_id": "mon_a",
                "title": "Monument A",
                "short_title": "Mon A",
                "total_physical_pages": 20,
                "default_cohort_size": 10,
                "status": "in_progress",
                "active": True,
                "workspace_dir": str(ws_a),
            },
            "mon_b": {
                "monument_id": "mon_b",
                "title": "Monument B",
                "short_title": "Mon B",
                "total_physical_pages": 20,
                "default_cohort_size": 10,
                "status": "in_progress",
                "active": True,
                "workspace_dir": str(ws_b),
            },
            "mon_c": {
                "monument_id": "mon_c",
                "title": "Monument C",
                "short_title": "Mon C",
                "total_physical_pages": 20,
                "default_cohort_size": 10,
                "status": "in_progress",
                "active": True,
                "workspace_dir": str(ws_c),
            },
        }
    }
    fake_reg_file.write_text(json.dumps(fake_registry, indent=2), encoding="utf-8")
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_reg_file)

    # Seed all 3 monuments in Phase 0 planning -> pin must remain False
    for mid in ("mon_a", "mon_b", "mon_c"):
        orchestrator_state.load_state(mid)
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is False

    # Scenario 1: Unlock mon_a into Stage-1A while mon_b remains leased in Phase 0 -> pin becomes True;
    # pausing mon_a must flip pin back to False so mon_b's Phase 0 planning is not blocked!
    autonomous_orchestrator.unlock_flash_sprint("mon_a")
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is True
    orchestrator_state.pause_monument("mon_a")
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is False

    # Scenario 2: Resume mon_a AND unlock mon_c so two Stage-1A sprints run concurrently -> pin is True;
    # when mon_a transitions to Phase 2 Argon audit, pin MUST stay True for mon_c until mon_c also pauses!
    orchestrator_state.resume_monument("mon_a")
    autonomous_orchestrator.unlock_flash_sprint("mon_c")
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is True

    autonomous_orchestrator.run_argon_post_sprint_audit("mon_a")
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is True

    orchestrator_state.pause_monument("mon_c")
    assert json.loads(orchestrator_state.EPOCH_PIN_FILE.read_text(encoding="utf-8"))["enforce_pre_invocation_pin"] is False


def test_sme05_300_leaf_session_brake_and_stateless_pipeline_workflow(monkeypatch, tmp_path):
    """SME-01 & SME-05: Verifies 300-leaf / 30-cohort session brake, 15% 5h floor, and stateless run_workflow pipeline() generation."""
    import chronicle_manager as cm

    _sandbox_mon7_env(monkeypatch, tmp_path)
    fake_chronicle = tmp_path / "CHRONICLE.md"
    fake_chronicle.write_text("# Fake Chronicle\n", encoding="utf-8")
    monkeypatch.setattr(cm, "CHRONICLE_PATH", fake_chronicle)
    monkeypatch.setattr(cm.ChronicleManager, "CHRONICLE_PATH", fake_chronicle)

    orchestrator_state.set_monument("1895_dmitrievsky_vol1")
    autonomous_orchestrator.unlock_flash_sprint("1895_dmitrievsky_vol1")

    # 1. Stateless run_workflow pipeline() script is capped at <= 30 cohorts (300 leaves) and uses schema=LEAF_RESULT_SCHEMA & model='inherit'
    import ast as _ast

    wf = autonomous_orchestrator.build_stateless_pipeline_workflow_script("1895_dmitrievsky_vol1")
    assert wf["execution_primitive"] == "run_workflow"
    assert wf["workflow_pattern"] == "stateless_python_pipeline"
    assert wf["worker_model"] == "inherit"
    assert len(wf["cohort_ids"]) == 30
    assert wf["cohort_ids"] == list(range(1, 31))
    assert "LEAF_RESULT_SCHEMA =" in wf["script"]
    assert "schema=LEAF_RESULT_SCHEMA" in wf["script"]
    assert 'model="inherit"' in wf["script"]
    assert "await pipeline(COHORTS, run_cohort)" in wf["script"]
    assert "type_name=\"ephemeral_translator\"" in wf["script"]
    compile(wf["script"], "<stateless_wf>", "exec", flags=_ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

    # 2. Simulate 290 leaves (29 cohorts) already dispatched in current session; Cohort 30 pushes to 300 -> brake triggers
    st = orchestrator_state.load_state("1895_dmitrievsky_vol1")
    st["completed_cohorts"] = list(range(1, 30))
    st["session_leaves_dispatched"] = 290
    st["session_cohorts_dispatched"] = 29
    orchestrator_state.save_state(st, "1895_dmitrievsky_vol1")

    monkeypatch.setattr(autonomous_orchestrator, "run_gate", lambda **kwargs: 0)
    monkeypatch.setattr(autonomous_orchestrator, "ingest_and_sync", lambda **kwargs: None)

    res_brake = autonomous_orchestrator.verify_cohort_and_advance(
        monument_id="1895_dmitrievsky_vol1",
        cohort_num=30,
        five_hour_quota_pct=42.0,
    )
    assert res_brake["status"] == "SESSION_BRAKE_AWAITING_7D_CHECK"
    assert res_brake["brake"]["reason"] == "SESSION_BRAKE_300_LEAVES_REACHED"
    assert res_brake["brake"]["session_leaves_dispatched"] == 300
    assert res_brake["brake"]["session_cohorts_dispatched"] == 30

    # Attempting to prepare Cohort 31 while brake is active must raise PermissionError
    with pytest.raises(PermissionError, match="SESSION_BRAKE_AWAITING_7D_CHECK"):
        autonomous_orchestrator.prepare_cohort(monument_id="1895_dmitrievsky_vol1", cohort_num=31)

    # Resetting session brake clears counters, but <=15% 5h floor must still trip the brake
    reset_res = orchestrator_state.reset_session_brake("1895_dmitrievsky_vol1")
    assert reset_res["status"] == "SESSION_BRAKE_RESET"
    with pytest.raises(PermissionError, match="FIVE_HOUR_QUOTA_FLOOR_BREACHED"):
        autonomous_orchestrator.prepare_cohort(
            monument_id="1895_dmitrievsky_vol1",
            cohort_num=31,
            five_hour_quota_pct=15.0,
        )


def test_v9_compact_json_stdout_and_emit_monument_workflow(monkeypatch, tmp_path):
    """v9.0: Verifies <=2000B single-line JSON CLI outputs, scratch/cohorts/ briefs, and emit_monument_workflow.py."""
    import ast
    import subprocess
    import chronicle_manager as cm
    import emit_monument_workflow

    fake_state_file = tmp_path / "ACTIVE_ORCHESTRATOR_STATE.json"
    fake_mon_state = tmp_path / "mon7_ws" / "orchestrator_state.json"
    fake_reg_file = tmp_path / "codex_registry.json"
    fake_ws = tmp_path / "mon7_ws"
    (fake_ws / "Source Text" / "images").mkdir(parents=True)
    (fake_ws / "Draft").mkdir(parents=True)
    (fake_ws / "Audit_Reports").mkdir(parents=True)
    (fake_ws / "Work_Orders").mkdir(parents=True)
    fake_chronicle = tmp_path / "CHRONICLE.md"
    fake_chronicle.write_text("# Fake Chronicle\n", encoding="utf-8")

    fake_registry = {
        "monuments": {
            "1895_dmitrievsky_vol1": {
                "monument_id": "1895_dmitrievsky_vol1",
                "title": "1895 Dmitrievsky Vol 1",
                "short_title": "1895 Dmitrievsky Vol 1",
                "total_physical_pages": 350,
                "default_cohort_size": 10,
                "status": "in_progress",
                "workspace_dir": str(fake_ws),
            }
        }
    }
    fake_reg_file.write_text(json.dumps(fake_registry, indent=2), encoding="utf-8")
    monkeypatch.setattr(orchestrator_state, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(autonomous_orchestrator, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(emit_monument_workflow, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(orchestrator_state, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(autonomous_orchestrator, "STATE_FILE", fake_state_file)
    monkeypatch.setattr(orchestrator_state, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(autonomous_orchestrator, "REGISTRY_FILE", fake_reg_file)
    monkeypatch.setattr(orchestrator_state, "get_state_file_path", lambda mid=None: fake_mon_state)
    monkeypatch.setattr(cm, "CHRONICLE_PATH", fake_chronicle)
    monkeypatch.setattr(cm.ChronicleManager, "CHRONICLE_PATH", fake_chronicle)
    monkeypatch.setattr(autonomous_orchestrator, "extract_leaves", lambda **kwargs: None)
    monkeypatch.setattr(autonomous_orchestrator, "generate_work_order", lambda **kwargs: fake_ws / "Work_Orders" / "WO_Cohort_1.md")

    orchestrator_state.set_monument("1895_dmitrievsky_vol1")
    autonomous_orchestrator.unlock_flash_sprint("1895_dmitrievsky_vol1")

    prep_res = autonomous_orchestrator.prepare_cohort(monument_id="1895_dmitrievsky_vol1", cohort_num=1, quiet=True)
    assert len(prep_res["leaf_briefs"]) == 10
    assert (tmp_path / prep_res["manifest_path"]).is_file()
    for lb in prep_res["leaf_briefs"]:
        assert (tmp_path / lb["brief_path"]).is_file()

    compact_prep = autonomous_orchestrator._compact_json_str(
        {k: v for k, v in prep_res.items() if k not in ("prompt", "define_subagent_if_missing")}
    )
    assert "\n" not in compact_prep
    assert len(compact_prep.encode("utf-8")) <= 2000
    assert json.loads(compact_prep)["monument_id"] == "1895_dmitrievsky_vol1"

    # Assemble 10 leaf fragments via emit_monument_workflow.assemble_cohort_leaf_outputs
    for p in range(1, 11):
        (tmp_path / "scratch" / "cohorts" / f"1895_dmitrievsky_vol1_cohort1_leaf_{p:04d}_source.txt").write_text(
            f"=== LEAF p{p} ===\nSlavonic {p}\n", encoding="utf-8"
        )
        (tmp_path / "scratch" / "cohorts" / f"1895_dmitrievsky_vol1_cohort1_leaf_{p:04d}_draft.md").write_text(
            f"=== LEAF p{p} ===\nEnglish {p}\n", encoding="utf-8"
        )
        (tmp_path / "scratch" / "cohorts" / f"1895_dmitrievsky_vol1_cohort1_leaf_{p:04d}_footnotes.txt").write_text(
            "", encoding="utf-8"
        )
    asm = emit_monument_workflow.assemble_cohort_leaf_outputs("1895_dmitrievsky_vol1", 1)
    assert asm["status"] == "ASSEMBLED"
    assert asm["leaves_assembled"] == 10

    emitted = emit_monument_workflow.emit_monument_workflow_script("1895_dmitrievsky_vol1")
    assert emitted["execution_primitive"] == "run_workflow"
    assert emitted["worker_model"] == "inherit"
    assert emitted["sub_batch_units"] == 5
    assert emitted["parallel_leaf_workers"] == 2
    assert emitted["max_warm_worker_context_tokens"] == 80000
    assert emitted["session_brake_max_leaves"] == 300
    assert emitted["session_brake_max_cohorts"] == 30
    assert len(emitted["cohort_ids"]) == 30
    assert "SUB_BATCH_UNITS = 5" in emitted["script"]
    assert "PARALLEL_LEAF_WORKERS = 2" in emitted["script"]
    assert "LEAF_RESULT_SCHEMA =" in emitted["script"]
    assert "schema=LEAF_RESULT_SCHEMA" in emitted["script"]
    assert 'model="inherit"' in emitted["script"]
    assert "await pipeline(COHORTS, run_cohort)" in emitted["script"]
    assert "await parallel(wave, run_warm_sub_batch)" in emitted["script"]
    assert "await worker(turn_prompt, LEAF_RESULT_SCHEMA)" in emitted["script"]
    assert "You are ephemeral_translator" in emitted["script"]
    assert "immediately checkpoint" in emitted["script"].lower()
    compile(emitted["script"], "<workflow>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)

    # Verify deterministic 2x5 partitioning and partial-cohort partitioning (7 leaves -> 5 + 2)
    batches_10 = emit_monument_workflow.partition_leaf_sub_batches([{"leaf_num": i} for i in range(1, 11)], 5)
    assert [len(b["leaves"]) for b in batches_10] == [5, 5]
    batches_7 = emit_monument_workflow.partition_leaf_sub_batches([{"leaf_num": i} for i in range(1, 8)], 5)
    assert [len(b["leaves"]) for b in batches_7] == [5, 2]

    ast_res = emit_monument_workflow.verify_subgate_3d_ast("1895_dmitrievsky_vol1")
    assert ast_res["status"] == "PASS"
    assert ast_res["subgate_3d_ast_verified"] is True

    # Verify resolve_worker_subagent_model accepts Pure Gemini 4 Neon pins
    neon_pin = tmp_path / "NEON_EPOCH_PIN.json"
    neon_pin.write_text(
        json.dumps({"pinned_model_id": "gemini-4-neon-medium", "subagent_model_parameter": "inherit"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(orchestrator_state, "EPOCH_PIN_FILE", neon_pin)
    assert orchestrator_state.resolve_worker_subagent_model() == "inherit"

    indented_wf = "\n".join("    " + ln for ln in emitted["script"].splitlines())
    wf_tree = ast.parse(f"async def __wf_test__():\n{indented_wf}\n")
    agent_calls = [
        n for n in ast.walk(wf_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "agent"
    ]
    assert len(agent_calls) >= 1
    for ac in agent_calls:
        kw_map = {kw.arg: kw.value for kw in ac.keywords if kw.arg}
        assert isinstance(kw_map.get("schema"), ast.Name) and kw_map["schema"].id == "LEAF_RESULT_SCHEMA"
        assert isinstance(kw_map.get("model"), ast.Constant) and kw_map["model"].value == "inherit"
    pipeline_calls = [
        n for n in ast.walk(wf_tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("pipeline", "parallel")
    ]
    assert {pc.func.id for pc in pipeline_calls} == {"pipeline", "parallel"}
    for pc in pipeline_calls:
        assert len(pc.args) == 2 and not pc.keywords

    proc_status = subprocess.run(
        ["py", "scripts/autonomous_orchestrator.py", "--status"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc_status.returncode == 0
    lines = [ln for ln in proc_status.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1
    assert len(lines[0].encode("utf-8")) <= 2000
    assert json.loads(lines[0])["status"] == "OK"


def test_verify_cohort_emits_targeted_neon_retry_label(monkeypatch, tmp_path):
    """Verifies verify_cohort_and_advance labels retries 'TARGETED NEON RETRY' under gemini-4-neon* pins."""
    _sandbox_mon7_env(monkeypatch, tmp_path)
    neon_pin = tmp_path / "NEON_EPOCH_PIN.json"
    neon_pin.write_text(
        json.dumps(
            {
                "spoke": "Translation",
                "pinned_model_id": "gemini-4-neon-medium",
                "coordinator_model_id": "gemini-4-neon-high",
                "subagent_model_parameter": "inherit",
                "forbidden_subagent_models": ["flash", "flash_lite"],
                "enforce_pre_invocation_pin": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(orchestrator_state, "EPOCH_PIN_FILE", neon_pin)

    ws = tmp_path / "mon7_ws"
    (ws / "Source Text").mkdir(parents=True)
    (ws / "Draft").mkdir(parents=True)
    (ws / "Audit_Reports").mkdir(parents=True)
    (ws / "Source Text" / "1895_dmitrievsky_vol1_cohort1_source.txt").write_text(
        "".join(f"=== LEAF p{p} ===\nSlavonic {p}\n" for p in range(1, 11)),
        encoding="utf-8",
    )
    (ws / "Draft" / "1895_dmitrievsky_vol1_cohort1_raw_draft.md").write_text(
        "".join(f"=== LEAF p{p} ===\nEnglish {p}\n" for p in range(1, 11)),
        encoding="utf-8",
    )
    (ws / "Draft" / "1895_dmitrievsky_vol1_cohort1_footnotes.txt").write_text("", encoding="utf-8")
    (ws / "Audit_Reports" / "cohort1_small_pause_report.json").write_text(
        json.dumps({"failed_gates": ["gate_1b_slop"], "failed_leaves": [3]}),
        encoding="utf-8",
    )

    orchestrator_state.set_monument("1895_dmitrievsky_vol1")
    autonomous_orchestrator.unlock_flash_sprint("1895_dmitrievsky_vol1")
    monkeypatch.setattr(autonomous_orchestrator, "run_gate", lambda **kwargs: 1)

    res = autonomous_orchestrator.verify_cohort_and_advance(
        monument_id="1895_dmitrievsky_vol1",
        cohort_num=1,
        quiet=True,
    )
    assert res["status"] == "RETRY_ON_FLASH"
    assert res["model"] == "inherit"
    assert res["prompt"].startswith("TARGETED NEON RETRY (Attempt 1/1) for ")
    assert "TARGETED FLASH RETRY" not in res["prompt"]






