---
name: monument_translation_orchestrator
description: Orchestrates Phase 0/1/2 Pure Gemini 4 Neon Model Routing (Neon High -> Neon Medium 2x5 warm sub-batch -> Neon High), stateless run_workflow leaf concurrency, CAPC 90K/15m handoff rotation, 8 engine defaults, Statutory Mandates 1-13, Drive E extraction, and Hub sync.
---

# Monument Translation Orchestrator Skill Guidelines

Use when onboarding, planning, executing, auditing, pausing, compiling, syncing, or sealing a monument in `Liturgical Monuments/<monument_id>/`.

## 1. 3-Phase Pure Gemini 4 Neon Routing (`Rule 14`: deterministic Low / standard Medium / deep High)
1. **Phase 0 (`PHASE_0_ARGON_PLANNING` on `Gemini 4 Neon (High)`)**:
   - Run `py scripts/autonomous_orchestrator.py --preflight --monument <ID>` (`Audit_Reports/phase0_preflight_brief.json` + `recommended_publication_spec`).
   - **Hard Vision Cap (`<= 8` Leaves / `<= 2` Batches)**: Inspect at most `Page_0001.jpg`–`Page_0005.jpg` and `Page_(N-2).jpg`–`Page_N.jpg`; normalize rotated scans via `--rotate-jpgs`.
   - **Gate 0 Fast-Fail**: On modern excerpts, monographs, or truncated scans, run `--defer-monument --monument <ID> --reason "..."`.
   - **Circuit-Breaker & CAPC Guard**: Cohort 1 is blocked until `implementation_plan.md` is approved, `EXEC-GATE-03` passes (warm `/compact` ONLY when `< 10m` idle at `>= 140K`; at `>= 90K` after `>= 15m` idle, ban cold `/compact` and rotate via `compact_handoff.md`), `_brain/EPOCH_PIN.json` pins `Gemini 4 Neon (Medium)` (`zero_ui_dropdown_switching: true`), and `--unlock-flash-sprint` runs.
2. **Phase 1 (`PHASE_1_FLASH_SPRINT` on `Gemini 4 Neon (Medium)`)**:
   - Emit stateless `run_workflow` loop via `py scripts/emit_monument_workflow.py --monument <ID> --out scratch/run_<ID>.py --json` (`pipeline()` up to SME-05 300-leaf/30-cohort brake, `parallel()` over `2` warm workers x `5` leaves each, `<= 80K` peak context, immediate per-leaf disk checkpointing, `Model="inherit"`, `schema=LEAF_RESULT_SCHEMA`).
   - Run `--verify-cohort --monument <ID>` for 4-part self-healing, max 1 `Model="inherit"` retry, and `argon_review_queue.json` quarantine.
3. **Phase 2 (`PHASE_2_ARGON_DEEP_AUDIT` on `Gemini 4 Neon (High)`)**:
   - At `remaining_pages == 0`, halt at `AWAITING_ARGON_POST_SPRINT_AUDIT`, pass `EXEC-GATE-03`, and audit on `Gemini 4 Neon (High)`.
   - Resolve `QUEUED_FOR_ARGON`/`QUARANTINED_FOR_ARGON` via `--run-argon-audit`, run `--compile-publication` (or `py scripts/run_edition_sync.py compile|corpus|vault|hub-sync|verify`), and on sign-off run `--approve-grand-pause` (syncs Inbox, emits next onboarding prompt, retires chat).

## 2. Zero-Redundancy `/grill-me` & Sequestered Concurrency
* Never re-ask the **8 Engine-Codified Liturgical Defaults** or **Statutory Mandates 1–13** in Phase 0 `/grill-me` unless bookend leaves show a physical anomaly.
* Pass `--monument <ID>` (or `$env:ACTIVE_MONUMENT_ID`) on mutating CLIs; manage leases via `--claim-next-monument`, `--pause-monument`, `--resume-monument`.

## 3. On-Demand Reference Playbooks
* [`references/bookend_routing_and_concurrency.md`](references/bookend_routing_and_concurrency.md) — Phase 0/1/2 `run_workflow` CLIs, 2x5 warm workers, CAPC `90K/15m` guard, self-healing, Grand Pause.
* [`references/house_style_and_work_order_mandates.md`](references/house_style_and_work_order_mandates.md) — 8 `engine_codified_decisions` (`publication_spec_scaffolds.json`) and Statutory Mandates 1–13.
* [`references/drive_e_vault_and_extraction.md`](references/drive_e_vault_and_extraction.md) — Drive E vault tiering, NTFS junctions, `extract_cohort_leaves.py`, `.rglob()`.
* [`references/edition_compilation_and_hub_sync.md`](references/edition_compilation_and_hub_sync.md) — Unified `scripts/run_edition_sync.py`, corpus extraction, PDF/plates, Step M->S sync.
* [`references/rerun_vs_patch_and_autopsy.md`](references/rerun_vs_patch_and_autopsy.md) — Rule 18 Re-Run vs. Patch matrix, pre-rerun archiving, `PA-NNN` autopsy.
