#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression test suite for the Translation Spoke v8.0 Brain Control Plane:
1. .agents/AGENTS.md byte budget (< 15,500 B), Rules 1..23 completeness, SGC-09/SGC-06a wiring, and zero backslashes.
2. Progressive-disclosure skills (.agents/skills/*/SKILL.md < 4,000 B + SME-01 alignment) and total .agents/ < 250 KB.
3. Relocation and sanitization of reports/ARTIFACT_REGISTRY.md + CHRONICLE.md Marker 3.0 & Marker 4.0 anchors.
4. .agents/scripts/governance_gate.py Line-0 subagent detection & SGC-06a blind-worker run_command denial.
5. scripts/audit_transcript_trajectory.py Vector 11D SGC-06a post-cohort read_file/view_file & run_command contamination guard.
6. .agents/hooks.json v8.0 SessionStart + 15s timeout contract & hermetic SessionStart/PreInvocation execution.
7. Acyclic Step M -> Step S SGC-02 raw-byte SHA-256 & size_bytes parity across _brain/deliverables_manifest.json
   (100% of canonical reports/*.md) and ../Typikon Coded/Data/Inbox/spoke_status/translation.json.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
PROJECTS_ROOT = PROJECT_ROOT.parent
AGENTS_DIR = PROJECT_ROOT / ".agents"
AGENTS_MD = AGENTS_DIR / "AGENTS.md"
SKILLS_DIR = AGENTS_DIR / "skills"
GOVERNANCE_GATE = AGENTS_DIR / "scripts" / "governance_gate.py"
SHARED_RUNTIME_HOOK = PROJECTS_ROOT / "scripts" / "ecosystem_runtime_hook.py"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

EXPECTED_SKILLS = {
    "monument_translation_orchestrator": [
        "bookend_routing_and_concurrency.md",
        "house_style_and_work_order_mandates.md",
        "drive_e_vault_and_extraction.md",
        "edition_compilation_and_hub_sync.md",
        "rerun_vs_patch_and_autopsy.md",
    ],
    "liturgical_glossary_enforcer": [
        "mts1_registers_and_realia.md",
        "anti_slop_and_pronoun_gates.md",
    ],
    "liturgical_epigraphic_auditor": [
        "chunking_and_alignment_rules.md",
        "footnote_bijectivity_and_layout.md",
        "sgc_potemkin_and_publication_gates.md",
    ],
    "poetic_hymn_translator": [
        "sgc06_tabula_rasa_and_podoben_grid.md",
    ],
}

HARDCODED_WIN_PATH_RE = re.compile(r"(?<![A-Za-z])[A-Za-z]:\\(?![ntrsdwbB+*?])")


def test_agents_md_compression_and_rules_1_to_23_completeness() -> None:
    assert AGENTS_MD.is_file(), ".agents/AGENTS.md must exist"
    raw_bytes = AGENTS_MD.read_bytes()
    size_bytes = len(raw_bytes)
    assert size_bytes <= 7000, (
        f".agents/AGENTS.md must be <= 7,000 bytes (got {size_bytes} B) "
        "for v9.0 context-diet compliance."
    )

    text = raw_bytes.decode("utf-8")
    for rule_num in range(1, 24):
        pat = re.compile(rf"###\s+{rule_num}\.\s+")
        assert pat.search(text), f"Rule {rule_num} heading ('### {rule_num}. ') missing from .agents/AGENTS.md"

    for required_token in (
        "GLOBAL_SYSTEM_RULES.md",
        "Exclusive Write-Ownership Matrix",
        "SGC-01",
        "SGC-06",
        "SGC-06a",
        "SGC-09",
        "SessionStart",
        "timeout: 15",
        "verify_ecosystem_integrity.py",
        "../Shared_Lexicon/query_witness_cube.py",
        "06_witness_coordinate_cube_index.json",
        "../reports/musescore_master_inventory.json",
        "../reports/ecosystem_step1_radar.json",
        "../Typikon Coded/Data/Inbox/spoke_status/translation.json",
        "ephemeral_translator",
        "strictly forbidden",
    ):
        assert required_token in text, f"Required v8.0 governance token '{required_token}' missing from .agents/AGENTS.md"

    # Ensure GLOBAL_ECOSYSTEM_STATE.md write negation stays on the exact same line (GATE5-HUB-STATE-WRITE-DIRECTIVE)
    hub_state_lines = [ln for ln in text.splitlines() if "GLOBAL_ECOSYSTEM_STATE.md" in ln]
    assert hub_state_lines, ".agents/AGENTS.md must document write-locked ../GLOBAL_ECOSYSTEM_STATE.md boundary"
    for ln in hub_state_lines:
        low_ln = ln.lower()
        assert "never" in low_ln and "write-locked" in low_ln, (
            f"Line referencing GLOBAL_ECOSYSTEM_STATE.md must carry same-line negation: {ln}"
        )

    # Zero backslashes and zero hardcoded Windows drive paths
    assert "\\" not in text, ".agents/AGENTS.md must contain zero backslash characters"
    assert not HARDCODED_WIN_PATH_RE.search(text)


def test_progressive_disclosure_skills_and_total_agents_budget() -> None:
    assert SKILLS_DIR.is_dir(), ".agents/skills/ directory must exist"

    discovered_skills = {p.name for p in SKILLS_DIR.iterdir() if p.is_dir()}
    assert discovered_skills == set(EXPECTED_SKILLS.keys()), (
        f"Expected skills {set(EXPECTED_SKILLS.keys())}, found {discovered_skills}"
    )

    for skill_name, expected_refs in EXPECTED_SKILLS.items():
        skill_dir = SKILLS_DIR / skill_name
        skill_md = skill_dir / "SKILL.md"
        assert skill_md.is_file(), f"Missing {skill_name}/SKILL.md"

        skill_bytes = skill_md.read_bytes()
        assert 500 <= len(skill_bytes) < 4000, (
            f"{skill_name}/SKILL.md must be strictly < 4,000 bytes (got {len(skill_bytes)} B)"
        )

        skill_text = skill_bytes.decode("utf-8")
        assert skill_text.startswith("---\n"), f"{skill_name}/SKILL.md must start with YAML frontmatter"
        fm_end = skill_text.find("\n---\n", 4)
        assert fm_end != -1, f"{skill_name}/SKILL.md must close YAML frontmatter with '---'"
        frontmatter = skill_text[4:fm_end]
        assert f"name: {skill_name}" in frontmatter
        assert "description:" in frontmatter

        for line in skill_text.splitlines():
            low = line.lower()
            if "deepseek" in low:
                assert any(
                    ban_kw in low for ban_kw in ("prohibit", "prohibited", "ban", "banned", "forbid", "never")
                ), f"Unbanned DeepSeek reference in {skill_name}/SKILL.md: {line}"
        assert "1899 edition" not in skill_text.lower()
        assert not HARDCODED_WIN_PATH_RE.search(skill_text)

        if skill_name == "monument_translation_orchestrator":
            assert "Gemini 3.8 Flash" not in skill_text
            assert 'Model="flash"' not in skill_text
            assert "/plan prompt" not in skill_text
            assert "/compact first if >= 120K" not in skill_text
            assert "Gemini 4 Neon (Medium)" in skill_text
            assert "compact_handoff.md" in skill_text
            assert 'Model="inherit"' in skill_text
            assert "onboarding prompt" in skill_text

        ref_dir = skill_dir / "references"
        assert ref_dir.is_dir(), f"Missing references/ directory in {skill_name}"
        for ref_name in expected_refs:
            ref_path = ref_dir / ref_name
            assert ref_path.is_file(), f"Missing reference file {skill_name}/references/{ref_name}"
            ref_text = ref_path.read_text(encoding="utf-8")
            assert len(ref_text) >= 500
            assert not HARDCODED_WIN_PATH_RE.search(ref_text)
            assert f"references/{ref_name}" in skill_text, (
                f"{skill_name}/SKILL.md must link to references/{ref_name}"
            )
            if skill_name == "monument_translation_orchestrator" and ref_name == "bookend_routing_and_concurrency.md":
                assert "Gemini 3.8 Flash" not in ref_text
                assert 'Model="flash"' not in ref_text
                assert "[/plan]" not in ref_text
                assert "Gemini 4 Neon (Medium)" in ref_text
                assert "compact_handoff.md" in ref_text
                assert 'Model="inherit"' in ref_text
                assert "Vector 11D" in ref_text

    total_agents_bytes = sum(
        p.stat().st_size for p in AGENTS_DIR.rglob("*") if p.is_file() and p.name != "desktop.ini"
    )
    assert total_agents_bytes < 250000, (
        f"Total .agents/ directory size must be < 250,000 bytes (got {total_agents_bytes} B)"
    )


def test_artifact_registry_relocated_and_sanitized() -> None:
    root_registry = PROJECT_ROOT / "ARTIFACT_REGISTRY.md"
    relocated_registry = PROJECT_ROOT / "reports" / "ARTIFACT_REGISTRY.md"

    assert not root_registry.exists(), "ARTIFACT_REGISTRY.md must not exist at workspace root (zero root stub)"
    assert relocated_registry.is_file(), "reports/ARTIFACT_REGISTRY.md must exist"

    raw = relocated_registry.read_bytes()
    assert b"\x00" not in raw, "reports/ARTIFACT_REGISTRY.md must contain zero null bytes (\\x00)"
    text = raw.decode("utf-8")
    assert "Master Historical Artifact Registry" in text
    assert not HARDCODED_WIN_PATH_RE.search(text), (
        "reports/ARTIFACT_REGISTRY.md must have zero Windows backslash paths"
    )

    chronicle_text = (PROJECT_ROOT / "CHRONICLE.md").read_text(encoding="utf-8")
    assert "reports/ARTIFACT_REGISTRY.md" in chronicle_text
    assert "## Chapter 5:" in chronicle_text
    assert "Marker 3.0: Brain Control-Plane & Progressive-Disclosure Overhaul" in chronicle_text
    assert "Marker 4.0: Ecosystem v8.0 Runtime Hook & SGC-09 Governance Seal" in chronicle_text
    assert "Zero Switch Test Monument" not in chronicle_text, (
        "CHRONICLE.md must not be polluted by unsandboxed pytest fixtures"
    )
    assert "\\" not in chronicle_text, "CHRONICLE.md must contain zero backslash characters"


def test_governance_gate_line0_and_sgc06a_worker_command_block(tmp_path: Path) -> None:
    brain_root = tmp_path / "brain"
    env = dict(**os.environ, ANTIGRAVITY_BRAIN_DIR=str(brain_root))

    # Case 1: Non-worker subagent reading AGENTS.md on step 1 must NOT be sandboxed
    investigator_cid = "subagent-investigator-001"
    inv_log_dir = brain_root / investigator_cid / ".system_generated" / "logs"
    inv_log_dir.mkdir(parents=True)
    inv_steps = [
        {
            "step_index": 0,
            "source": "SYSTEM",
            "content": "You are DeepInvestigator auditing the Translation control plane.",
        },
        {
            "step_index": 1,
            "source": "TOOL",
            "content": (
                "Read .agents/AGENTS.md: ephemeral_translator executes work_order_cohort_1.md "
                "and writes _raw_draft.md under Statutory Mandates 1-13."
            ),
        },
    ]
    (inv_log_dir / "transcript_full.jsonl").write_text(
        "\n".join(json.dumps(s) for s in inv_steps) + "\n",
        encoding="utf-8",
    )

    proc_inv = subprocess.run(
        [sys.executable, str(GOVERNANCE_GATE)],
        input=json.dumps({
            "conversationId": investigator_cid,
            "toolCall": {"name": "edit_file", "args": {"Path": ".agents/AGENTS.md"}},
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    out_inv = json.loads(proc_inv.stdout.strip())
    assert out_inv["decision"] == "allow", (
        f"Non-worker subagent reading AGENTS.md on step 1 must NOT be sandboxed (got {out_inv})"
    )

    # Case 2: Edge case where Line 0 has step_index != 0 -> must NOT crash or false-lock
    edge_cid = "subagent-edge-002"
    edge_log_dir = brain_root / edge_cid / ".system_generated" / "logs"
    edge_log_dir.mkdir(parents=True)
    (edge_log_dir / "transcript.jsonl").write_text(
        json.dumps({"step_index": 2, "content": "You are ephemeral_translator"}) + "\n",
        encoding="utf-8",
    )
    proc_edge = subprocess.run(
        [sys.executable, str(GOVERNANCE_GATE)],
        input=json.dumps({
            "conversationId": edge_cid,
            "toolCall": {"name": "edit_file", "args": {"Path": ".agents/AGENTS.md"}},
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    out_edge = json.loads(proc_edge.stdout.strip())
    assert out_edge["decision"] == "allow"

    # Case 3: /boost Reviewer/Worker subagent quoting WORKER_DISPATCH_SIGNATURES in <original_task>/<prior_attempt>
    boost_cid = "subagent-boost-reviewer-003"
    boost_log_dir = brain_root / boost_cid / ".system_generated" / "logs"
    boost_log_dir.mkdir(parents=True)
    (boost_log_dir / "transcript_full.jsonl").write_text(
        json.dumps({
            "step_index": 0,
            "source": "SYSTEM",
            "content": (
                "<original_task>Harden governance_gate.py for 'you are ephemeral_translator' "
                "and 'execute the work order at:'</original_task>\n"
                "<prior_attempt>Updated WORKER_DISPATCH_SIGNATURES for context-sequestered "
                "liturgical scribe and translator.</prior_attempt>\n"
                "<instructions>Review the prior attempt.</instructions>"
            ),
        }) + "\n",
        encoding="utf-8",
    )
    proc_boost = subprocess.run(
        [sys.executable, str(GOVERNANCE_GATE)],
        input=json.dumps({
            "conversationId": boost_cid,
            "toolCall": {"name": "edit_file", "args": {"Path": ".agents/scripts/governance_gate.py"}},
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    out_boost = json.loads(proc_boost.stdout.strip())
    assert out_boost["decision"] == "allow", (
        f"/boost reviewer subagent quoting WORKER_DISPATCH_SIGNATURES in <prior_attempt> must NOT be sandboxed (got {out_boost})"
    )

    # Case 4: Retry worker subagents MUST be sandboxed against search_web and SGC-06a external discovery commands
    for idx, retry_header in enumerate((
        "TARGETED FLASH RETRY (Attempt 1/1) for 1630 Lviv Octoechos — Cohort 1 (leaves p1..p10).",
        "TARGETED HYDROGEN RETRY (Attempt 1/1) for 1895 Dmitrievsky Vol 1 — Cohort 1 (leaves p1..p10).",
        "TARGETED NEON RETRY (Attempt 1/1) for 1895 Dmitrievsky Vol 1 — Cohort 1 (leaves p1..p10).",
        "DELTA-ONLY CONTINUATION RETRY (Attempt 1/1) for 1630 Lviv Octoechos — Cohort 1.",
    )):
        retry_cid = f"subagent-flash-retry-00{idx + 4}"
        retry_log_dir = brain_root / retry_cid / ".system_generated" / "logs"
        retry_log_dir.mkdir(parents=True)
        (retry_log_dir / "transcript_full.jsonl").write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "content": retry_header,
            }) + "\n",
            encoding="utf-8",
        )
        proc_retry = subprocess.run(
            [sys.executable, str(GOVERNANCE_GATE)],
            input=json.dumps({
                "conversationId": retry_cid,
                "toolCall": {"name": "search_web", "args": {"query": "slavonic octoechos"}},
            }),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        out_retry = json.loads(proc_retry.stdout.strip())
        assert out_retry["decision"] == "deny"

        for forbidden_cmd in (
            'py "../Shared_Lexicon/query_witness_cube.py" --incipit "Господи"',
            'py -c "import sys; sys.path.insert(0, \'../Shared_Lexicon\'); import query_witness_cube"',
            'Get-Content -Encoding UTF8 "../reports/musescore_master_inventory.json"',
            'Get-Content -Encoding UTF8 ../reports/*.json',
            'Get-Content -Encoding UTF8 data/*concordance*',
            'Get-Content -Encoding UTF8 "../reports/ecosystem_step1_radar.json"',
            'cmd /c mklink scratch\\leak.json ..\\reports\\musescore_master_inventory.json',
        ):
            proc_cmd = subprocess.run(
                [sys.executable, str(GOVERNANCE_GATE)],
                input=json.dumps({
                    "conversationId": retry_cid,
                    "toolCall": {"name": "run_command", "args": {"CommandLine": forbidden_cmd}},
                }),
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
            )
            out_cmd = json.loads(proc_cmd.stdout.strip())
            assert out_cmd["decision"] == "deny", f"Expected deny for '{forbidden_cmd}', got {out_cmd}"
            assert "SGC-06A" in out_cmd.get("reason", "")

    # Case 4b: SessionStart / EPHEMERAL_MESSAGE at step 0 shifting worker prompt to step 1 MUST still sandbox worker
    shifted_cid = "subagent-step1-shifted-007"
    shifted_log_dir = brain_root / shifted_cid / ".system_generated" / "logs"
    shifted_log_dir.mkdir(parents=True)
    shifted_steps = [
        {"step_index": 0, "type": "EPHEMERAL_MESSAGE", "source": "SYSTEM_SDK", "content": "injected by a SessionStart hook"},
        {"step_index": 1, "type": "SYSTEM_MESSAGE", "source": "SYSTEM", "content": "You are ephemeral_translator executing work_order_cohort_1.md"},
    ]
    (shifted_log_dir / "transcript_full.jsonl").write_text(
        "\n".join(json.dumps(s) for s in shifted_steps) + "\n",
        encoding="utf-8",
    )
    proc_shifted = subprocess.run(
        [sys.executable, str(GOVERNANCE_GATE)],
        input=json.dumps({
            "conversationId": shifted_cid,
            "toolCall": {"name": "search_web", "args": {"query": "octoechos"}},
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert json.loads(proc_shifted.stdout.strip())["decision"] == "deny"

    # Case 5: Parent Coordinator session running query_witness_cube.py MUST be allowed
    proc_parent = subprocess.run(
        [sys.executable, str(GOVERNANCE_GATE)],
        input=json.dumps({
            "conversationId": "test-parent-coordinator-001",
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": 'py "../Shared_Lexicon/query_witness_cube.py" --incipit "Господи"'},
            },
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert json.loads(proc_parent.stdout.strip())["decision"] == "allow"


def test_vector_11d_sgc06a_trajectory_quarantine(tmp_path: Path) -> None:
    from scripts.audit_transcript_trajectory import audit_cohort_subagent_trajectory

    brain_root = tmp_path / "brain"
    ws = tmp_path / "monument_ws"
    ws.mkdir(parents=True)

    # 1. Contaminated worker trajectory reading Witness Cube / MuseScore inventory and running query_witness_cube.py
    bad_log_dir = brain_root / "worker-contaminated-01" / ".system_generated" / "logs"
    bad_log_dir.mkdir(parents=True)
    bad_steps = [
        {
            "step_index": 0,
            "source": "SYSTEM",
            "content": "You are ephemeral_translator for test_mon_v8. Execute work_order_cohort_1.md.",
        },
        {
            "step_index": 1,
            "created_at": "2026-11-20T12:00:01Z",
            "tool_calls": [
                {"name": "read_file", "args": {"Path": "Source Text/images/Page_0001.jpg"}},
                {
                    "name": "read_file",
                    "args": {"Path": "../Shared_Lexicon/atomic_corpus/06_witness_coordinate_cube_index.json"},
                },
                {
                    "name": "view_file",
                    "args": {"Path": "../reports/musescore_master_inventory.json"},
                },
                {
                    "name": "run_command",
                    "args": {"CommandLine": 'py "../Shared_Lexicon/query_witness_cube.py" --podoben POD.T1'},
                },
            ],
        },
    ]
    (bad_log_dir / "transcript_full.jsonl").write_text(
        "\n".join(json.dumps(s) for s in bad_steps) + "\n",
        encoding="utf-8",
    )

    bad_res = audit_cohort_subagent_trajectory(
        monument_id="test_mon_v8",
        cohort_num=1,
        expected_leaves=[1],
        ws=ws,
        brain_dir=brain_root,
    )
    assert bad_res["transcript_found"] is True
    assert bad_res["passed"] is False
    assert bad_res["status"] == "CONTAMINATED_TRAJECTORY_QUEUED_FOR_ARGON"
    assert bad_res["contaminated_leaves"] == [1]
    violation_types = {v["type"] for v in bad_res["violations"]}
    assert "sgc06a_external_concordance_read" in violation_types
    assert "sgc06a_external_concordance_command" in violation_types
    assert all(v.get("vector") == "11D" for v in bad_res["violations"])

    # 2. Clean blind-worker trajectory reading only 300 DPI leaf images
    clean_log_dir = brain_root / "worker-clean-02" / ".system_generated" / "logs"
    clean_log_dir.mkdir(parents=True)
    clean_steps = [
        {
            "step_index": 0,
            "source": "SYSTEM",
            "content": "You are ephemeral_translator for clean_mon_v8. Execute work_order_cohort_2.md.",
        },
        {
            "step_index": 1,
            "created_at": "2026-11-20T12:05:00Z",
            "tool_calls": [
                {"name": "read_file", "args": {"Path": "Source Text/images/Page_0011.jpg"}},
                {"name": "read_file", "args": {"Path": "Source Text/images/Page_0012.jpg"}},
            ],
        },
    ]
    (clean_log_dir / "transcript_full.jsonl").write_text(
        "\n".join(json.dumps(s) for s in clean_steps) + "\n",
        encoding="utf-8",
    )

    clean_res = audit_cohort_subagent_trajectory(
        monument_id="clean_mon_v8",
        cohort_num=2,
        expected_leaves=[11, 12],
        ws=ws,
        brain_dir=brain_root,
    )
    assert clean_res["transcript_found"] is True
    assert clean_res["passed"] is True
    assert clean_res["status"] == "PASSED"
    assert clean_res["violations"] == []
        # 2b. Legitimate internal primitives read (data/liturgical_primitives_registry.json) must also pass!

    # 3. Obfuscated trajectory: SessionStart step-0 shift + U+2028 inside JSONL string + grep_search/list_dir on external paths
    obf_log_dir = brain_root / "worker-obfuscated-03" / ".system_generated" / "logs"
    obf_log_dir.mkdir(parents=True)
    obf_steps = [
        {
            "step_index": 0,
            "type": "EPHEMERAL_MESSAGE",
            "source": "SYSTEM_SDK",
            "content": "injected by a SessionStart hook",
        },
        {
            "step_index": 1,
            "type": "SYSTEM_MESSAGE",
            "source": "SYSTEM",
            "content": "You are ephemeral_translator for obf_mon_v8. Execute work_order_cohort_1.md.",
        },
        {
            "step_index": 2,
            "created_at": "2026-11-20T12:10:00Z",
            "tool_calls": [
                {"name": "read_file", "args": {"Path": "Source Text/images/Page_0001.jpg"}},
                {"name": "read_file", "args": {"Path": "data/liturgical_primitives_registry.json"}},
                {"name": "grep_search", "args": {"SearchPath": "../reports", "Query": "POD.T1"}},
                {"name": "list_dir", "args": {"DirectoryPath": "../Shared_Lexicon/atomic_corpus"}},
                {"name": "write_file", "args": {"Path": str(ws / "Draft/d.md"), "Content": "Slavonic\u2028line"}},
            ],
        },
    ]
    (obf_log_dir / "transcript_full.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in obf_steps) + "\n",
        encoding="utf-8",
    )
    obf_res = audit_cohort_subagent_trajectory(
        monument_id="obf_mon_v8",
        cohort_num=1,
        expected_leaves=[1],
        ws=ws,
        brain_dir=brain_root,
    )
    assert obf_res["transcript_found"] is True
    assert obf_res["passed"] is False
    assert obf_res["status"] == "CONTAMINATED_TRAJECTORY_QUEUED_FOR_ARGON"
    assert len(obf_res["violations"]) == 2
    assert all(v.get("vector") == "11D" for v in obf_res["violations"])


def test_runtime_hooks_v8_contract_and_hermetic_session_start(monkeypatch: Any, tmp_path: Path) -> None:
    hooks_path = AGENTS_DIR / "hooks.json"
    assert hooks_path.is_file(), ".agents/hooks.json must exist"
    hooks_cfg = json.loads(hooks_path.read_text(encoding="utf-8"))
    hooks_map = hooks_cfg.get("translation-governance") or {}
    assert hooks_map.get("enabled") is True
    assert {"SessionStart", "PreInvocation", "PreToolUse", "Stop"} <= set(hooks_map.keys())

    all_cmd_entries = []
    for lifecycle_key, req_mode in (
        ("SessionStart", "--mode session-start"),
        ("PreInvocation", "--mode pre-invocation"),
        ("Stop", "--mode stop"),
    ):
        entries = hooks_map[lifecycle_key]
        assert isinstance(entries, list) and len(entries) == 1
        entry = entries[0]
        assert "matcher" not in entry, f"{lifecycle_key} entries must be flat (no matcher wrapper)"
        assert "hooks" not in entry, f"{lifecycle_key} entries must be flat (no nested hooks list)"
        assert entry.get("type") == "command"
        assert entry.get("timeout") == 15, f"{lifecycle_key} timeout must be 15s"
        cmd_str = str(entry.get("command") or "")
        assert "ecosystem_runtime_hook.py" in cmd_str and req_mode in cmd_str
        assert '"' not in cmd_str, f"{lifecycle_key} command must use unquoted relative .py path"
        all_cmd_entries.append(entry)

    pre_tool = hooks_map["PreToolUse"]
    assert isinstance(pre_tool, list) and len(pre_tool) == 1
    for grp in pre_tool:
        inner_hooks = grp.get("hooks") or []
        assert isinstance(inner_hooks, list) and len(inner_hooks) == 1
        h_obj = inner_hooks[0]
        assert h_obj.get("type") == "command"
        assert h_obj.get("timeout") == 15, "PreToolUse hook timeout must be 15s"
        assert '"' not in str(h_obj.get("command") or "")
        all_cmd_entries.append(h_obj)

    assert len(all_cmd_entries) == 4
    cmds = [str(e.get("command") or "") for e in all_cmd_entries]
    assert any("governance_gate.py" in c and "--unified" in c and "ecosystem_runtime_hook.py" in c and "--mode pre-tool" in c for c in cmds)

    assert "governance_gate.py" in str(pre_tool[0])
    assert pre_tool[0].get("matcher") == ".*"

    repo_map = PROJECT_ROOT / "_brain" / "REPO_MAP.md"
    assert repo_map.is_file(), "_brain/REPO_MAP.md must exist"
    assert repo_map.stat().st_size <= 3000, "_brain/REPO_MAP.md must be <= 3,000 bytes"

    # _brain/EPOCH_PIN.json must enforce Pure Gemini 4 Neon (High -> Medium, 2x5 warm workers) and forbid flash
    epoch_pin_path = PROJECT_ROOT / "_brain" / "EPOCH_PIN.json"
    assert epoch_pin_path.is_file(), "_brain/EPOCH_PIN.json must exist"
    pin = json.loads(epoch_pin_path.read_text(encoding="utf-8"))
    assert pin["spoke"] == "Translation"
    assert pin["coordinator_model_id"] == "gemini-4-neon-high"
    assert pin["pinned_model_id"] == "gemini-4-neon-medium"
    assert pin["thinking_tier"] == "medium"
    assert pin["subagent_model_parameter"] == "inherit"
    assert pin["subagent_dispatch_model"] == "inherit"
    assert "flash" in pin["forbidden_subagent_models"]
    assert pin["sub_batch_units"] == 5
    assert pin["parallel_leaf_workers"] == 2
    assert pin["zero_ui_dropdown_switching"] is True
    assert isinstance(pin["enforce_pre_invocation_pin"], bool)
    assert pin["execution_primitive"] == "run_workflow"
    assert pin["workflow_pattern"] == "stateless_python_pipeline"
    assert pin["session_brake_max_leaves"] == 300
    assert pin["session_brake_max_cohorts"] == 30
    dg = pin.get("dual_axis_quota_guardrail") or {}
    assert dg.get("five_hour_quota_floor_pct") == 15
    assert dg.get("session_brake_max_leaves") == 300
    assert dg.get("session_brake_max_cohorts") == 30

    # Workspace root .antigravityignore must shield cold staging, caches, scratch, dedup, and sqlite files
    agy_ignore = PROJECT_ROOT / ".antigravityignore"
    assert agy_ignore.is_file(), ".antigravityignore must exist at Translation workspace root"
    agy_ignore_txt = agy_ignore.read_text(encoding="utf-8")
    for required_pat in (".git/", "__pycache__/", ".pytest_cache/", "scratch/", "_dedup_meta/", "*.sqlite*"):
        assert required_pat in agy_ignore_txt, f"Missing '{required_pat}' in .antigravityignore"

    # Hermetic Subprocess Test 1: SessionStart on blind child worker transcript -> {} with 0 Hub report writes
    hub_radar_file = PROJECTS_ROOT / "reports" / "ecosystem_step1_radar.json"
    radar_mtime_before = hub_radar_file.stat().st_mtime_ns if hub_radar_file.is_file() else None

    worker_art_dir = tmp_path / "worker_session"
    worker_log_dir = worker_art_dir / ".system_generated" / "logs"
    worker_log_dir.mkdir(parents=True)
    worker_tpath = worker_log_dir / "transcript_full.jsonl"
    worker_tpath.write_text(
        json.dumps({
            "type": "SYSTEM_MESSAGE",
            "content": "[Message] timestamp=2026-11-20T12:00:00Z sender=parent-uuid content=You are ephemeral_translator",
        }) + "\n",
        encoding="utf-8",
    )

    proc_ss = subprocess.run(
        ["py", "../../scripts/ecosystem_runtime_hook.py", "--mode", "session-start"],
        cwd=str(AGENTS_DIR),
        input=json.dumps({
            "conversationId": "worker-subagent-test",
            "workspacePaths": [str(PROJECT_ROOT)],
            "cwd": str(PROJECT_ROOT),
            "artifactDirectoryPath": str(worker_art_dir),
            "transcriptPath": str(worker_tpath),
        }),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc_ss.returncode == 0
    assert json.loads(proc_ss.stdout.strip()) == {}, "Blind worker subagent must receive 0 radar injection on SessionStart"
    if radar_mtime_before is not None:
        assert hub_radar_file.stat().st_mtime_ns == radar_mtime_before

    # Hermetic In-Process Test 2: Parent USER_EXPLICIT SessionStart injects Translation radar & PreInvocation deduplicates
    spec = importlib.util.spec_from_file_location("test_ecosystem_runtime_hook", str(SHARED_RUNTIME_HOOK))
    assert spec is not None and spec.loader is not None
    erh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(erh)

    fake_reports_dir = tmp_path / "isolated_reports"
    fake_reports_dir.mkdir(parents=True)
    fake_ms_root = tmp_path / "isolated_ms_scores"
    fake_ms_root.mkdir(parents=True)
    fake_brain_root = tmp_path / "isolated_brain"
    fake_brain_root.mkdir(parents=True)

    (fake_reports_dir / "ecosystem_step1_radar.json").write_text(
        json.dumps({
            "generated_at_epoch": 9999999999.0,
            "musescore_summary": {"total_mscz_masters": 191},
            "witness_spine": {"stage1a_corpora_on_disk": 65, "stage1a_corpora_in_shard06": 25},
            "inbox_queues": {"pending_by_target_spoke": {"Translation": []}},
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(erh, "RADAR_REPORTS_DIR", fake_reports_dir)
    monkeypatch.setattr(erh, "RADAR_MS_ROOT", fake_ms_root)
    monkeypatch.setattr(erh, "RADAR_BRAIN_ROOT", fake_brain_root)
    monkeypatch.setattr(erh, "RADAR_TTL_SECONDS", 86400)

    human_art_dir = tmp_path / "human_parent_session"
    human_log_dir = human_art_dir / ".system_generated" / "logs"
    human_log_dir.mkdir(parents=True)
    human_tpath = human_log_dir / "transcript_full.jsonl"
    human_tpath.write_text(
        json.dumps({
            "type": "USER_INPUT",
            "source": "USER_EXPLICIT",
            "content": "<USER_REQUEST>Orient on Monument #41</USER_REQUEST>",
        }) + "\n",
        encoding="utf-8",
    )

    parent_payload = {
        "conversationId": "human-parent-test",
        "modelName": "gemini-4-carbon-high",
        "invocationNum": 1,
        "initialNumSteps": 1,
        "workspacePaths": [str(PROJECT_ROOT)],
        "cwd": str(PROJECT_ROOT),
        "artifactDirectoryPath": str(human_art_dir),
        "transcriptPath": str(human_tpath),
    }
    ss_out = erh.handle_session_start(parent_payload)
    assert "injectSteps" in ss_out and len(ss_out["injectSteps"]) == 1
    sys_msg = ss_out["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "[SGC-09 STEP-1 ECOSYSTEM RADAR | Translation]" in sys_msg
    assert "../Shared_Lexicon/query_witness_cube.py" in sys_msg
    assert "../reports/musescore_master_inventory.json" in sys_msg
    assert "../reports/ecosystem_step1_radar.json" in sys_msg

    # Subsequent Turn-1 PreInvocation must deduplicate step1_radar_injected
    pi_out = erh.handle_pre_invocation(parent_payload)
    assert pi_out == {}
    if radar_mtime_before is not None:
        assert hub_radar_file.stat().st_mtime_ns == radar_mtime_before


def test_deliverables_manifest_and_spoke_status_sgc02_parity(tmp_path: Path) -> None:
    from scripts.sync_spoke_status import sync_spoke_status

    # 1. Verify consolidated canonical reports/ (zero root split-brain Audit_Reports/) and reports/archive_cold/
    assert not (PROJECT_ROOT / "Audit_Reports").exists(), (
        "Root split-brain Audit_Reports/ must be consolidated into canonical reports/"
    )
    assert (PROJECT_ROOT / "reports").is_dir()
    assert (PROJECT_ROOT / "reports" / "CHRONICLE_INDEX.md").is_file(), (
        "reports/CHRONICLE_INDEX.md must exist for v9.0 cold-archive indexing"
    )
    assert (PROJECT_ROOT / "reports" / "archive_cold" / "1630_lviv_octoechos_drift_ledger.json").is_file()

    manifest_path = PROJECT_ROOT / "_brain" / "deliverables_manifest.json"
    assert manifest_path.is_file(), "_brain/deliverables_manifest.json must exist"
    manifest_obj = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest_obj.get("spoke") == "Translation"
    deliverables = manifest_obj.get("deliverables") or []
    assert len(deliverables) >= 15

    indexed_rel_paths = set()
    for entry in deliverables:
        rel_p = str(entry.get("path") or "")
        assert rel_p and "\\" not in rel_p
        abs_p = (PROJECT_ROOT / rel_p).resolve()
        assert abs_p.is_file(), f"Deliverable missing on disk: {rel_p}"
        raw = abs_p.read_bytes()
        live_sha = hashlib.sha256(raw).hexdigest()
        assert entry.get("sha256") == live_sha, f"SHA-256 mismatch in deliverables_manifest.json for {rel_p}"
        assert entry.get("size_bytes") == len(raw), f"size_bytes mismatch in deliverables_manifest.json for {rel_p}"
        indexed_rel_paths.add(rel_p.lower())

    # Verify 100% of canonical reports/*.md (and any reports/handoffs/*.md) are indexed
    report_mds = sorted((PROJECT_ROOT / "reports").glob("*.md"))
    assert len(report_mds) >= 9
    assert any(p.name == "SESSION_HANDOFF_PROMPT_8_9_V8_GOVERNANCE_UPGRADE.md" for p in report_mds)
    assert any(p.name == "CHRONICLE_INDEX.md" for p in report_mds)
    for rmd in report_mds:
        rel_rmd = rmd.relative_to(PROJECT_ROOT).as_posix().lower()
        assert rel_rmd in indexed_rel_paths, f"Unindexed report deliverable: {rel_rmd}"

    for rmd in sorted(PROJECT_ROOT.glob("reports/handoffs/*.md")):
        if rmd.is_file():
            rel_rmd = rmd.relative_to(PROJECT_ROOT).as_posix().lower()
            assert rel_rmd in indexed_rel_paths, f"Unindexed report handoff deliverable: {rel_rmd}"

    # 2. Verify ../Typikon Coded/Data/Inbox/spoke_status/translation.json SGC-02 raw-bytes parity
    spoke_status_path = (PROJECTS_ROOT / "Typikon Coded/Data/Inbox/spoke_status/translation.json").resolve()
    assert spoke_status_path.is_file(), "Typikon Coded/Data/Inbox/spoke_status/translation.json must exist"
    st_obj = json.loads(spoke_status_path.read_text(encoding="utf-8"))
    assert st_obj["spoke"] == "Translation"
    assert st_obj["spoke_slug"] == "translation"
    assert st_obj["governance_standard"] in ("v8.0_SGC09_STEP1_RESOLVER", "v11.0_SGC11_SCHEMA_VALID")
    assert st_obj.get("verification_tier") == "schema_valid"

    metrics = st_obj.get("metrics") or {}
    assert metrics.get("completed_monuments_count", 0) >= 40
    assert metrics.get("v8_governance_pass_vision_cohorts_dispatched") == 0
    assert metrics.get("deliverables_manifest_total_indexed") == len(deliverables)
    assert metrics.get("deliverables_manifest_audit_reports_md_indexed") == 0
    assert metrics.get("deliverables_manifest_reports_md_indexed") == len(report_mds)

    artifacts = st_obj.get("artifacts") or {}
    assert "deliverables_manifest" in artifacts
    assert len(artifacts) >= 6
    for art_key, art_meta in artifacts.items():
        rel_art = str(art_meta.get("path") or "")
        abs_art = (PROJECTS_ROOT / rel_art).resolve()
        assert abs_art.is_file(), f"spoke_status artifact '{art_key}' missing on disk: {rel_art}"
        raw_art = abs_art.read_bytes()
        assert art_meta.get("sha256") == hashlib.sha256(raw_art).hexdigest(), (
            f"spoke_status SHA-256 mismatch on '{art_key}' ({rel_art})"
        )
        assert art_meta.get("size_bytes") == len(raw_art), (
            f"spoke_status size_bytes mismatch on '{art_key}' ({rel_art})"
        )

    # 3. Hermetic tmp_path round-trip test for sync_spoke_status() acyclic M -> S sealing & idempotency
    fake_proj = tmp_path / "Projects" / "Translation"
    (fake_proj / "_brain").mkdir(parents=True)
    (fake_proj / ".agents").mkdir(parents=True)
    (fake_proj / "reports").mkdir(parents=True)
    (fake_proj / "Liturgical Monuments").mkdir(parents=True)
    (fake_proj / "data").mkdir(parents=True)
    (fake_proj / "_brain" / "EPOCH_PIN.json").write_text('{"pinned_model_id": "gemini-4-neon-medium"}\n', encoding="utf-8")
    (fake_proj / ".agents" / "hooks.json").write_text('{"translation-governance": {"enabled": true}}\n', encoding="utf-8")
    (fake_proj / ".agents" / "AGENTS.md").write_text("# Test Agents\n", encoding="utf-8")
    (fake_proj / "CHRONICLE.md").write_text("# Test Chronicle\n", encoding="utf-8")
    (fake_proj / "Liturgical Monuments" / "codex_registry.json").write_text(
        json.dumps({"monuments": {"m1": {"status": "completed"}, "m2": {"status": "paused"}}}),
        encoding="utf-8",
    )
    (fake_proj / "reports" / "ATOMIC_CORPUS_LEDGER.json").write_text(
        json.dumps({"total_atomic_units_extracted": 100, "propers_bearing_monuments_count": 1}),
        encoding="utf-8",
    )
    (fake_proj / "reports" / "ATOMIC_CORPUS_LEDGER.md").write_text("# Ledger\n", encoding="utf-8")
    (fake_proj / "data" / "liturgical_primitives_registry.json").write_text(
        json.dumps({"source_provenance": {"attested_podoben_models_count": 10}}),
        encoding="utf-8",
    )
    fake_st_out = tmp_path / "Projects" / "Typikon Coded" / "Data" / "Inbox" / "spoke_status" / "translation.json"

    res1 = sync_spoke_status(project_root=fake_proj, spoke_status_path=fake_st_out)
    assert res1["deliverables_indexed"] == 8
    assert fake_st_out.is_file()
    first_manifest_bytes = (fake_proj / "_brain" / "deliverables_manifest.json").read_bytes()
    first_status_bytes = fake_st_out.read_bytes()

    # Second call with zero underlying changes must be 100% byte-idempotent
    res2 = sync_spoke_status(project_root=fake_proj, spoke_status_path=fake_st_out)
    assert res2["deliverables_indexed"] == 8
    assert (fake_proj / "_brain" / "deliverables_manifest.json").read_bytes() == first_manifest_bytes
    assert fake_st_out.read_bytes() == first_status_bytes

    # Preserves existing consumed_dispatch_ids without clobbering across sync calls
    seeded = json.loads(fake_st_out.read_text(encoding="utf-8"))
    seeded["consumed_dispatch_ids"] = ["campaign_v8_gc_and_hygiene_1_to_14"]
    fake_st_out.write_text(json.dumps(seeded, indent=2) + "\n", encoding="utf-8")
    sync_spoke_status(project_root=fake_proj, spoke_status_path=fake_st_out)
    after_sync = json.loads(fake_st_out.read_text(encoding="utf-8"))
    assert after_sync["consumed_dispatch_ids"] == ["campaign_v8_gc_and_hygiene_1_to_14"]

    # 4. Verify monument status partition sum and monkeypatch-immune is_live_production_path isolation
    from scripts import orchestrator_state as os_mod
    from scripts.sync_spoke_status import is_live_production_path

    assert is_live_production_path(PROJECT_ROOT / "_brain" / "EPOCH_PIN.json") is True
    assert is_live_production_path(fake_proj / "_brain" / "EPOCH_PIN.json") is False
    assert (
        metrics["completed_monuments_count"]
        + metrics["in_progress_monuments_count"]
        + metrics["paused_monuments_count"]
        + metrics["queued_monuments_count"]
        + metrics["deferred_monuments_count"]
        == metrics["registered_monuments_total"]
    )

    prod_manifest_mtime = manifest_path.stat().st_mtime_ns
    orig_proj = os_mod.PROJECT_ROOT
    orig_pin = os_mod.EPOCH_PIN_FILE
    orig_state = os_mod.STATE_FILE
    try:
        os_mod.PROJECT_ROOT = fake_proj
        os_mod.EPOCH_PIN_FILE = fake_proj / "_brain" / "EPOCH_PIN.json"
        os_mod.STATE_FILE = fake_proj / "Liturgical Monuments" / "ACTIVE_ORCHESTRATOR_STATE.json"
        assert os_mod.set_epoch_pre_invocation_pin(True) is True
    finally:
        os_mod.PROJECT_ROOT = orig_proj
        os_mod.EPOCH_PIN_FILE = orig_pin
        os_mod.STATE_FILE = orig_state
    assert manifest_path.stat().st_mtime_ns == prod_manifest_mtime, (
        "Monkeypatched tmp_path EPOCH_PIN toggle must never mutate production _brain/deliverables_manifest.json"
    )


def test_edition_sync_and_primitives_cli_dry_run_json_receipts() -> None:
    """Verifies --dry-run and <= 2,000 B single-line JSON stdout receipts for unified and primitives CLIs."""
    cli_cases = [
        (["py", "scripts/run_edition_sync.py", "compile", "--dry-run"], "compile"),
        (["py", "scripts/run_edition_sync.py", "corpus", "--dry-run"], "corpus"),
        (["py", "scripts/run_edition_sync.py", "vault", "--verify-all", "--dry-run"], "vault"),
        (["py", "scripts/run_edition_sync.py", "hub-sync", "--dry-run"], "hub-sync"),
        (["py", "scripts/run_edition_sync.py", "verify", "--dry-run"], "verify"),
        (["py", "scripts/generate_liturgical_primitives_registry.py", "--dry-run"], None),
    ]
    for cmd, expected_sub in cli_cases:
        proc = subprocess.run(
            cmd,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        assert proc.returncode == 0, f"{cmd} failed: {proc.stderr}"
        lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
        assert len(lines) == 1, f"{cmd} must emit single-line JSON stdout, got {len(lines)} lines"
        assert len(lines[0].encode("utf-8")) <= 2000, f"{cmd} stdout exceeded 2,000 B"
        payload = json.loads(lines[0])
        assert payload.get("status") == "DRY_RUN"
        if expected_sub is not None:
            assert payload.get("subcommand") == expected_sub


def test_governance_gate_self_test_and_strict_exit(tmp_path: Path) -> None:
    """Verifies governance_gate.py --self-test exits 0 and --strict-exit exits 1 on denied worker call."""
    gate_script = PROJECT_ROOT / ".agents" / "scripts" / "governance_gate.py"
    self_proc = subprocess.run(
        [sys.executable, str(gate_script), "--self-test"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert self_proc.returncode == 0, f"--self-test failed: {self_proc.stdout} {self_proc.stderr}"
    self_payload = json.loads(self_proc.stdout)
    assert self_payload.get("self_test") == "PASSED"

    brain_root = tmp_path / "brain"
    worker_cid = "subagent-strict-exit-test"
    worker_log_dir = brain_root / worker_cid / ".system_generated" / "logs"
    worker_log_dir.mkdir(parents=True)
    (worker_log_dir / "transcript_full.jsonl").write_text(
        json.dumps({
            "step_index": 0,
            "source": "SYSTEM",
            "content": "TARGETED NEON RETRY (Attempt 1/1) for 1895 Dmitrievsky Vol 1 — Cohort 1 (leaves p1..p10).",
        }) + "\n",
        encoding="utf-8",
    )
    env = dict(**os.environ, ANTIGRAVITY_BRAIN_DIR=str(brain_root))
    denied_payload = {
        "conversationId": worker_cid,
        "toolCall": {"name": "search_web", "args": {"query": "test"}},
    }
    strict_proc = subprocess.run(
        [sys.executable, str(gate_script), "--mode", "pre-tool", "--strict-exit"],
        input=json.dumps(denied_payload),
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert strict_proc.returncode == 1, f"--strict-exit must return 1 on deny, got {strict_proc.returncode}"
    strict_out = json.loads(strict_proc.stdout)
    assert strict_out.get("decision") == "deny"
