# Session Retirement & Archival Handoff Dossier: `v8.0` Runtime Hook Timeout Hardening (`5s -> 15s`), `SessionStart` Mounting, & Parent-Coordinator `SGC-09` Back-Wiring (`Prompt 8.9`)

- **Session ID**: `999ea311-d3da-43e7-8788-6399d1c0c0bc`
- **Upstream Dispatch Session**: `e30b14b6-45e0-4b16-9be0-02367625fdda`
- **Sealed Date**: `2026-11-20`
- **Active Subagents / Background Tasks / Active Sprint Leases**: `0` active subagents, `0` background tasks, `0` active Stage-1A sprint leases (`enforce_pre_invocation_pin: false`)
- **Governance & Test Suite**: `100%` pytest pass (`py -B -m pytest tests/ -v`), `0` active `.py` / `.agents/` / `Audit_Reports/` anti-patterns (`py -B scratch/search_anti_patterns.py`), `0` Gate 1–6 violations and `0` Gate 5 advisories (`python "../scripts/verify_ecosystem_integrity.py" --spoke "Translation"`), and `0` Hub Inbox violations (`py -B "../Typikon Coded/scripts/audit_inbox_handoffs.py"`)
- **Vision Extraction Cohorts Dispatched**: `0` (Monument `#41` `1895_dmitrievsky_vol1` remains vaulted for post-Phase-8 `Prompt 4.12` DR2 extraction)

---

## 1. Summary of Sealed `v8.0` Governance Deliverables

| Component | Target Artifacts | Verified Post-Upgrade State |
| :--- | :--- | :--- |
| **Part (a): Runtime Hook Hardening, `SKILL.md` Alignment & Dual-Layer `SGC-06a` Guard** | `.agents/hooks.json`, `.agents/skills/monument_translation_orchestrator/SKILL.md`, `.agents/scripts/governance_gate.py`, `scripts/audit_transcript_trajectory.py` | `"enabled": true` + Flat `SessionStart` (`--mode session-start`, `timeout: 15`) + `timeout: 15` across `PreInvocation`, `PreToolUse` (Groups 1 & 2), and `Stop` via unquoted relative `.py` paths; `monument_translation_orchestrator/SKILL.md` aligned in-place (`< 4,000 B`) to `Gemini 4 Hydrogen (High)`, `Model="inherit"`, and §10-compliant `onboarding prompt` terminology; `governance_gate.py` (`run_command` block) paired with Vector 11D in `audit_transcript_trajectory.py` (`read_file`/`view_file` & `run_command` trajectory contamination check in `< 5 ms`, `0` 300 DPI JPEG `PreToolUse` latency). |
| **Part (b): Parent-Coordinator `SGC-09` & `spoke_status` Back-Wiring** | `.agents/AGENTS.md` | Updated Preamble (`SGC-01..SGC-09`, `.agents/hooks.json` `timeout: 15`), Rule 13 Post-Flight (`../Typikon Coded/Data/Inbox/spoke_status/translation.json` via `py scripts/sync_spoke_status.py`, retaining same-line `write-locked ../GLOBAL_ECOSYSTEM_STATE.md` guard), and codified **Rule 23 (`SGC-09`)** binding `../Shared_Lexicon/query_witness_cube.py`, full-`EOF` catalog `.md` sidecar reads, `../reports/musescore_master_inventory.json` (read-only OneDrive MuseScore4 `.mscz` inventory), and `../reports/ecosystem_step1_radar.json` strictly to Parent Coordinator verification turns while quarantining Phase 1 `ephemeral_translator` workers (`< 15,500 B`, `0` backslashes). |
| **Part (c): Auto-Wired `M -> S` Synchronizer, Chronicle Seal & Hermetic Tests** | `scripts/sync_spoke_status.py`, `scripts/universal_corpus_extractor.py`, `scripts/autonomous_orchestrator.py`, `scripts/orchestrator_state.py`, `_brain/deliverables_manifest.json`, `../Typikon Coded/Data/Inbox/spoke_status/translation.json`, `CHRONICLE.md`, `tests/test_brain_control_plane.py` | `scripts/sync_spoke_status.py` executes `Step M` (`_brain/deliverables_manifest.json`: `15` entries including `7 / 7 = 100%` of `Audit_Reports/*.md` while preserving pinned `Audit_Reports/` with `0` split-brain `Translation/reports/`) followed by `Step S` (`spoke_status/translation.json`: `40` completed DR1 monuments, `183,087` atomic units, `80,590` `PROPER_HYMN`, `155` attested `POD.T1..8.*` models, `100%` raw-byte `sha256` & `size_bytes` parity), auto-wired into `universal_corpus_extractor.py` (`--emit-event`), `autonomous_orchestrator.py::approve_grand_pause()`, and `orchestrator_state.py::set_epoch_pre_invocation_pin()`. |

---

## 2. Next `Translation` Session Onboarding Prompt (`Prompt 4.12` — Post-Phase-8 Monument `#41` DR2 Sprint)

```text
Orient on and prepare the Phase 0 structural profiling and quota-quantized execution plan for Description of Liturgical Manuscripts Vol. 1: Typika Part 1 (1895_dmitrievsky_vol1, Monument #41, 1,090 physical leaves / 109 cohorts) inside Translation under _brain/EPOCH_PIN.json (gemini-4-hydrogen-high, Model="inherit"). Inspect Liturgical Monuments/codex_registry.json, Audit_Reports/SESSION_HANDOFF_PROMPT_8_9_V8_GOVERNANCE_UPGRADE.md, and at most <= 8 physical bookend leaves across <= 2 batches, design the Waves 41-A (Cohorts 1-15), 41-B (Cohorts 16-60), and 41-C (Cohorts 61-109) execution plan with 3x PIL zoom crops on dense polytonic Greek and Church Slavonic footnotes, author implementation_plan.md (UserFacing: true, RequestFeedback: true) in Turn 1 with zero workspace mutations and zero worker subagents dispatched, and STOP for user approval.
```
