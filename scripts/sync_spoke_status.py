#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Translation Spoke Acyclic M -> S Manifest & Hub Spoke-Status Synchronizer (v8.0)
================================================================================
Executes deterministic, stdlib-only two-phase synchronization:
  - Step M (_brain/deliverables_manifest.json):
    Computes raw-byte SHA-256 and size_bytes across all canonical governance,
    registry, and JSON ledger artifacts plus 100% of Audit_Reports/*.md (and any
    reports/*.md or reports/handoffs/*.md if present, without creating split-brain
    Translation/reports/).
  - Step S (../Typikon Coded/Data/Inbox/spoke_status/translation.json):
    Hydrates live counts from codex_registry.json, ATOMIC_CORPUS_LEDGER.json,
    liturgical_primitives_registry.json, and translation_corpus_manifest.ready.json,
    and seals raw-byte SHA-256 + size_bytes across all published spoke artifacts
    (including the freshly written _brain/deliverables_manifest.json).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
elif sys.stdout:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
elif sys.stderr:
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
_REAL_PROJECT_ROOT = PROJECT_ROOT.resolve()
_AUTO_SYNC_SUSPENDED_DEPTH = 0
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from contextlib import contextmanager
from concurrency_lock import atomic_write_json


def is_live_production_path(target_path: Path) -> bool:
    """
    Returns True iff `target_path` resolves inside the real Translation workspace root
    (immune to unit-test monkeypatches of caller-module PROJECT_ROOT to tmp_path).
    """
    try:
        resolved = target_path.resolve()
        return resolved == _REAL_PROJECT_ROOT or _REAL_PROJECT_ROOT in resolved.parents
    except OSError:
        return False


@contextmanager
def suspend_auto_spoke_status_sync():
    """Temporarily suspends intermediate auto-sync calls during multi-monument batch loops."""
    global _AUTO_SYNC_SUSPENDED_DEPTH
    _AUTO_SYNC_SUSPENDED_DEPTH += 1
    try:
        yield
    finally:
        _AUTO_SYNC_SUSPENDED_DEPTH = max(0, _AUTO_SYNC_SUSPENDED_DEPTH - 1)


def auto_sync_if_live_production(target_path: Path) -> bool:
    """Runs sync_spoke_status() iff `target_path` is inside the real production workspace and auto-sync is not suspended."""
    if _AUTO_SYNC_SUSPENDED_DEPTH > 0 or not is_live_production_path(target_path):
        return False
    sync_spoke_status(project_root=_REAL_PROJECT_ROOT)
    return True

DEFAULT_SPOKE_STATUS_PATH = (
    PROJECT_ROOT / "../Typikon Coded/Data/Inbox/spoke_status/translation.json"
).resolve()

CORE_DELIVERABLE_SPECS: Tuple[Tuple[str, str, str], ...] = (
    (
        "CODEX_REGISTRY",
        "Liturgical Monuments/codex_registry.json",
        "Master 136-Monument Historical Liturgical Translation Registry (Sealed DR1 Monuments + DR2 Queue)",
    ),
    (
        "LITURGICAL_PRIMITIVES_REGISTRY",
        "data/liturgical_primitives_registry.json",
        "Canonical POD.T1..8.* Diachronic Primitives Registry v2.2.0 (100% Physically Attested Podoben Models)",
    ),
    (
        "EPOCH_PIN",
        "_brain/EPOCH_PIN.json",
        "SME-01..05 Sovereign Model Epoch Pin (Pure Gemini 4 Neon High -> Medium, 2x5 warm sub-batch, Model=inherit)",
    ),
    (
        "RUNTIME_HOOKS",
        ".agents/hooks.json",
        "Ecosystem & Spoke v8.0 Runtime Governance Hooks (SessionStart, PreInvocation, PreToolUse, Stop at timeout=15s)",
    ),
    (
        "SPOKE_AGENTS_CONSTITUTION",
        ".agents/AGENTS.md",
        "Translation Spoke Master Rules & Operational Standards (Rules 1-23, SGC-01..09, SME-01..05)",
    ),
    (
        "LAB_CHRONICLE",
        "CHRONICLE.md",
        "Byzantine-Ruthenian Typikon Translation Lab Chronicle & Ledger of Intent (Markers 1.0-4.0)",
    ),
    (
        "ATOMIC_CORPUS_LEDGER_JSON",
        "Audit_Reports/ATOMIC_CORPUS_LEDGER.json",
        "Machine-Readable Cross-Monument Stage-1A Atomic Liturgical Corpus Ledger",
    ),
    (
        "CROSS_MONUMENT_TELEMETRY_LEDGER_JSON",
        "Audit_Reports/CROSS_MONUMENT_TELEMETRY_LEDGER.json",
        "Machine-Readable Cross-Monument 3-Phase Hybrid Routing & SGC-02 Telemetry Ledger",
    ),
)

CURATED_REPORT_METADATA: Dict[str, Tuple[str, str]] = {
    "Audit_Reports/ATOMIC_CORPUS_LEDGER.md": (
        "ATOMIC_CORPUS_LEDGER",
        "Cross-Monument Stage-1A Atomic Liturgical Corpus Ledger (0 EXT_*/SAME Orphans)",
    ),
    "Audit_Reports/CROSS_MONUMENT_TELEMETRY_LEDGER.md": (
        "CROSS_MONUMENT_TELEMETRY_LEDGER",
        "3-Phase Bookend Hybrid Routing & Quality Gate Telemetry Ledger",
    ),
    "Audit_Reports/ARTIFACT_REGISTRY.md": (
        "ARTIFACT_REGISTRY",
        "Sanitized Master Historical Artifact Registry (342 Tracked Deliverables)",
    ),
    "Audit_Reports/41_MONUMENT_ENGINE_PARITY_AND_STRATIFICATION_REPORT.md": (
        "ENGINE_PARITY_AND_STRATIFICATION_REPORT",
        "41-Monument Engine Parity, Recensional Stratification, & Quality Gate Audit Report",
    ),
    "Audit_Reports/SESSION_HANDOFF_1761_POCHAIV_MENAION_CYCLE.md": (
        "SESSION_HANDOFF_1761_POCHAIV_MENAION_CYCLE",
        "Archival Session Handoff Dossier: 12-Volume 1761 Pochaiv Menaion Cycle Seal",
    ),
    "Audit_Reports/SESSION_HANDOFF_PROMPT_4_2_GOVERNANCE_AND_PODOBEN_OVERHAUL.md": (
        "SESSION_HANDOFF_PROMPT_4_2_GOVERNANCE_AND_PODOBEN_OVERHAUL",
        "Archival Session Handoff Dossier: Internal Governance Overhaul & POD.T1..8.* Normalization (Prompt 4.2)",
    ),
    "Audit_Reports/SESSION_HANDOFF_PROMPT_8_9_V8_GOVERNANCE_UPGRADE.md": (
        "SESSION_HANDOFF_PROMPT_8_9_V8_GOVERNANCE_UPGRADE",
        "Archival Session Handoff Dossier: Ecosystem v8.0 Hook Hardening, SessionStart, & SGC-09 Back-Wiring (Prompt 8.9)",
    ),
}


