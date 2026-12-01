#!/usr/bin/env python3
"""
Native run_workflow Emitter & Leaf Assembler for Translation Cohorts (v9.0)
===========================================================================
Emits a stateless run_workflow Python script using:
  - pipeline() over pending cohorts up to the SME-05 300-leaf (30-cohort) session brake
  - --prepare-cohort and --verify-cohort compact single-line JSON CLI calls
  - parallel() over 10 single-leaf agent(..., model="inherit") workers (1 leaf image + 1 scratch/cohorts/ brief each)
  - --assemble-cohort to merge isolated per-leaf fragments without write races
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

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

from concurrency_lock import atomic_write_text
from orchestrator_state import (
    get_dual_axis_quota_guardrail,
    load_registry,
    load_state,
    resolve_monument_id,
    resolve_worker_subagent_model,
)

REL_COHORTS_DIR = Path("scratch") / "cohorts"

LEAF_RESULT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "leaf_num": {"type": "integer"},
        "status": {"type": "string"},
        "source_path": {"type": "string"},
        "draft_path": {"type": "string"},
        "footnotes_path": {"type": "string"},
    },
    "required": ["leaf_num", "status"],
}


def emit_monument_workflow_script(
    monument_id: Optional[str] = None,
    start_cohort: Optional[int] = None,
    max_cohorts: Optional[int] = None,
    five_hour_quota_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """Build a native run_workflow Python loop for pending monument cohorts up to the 300-leaf brake."""
    resolved_id = resolve_monument_id(monument_id)
    state = load_state(monument_id=resolved_id)
    registry = load_registry()
    mon_info = registry.get("monuments", {}).get(resolved_id)
    if not mon_info:
        raise ValueError(f"Monument '{resolved_id}' not found in codex_registry.json")

    guardrail = get_dual_axis_quota_guardrail()
    worker_model = resolve_worker_subagent_model()

    total_pages = int(mon_info.get("total_physical_pages", 0) or 0)
    cohort_size = int(mon_info.get("default_cohort_size", 10) or 10)
    total_cohorts = max(1, (total_pages + cohort_size - 1) // cohort_size) if total_pages > 0 else 1

    completed_set = {int(c) for c in state.get("completed_cohorts", []) if str(c).isdigit()}
    c_start = int(start_cohort or state.get("current_cohort", 1) or 1)
    pending = [c for c in range(c_start, total_cohorts + 1) if c not in completed_set]

    max_leaves = int(guardrail.get("session_brake_max_leaves", 300) or 300)
    max_coh_brake = int(guardrail.get("session_brake_max_cohorts", 30) or 30)
    rem_cohorts = max(0, max_coh_brake - int(state.get("session_cohorts_dispatched", 0) or 0))
    rem_leaves = max(0, max_leaves - int(state.get("session_leaves_dispatched", 0) or 0))
    effective_cap = min(max_coh_brake, rem_cohorts, max(0, rem_leaves // max(1, cohort_size)))
    if max_cohorts is not None:
        effective_cap = min(effective_cap, max(1, int(max_cohorts)))

    cohort_ids = pending[:effective_cap]
    quota_arg = f" --quota-pct {float(five_hour_quota_pct)}" if five_hour_quota_pct is not None else ""
    leaf_schema_literal = json.dumps(LEAF_RESULT_SCHEMA, ensure_ascii=False)

    script_text = f'''# Native run_workflow loop for {resolved_id} (SME-01 & SME-05 300-leaf session brake)
import json
from pathlib import Path

MONUMENT_ID = {resolved_id!r}
COHORTS = {cohort_ids!r}
WORKER_MODEL = {worker_model!r}
QUOTA_ARG = {quota_arg!r}
LEAF_RESULT_SCHEMA = {leaf_schema_literal}


def _load_leaf_briefs(prep_meta: dict) -> list:
    if isinstance(prep_meta.get("leaf_briefs"), list) and prep_meta["leaf_briefs"]:
        return prep_meta["leaf_briefs"]
    m_path = prep_meta.get("manifest_path")
    if m_path and Path(m_path).is_file():
        full_m = json.loads(Path(m_path).read_text(encoding="utf-8"))
        return full_m.get("leaf_briefs") or []
    return []


async def run_leaf(leaf_meta: dict):
    leaf_num = leaf_meta["leaf_num"]
    image_path = leaf_meta["image_path"]
    brief_path = leaf_meta["brief_path"]
    prompt = (
        f"Translate physical leaf p{{leaf_num}} of {{MONUMENT_ID}}.\\n"
        f"1. Read ONLY your assigned leaf brief at '{{brief_path}}' and 300 DPI leaf scan at '{{image_path}}'.\\n"
        f"2. Write your exact '=== LEAF p{{leaf_num}} ===' Slavonic transcription to leaf_source_out_path, "
        f"English Draft MD to leaf_draft_out_path, and footnotes '[^N]: ...' to leaf_footnotes_out_path specified in '{{brief_path}}'.\\n"
        f"3. Do NOT read other leaves, external concordance files, or run verification scripts."
    )
    return await agent(
        prompt=prompt,
        schema=LEAF_RESULT_SCHEMA,
        role=f"Leaf p{{leaf_num}} ({{MONUMENT_ID}})",
        type_name="ephemeral_translator",
        model="inherit",
    )


async def run_cohort(c_num: int):
    prep_out = await call_tool(
        "run_command",
        CommandLine=f"py scripts/autonomous_orchestrator.py --prepare-cohort --monument {{MONUMENT_ID}} --cohort {{c_num}}{{QUOTA_ARG}}",
        WaitMsBeforeAsync=10000,
        toolSummary=f"Prepare Cohort {{c_num}}",
    )
    prep_meta = json.loads(prep_out.strip().splitlines()[-1]) if prep_out.strip() else {{}}
    leaf_briefs = _load_leaf_briefs(prep_meta)
    leaf_results = await parallel(leaf_briefs, run_leaf)
    await call_tool(
        "run_command",
        CommandLine=f"py scripts/emit_monument_workflow.py --assemble-cohort --monument {{MONUMENT_ID}} --cohort {{c_num}}",
        WaitMsBeforeAsync=10000,
        toolSummary=f"Assemble Cohort {{c_num}}",
    )
    verify_out = await call_tool(
        "run_command",
        CommandLine=f"py scripts/autonomous_orchestrator.py --verify-cohort --monument {{MONUMENT_ID}} --cohort {{c_num}}{{QUOTA_ARG}}",
        WaitMsBeforeAsync=10000,
        toolSummary=f"Verify Cohort {{c_num}}",
    )
    verify_meta = json.loads(verify_out.strip().splitlines()[-1]) if verify_out.strip() else {{}}
    return {{"cohort": c_num, "leaves": len(leaf_results), "verify": verify_meta}}


phase(f"Stateless Monument Workflow: {{MONUMENT_ID}} ({{len(COHORTS)}} cohorts, max 300 leaves)")
results = await pipeline(COHORTS, run_cohort)
log(f"Finished {{len(results)}} cohort(s) under 300-leaf session brake.")
'''
    return {
        "status": "WORKFLOW_EMITTED",
        "monument_id": resolved_id,
        "execution_primitive": "run_workflow",
        "worker_model": worker_model,
        "cohort_ids": cohort_ids,
        "session_brake_max_leaves": max_leaves,
        "session_brake_max_cohorts": max_coh_brake,
        "script": script_text,
    }


def assemble_cohort_leaf_outputs(monument_id: str, cohort_num: int) -> Dict[str, Any]:
    """Merge per-leaf scratch/cohorts/ outputs in ascending leaf order into cohort Source, Draft, and Footnotes files."""
    resolved_id = resolve_monument_id(monument_id)
    registry = load_registry()
    mon_info = registry.get("monuments", {}).get(resolved_id)
    if not mon_info:
        raise ValueError(f"Monument '{resolved_id}' not found in codex_registry.json")

    total_pages = int(mon_info.get("total_physical_pages", 0) or 0)
    cohort_size = int(mon_info.get("default_cohort_size", 10) or 10)
    start_page = ((cohort_num - 1) * cohort_size) + 1
    end_page = min(total_pages, cohort_num * cohort_size)

    ws_rel = Path(mon_info.get("workspace_dir", f"Liturgical Monuments/{resolved_id}"))
    ws = ws_rel if ws_rel.is_absolute() else (PROJECT_ROOT / ws_rel)
    cohorts_dir = PROJECT_ROOT / REL_COHORTS_DIR

    src_chunks: List[str] = []
    drf_chunks: List[str] = []
    fn_chunks: List[str] = []
    missing_leaves: List[int] = []

    for leaf_num in range(start_page, end_page + 1):
        src_p = cohorts_dir / f"{resolved_id}_cohort{cohort_num}_leaf_{leaf_num:04d}_source.txt"
        drf_p = cohorts_dir / f"{resolved_id}_cohort{cohort_num}_leaf_{leaf_num:04d}_draft.md"
        fn_p = cohorts_dir / f"{resolved_id}_cohort{cohort_num}_leaf_{leaf_num:04d}_footnotes.txt"
        if not src_p.is_file() or not drf_p.is_file():
            missing_leaves.append(leaf_num)
            continue
        src_txt = src_p.read_text(encoding="utf-8").strip()
        drf_txt = drf_p.read_text(encoding="utf-8").strip()
        if not re.search(rf"===\s*LEAF\s+p{leaf_num}\s*===", src_txt):
            src_txt = f"=== LEAF p{leaf_num} ===\n{src_txt}"
        if not re.search(rf"===\s*LEAF\s+p{leaf_num}\s*===", drf_txt):
            drf_txt = f"=== LEAF p{leaf_num} ===\n{drf_txt}"
        src_chunks.append(src_txt)
        drf_chunks.append(drf_txt)
        if fn_p.is_file():
            fn_txt = fn_p.read_text(encoding="utf-8").strip()
            if fn_txt:
                fn_chunks.append(fn_txt)

    if missing_leaves:
        return {
            "status": "MISSING_LEAF_FRAGMENTS",
            "monument_id": resolved_id,
            "cohort": cohort_num,
            "missing_leaves": missing_leaves,
        }

    out_src = ws / "Source Text" / f"{resolved_id}_cohort{cohort_num}_source.txt"
    out_drf = ws / "Draft" / f"{resolved_id}_cohort{cohort_num}_raw_draft.md"
    out_fn = ws / "Draft" / f"{resolved_id}_cohort{cohort_num}_footnotes.txt"

    atomic_write_text(out_src, "\n\n".join(src_chunks) + "\n")
    atomic_write_text(out_drf, "\n\n".join(drf_chunks) + "\n")
    atomic_write_text(out_fn, ("\n".join(fn_chunks) + "\n") if fn_chunks else "")

    return {
        "status": "ASSEMBLED",
        "monument_id": resolved_id,
        "cohort": cohort_num,
        "leaves_assembled": end_page - start_page + 1,
        "source_path": str(out_src),
        "draft_path": str(out_drf),
        "footnotes_path": str(out_fn),
    }


def verify_subgate_3d_ast(monument_id: Optional[str] = None) -> Dict[str, Any]:
    """Verify emitted workflow script satisfies Sub-Gate 3D AST rules (top-level await, schema=, model='inherit')."""
    registry = load_registry()
    mons = registry.get("monuments", {})
    target_mid = monument_id or next(iter(mons.keys()), "1895_dmitrievsky_vol1")
    emitted = emit_monument_workflow_script(monument_id=target_mid, start_cohort=1, max_cohorts=2)
    src = emitted["script"]
    compile(src, "<subgate_3d_check>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    wrapped = "async def __wf_sdk_check__():\n" + "\n".join("    " + ln for ln in src.splitlines()) + "\n"
    tree = ast.parse(wrapped, feature_version=(3, 11))

    agent_calls = 0
    pipeline_calls = 0
    parallel_calls = 0
    violations: List[str] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "run":
            if any(a.arg == "wf" for a in node.args.args):
                violations.append("Forbidden def run(wf)")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "agent":
                agent_calls += 1
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                if "schema" not in kw_map:
                    violations.append("agent() missing schema=")
                m_node = kw_map.get("model")
                if not (isinstance(m_node, ast.Constant) and m_node.value == "inherit"):
                    violations.append("agent() model != 'inherit'")
            elif node.func.id == "pipeline":
                pipeline_calls += 1
                if len(node.args) != 2:
                    violations.append(f"pipeline() args={len(node.args)} != 2")
            elif node.func.id == "parallel":
                parallel_calls += 1
                if len(node.args) != 2:
                    violations.append(f"parallel() args={len(node.args)} != 2")
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Call):
            if isinstance(node.value.func, ast.Name) and node.value.func.id == "call_tool":
                violations.append("Unawaited call_tool()[...]")

    if violations or agent_calls == 0 or pipeline_calls == 0 or parallel_calls == 0:
        raise ValueError(f"Sub-Gate 3D AST check failed: {violations}")
    return {
        "status": "PASS",
        "subgate_3d_ast_verified": True,
        "monument_id": target_mid,
        "agent_calls": agent_calls,
        "pipeline_calls": pipeline_calls,
        "parallel_calls": parallel_calls,
        "violations": violations,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Emit native run_workflow loop or assemble parallel leaf outputs")
    parser.add_argument("--monument", help="Target monument ID")
    parser.add_argument("--start-cohort", type=int, default=None, help="Starting cohort number")
    parser.add_argument("--max-cohorts", type=int, default=None, help="Optional cohort cap (<= 30)")
    parser.add_argument("--quota-pct", type=float, default=None, help="5h quota percentage")
    parser.add_argument("--out", help="Optional path to write emitted workflow Python script")
    parser.add_argument("--assemble-cohort", action="store_true", help="Assemble 10 per-leaf fragments for --cohort")
    parser.add_argument("--cohort", type=int, default=None, help="Cohort number for --assemble-cohort")
    parser.add_argument("--verify-subgate-3d-ast", action="store_true", help="Verify emitted workflow passes Sub-Gate 3D AST rules")
    parser.add_argument("--json", action="store_true", help="Emit compact JSON output")
    args = parser.parse_args()

    if args.verify_subgate_3d_ast:
        res = verify_subgate_3d_ast(monument_id=args.monument)
        print(json.dumps(res, separators=(",", ":"), ensure_ascii=False))
        return

    if args.assemble_cohort:
        if args.cohort is None:
            raise ValueError("--cohort is required with --assemble-cohort")
        res = assemble_cohort_leaf_outputs(args.monument, args.cohort)
        print(json.dumps(res, separators=(",", ":"), ensure_ascii=False))
        return

    emitted = emit_monument_workflow_script(
        monument_id=args.monument,
        start_cohort=args.start_cohort,
        max_cohorts=args.max_cohorts,
        five_hour_quota_pct=args.quota_pct,
    )
    if args.out:
        out_p = Path(args.out)
        atomic_write_text(out_p, emitted["script"])
    if args.json:
        summary = {k: v for k, v in emitted.items() if k != "script"}
        summary["script_bytes"] = len(emitted["script"].encode("utf-8"))
        print(json.dumps(summary, separators=(",", ":"), ensure_ascii=False))
    else:
        print(emitted["script"])


if __name__ == "__main__":
    main()
