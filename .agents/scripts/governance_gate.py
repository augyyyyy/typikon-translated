#!/usr/bin/env python3
"""
Translation Spoke Runtime Pre-Tool Hook Sandbox (governance_gate.py)
====================================================================
Enforces subagent sandbox boundaries at runtime via race-free transcript
header self-identification:
  1. Blocks ephemeral_translator subagents from calling search_web.
  2. Blocks ephemeral_translator subagents from executing external network
     queries or orthographic regex gaming via run_command.
  3. Restricts ephemeral_translator file writes/edits strictly to
     Liturgical Monuments/ (Source Text/, Draft/, Audit_Reports/),
     scratch/, or .gemini/antigravity/brain/.
  4. Blocks ephemeral_translator subagents from running SGC-09 external
     discovery/concordance queries via run_command (SGC-06a blind worker law).
"""

import argparse
import importlib.util
import io
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
if sys.stdin and hasattr(sys.stdin, "reconfigure"):
    sys.stdin.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent

NETWORK_CMD_RE = re.compile(
    r"(?:urllib\.request|requests\.(?:get|post)|invoke-webrequest|invoke-restmethod|api\.duckduckgo\.com|curl\s+http)",
    re.IGNORECASE,
)

REGEX_GAMING_CMD_RE = re.compile(
    r"(?:\.replace\(\s*['\"]от['\"]\s*,\s*['\"]ѿ['\"]\)|слава\s+ѿцю|test_replacements)",
    re.IGNORECASE,
)

SGC06A_EXTERNAL_DISCOVERY_TOKENS = (
    "query_witness_cube",
    "06_witness_coordinate_cube",
    "witness_coordinate_cube",
    "musescore_master_inventory",
    "musescore4/scores",
    "ecosystem_step1_radar",
    ".radar_state_cache",
    "byzantine_automela_concordance",
    "shared_lexicon/atomic_corpus",
    "chant indexer",
    "kyivan musicology",
    "spoke_status/",
)

SGC06A_EXTERNAL_DISCOVERY_RE = re.compile(
    r"(?:^|[\s\"'/])\.\./(?:\.\./)?reports(?:[/\*]|$|\s|[\"'])"
    r"|projects/reports(?:/|$|\s|[\"'])"
    r"|(?:^|[\s\"'/])data/[^\s\"']*concordance"
    r"|\b(?:mklink|os\.symlink)\b"
    r"|new-item\b[^\n;|]*symboliclink"
    r"|\.symlink_to\s*\(",
    re.IGNORECASE,
)


def _matches_sgc06a_external_discovery(raw_cmd: str) -> bool:
    norm = raw_cmd.replace("\\", "/").lower()
    if any(tok in norm for tok in SGC06A_EXTERNAL_DISCOVERY_TOKENS):
        return True
    return bool(SGC06A_EXTERNAL_DISCOVERY_RE.search(norm))


def _is_hook_or_ephemeral_step(step_obj: Dict[str, Any]) -> bool:
    stype = str(step_obj.get("type") or "").upper()
    if stype == "EPHEMERAL_MESSAGE":
        return True
    scontent = str(step_obj.get("content") or "").lower()
    return (
        "injected by a sessionstart hook" in scontent
        or "injected by a preinvocation hook" in scontent
    )


def get_brain_root() -> Path:
    env_brain = os.environ.get("ANTIGRAVITY_BRAIN_DIR")
    if env_brain:
        return Path(env_brain)
    return Path.home() / ".gemini" / "antigravity" / "brain"


WORKER_DISPATCH_SIGNATURES = (
    "context-sequestered liturgical scribe and translator",
    "execute the work order at:",
    "you are ephemeral_translator",
    "execute work_order_cohort_",
    "targeted flash retry (attempt 1/1) for",
    "targeted hydrogen retry (attempt 1/1) for",
    "targeted neon retry (attempt 1/1) for",
    "targeted cohort retry (attempt 1/1) for",
    "targeted retry (attempt 1/1) for",
    "delta-only continuation retry (attempt 1/1) for",
)