def _file_digest_and_size(path: Path) -> Tuple[str, int]:
    raw = path.read_bytes()
    return hashlib.sha256(raw).hexdigest(), len(raw)


def _derive_report_id_and_desc(rel_posix: str, md_path: Path) -> Tuple[str, str]:
    if rel_posix in CURATED_REPORT_METADATA:
        return CURATED_REPORT_METADATA[rel_posix]
    stem_clean = re.sub(r"[^A-Za-z0-9]+", "_", md_path.stem).strip("_").upper()
    deliv_id = f"REPORT_{stem_clean}" if not stem_clean.startswith(("REPORT_", "SESSION_")) else stem_clean
    first_heading = ""
    try:
        for line in md_path.read_text(encoding="utf-8", errors="replace").splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                first_heading = stripped.lstrip("#").strip()
                break
    except OSError:
        first_heading = ""
    desc = first_heading or f"Canonical Translation Markdown Deliverable ({rel_posix})"
    return deliv_id, desc


def _load_json_dict(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def build_deliverables_manifest(root: Path = PROJECT_ROOT) -> Tuple[Dict[str, Any], int, int]:
    """Builds the Step-M _brain/deliverables_manifest.json payload and returns (payload, audit_md_count, reports_md_count)."""
    deliverables: List[Dict[str, Any]] = []
    seen_rel_paths: set[str] = set()

    for deliv_id, rel_posix, desc in CORE_DELIVERABLE_SPECS:
        abs_p = root / rel_posix
        if not abs_p.is_file():
            continue
        sha_hex, sz = _file_digest_and_size(abs_p)
        deliverables.append(
            {
                "deliverable_id": deliv_id,
                "path": rel_posix,
                "description": desc,
                "sha256": sha_hex,
                "size_bytes": sz,
            }
        )
        seen_rel_paths.add(rel_posix.lower())

    audit_md_count = 0
    audit_dir = root / "Audit_Reports"
    if audit_dir.is_dir():
        for md_path in sorted(audit_dir.glob("*.md")):
            if not md_path.is_file():
                continue
            rel_posix = md_path.relative_to(root).as_posix()
            audit_md_count += 1
            if rel_posix.lower() in seen_rel_paths:
                continue
            deliv_id, desc = _derive_report_id_and_desc(rel_posix, md_path)
            sha_hex, sz = _file_digest_and_size(md_path)
            deliverables.append(
                {
                    "deliverable_id": deliv_id,
                    "path": rel_posix,
                    "description": desc,
                    "sha256": sha_hex,
                    "size_bytes": sz,
                }
            )
            seen_rel_paths.add(rel_posix.lower())

    reports_md_count = 0
    for sub_glob in ("reports/*.md", "reports/handoffs/*.md"):
        for md_path in sorted(root.glob(sub_glob)):
            if not md_path.is_file():
                continue
            rel_posix = md_path.relative_to(root).as_posix()
            reports_md_count += 1
            if rel_posix.lower() in seen_rel_paths:
                continue
            deliv_id, desc = _derive_report_id_and_desc(rel_posix, md_path)
            sha_hex, sz = _file_digest_and_size(md_path)
            deliverables.append(
                {
                    "deliverable_id": deliv_id,
                    "path": rel_posix,
                    "description": desc,
                    "sha256": sha_hex,
                    "size_bytes": sz,
                }
            )
            seen_rel_paths.add(rel_posix.lower())

    manifest_path = root / "_brain" / "deliverables_manifest.json"
    existing = _load_json_dict(manifest_path)
    now_iso = datetime.now(timezone.utc).isoformat()
    candidate_no_ts: Dict[str, Any] = {
        "schema_version": "4.3.0",
        "spoke": "Translation",
        "total_deliverables_indexed": len(deliverables),
        "audit_reports_md_indexed": audit_md_count,
        "reports_md_indexed": reports_md_count,
        "deliverables": deliverables,
    }
    existing_no_ts = {k: v for k, v in existing.items() if k != "generated_at_utc"}
    gen_ts = (
        str(existing["generated_at_utc"])
        if existing_no_ts == candidate_no_ts and existing.get("generated_at_utc")
        else now_iso
    )

    payload: Dict[str, Any] = {
        "schema_version": "4.3.0",
        "spoke": "Translation",
        "generated_at_utc": gen_ts,
        "total_deliverables_indexed": len(deliverables),
        "audit_reports_md_indexed": audit_md_count,
        "reports_md_indexed": reports_md_count,
        "deliverables": deliverables,
    }
    return payload, audit_md_count, reports_md_count


def sync_spoke_status(
    project_root: Optional[Path] = None,
    spoke_status_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Executes Step M (_brain/deliverables_manifest.json) -> Step S (spoke_status/translation.json)
    atomically and returns a summary dictionary.
    """
    root = (project_root or _REAL_PROJECT_ROOT).resolve()
    projects_base = root.parent
    manifest_path = root / "_brain" / "deliverables_manifest.json"
    status_out_path = (
        spoke_status_path.resolve()
        if spoke_status_path is not None
        else (
            DEFAULT_SPOKE_STATUS_PATH
            if root == _REAL_PROJECT_ROOT
            else (projects_base / "Typikon Coded/Data/Inbox/spoke_status/translation.json").resolve()
        )
    )

    # Step M: Write _brain/deliverables_manifest.json FIRST
    manifest_payload, audit_md_count, reports_md_count = build_deliverables_manifest(root)
    lock_m = "deliverables_manifest" if root == _REAL_PROJECT_ROOT else None
    atomic_write_json(manifest_path, manifest_payload, lock_name=lock_m)

    # Hydrate live metrics from primary spoke registries and ledgers
    reg_obj = _load_json_dict(root / "Liturgical Monuments" / "codex_registry.json")
    monuments = reg_obj.get("monuments") if isinstance(reg_obj.get("monuments"), dict) else {}
    completed_count = sum(
        1 for m in monuments.values() if isinstance(m, dict) and m.get("status") in ("completed", "sealed")
    )
    in_progress_ids = [
        str(mid)
        for mid, m in monuments.items()
        if isinstance(m, dict) and m.get("status") in ("in_progress", "ready")
    ]
    paused_ids = [
        str(mid) for mid, m in monuments.items() if isinstance(m, dict) and m.get("status") == "paused"
    ]
    queued_ids = [
        str(mid) for mid, m in monuments.items() if isinstance(m, dict) and m.get("status") == "queued"
    ]
    deferred_count = sum(
        1
        for m in monuments.values()
        if isinstance(m, dict)
        and (
            m.get("status") in ("deferred", "failed")
            or str(m.get("status") or "").startswith("superseded_")
        )
    )
    next_dr2_id = (
        paused_ids[0]
        if paused_ids
        else (in_progress_ids[0] if in_progress_ids else (queued_ids[0] if queued_ids else ""))
    )

    ledger_obj = _load_json_dict(root / "Audit_Reports" / "ATOMIC_CORPUS_LEDGER.json")
    unit_classes = (
        ledger_obj.get("global_counts_by_unit_class")
        if isinstance(ledger_obj.get("global_counts_by_unit_class"), dict)
        else {}
    )
    primitives_obj = _load_json_dict(root / "data" / "liturgical_primitives_registry.json")
    prim_prov = (
        primitives_obj.get("source_provenance")
        if isinstance(primitives_obj.get("source_provenance"), dict)
        else {}
    )
    pin_obj = _load_json_dict(root / "_brain" / "EPOCH_PIN.json")

    ready_ticket_path = (
        projects_base / "Typikon Coded/Data/Inbox/pipeline_events/translation_corpus_manifest.ready.json"
    ).resolve()
    ready_obj = _load_json_dict(ready_ticket_path)

    propers_monuments_count = int(
        ledger_obj.get("propers_bearing_monuments_count")
        or ready_obj.get("propers_bearing_monuments_count")
        or 0
    )
    total_atomic_units = int(
        ledger_obj.get("total_atomic_units_extracted")
        or ready_obj.get("total_atomic_units")
        or 0
    )
    proper_hymn_units = int(
        unit_classes.get("PROPER_HYMN")
        or ready_obj.get("total_propers_units")
        or 0
    )
    attested_podoben_models = int(prim_prov.get("attested_podoben_models_count") or 0)

    metrics: Dict[str, Any] = {
        "registered_monuments_total": len(monuments),
        "completed_monuments_count": completed_count,
        "in_progress_monuments_count": len(in_progress_ids),
        "paused_monuments_count": len(paused_ids),
        "queued_monuments_count": len(queued_ids),
        "deferred_monuments_count": deferred_count,
        "next_vaulted_dr2_monument_id": next_dr2_id,
        "v8_governance_pass_vision_cohorts_dispatched": 0,
        "propers_bearing_monuments_count": propers_monuments_count,
        "total_atomic_units_extracted": total_atomic_units,
        "proper_hymn_units_count": proper_hymn_units,
        "attested_podoben_models_count": attested_podoben_models,
        "epoch_pinned_model_id": str(pin_obj.get("pinned_model_id") or "gemini-4-neon-medium"),
        "enforce_pre_invocation_pin": bool(pin_obj.get("enforce_pre_invocation_pin", False)),
        "deliverables_manifest_total_indexed": len(manifest_payload["deliverables"]),
        "deliverables_manifest_audit_reports_md_indexed": audit_md_count,
        "deliverables_manifest_reports_md_indexed": reports_md_count,
    }

    artifact_candidates: Tuple[Tuple[str, Path], ...] = (
        ("codex_registry", root / "Liturgical Monuments" / "codex_registry.json"),
        ("atomic_corpus_ledger_json", root / "Audit_Reports" / "ATOMIC_CORPUS_LEDGER.json"),
        ("atomic_corpus_ledger_md", root / "Audit_Reports" / "ATOMIC_CORPUS_LEDGER.md"),
        ("cross_monument_telemetry_ledger_json", root / "Audit_Reports" / "CROSS_MONUMENT_TELEMETRY_LEDGER.json"),
        ("liturgical_primitives_registry", root / "data" / "liturgical_primitives_registry.json"),
        ("epoch_pin", root / "_brain" / "EPOCH_PIN.json"),
        ("translation_corpus_ready_ticket", ready_ticket_path),
        ("deliverables_manifest", manifest_path),
    )

    artifacts: Dict[str, Dict[str, Any]] = {}
    for art_key, abs_art in artifact_candidates:
        if not abs_art.is_file():
            continue
        sha_hex, sz = _file_digest_and_size(abs_art)
        try:
            rel_to_projects = abs_art.resolve().relative_to(projects_base.resolve()).as_posix()
        except ValueError:
            rel_to_projects = abs_art.as_posix()
        artifacts[art_key] = {
            "path": rel_to_projects,
            "sha256": sha_hex,
            "size_bytes": sz,
        }

    existing_status = _load_json_dict(status_out_path)
    preserved_consumed_ids: List[str] = []
    seen_consumed_ids: set[str] = set()
    for id_key in ("consumed_dispatch_ids", "consumed_inbox_dispatches"):
        raw_list = existing_status.get(id_key)
        if isinstance(raw_list, list):
            for raw_id in raw_list:
                s_id = str(raw_id).strip()
                if s_id and s_id not in seen_consumed_ids:
                    seen_consumed_ids.add(s_id)
                    preserved_consumed_ids.append(s_id)

    now_iso = datetime.now(timezone.utc).isoformat()
    candidate_status_no_ts: Dict[str, Any] = {
        "schema_version": "1.0.0",
        "spoke": "Translation",
        "spoke_slug": "translation",
        "governance_standard": "v11.0_SGC11_SCHEMA_VALID",
        "verification_tier": "schema_valid",
        "verification_status": f"SCHEMA_VALID_STAGE1A_{completed_count}_MONUMENTS",
        "downstream_shared_lexicon_sync_status": "SYNCHRONIZED",
        "consumed_dispatch_ids": preserved_consumed_ids,
        "metrics": metrics,
        "artifacts": artifacts,
    }
    if isinstance(existing_status.get("last_flush_notes"), str) and existing_status["last_flush_notes"].strip():
        candidate_status_no_ts["last_flush_notes"] = existing_status["last_flush_notes"]
    existing_status_no_ts = {k: v for k, v in existing_status.items() if k != "updated_at"}
    status_ts = (
        str(existing_status["updated_at"])
        if existing_status_no_ts == candidate_status_no_ts and existing_status.get("updated_at")
        else now_iso
    )

    status_payload: Dict[str, Any] = {
        "schema_version": "1.0.0",
        "spoke": "Translation",
        "spoke_slug": "translation",
        "updated_at": status_ts,
        "governance_standard": "v11.0_SGC11_SCHEMA_VALID",
        "verification_tier": "schema_valid",
        "verification_status": f"SCHEMA_VALID_STAGE1A_{completed_count}_MONUMENTS",
        "downstream_shared_lexicon_sync_status": "SYNCHRONIZED",
        "consumed_dispatch_ids": preserved_consumed_ids,
        "metrics": metrics,
        "artifacts": artifacts,
    }
    if "last_flush_notes" in candidate_status_no_ts:
        status_payload["last_flush_notes"] = candidate_status_no_ts["last_flush_notes"]

    # Step S: Write ../Typikon Coded/Data/Inbox/spoke_status/translation.json SECOND
    if status_out_path.parent.exists() or spoke_status_path is not None:
        lock_s = "spoke_status_translation" if root == _REAL_PROJECT_ROOT else None
        atomic_write_json(status_out_path, status_payload, lock_name=lock_s)

    return {
        "manifest_path": str(manifest_path),
        "spoke_status_path": str(status_out_path),
        "deliverables_indexed": len(manifest_payload["deliverables"]),
        "audit_reports_md_indexed": audit_md_count,
        "spoke_status_artifacts_sealed": len(artifacts),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Synchronize Translation _brain/deliverables_manifest.json (Step M) and Hub spoke_status/translation.json (Step S)."
    )
    _ = parser.parse_args()
    summary = sync_spoke_status()
    print(
        f"[Sync Spoke Status] Step M indexed {summary['deliverables_indexed']} deliverables "
        f"({summary['audit_reports_md_indexed']} Audit_Reports/*.md) -> "
        f"Step S sealed {summary['spoke_status_artifacts_sealed']} artifacts in spoke_status/translation.json."
    )


if __name__ == "__main__":
    main()
