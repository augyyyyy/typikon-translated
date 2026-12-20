#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sovereign Translation Orchestrator State Controller
===================================================
Manages per-monument isolated telemetry (<workspace_dir>/orchestrator_state.json),
multi-monument active lease disambiguation, pause/resume transitions, and
atomic state mirroring to Liturgical Monuments/ACTIVE_ORCHESTRATOR_STATE.json.

Enforces the 3-Phase Bookend Hybrid Model Routing Architecture:
  - Phase 0 (PHASE_0_ARGON_PLANNING): Locked for Argon Pre-Flight, /plan, and /grill-me.
  - Phase 1 (PHASE_1_FLASH_SPRINT): Unattended 100% Flash cohort sprint + argon_review_queue.json.
  - Phase 2 (PHASE_2_AWAITING_ARGON_AUDIT): Argon post-sprint queue audit & LCPE compilation.

Usage:
    python scripts/orchestrator_state.py --status [--monument <id>]
    python scripts/orchestrator_state.py --set-status <STATUS> --monument <id>
    python scripts/orchestrator_state.py --advance-cohort --monument <id>
    python scripts/orchestrator_state.py --set-monument <monument_id>
    python scripts/orchestrator_state.py --pause-monument --monument <id>
    python scripts/orchestrator_state.py --resume-monument --monument <id>
"""

import sys
import os
import re
import json
import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, List

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from concurrency_lock import atomic_write_json, atomic_update_registry

STATE_FILE = PROJECT_ROOT / "Liturgical Monuments" / "ACTIVE_ORCHESTRATOR_STATE.json"
REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
SCAFFOLDS_FILE = PROJECT_ROOT / "data" / "templates" / "publication_spec_scaffolds.json"
EPOCH_PIN_FILE: Optional[Path] = None
REDO_QUEUE_FILE: Optional[Path] = None


def get_redo_queue_path(ws_dir: Optional[Path] = None) -> Path:
    if REDO_QUEUE_FILE is not None:
        return REDO_QUEUE_FILE
    if ws_dir is not None:
        try:
            if not ws_dir.resolve().is_relative_to(PROJECT_ROOT.resolve()):
                return ws_dir / "data" / "redo_queue.json"
        except (OSError, ValueError):
            pass
    return PROJECT_ROOT / "data" / "redo_queue.json"


def _resolve_epoch_pin_path() -> Path:
    return EPOCH_PIN_FILE if EPOCH_PIN_FILE is not None else (PROJECT_ROOT / "_brain" / "EPOCH_PIN.json")


def load_epoch_pin() -> Dict[str, Any]:
    """Loads _brain/EPOCH_PIN.json dynamically (sandbox-safe for tmp_path monkeypatches)."""
    pin_path = _resolve_epoch_pin_path()
    if not pin_path.exists():
        return {}
    try:
        return json.loads(pin_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def resolve_worker_subagent_model() -> str:
    """
    Resolves the Stage-1A worker subagent Model parameter from _brain/EPOCH_PIN.json:
      - Returns 'inherit' when pinned_model_id starts with 'gemini-4-neon' or 'gemini-4-hydrogen' (SME-01).
      - Falls back to 'flash' only when unpinned.
    """
    pin = load_epoch_pin()
    pinned_id = str(pin.get("pinned_model_id", "")).strip().lower()
    if pinned_id.startswith(("gemini-4-neon", "gemini-4-hydrogen")):
        return str(pin.get("subagent_model_parameter") or "inherit")
    if pin.get("subagent_model_parameter"):
        return str(pin["subagent_model_parameter"])
    return "flash"


def get_dual_axis_quota_guardrail() -> Dict[str, Any]:
    """
    Returns SME-05 dual-axis quota guardrail configuration from _brain/EPOCH_PIN.json
    (15% 5h floor + hard 300-leaf / 30-cohort session brake for 7-day UI meter verification).
    """
    pin = load_epoch_pin()
    dg = pin.get("dual_axis_quota_guardrail") if isinstance(pin.get("dual_axis_quota_guardrail"), dict) else {}
    return {
        "five_hour_quota_floor_pct": int(dg.get("five_hour_quota_floor_pct") or pin.get("quota_floor_pct") or 15),
        "session_brake_max_leaves": int(dg.get("session_brake_max_leaves") or pin.get("session_brake_max_leaves") or 300),
        "session_brake_max_cohorts": int(dg.get("session_brake_max_cohorts") or pin.get("session_brake_max_cohorts") or 30),
        "wave_quantization_max_cohorts_per_24h": int(
            dg.get("wave_quantization_max_cohorts_per_24h") or pin.get("wave_quantization_max_cohorts_per_24h") or 35
        ),
        "requires_manual_7d_ui_meter_check_at_brake": bool(dg.get("requires_manual_7d_ui_meter_check_at_brake", True)),
    }


def evaluate_session_brake(
    state: Dict[str, Any],
    five_hour_quota_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Evaluates SME-05 dual-axis quota guardrail:
      1. 5h shared quota floor (> 15%)
      2. Hard 300-leaf / 30-cohort session brake for manual 7-day UI meter check.
    """
    guardrail = get_dual_axis_quota_guardrail()
    session_leaves = int(state.get("session_leaves_dispatched", 0) or 0)
    session_cohorts = int(state.get("session_cohorts_dispatched", 0) or 0)
    max_leaves = guardrail["session_brake_max_leaves"]
    max_cohorts = guardrail["session_brake_max_cohorts"]
    floor_pct = guardrail["five_hour_quota_floor_pct"]

    quota_val = five_hour_quota_pct if five_hour_quota_pct is not None else state.get("five_hour_quota_pct")
    if quota_val is not None and float(quota_val) <= float(floor_pct):
        return {
            "brake_triggered": True,
            "reason": "FIVE_HOUR_QUOTA_FLOOR_BREACHED",
            "five_hour_quota_pct": float(quota_val),
            "five_hour_quota_floor_pct": floor_pct,
            "session_leaves_dispatched": session_leaves,
            "session_cohorts_dispatched": session_cohorts,
            "session_brake_max_leaves": max_leaves,
            "session_brake_max_cohorts": max_cohorts,
        }

    if session_leaves >= max_leaves or session_cohorts >= max_cohorts:
        return {
            "brake_triggered": True,
            "reason": "SESSION_BRAKE_300_LEAVES_REACHED",
            "five_hour_quota_pct": float(quota_val) if quota_val is not None else None,
            "five_hour_quota_floor_pct": floor_pct,
            "session_leaves_dispatched": session_leaves,
            "session_cohorts_dispatched": session_cohorts,
            "session_brake_max_leaves": max_leaves,
            "session_brake_max_cohorts": max_cohorts,
        }

    return {
        "brake_triggered": False,
        "reason": "OK",
        "five_hour_quota_pct": float(quota_val) if quota_val is not None else None,
        "five_hour_quota_floor_pct": floor_pct,
        "session_leaves_dispatched": session_leaves,
        "session_cohorts_dispatched": session_cohorts,
        "session_brake_max_leaves": max_leaves,
        "session_brake_max_cohorts": max_cohorts,
    }