BOOST_ENVELOPE_RE = re.compile(
    r"<(?:original_task|prior_attempt|instructions)>.*?</(?:original_task|prior_attempt|instructions)>",
    re.IGNORECASE | re.DOTALL,
)


def _strip_boost_envelopes(text: str) -> str:
    if not text:
        return ""
    return BOOST_ENVELOPE_RE.sub("", text)


def _check_transcript_file_for_worker(tpath: Path) -> bool:
    try:
        with tpath.open("rb") as tf:
            head_raw = tf.read(32768).decode("utf-8", errors="ignore")
    except OSError:
        return False

    raw_lines = [ln.rstrip("\r").strip() for ln in head_raw.split("\n") if ln.rstrip("\r").strip()]
    if not raw_lines:
        return False

    expected_step_idx = 0
    for line_idx, raw_ln in enumerate(raw_lines):
        if line_idx > 2:
            break
        try:
            step_obj = json.loads(raw_ln)
        except ValueError:
            if line_idx == 0:
                hdr_low = _strip_boost_envelopes(raw_ln).lower()
                return '"source":"user_explicit"' not in hdr_low.replace(" ", "") and any(
                    sig in hdr_low for sig in WORKER_DISPATCH_SIGNATURES
                )
            return False

        if not isinstance(step_obj, dict):
            return False

        s_idx = step_obj.get("step_index")
        if s_idx is not None and s_idx != expected_step_idx:
            return False

        if line_idx < 2 and _is_hook_or_ephemeral_step(step_obj):
            expected_step_idx += 1
            continue

        src_up = str(step_obj.get("source") or "").upper()
        typ_up = str(step_obj.get("type") or "").upper()
        if src_up in ("USER_EXPLICIT", "TOOL") or typ_up in ("TOOL_RESULT", "TOOL_CALL"):
            return False

        content_str = str(step_obj.get("content") or "")
        if "<prior_attempt>" in content_str or "<original_task>" in content_str:
            content_str = _strip_boost_envelopes(content_str)
        hdr_low = content_str.lower()
        return '"source":"user_explicit"' not in hdr_low.replace(" ", "") and any(
            sig in hdr_low for sig in WORKER_DISPATCH_SIGNATURES
        )
    return False


def is_ephemeral_translator_subagent(
    conv_id: str,
    last_user_input: str = "",
    transcript_path: str = "",
) -> bool:
    if not conv_id or conv_id.startswith("test-parent-"):
        return False
    lui_clean = _strip_boost_envelopes(last_user_input or "").lower()
    if any(sig in lui_clean for sig in WORKER_DISPATCH_SIGNATURES):
        return True

    candidate_tpaths = []
    if transcript_path:
        tp = Path(transcript_path)
        full_tp = tp.with_name("transcript_full.jsonl")
        if full_tp.is_file():
            candidate_tpaths.append(full_tp)
        if tp.is_file() and tp not in candidate_tpaths:
            candidate_tpaths.append(tp)

    log_dir = get_brain_root() / conv_id.strip() / ".system_generated" / "logs"
    for tname in ("transcript_full.jsonl", "transcript.jsonl"):
        tpath = log_dir / tname
        if tpath.is_file() and tpath not in candidate_tpaths:
            candidate_tpaths.append(tpath)

    for cpath in candidate_tpaths:
        if _check_transcript_file_for_worker(cpath):
            return True
    return False


