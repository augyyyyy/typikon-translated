# Translation Spoke Repo Map

Architectural index for `Projects/Translation/`.

## Directories
- `.agents/`: Spoke constitution (`AGENTS.md`), hooks (`hooks.json`), sandbox (`scripts/governance_gate.py`), 4 skills (`skills/*/SKILL.md` + `references/`).
- `_brain/`: `EPOCH_PIN.json`, `REPO_MAP.md`, `deliverables_manifest.json`, `STAGE1A_REGISTER_AND_PROJECTION_POLICY.json`.
- `Liturgical Monuments/`: `codex_registry.json`, `ACTIVE_ORCHESTRATOR_STATE.json`, and per-monument workspaces (`Source Text/`, `Draft/`, `Final/`, `Final MD/`, `Work_Orders/`, `Audit_Reports/`).
- `Audit_Reports/`: Ledgers (`ATOMIC_CORPUS_LEDGER.{json,md}`, `CROSS_MONUMENT_TELEMETRY_LEDGER.{json,md}`, `ARTIFACT_REGISTRY.md`, `41_MONUMENT_ENGINE_PARITY_AND_STRATIFICATION_REPORT.md`, `PRIMARY_WITNESS_DOWNLOAD_QUEUE.md`, `SESSION_HANDOFF_*.md`).
- `reports/`: `CHRONICLE_INDEX.md` and `archive_cold/`.
- `data/`: `epistemic_ledger.jsonl`, `liturgical_primitives_registry.json`, `byzantine_automela_concordance.json`, `dictionaries/`, `templates/`.
- `scripts/` & `tests/`: Pipeline CLIs and hermetic pytest suites.
- `scratch/cohorts/`: Offloaded cohort manifests and per-leaf briefs.

## CLI Entrypoints
- `py scripts/autonomous_orchestrator.py --status|--prepare-cohort|--verify-cohort --monument <ID>`: Single-line compact JSON (`<= 2000 B`) to stdout.
- `py scripts/emit_monument_workflow.py --monument <ID>`: Emits `run_workflow` loop (`pipeline()` + `parallel()` 2 warm workers x 5 leaves `<=80K` peak on `model="inherit"` + 300-leaf brake).
- `py scripts/run_small_pause_gate.py --monument <ID> --cohort <N>` | `py scripts/verify_publication_edition.py --monument <ID>`
- `py scripts/run_edition_sync.py compile|corpus|vault|hub-sync|verify [--monument <ID>] [--dry-run]`: Unified post-extraction CLI (`<= 2000 B` JSON).
- `py scripts/sync_spoke_status.py`: Step M (`_brain/deliverables_manifest.json`) -> Step S (`../Typikon Coded/Data/Inbox/spoke_status/translation.json`).

## Verification
- `py -m pytest tests/test_bookend_model_routing.py tests/test_brain_control_plane.py tests/test_chronicle.py tests/test_linters_and_gates.py tests/test_epigraphic_fidelity_and_state_isolation.py -q --tb=short`
- `py "../scripts/verify_ecosystem_integrity.py" --spoke "Translation"`

## Manifest Deliverables (`_brain/deliverables_manifest.json`)
16 core governance/registry/ledger/handoff artifacts (`codex_registry.json`, `liturgical_primitives_registry.json`, `EPOCH_PIN.json`, `hooks.json`, `AGENTS.md`, `CHRONICLE.md`, `Audit_Reports/` ledgers & 3 `SESSION_HANDOFF_*.md` files) plus `reports/CHRONICLE_INDEX.md`.