def reset_session_brake(monument_id: Optional[str] = None) -> Dict[str, Any]:
    """Resets per-session leaf/cohort counters after manual 7-day UI meter & 5h floor verification."""
    mon_id = resolve_monument_id(monument_id)
    state = load_state(monument_id=mon_id)
    prev_leaves = int(state.get("session_leaves_dispatched", 0) or 0)
    prev_cohorts = int(state.get("session_cohorts_dispatched", 0) or 0)
    state["session_leaves_dispatched"] = 0
    state["session_cohorts_dispatched"] = 0
    if state.get("small_pause_gate_status") == "SESSION_BRAKE_AWAITING_7D_CHECK":
        state["small_pause_gate_status"] = "READY_FOR_NEXT_COHORT"
    save_state(state, monument_id=mon_id)
    sync_epoch_pre_invocation_pin()
    return {
        "status": "SESSION_BRAKE_RESET",
        "monument_id": mon_id,
        "previous_session_leaves": prev_leaves,
        "previous_session_cohorts": prev_cohorts,
        "small_pause_gate_status": state.get("small_pause_gate_status"),
    }


def set_epoch_pre_invocation_pin(enabled: bool) -> bool:
    """
    Sprint-scoped PreInvocation pin toggle (Decision 3):
    Flips enforce_pre_invocation_pin in _brain/EPOCH_PIN.json during active Stage-1A
    cohort extraction sprints while never mutating production _brain/EPOCH_PIN.json
    inside monkeypatched unit tests unless EPOCH_PIN_FILE is explicitly pointed at tmp_path.
    """
    default_state = PROJECT_ROOT / "Liturgical Monuments" / "ACTIVE_ORCHESTRATOR_STATE.json"
    if STATE_FILE != default_state and EPOCH_PIN_FILE is None:
        return False
    pin_path = _resolve_epoch_pin_path()
    if not pin_path.exists():
        return False
    try:
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
        if bool(pin.get("enforce_pre_invocation_pin", False)) == bool(enabled):
            return True
        pin["enforce_pre_invocation_pin"] = bool(enabled)
        atomic_write_json(pin_path, pin, lock_name="epoch_pin")
        from scripts.sync_spoke_status import auto_sync_if_live_production
        auto_sync_if_live_production(pin_path)
        return True
    except (OSError, json.JSONDecodeError):
        return False


NON_SPRINT_GATE_STATUSES = {
    "MONUMENT_SEALED_AND_HANDED_OFF",
    "MONUMENT_DEFERRED_GATE_0",
    "MONUMENT_PAUSED",
    "PHASE_0_ARGON_PLANNING_LOCKED",
    "AWAITING_ARGON_POST_SPRINT_AUDIT",
    "SESSION_BRAKE_AWAITING_7D_CHECK",
    "GRAND_PAUSE_READY_FOR_HUMAN_INSPECTION",
}