def _run_ecosystem_hook_in_process(eco_path: str, mode: str, raw_stdin: str) -> Optional[Dict[str, Any]]:
    """Execute ecosystem_runtime_hook.py in-process without spawning a second child process (EDA-4)."""
    resolved = Path(eco_path)
    if not resolved.is_absolute():
        cand_agents = (SCRIPT_DIR.parent / eco_path).resolve()
        cand_cwd = Path(eco_path).resolve()
        resolved = cand_agents if cand_agents.is_file() else cand_cwd
    if not resolved.is_file():
        return None

    spec = importlib.util.spec_from_file_location("ecosystem_runtime_hook_inproc", str(resolved))
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)

    class _HookBuf(io.StringIO):
        def reconfigure(self, **kwargs: Any) -> None:
            pass

    old_argv = sys.argv
    old_stdin = sys.stdin
    old_stdout = sys.stdout
    buf = _HookBuf()
    try:
        sys.argv = [str(resolved), "--mode", mode]
        sys.stdin = io.StringIO(raw_stdin)
        sys.stdout = buf
        try:
            spec.loader.exec_module(mod)
            if hasattr(mod, "main"):
                mod.main()
        except SystemExit:
            pass
    finally:
        sys.argv = old_argv
        sys.stdin = old_stdin
        sys.stdout = old_stdout

    out_txt = buf.getvalue().strip()
    if out_txt:
        try:
            return json.loads(out_txt.splitlines()[-1])
        except Exception:
            return None
    return None


