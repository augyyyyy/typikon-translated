---
name: monument_translation_orchestrator
description: Orchestrates Phase 0/1/2 Bookend Hybrid Model Routing (Carbon/Argon -> Hydrogen -> Carbon/Argon), stateless run_workflow leaf concurrency, 8 engine-codified house-style defaults, Statutory Mandates 1-13, Drive E vault extraction, and Re-Run vs. Patch decisions.
---

# Monument Translation Orchestrator Skill Guidelines

Use this skill whenever onboarding, planning, executing, auditing, pausing, resuming, or sealing a liturgical monument in `Liturgical Monuments/<monument_id>/`.

## 1. 3-Phase Bookend Hybrid Model Routing (`Rule 14`)
1. **Phase 0 (`PHASE_0_ARGON_PLANNING` on `Gemini 4 Carbon / Argon (High)`)**:
   - Run `py scripts/autonomous_orchestrator.py --preflight --monument <ID>` to generate `Audit_Reports/phase0_preflight_brief.json` and `recommended_publication_spec`.
   - **Hard Vision Cap (`<= 8` Leaves / `<= 2` Batches)**: Inspect at most Batch 1 (`Page_0001.jpg`–`Page_0005.jpg`) and Batch 2 (`Page_(N-2).jpg`–`Page_N.jpg`); normalize rotated scans via `--rotate-jpgs`.
   - **Gate 0 Fast-Fail**: On modern excerpts, monographs, or truncated scans, run `--defer-monument --monument <ID> --reason "..."`.
   - **Circuit-Breaker**: Cohort 1 dispatch is blocked until `implementation_plan.md` is approved, `EXEC-GATE-03` `Model & Cache Gate` passes (`/compact` first if `>= 120K` tokens), UI is pinned per `_brain/EPOCH_PIN.json` (`Gemini 4 Hydrogen (High)`), and `--unlock-flash-sprint` runs.
2. **Phase 1 (`PHASE_1_FLASH_SPRINT` on `Gemini 4 Hydrogen (High)`)**:
   - Emit stateless `run_workflow` loop via `py scripts/emit_monument_workflow.py --monument <ID> --out scratch/run_<ID>.py --json` (`pipeline()` up to SME-05 300-leaf/30-cohort brake, `parallel()` over 10 single-leaf `ephemeral_translator` workers with `Model="inherit"` and `schema=LEAF_RESULT_SCHEMA`).
   - Run `--verify-cohort --monument <ID>` for 4-part deterministic self-healing, max 1 `Model="inherit"` retry, and `argon_review_queue.json` quarantine.
3. **Phase 2 (`PHASE_2_ARGON_DEEP_AUDIT` on `Gemini 4 Carbon / Argon (High)`)**:
   - At `remaining_pages == 0`, halt at `AWAITING_ARGON_POST_SPRINT_AUDIT`, pass `EXEC-GATE-03` `Model & Cache Gate`, and switch UI to `Carbon / Argon (High)`.
   - Resolve 100% of `QUEUED_FOR_ARGON`/`QUARANTINED_FOR_ARGON` via `--run-argon-audit`, run `--compile-publication` (8-Gate `verify_publication_edition.py`, `verification_tier: "schema_valid"`), and on human sign-off run `--approve-grand-pause` (syncs Inbox, emits next onboarding prompt, retires chat).

## 2. Zero-Redundancy `/grill-me` & Sequestered Concurrency
* Never re-ask the **8 Engine-Codified Liturgical Defaults** or **Statutory Mandates 1–13** during Phase 0 `/grill-me`; only ask questions if the 8 bookend leaves expose a genuine physical anomaly.
* Pass `--monument <ID>` (or `$env:ACTIVE_MONUMENT_ID`) on mutating CLI calls; manage leases via `--claim-next-monument`, `--pause-monument`, and `--resume-monument`.

## 3. On-Demand Reference Playbooks
* [`references/bookend_routing_and_concurrency.md`](references/bookend_routing_and_concurrency.md) — Phase 0/1/2 `run_workflow` CLI commands, `argon_review_queue.json`, self-healing, Grand Pause sealing, and cross-process locking.
* [`references/house_style_and_work_order_mandates.md`](references/house_style_and_work_order_mandates.md) — All 8 `engine_codified_decisions` (`publication_spec_scaffolds.json`) and Statutory Mandates 1–13 (`work_order_template.md`).
* [`references/drive_e_vault_and_extraction.md`](references/drive_e_vault_and_extraction.md) — Drive E vault tiering, NTFS junctions, `extract_cohort_leaves.py`, and `.rglob()` law.
* [`references/rerun_vs_patch_and_autopsy.md`](references/rerun_vs_patch_and_autopsy.md) — Rule 18 Re-Run vs. Patch matrix, pre-rerun archiving, and `PA-NNN` autopsy generation.