def has_active_stage1a_sprint_lease() -> bool:
    """
    Returns True iff at least one leased monument is actively in PHASE_1_FLASH_SPRINT
    (Stage-1A cohort extraction), ensuring multi-monument concurrency never prematurely
    drops or sticks enforce_pre_invocation_pin.
    """
    try:
        registry = load_registry()
    except FileNotFoundError:
        return False
    monuments = registry.get("monuments", {})
    for mid, minfo in monuments.items():
        if minfo.get("status", "") in INACTIVE_MONUMENT_STATUSES:
            continue
        candidate_paths: List[Path] = []
        try:
            candidate_paths.append(get_state_file_path(mid))
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, json.JSONDecodeError) as exc:
            # Fall through to direct workspace_dir resolution below when active lease disambiguation raises
            _ = exc
        ws_state = _resolve_workspace_dir(mid, minfo) / "orchestrator_state.json"
        if ws_state not in candidate_paths:
            candidate_paths.append(ws_state)
        for spath in candidate_paths:
            if not spath.exists():
                continue
            try:
                st = json.loads(spath.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if st.get("monument_id") and st.get("monument_id") != mid:
                continue
            if st.get("active_lease", True) is False:
                break
            if st.get("status", "") in INACTIVE_MONUMENT_STATUSES:
                break
            if (
                st.get("routing_phase") == "PHASE_1_FLASH_SPRINT"
                and st.get("small_pause_gate_status", "") not in NON_SPRINT_GATE_STATUSES
            ):
                return True
            break
    return False


def sync_epoch_pre_invocation_pin() -> bool:
    """Synchronizes _brain/EPOCH_PIN.json enforce_pre_invocation_pin with live Stage-1A sprint leases."""
    return set_epoch_pre_invocation_pin(has_active_stage1a_sprint_lease())


def resolve_monument_model_epoch(
    monument_id: str,
    ws_dir: Path,
    mon_info: Optional[Dict[str, Any]] = None,
    pin_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Stamps SME-03 'google_model_epoch' provenance distinguishing DR1 (40 pre-Hydrogen
    bookend-sealed monuments) vs. DR2 (Hydrogen-pinned extraction from Monument #41 onward),
    recording all 6 required SME-03 fields (model_id, thinking_tier, routing_mode,
    sub_batch_units, calibration_bench_id, extracted_at_utc).
    """
    info = mon_info or {}
    pin_cfg = pin_override if pin_override is not None else load_epoch_pin()

    orch_state: Dict[str, Any] = {}
    orch_file = ws_dir / "orchestrator_state.json"
    if orch_file.is_file():
        try:
            orch_state = json.loads(orch_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            orch_state = {}

    queue_ts = ""
    queue_file = get_redo_queue_path(ws_dir)
    if queue_file.is_file():
        try:
            q_obj = json.loads(queue_file.read_text(encoding="utf-8"))
            mon_items = [
                it for it in q_obj.get("items", [])
                if isinstance(it, dict) and it.get("monument_id") == monument_id
            ]
            if mon_items:
                item_ts = max(
                    (str(it.get("resolved_at") or it.get("updated_at") or "") for it in mon_items),
                    default="",
                ).strip()
                queue_ts = item_ts or str(q_obj.get("updated_at_utc") or q_obj.get("updated_at") or q_obj.get("created_at") or "").strip()
        except (OSError, json.JSONDecodeError):
            queue_ts = ""

    cohort_report_ts = ""
    audit_dir = ws_dir / "Audit_Reports"
    if not queue_ts and audit_dir.is_dir():
        for rpt in sorted(audit_dir.glob("cohort*_small_pause_report.json"), reverse=True):
            try:
                r_obj = json.loads(rpt.read_text(encoding="utf-8"))
                cand_ts = str(r_obj.get("timestamp") or "").strip()
                if cand_ts:
                    cohort_report_ts = cand_ts
                    break
            except (OSError, json.JSONDecodeError):
                continue

    extracted_ts = (
        str(orch_state.get("updated_at") or "").strip()
        or str(orch_state.get("updated_at_utc") or "").strip()
        or str(orch_state.get("completed_at") or "").strip()
        or str(info.get("completed_at") or "").strip()
        or queue_ts
        or cohort_report_ts
        or str((info.get("pipeline_sync_state") or {}).get("last_extracted_at") or "").strip()
    )
    if not extracted_ts:
        comp_f = ws_dir / "Final MD" / f"{monument_id}_complete.md"
        ref_f = comp_f if comp_f.is_file() else orch_file
        if ref_f.is_file():
            extracted_ts = datetime.fromtimestamp(ref_f.stat().st_mtime, tz=timezone.utc).isoformat()
        else:
            extracted_ts = datetime.now(timezone.utc).isoformat()

    pin_model_low = str(pin_cfg.get("pinned_model_id", "")).strip().lower()
    translated_pages = int(orch_state.get("translated_pages", 0) or 0)
    is_dr3_neon = (
        orch_state.get("epoch_stratum") == "DR3_NEON_PINNED"
        or "neon" in str(orch_state.get("google_model_epoch", "")).lower()
        or "neon" in str(orch_state.get("pinned_model_id", "")).lower()
        or (info.get("status") != "completed" and translated_pages == 0 and "neon" in pin_model_low)
    )
    if is_dr3_neon:
        neon_sub_batch = int(pin_cfg.get("sub_batch_units") or 5)
        return {
            "epoch_stratum": "DR3_NEON_PINNED",
            "model_id": pin_cfg.get("pinned_model_id", "gemini-4-neon-medium"),
            "coordinator_model_id": pin_cfg.get("coordinator_model_id", "gemini-4-neon-high"),
            "thinking_tier": pin_cfg.get("thinking_tier", "medium"),
            "routing_mode": "pure_neon_warm_subbatch_pipeline",
            "sub_batch_units": neon_sub_batch,
            "parallel_leaf_workers": int(pin_cfg.get("parallel_leaf_workers") or 2),
            "subagent_model_parameter": pin_cfg.get("subagent_model_parameter", "inherit"),
            "calibration_bench_id": pin_cfg.get("calibration_bench_id", "BENCH_B_1895_DMITRIEVSKY_VOL1_COHORT_15"),
            "pinned_at_utc": pin_cfg.get("pinned_at_utc", "2026-12-15T20:54:00Z"),
            "extracted_at_utc": extracted_ts,
        }
    sub_batch_units = int(info.get("default_cohort_size") or pin_cfg.get("sub_batch_units") or 10)
    is_dr2 = (
        orch_state.get("epoch_stratum") == "DR2_HYDROGEN_PINNED"
        or "hydrogen" in str(orch_state.get("google_model_epoch", "")).lower()
        or "hydrogen" in str(orch_state.get("pinned_model_id", "")).lower()
        or "hydrogen" in str(orch_state.get("routing_phase", "")).lower()
        or (info.get("status") != "completed" and "hydrogen" in pin_model_low)
    )
    if is_dr2:
        return {
            "epoch_stratum": "DR2_HYDROGEN_PINNED",
            "model_id": str(orch_state.get("pinned_model_id") or "").strip()
            or pin_cfg.get("pinned_model_id", "gemini-4-neon-medium"),
            "thinking_tier": pin_cfg.get("thinking_tier", "high"),
            "routing_mode": "pinned_hydrogen_sprint_argon_bookend",
            "sub_batch_units": sub_batch_units,
            "subagent_model_parameter": pin_cfg.get("subagent_model_parameter", "inherit"),
            "calibration_bench_id": pin_cfg.get("calibration_bench_id", "BENCH_B_1895_DMITRIEVSKY_VOL1_COHORT_15"),
            "pinned_at_utc": pin_cfg.get("pinned_at_utc", "2026-11-14T00:00:00Z"),
            "extracted_at_utc": extracted_ts,
        }
    return {
        "epoch_stratum": "DR1_PRE_HYDROGEN_BOOKEND",
        "model_id": "gemini-3.8-flash+gemini-4-argon-high",
        "thinking_tier": "bookend_flash_sprint_argon_audit",
        "routing_mode": "bookend_hybrid",
        "sub_batch_units": sub_batch_units,
        "calibration_bench_id": "PRE_SME04_DR1_SEALED_BASELINE",
        "extracted_at_utc": extracted_ts,
    }

VALID_MONUMENT_TYPES = (
    "typikon",
    "octoechos",
    "lenten_triodion",
    "pentecostarion",
    "anthologion",
    "akathistnik",
    "irmologion",
    "horologion",
    "psalter",
    "euchologion_liturgikon",
    "trebnyk_euchologion",
    "juridical_synodal",
    "lexicon_scholarly",
)

INACTIVE_GATE_STATUSES = {
    "MONUMENT_SEALED_AND_HANDED_OFF",
    "MONUMENT_DEFERRED_GATE_0",
    "MONUMENT_PAUSED",
}
INACTIVE_MONUMENT_STATUSES = {
    "completed",
    "sealed",
    "failed",
    "paused",
}


def resolve_monument_type(monument_id: str, mon_info: Optional[Dict[str, Any]] = None) -> str:
    """
    Deterministically resolves a monument's specific liturgical type across all 13
    classes in publication_spec_scaffolds.json.
    """
    info = mon_info or {}
    explicit = str(info.get("monument_type", "")).strip().lower()
    if explicit in VALID_MONUMENT_TYPES:
        return explicit

    mid = (monument_id or "").strip().lower()
    title = str(info.get("title", "")).lower()
    genre = str(info.get("genre_register", "")).lower()
    combined = f"{mid} {title}"

    if any(k in mid for k in ("lexicon", "paterikon", "limonar", "dmitrievsky", "conybeare", "sheptytsky", "skaballanovich")):
        return "lexicon_scholarly"
    if any(k in mid for k in ("octoechos", "osmohlasnyk")):
        return "octoechos"
    if any(k in mid for k in ("pentecostarion", "flowery_triodion", "paschal_office")):
        return "pentecostarion"
    if "triodion" in mid:
        return "lenten_triodion"
    if any(k in mid for k in ("anthologion", "menaion", "minea", "festal_offices", "fathers_services", "bohorodychnyk", "izbornyk", "nativity_theophany")):
        return "anthologion"
    if any(k in mid for k in ("akafist", "akathist", "theotokos_canon")):
        return "akathistnik"
    if any(k in combined for k in ("irmologion", "heirmologion", "glasopisets")):
        return "irmologion"
    if any(k in mid for k in ("horologion", "chasoslov", "jamagirk")):
        return "horologion"
    if any(k in mid for k in ("psalter", "brashno_dukhovnoe")):
        return "psalter"
    if any(k in mid for k in ("liturgikon", "archieratikon", "sluzhebnyk")):
        return "euchologion_liturgikon"
    if any(k in mid for k in ("trebnyk", "molytvoslov", "communion_rule", "euchologion")):
        return "trebnyk_euchologion"
    if any(k in mid for k in ("synod", "palinodia", "knyzhytsia", "basilian_", "zamoysky")) and "sabbas" not in mid:
        return "juridical_synodal"
    if any(k in combined for k in ("typikon", "ustav", "poluustav", "oko_", "sabbas", "violakis", "ordo_celebrationis")):
        return "typikon"
    if genre == "juridical":
        return "juridical_synodal"
    if genre == "scholarly_critical":
        return "lexicon_scholarly"
    return "typikon"


def load_monument_scaffold(monument_id: str, mon_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Loads the monument-type scaffold and gate_policy from data/templates/publication_spec_scaffolds.json.
    """
    mon_type = resolve_monument_type(monument_id, mon_info)
    if not SCAFFOLDS_FILE.exists():
        return {"monument_type": mon_type, "gate_policy": {}, "prompt_guardrails": [], "allowed_h1_patterns": [], "parts": []}
    try:
        data = json.loads(SCAFFOLDS_FILE.read_text(encoding="utf-8"))
        by_type = data.get("scaffolds_by_monument_type", {})
        if mon_type in by_type:
            res = dict(by_type[mon_type])
            res["monument_type"] = mon_type
            return res
        fallback = dict(data.get("default", {}))
        fallback["monument_type"] = mon_type
        return fallback
    except (OSError, json.JSONDecodeError):
        return {"monument_type": mon_type, "gate_policy": {}, "prompt_guardrails": [], "allowed_h1_patterns": [], "parts": []}


def load_registry() -> Dict[str, Any]:
    if not REGISTRY_FILE.exists():
        raise FileNotFoundError(f"Codex registry not found at: {REGISTRY_FILE}")
    with open(REGISTRY_FILE, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def _resolve_workspace_dir(mon_id: str, mon_info: Dict[str, Any]) -> Path:
    ws_rel = mon_info.get("workspace_dir", f"Liturgical Monuments/{mon_id}")
    ws_path = Path(ws_rel)
    return ws_path if ws_path.is_absolute() else (PROJECT_ROOT / ws_path)


def get_active_leased_monuments() -> List[str]:
    """
    Returns all monument IDs that currently hold an active, unsealed, unpaused
    execution lease in their isolated <workspace_dir>/orchestrator_state.json.
    """
    try:
        registry = load_registry()
    except FileNotFoundError:
        return []
    monuments = registry.get("monuments", {})
    active_leased: List[str] = []

    for mid, minfo in monuments.items():
        if minfo.get("status", "") in INACTIVE_MONUMENT_STATUSES:
            continue
        ws_dir = _resolve_workspace_dir(mid, minfo)
        state_file = ws_dir / "orchestrator_state.json"
        if not state_file.exists():
            continue
        try:
            with open(state_file, "r", encoding="utf-8") as sf:
                st = json.load(sf)
            gate_st = st.get("small_pause_gate_status", "")
            st_status = st.get("status", "")
            has_lease = st.get("active_lease", True)
            if (
                gate_st not in INACTIVE_GATE_STATUSES
                and st_status not in INACTIVE_MONUMENT_STATUSES
                and has_lease is not False
            ):
                active_leased.append(mid)
        except (json.JSONDecodeError, OSError, KeyError):
            pass

    return active_leased


def get_concurrent_active_monuments_map() -> Dict[str, Dict[str, Any]]:
    """
    Builds a live summary map of all monuments currently holding an active lease.
    """
    try:
        registry = load_registry()
    except FileNotFoundError:
        return {}
    monuments = registry.get("monuments", {})
    active_ids = get_active_leased_monuments()
    summary_map: Dict[str, Dict[str, Any]] = {}

    for mid in active_ids:
        minfo = monuments.get(mid, {})
        ws_dir = _resolve_workspace_dir(mid, minfo)
        state_file = ws_dir / "orchestrator_state.json"
        if not state_file.exists():
            continue
        try:
            st = json.loads(state_file.read_text(encoding="utf-8"))
            summary_map[mid] = {
                "monument_id": mid,
                "active_monument": st.get("active_monument", minfo.get("title", mid)),
                "routing_phase": st.get("routing_phase", "PHASE_1_FLASH_SPRINT"),
                "current_cohort": st.get("current_cohort", 1),
                "current_cohort_range": st.get("current_cohort_range", ""),
                "translated_pages": st.get("translated_pages", 0),
                "total_physical_pages": st.get("total_physical_pages", minfo.get("total_physical_pages", 0)),
                "remaining_pages": st.get("remaining_pages", 0),
                "small_pause_gate_status": st.get("small_pause_gate_status", "UNKNOWN"),
                "argon_review_queue_count": st.get("argon_review_queue_count", 0),
                "unresolved_quarantines": st.get("unresolved_quarantines", 0),
                "active_lease": st.get("active_lease", True),
            }
        except (json.JSONDecodeError, OSError):
            pass

    return summary_map


def select_next_unclaimed_monument(exclude_ids: Optional[List[str]] = None) -> Optional[str]:
    """
    Resolves the next monument in codex_registry.json that is not completed,
    sealed, failed, paused, or currently leased by an active parallel chat.
    """
    registry = load_registry()
    monuments = registry.get("monuments", {})
    excluded = set(exclude_ids or []) | set(get_active_leased_monuments())

    for mid, minfo in monuments.items():
        if mid in excluded:
            continue
        cand_status = minfo.get("status", "")
        if cand_status in ("completed", "sealed", "failed", "in_progress", "paused"):
            continue
        ws_dir = _resolve_workspace_dir(mid, minfo)
        state_file = ws_dir / "orchestrator_state.json"
        if state_file.exists():
            try:
                st = json.loads(state_file.read_text(encoding="utf-8"))
                if (
                    st.get("small_pause_gate_status") in ("MONUMENT_SEALED_AND_HANDED_OFF", "MONUMENT_DEFERRED_GATE_0", "MONUMENT_PAUSED")
                    or st.get("status") in ("completed", "sealed", "failed", "paused")
                ):
                    continue
                if st.get("active_lease") is True:
                    continue
            except (json.JSONDecodeError, OSError):
                pass
        return mid

    return None


def resolve_monument_id(monument_id: Optional[str] = None, allow_fallback: bool = False) -> str:
    """
    Resolves the target monument ID enforcing strict multi-monument disambiguation:
      1. Explicit monument_id argument (highest priority).
      2. Environment variable ACTIVE_MONUMENT_ID.
      3. If >=2 monuments hold active leases and allow_fallback is False, raises RuntimeError.
      4. If exactly 1 monument holds an active lease, auto-resolves to it.
      5. Fallback to ACTIVE_ORCHESTRATOR_STATE.json if present.
    """
    if monument_id and monument_id.strip():
        return monument_id.strip()

    env_id = os.environ.get("ACTIVE_MONUMENT_ID")
    if env_id and env_id.strip():
        return env_id.strip()

    active_leased = get_active_leased_monuments()
    if len(active_leased) == 1:
        return active_leased[0]
    elif len(active_leased) >= 2 and not allow_fallback:
        active_list = ", ".join(active_leased)
        raise RuntimeError(
            f"[DISAMBIGUATION REQUIRED] Multiple monuments are currently active in parallel: [{active_list}]. "
            f"You must specify --monument <id> explicitly (or set ACTIVE_MONUMENT_ID)."
        )

    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            mid = st.get("monument_id")
            registry = load_registry()
            if mid and mid in registry.get("monuments", {}):
                return mid
        except (json.JSONDecodeError, OSError, KeyError):
            pass

    return "1629_kyiv_octoechos"


def get_state_file_path(monument_id: Optional[str] = None) -> Path:
    """Returns the isolated path to <workspace_dir>/orchestrator_state.json for the resolved monument."""
    mon_id = resolve_monument_id(monument_id)
    registry = load_registry()
    mon_info = registry.get("monuments", {}).get(mon_id, {})
    ws_dir = _resolve_workspace_dir(mon_id, mon_info)
    return ws_dir / "orchestrator_state.json"


def load_state(monument_id: Optional[str] = None) -> Dict[str, Any]:
    """Loads state from the monument's isolated orchestrator_state.json with automatic fallback/seeding."""
    mon_id = resolve_monument_id(monument_id)
    state_path = get_state_file_path(mon_id)

    if state_path.exists():
        with open(state_path, "r", encoding="utf-8") as f:
            state = json.load(f)
            state["monument_id"] = mon_id
            return state

    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            if st.get("monument_id") == mon_id:
                save_state(st, mon_id)
                return st
        except (json.JSONDecodeError, OSError, KeyError):
            pass

    registry = load_registry()
    mon_info = registry.get("monuments", {}).get(mon_id, {})
    total = int(mon_info.get("total_physical_pages", 0))
    cohort_sz = int(mon_info.get("default_cohort_size", 10))
    first_end = min(total, cohort_sz)
    reg_status = mon_info.get("status", "")
    is_completed = reg_status in ("completed", "sealed")
    is_paused = reg_status == "paused"
    num_cohorts = (total // cohort_sz) + (1 if total % cohort_sz else 0) if total > 0 else 0

    default_state: Dict[str, Any] = {
        "active_monument": mon_info.get("title", mon_id),
        "monument_id": mon_id,
        "status": reg_status or "ready",
        "active_lease": (reg_status == "in_progress"),
        "total_physical_pages": total,
        "completed_cohorts": list(range(1, num_cohorts + 1)) if is_completed else [],
        "translated_pages": total if is_completed else 0,
        "remaining_pages": 0 if is_completed else total,
        "current_cohort": num_cohorts if is_completed else 1,
        "current_cohort_range": f"pp. 1-{first_end} (leaves p1-p{first_end})",
        "routing_phase": "PHASE_2_ARGON_DEEP_AUDIT" if is_completed else "PHASE_0_ARGON_PLANNING",
        "active_subagent_model": "inherit" if is_completed else resolve_worker_subagent_model(),
        "argon_review_queue_count": 0,
        "unresolved_quarantines": 0,
        "cohort_retry_counts": {},
        "small_pause_gate_status": (
            "MONUMENT_SEALED_AND_HANDED_OFF"
            if is_completed
            else ("MONUMENT_PAUSED" if is_paused else "PHASE_0_ARGON_PLANNING_LOCKED")
        ),
        "active_blockers": [],
    }
    save_state(default_state, mon_id)
    return default_state


def save_state(state: Dict[str, Any], monument_id: Optional[str] = None) -> None:
    """
    Saves state atomically to isolated <workspace_dir>/orchestrator_state.json and
    mirrors to ACTIVE_ORCHESTRATOR_STATE.json (enriched with concurrent_active_monuments).
    """
    mon_id = monument_id or state.get("monument_id")
    mon_id = resolve_monument_id(mon_id)
    state["monument_id"] = mon_id
    state["updated_at"] = datetime.now(timezone.utc).isoformat()

    gate_st = state.get("small_pause_gate_status", "")
    if gate_st in INACTIVE_GATE_STATUSES or state.get("status") in INACTIVE_MONUMENT_STATUSES:
        state["active_lease"] = False
    elif "active_lease" not in state:
        state["active_lease"] = True

    state_path = get_state_file_path(mon_id)
    state_copy = {k: v for k, v in state.items() if k != "concurrent_active_monuments"}
    atomic_write_json(state_path, state_copy, lock_name=f"state_{mon_id}")

    concurrent_map = get_concurrent_active_monuments_map()
    if not state_copy.get("active_lease", False) and concurrent_map:
        primary_id = next(iter(concurrent_map.keys()))
        if STATE_FILE.exists():
            try:
                existing_mirror = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                if existing_mirror.get("monument_id") in concurrent_map:
                    primary_id = existing_mirror["monument_id"]
            except (json.JSONDecodeError, OSError):
                pass
        primary_path = get_state_file_path(primary_id)
        try:
            mirror_payload = json.loads(primary_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            mirror_payload = dict(state_copy)
    else:
        mirror_payload = dict(state_copy)
    mirror_payload["concurrent_active_monuments"] = concurrent_map
    atomic_write_json(STATE_FILE, mirror_payload, lock_name="orchestrator_state")


def pause_monument(monument_id: str) -> Dict[str, Any]:
    """
    Marks a monument as MONUMENT_PAUSED, releases its active_lease so it does not
    trigger multi-monument disambiguation blocks while shelved, and syncs completed
    cohorts from disk.
    """
    registry = load_registry()
    mon_info = registry.get("monuments", {}).get(monument_id)
    if not mon_info:
        raise ValueError(f"Unknown monument ID '{monument_id}'")

    state = load_state(monument_id=monument_id)
    total_pages = int(mon_info.get("total_physical_pages", state.get("total_physical_pages", 0)))
    cohort_size = int(mon_info.get("default_cohort_size", 10))
    ws = _resolve_workspace_dir(monument_id, mon_info)
    final_md_dir = ws / "Final MD"

    disk_completed: List[int] = []
    if final_md_dir.exists():
        for f in final_md_dir.glob(f"{monument_id}_cohort*.md"):
            m = re.search(r"cohort(\d+)", f.name)
            if m:
                disk_completed.append(int(m.group(1)))
    if disk_completed:
        merged_completed = sorted(set(state.get("completed_cohorts", [])) | set(disk_completed))
        state["completed_cohorts"] = merged_completed
        translated = 0
        for c in merged_completed:
            sp = ((c - 1) * cohort_size) + 1
            ep = min(total_pages, c * cohort_size)
            translated += (ep - sp + 1)
        state["translated_pages"] = translated
        state["remaining_pages"] = max(0, total_pages - translated)
        next_c = max(merged_completed) + 1
        next_sp = ((next_c - 1) * cohort_size) + 1
        next_ep = min(total_pages, next_c * cohort_size)
        state["current_cohort"] = next_c
        state["current_cohort_range"] = f"pp. {next_sp}-{next_ep} (leaves p{next_sp}-p{next_ep})"

    old_gate = state.get("small_pause_gate_status", "READY_FOR_NEXT_COHORT")
    if old_gate != "MONUMENT_PAUSED":
        state["pre_pause_gate_status"] = old_gate
    state["status"] = "paused"
    state["active_lease"] = False
    state["small_pause_gate_status"] = "MONUMENT_PAUSED"

    def _mark_paused(reg: Dict[str, Any]) -> None:
        if monument_id in reg.get("monuments", {}):
            reg["monuments"][monument_id]["status"] = "paused"
            reg["monuments"][monument_id]["active"] = False

    if REGISTRY_FILE.exists():
        atomic_update_registry(_mark_paused, registry_path=REGISTRY_FILE)

    save_state(state, monument_id=monument_id)
    sync_epoch_pre_invocation_pin()

    print(f"Paused monument '{monument_id}' (active_lease=False, completed_cohorts={len(state.get('completed_cohorts', []))}).")
    return state


def resume_monument(monument_id: str) -> Dict[str, Any]:
    """
    Re-acquires active_lease=True on a paused monument and restores its gate status.
    """
    registry = load_registry()
    if monument_id not in registry.get("monuments", {}):
        raise ValueError(f"Unknown monument ID '{monument_id}'")

    state = load_state(monument_id=monument_id)
    restored_gate = state.pop("pre_pause_gate_status", None) or "READY_FOR_NEXT_COHORT"
    if restored_gate == "MONUMENT_PAUSED":
        restored_gate = "READY_FOR_NEXT_COHORT"
    state["status"] = "in_progress"
    state["active_lease"] = True
    state["small_pause_gate_status"] = restored_gate

    def _mark_in_progress(reg: Dict[str, Any]) -> None:
        if monument_id in reg.get("monuments", {}):
            reg["monuments"][monument_id]["status"] = "in_progress"
            reg["monuments"][monument_id]["active"] = True

    if REGISTRY_FILE.exists():
        atomic_update_registry(_mark_in_progress, registry_path=REGISTRY_FILE)

    save_state(state, monument_id=monument_id)
    sync_epoch_pre_invocation_pin()

    print(f"Resumed monument '{monument_id}' (active_lease=True, gate={restored_gate}).")
    return state


def display_parallel_status() -> None:
    """
    Displays a side-by-side telemetry table of all concurrently leased monuments.
    """
    concurrent_map = get_concurrent_active_monuments_map()
    print("=" * 88)
    print(f"  PARALLEL SEQUESTERED MONUMENTS TELEMETRY DASHBOARD ({len(concurrent_map)} Active Leases)")
    print("=" * 88)
    if not concurrent_map:
        print("  No monuments currently hold an active execution lease.")
        print("=" * 88)
        return

    header = f"  {'Monument ID':<28} | {'Phase':<24} | {'Cohort':<8} | {'Progress':<15} | {'Gate Status'}"
    print(header)
    print("  " + "-" * 84)
    for mid, info in concurrent_map.items():
        phase = str(info.get("routing_phase", ""))[:24]
        cohort = f"#{info.get('current_cohort', 1)}"
        done = info.get("translated_pages", 0)
        total = info.get("total_physical_pages", 0)
        pct = (done / total * 100.0) if total > 0 else 0.0
        prog = f"{done}/{total} ({pct:.0f}%)"
        gate = info.get("small_pause_gate_status", "")
        print(f"  {mid:<28} | {phase:<24} | {cohort:<8} | {prog:<15} | {gate}")
    print("=" * 88)


def display_status(state: Dict[str, Any]) -> None:
    concurrent_map = state.get("concurrent_active_monuments") or get_concurrent_active_monuments_map()
    if len(concurrent_map) >= 2:
        display_parallel_status()

    print("=" * 65)
    print("  SOVEREIGN TRANSLATION ORCHESTRATOR TELEMETRY DASHBOARD")
    print("=" * 65)
    print(f"  Active Monument       : {state.get('active_monument')} [{state.get('monument_id', 'unknown')}]")
    print(f"  Active Lease Held     : {state.get('active_lease', True)}")
    print(f"  Total Physical Pages  : {state.get('total_physical_pages')}")
    print(f"  Completed Cohorts     : {state.get('completed_cohorts')}")
    print(f"  Pages Translated      : {state.get('translated_pages')} / {state.get('total_physical_pages')}")
    print(f"  Pages Remaining       : {state.get('remaining_pages')}")
    print(f"  Current Cohort        : #{state.get('current_cohort')}")
    print(f"  Current Cohort Range  : {state.get('current_cohort_range')}")
    print(f"  Routing Phase         : {state.get('routing_phase', 'PHASE_1_FLASH_SPRINT')}")
    print(f"  Subagent Model Lock   : {state.get('active_subagent_model', 'flash')}")
    print(f"  Argon Review Queue    : {state.get('argon_review_queue_count', 0)} queued ({state.get('unresolved_quarantines', 0)} quarantined)")
    guardrail = get_dual_axis_quota_guardrail()
    print(
        f"  Session Brake (SME-05): {state.get('session_leaves_dispatched', 0)}/{guardrail['session_brake_max_leaves']} leaves, "
        f"{state.get('session_cohorts_dispatched', 0)}/{guardrail['session_brake_max_cohorts']} cohorts (5h floor >{guardrail['five_hour_quota_floor_pct']}%)"
    )
    print(f"  Gate Status           : {state.get('small_pause_gate_status')}")
    blockers = state.get("active_blockers", [])
    if blockers:
        print(f"  Active Blockers       : {len(blockers)} BLOCKERS ACTIVE:")
        for b in blockers:
            print(f"    - {b}")
    else:
        print("  Active Blockers       : None (All Clear)")

    total = state.get("total_physical_pages", 0)
    done = state.get("translated_pages", 0)
    pct = (done / total * 100) if total > 0 else 0
    bar_width = 30
    filled = int(bar_width * done / total) if total > 0 else 0
    bar = "[" + "#" * filled + "-" * (bar_width - filled) + "]"
    print(f"  Codex Progress        : {bar} {pct:.1f}% ({done}/{total} leaves)")
    print("=" * 65)


def set_status(new_status: str, monument_id: Optional[str] = None) -> None:
    mon_id = resolve_monument_id(monument_id)
    state = load_state(monument_id=mon_id)
    old_status = state.get("small_pause_gate_status")
    state["small_pause_gate_status"] = new_status
    save_state(state, monument_id=mon_id)
    print(f"Updated gate status ({mon_id}): {old_status} -> {new_status}")


def add_blocker(blocker_text: str, monument_id: Optional[str] = None) -> None:
    mon_id = resolve_monument_id(monument_id)
    state = load_state(monument_id=mon_id)
    blockers = state.setdefault("active_blockers", [])
    if blocker_text not in blockers:
        blockers.append(blocker_text)
    save_state(state, monument_id=mon_id)
    print(f"Added blocker ({mon_id}): {blocker_text}")


def clear_blockers(monument_id: Optional[str] = None) -> None:
    mon_id = resolve_monument_id(monument_id)
    state = load_state(monument_id=mon_id)
    state["active_blockers"] = []
    save_state(state, monument_id=mon_id)
    print(f"Cleared all active blockers ({mon_id}).")


def advance_cohort(monument_id: Optional[str] = None) -> None:
    mon_id = resolve_monument_id(monument_id)
    state = load_state(monument_id=mon_id)
    current_cohort = state.get("current_cohort", 1)
    completed = state.setdefault("completed_cohorts", [])
    if current_cohort not in completed:
        completed.append(current_cohort)

    range_str = state.get("current_cohort_range", "")
    cohort_pages = 20
    end_p = None
    if "leaves p" in range_str:
        try:
            part = range_str.split("leaves p")[1].split(")")[0]
            start_p, end_p = [int(x) for x in part.split("-p")]
            cohort_pages = (end_p - start_p) + 1
        except (ValueError, IndexError):
            cohort_pages = 20

    state["translated_pages"] = state.get("translated_pages", 0) + cohort_pages
    total = state.get("total_physical_pages", 278)
    state["remaining_pages"] = max(0, total - state["translated_pages"])

    next_cohort = current_cohort + 1
    state["current_cohort"] = next_cohort

    next_start = (end_p + 1) if end_p is not None else (((next_cohort - 1) * 10) + 1)
    registry = load_registry()
    mon_info = registry.get("monuments", {}).get(mon_id, {})
    cohort_size = mon_info.get("default_cohort_size", 20)

    next_end = min(total, next_start + cohort_size - 1)
    state["current_cohort_range"] = f"pp. {next_start}-{next_end} (leaves p{next_start}-p{next_end})"
    state["small_pause_gate_status"] = "READY_FOR_NEXT_COHORT"

    save_state(state, monument_id=mon_id)
    print(f"Advanced {mon_id} to Cohort #{next_cohort}: {state['current_cohort_range']}")
    display_status(state)


def set_monument(monument_id: str) -> None:
    registry = load_registry()
    monuments = registry.get("monuments", {})
    if monument_id not in monuments:
        available = ", ".join(monuments.keys())
        raise ValueError(f"Unknown monument ID '{monument_id}'. Available: {available}")

    mon = monuments[monument_id]
    total = mon.get("total_physical_pages", 0)
    cohort_size = mon.get("default_cohort_size", 20)
    first_end = min(total, cohort_size)

    new_state: Dict[str, Any] = {
        "active_monument": mon.get("title", monument_id),
        "monument_id": monument_id,
        "status": "in_progress",
        "active_lease": True,
        "total_physical_pages": total,
        "completed_cohorts": [],
        "translated_pages": 0,
        "remaining_pages": total,
        "current_cohort": 1,
        "current_cohort_range": f"pp. 1-{first_end} (leaves p1-p{first_end})",
        "routing_phase": "PHASE_0_ARGON_PLANNING",
        "active_subagent_model": resolve_worker_subagent_model(),
        "argon_review_queue_count": 0,
        "unresolved_quarantines": 0,
        "session_leaves_dispatched": 0,
        "session_cohorts_dispatched": 0,
        "cohort_retry_counts": {},
        "small_pause_gate_status": "PHASE_0_ARGON_PLANNING_LOCKED",
        "active_blockers": [],
    }
    save_state(new_state, monument_id=monument_id)
    print(f"Switched active monument to: {mon.get('title')} (Phase 0 Argon Planning Lock engaged)")
    display_status(new_state)


def main() -> None:
    parser = argparse.ArgumentParser(description="Sovereign Orchestrator State Controller")
    parser.add_argument("--monument", help="Target Monument ID")
    parser.add_argument("--status", action="store_true", help="Display telemetry dashboard")
    parser.add_argument("--set-status", help="Update small_pause_gate_status")
    parser.add_argument("--advance-cohort", action="store_true", help="Advance current cohort to next")
    parser.add_argument("--set-monument", help="Switch active monument by ID")
    parser.add_argument("--pause-monument", action="store_true", help="Pause a monument and release its active lease")
    parser.add_argument("--resume-monument", action="store_true", help="Resume a paused monument and acquire its active lease")
    parser.add_argument("--add-blocker", help="Register an active blocker")
    parser.add_argument("--clear-blockers", action="store_true", help="Clear all blockers")
    parser.add_argument("--reset-session-brake", action="store_true", help="Reset 300-leaf / 30-cohort session brake counters after manual 7d UI meter verification")

    args = parser.parse_args()

    if args.reset_session_brake:
        res = reset_session_brake(monument_id=args.monument)
        print(f"Reset session brake ({res['monument_id']}): {res['previous_session_leaves']} leaves -> 0")
        return

    if args.pause_monument:
        if not args.monument:
            raise ValueError("You must specify --monument <id> with --pause-monument.")
        pause_monument(args.monument)
        return
    if args.resume_monument:
        if not args.monument:
            raise ValueError("You must specify --monument <id> with --resume-monument.")
        resume_monument(args.monument)
        return

    if args.status or (len(sys.argv) == 1) or (len(sys.argv) == 3 and args.monument):
        if not args.monument and len(get_active_leased_monuments()) >= 2:
            display_parallel_status()
        else:
            display_status(load_state(monument_id=args.monument))
    elif args.set_status:
        set_status(args.set_status, monument_id=args.monument)
    elif args.advance_cohort:
        advance_cohort(monument_id=args.monument)
    elif args.set_monument:
        set_monument(args.set_monument)
    elif args.add_blocker:
        add_blocker(args.add_blocker, monument_id=args.monument)
    elif args.clear_blockers:
        clear_blockers(monument_id=args.monument)


if __name__ == "__main__":
    main()