def _run_self_test() -> int:
    """Deterministic self-test verifying regex guards, SGC-06a matcher, and hooks.json integrity."""
    hooks_path = SCRIPT_DIR.parent / "hooks.json"
    checks: Dict[str, bool] = {}
    errors: list[str] = []

    checks["network_cmd_re_blocks_curl"] = bool(NETWORK_CMD_RE.search("curl https://example.com"))
    checks["network_cmd_re_allows_pytest"] = not bool(NETWORK_CMD_RE.search("py -m pytest -q"))
    checks["regex_gaming_re_blocks_omega_replace"] = bool(
        REGEX_GAMING_CMD_RE.search("py -c \"s.replace('от', 'ѿ')\"")
    )
    checks["sgc06a_blocks_witness_cube"] = _matches_sgc06a_external_discovery(
        "py ../Shared_Lexicon/query_witness_cube.py --query test"
    )
    checks["sgc06a_allows_local_lint"] = not _matches_sgc06a_external_discovery(
        "py scripts/lint_liturgical_slop.py --help"
    )

    hooks_ok = False
    try:
        hooks_data = json.loads(hooks_path.read_text(encoding="utf-8"))
        hooks_ok = isinstance(hooks_data, dict) and len(hooks_data) > 0
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"hooks.json invalid: {exc}")
    checks["hooks_json_valid"] = hooks_ok

    for name, passed in checks.items():
        if not passed:
            errors.append(f"check_failed:{name}")

    ok = len(errors) == 0
    print(
        json.dumps(
            {
                "self_test": "PASSED" if ok else "FAILED",
                "checks": checks,
                "errors": errors,
            },
            ensure_ascii=False,
        )
    )
    return 0 if ok else 1


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--mode", choices=("pre-tool", "post-tool", "stop"), default="pre-tool")
    parser.add_argument("--unified", action="store_true", default=False)
    parser.add_argument("--ecosystem-hook", default=None)
    parser.add_argument("--strict-exit", action="store_true", default=False)
    parser.add_argument("--self-test", action="store_true", default=False)
    cli_args, _ = parser.parse_known_args()

    if cli_args.self_test:
        return _run_self_test()

    deny_exit = 1 if cli_args.strict_exit else 0

    try:
        raw_stdin = sys.stdin.read()
        input_data: Dict[str, Any] = json.loads(raw_stdin) if raw_stdin.strip() else {}
    except Exception as exc:
        if cli_args.strict_exit:
            print(json.dumps({"decision": "deny", "reason": f"malformed_stdin_json: {exc}"}))
            return 1
        print(json.dumps({"decision": "allow"}))
        return 0

    if cli_args.unified and cli_args.ecosystem_hook and cli_args.mode in ("pre-tool", "stop"):
        eco_res = _run_ecosystem_hook_in_process(cli_args.ecosystem_hook, cli_args.mode, raw_stdin)
        if isinstance(eco_res, dict) and eco_res.get("decision") in ("deny", "continue", "block"):
            print(json.dumps(eco_res, ensure_ascii=False))
            return deny_exit if eco_res.get("decision") in ("deny", "block") else 0

    if cli_args.mode in ("post-tool", "stop"):
        print(json.dumps({"decision": "allow"}))
        return 0

    conv_id = str(input_data.get("conversationId") or "")
    last_user_input = str(input_data.get("lastUserInput") or "")
    transcript_path = str(input_data.get("transcriptPath") or "")
    tool_call = input_data.get("toolCall") or {}
    tool_name = str(tool_call.get("name") or "")
    args = tool_call.get("args") or {}
    if not isinstance(args, dict):
        args = {}

    if is_ephemeral_translator_subagent(conv_id, last_user_input, transcript_path):
        if tool_name == "search_web":
            print(json.dumps({
                "decision": "deny",
                "reason": (
                    "[SUBAGENT SANDBOX VIOLATION — RULE 1 & RULE 16] "
                    "ephemeral_translator subagents are strictly prohibited from calling search_web. "
                    "Translate strictly from the physical 300-DPI facsimile images; mark illegible loci "
                    "with [illegible] or [lacuna] for Phase 2 Argon review."
                ),
            }))
            return deny_exit

        if tool_name in ("write_file", "edit_file"):
            t_path = str(args.get("Path") or args.get("TargetFile") or "").replace("\\", "/").lower()
            if t_path.endswith(".py"):
                print(json.dumps({
                    "decision": "deny",
                    "reason": (
                        "[SUBAGENT SANDBOX VIOLATION — SGC-01A] ephemeral_translator subagents are strictly forbidden "
                        "from creating Python generator scripts (.py). Write Markdown/text deliverables directly to "
                        "Source Text/ and Draft/ using write_file."
                    ),
                }))
                return deny_exit
            allowed_write = (
                "/source text/" in t_path
                or "/draft/" in t_path
                or "/audit_reports/" in t_path
                or "/scratch/" in t_path
                or "/.gemini/antigravity/brain/" in t_path
            )
            if t_path and not allowed_write:
                print(json.dumps({
                    "decision": "deny",
                    "reason": (
                        f"[SUBAGENT SANDBOX VIOLATION] ephemeral_translator subagents may only write to "
                        f"Source Text/, Draft/, or scratch/. Attempted write to '{t_path}' is strictly prohibited."
                    ),
                }))
                return deny_exit

        if tool_name == "run_command":
            cmd_str = str(args.get("CommandLine") or "")
            cmd_low = cmd_str.lower()
            if NETWORK_CMD_RE.search(cmd_str):
                print(json.dumps({
                    "decision": "deny",
                    "reason": (
                        "[SUBAGENT SANDBOX VIOLATION — ZERO EXTERNAL NETWORK LOOKUPS] "
                        "ephemeral_translator subagents are strictly forbidden from executing network/web queries via run_command."
                    ),
                }))
                return deny_exit
            if REGEX_GAMING_CMD_RE.search(cmd_str):
                print(json.dumps({
                    "decision": "deny",
                    "reason": (
                        "[SUBAGENT SANDBOX VIOLATION — VECTOR 5C ORTHOGRAPHIC GAMING] "
                        "Programmatic regex replacement of 'от' -> 'ѿ' is strictly forbidden."
                    ),
                }))
                return deny_exit
            if any(tok in cmd_low for tok in ("governance_gate.py", "run_small_pause_gate.py", "autonomous_orchestrator.py", "git_index.lock")):
                print(json.dumps({
                    "decision": "deny",
                    "reason": (
                        "[SUBAGENT SANDBOX VIOLATION] "
                        "ephemeral_translator subagents are strictly forbidden from executing or modifying engine gate scripts or lock files."
                    ),
                }))
                return deny_exit
            if _matches_sgc06a_external_discovery(cmd_str):
                print(json.dumps({
                    "decision": "deny",
                    "reason": (
                        "[SUBAGENT SANDBOX VIOLATION — SGC-06A BLIND WORKER QUARANTINE] "
                        "ephemeral_translator subagents are strictly forbidden from querying external "
                        "Witness Cube, MuseScore inventory, ecosystem radar, or concordance files."
                    ),
                }))
                return deny_exit

    print(json.dumps({"decision": "allow"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
