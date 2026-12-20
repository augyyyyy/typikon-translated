# Translation Spoke Master Rules & Operational Standards

Inherits [GLOBAL_SYSTEM_RULES.md](file:///c:/Users/augus/Documents/Google%20Antigravity/Projects/GLOBAL_SYSTEM_RULES.md): Honesty Protocol, Evidence Gate, UTF-8, Dynamic Paths, **Exclusive Write-Ownership Matrix** (§7 — owner of `Projects/Translation/` with Drive E carve-out to `JPGs/` & `codex_registry.json`), `SGC-01`..`SGC-09`, Runtime Hooks (`.agents/hooks.json`: `SessionStart`, `PreInvocation`, `PreToolUse`, `Stop`, `timeout: 15`), and `SME-01`..`SME-05` (`_brain/EPOCH_PIN.json`). Index: `_brain/REPO_MAP.md`, `reports/CHRONICLE_INDEX.md`.

## Rules & Anti-Patterns (1–13)

- ### 1. Native Gemini Vision Mandate: Use Native Gemini Vision (`read_file` on 300 DPI leaf scans) and sequestered subagents (`invoke_subagent`/`run_workflow`). All third-party LLM/Vision APIs (DeepSeek, OpenAI, Anthropic) are permanently banned/prohibited.
- ### 2. Logical & Semantic Chunking: Split by structural keys (`###`, `I.`, `1.`), align by key (never `zip()`), subdivide `> 15,000` chars only at sentence boundaries.
- ### 3. Master Standard (MTS-1): Enforce `../Shared_Lexicon/MASTER_TRANSLATION_STANDARD.md`: Physical Ink Primacy, 4 Registers, LXX Psalter (MT in `[^N]`), Realia & Chant Models (*Tone 1–8*, *Podoben*), 100% Deity pronoun capitalization, and Father Paul Doxology (ban *"for ever and ever"*).
- ### 4. Footnote Referencing Protocol: Every `[^N]` in Draft/Part files must have a 1:1 `[^N]:` in `*_footnotes.txt` / `Final_footnotes.txt` (never inline).
- ### 5. Path Enforcement Policy: Use relative `pathlib.Path` or `os.environ.get('TRANSLATION_DATA')`; hardcoded absolute paths prohibited.
- ### 6. P01 – Fabricated Narrative: Never claim execution without tool output, byte size, or diff; else state *"I have not verified this claim."*
- ### 7. P03 – Exploratory Drift: Stay strictly within the approved `implementation_plan.md`.
- ### 8. P04 – Bare except: Catch specific exceptions and log explicitly.
- ### 9. P05 – Hardcoded Path: Never hardcode user-home or drive paths in `.py`/docs.
- ### 10. P09 – Missing Encoding: Always pass `encoding="utf-8"` in text I/O.
- ### 11. P12 – State Hallucination: Back file/log claims with recent tool calls.
- ### 12. Pre-Flight Checklist: Pass `EXEC-GATE-01..03` & `CACHE-01..04`, check `_brain/REPO_MAP.md` & target dirs, confirm zero third-party APIs and relative `Path`.
- ### 13. Post-Flight Checklist: Run `git --no-pager diff --stat`, `py -m pytest tests/ -v`, and `python "../scripts/verify_ecosystem_integrity.py" --spoke "Translation"`; publish status via `../Typikon Coded/Data/Inbox/spoke_status/translation.json` (`py scripts/sync_spoke_status.py` / `py scripts/run_edition_sync.py hub-sync`), `pipeline_events/*.ready.json`, and `handoff_note.md` (never write directly to write-locked `../GLOBAL_ECOSYSTEM_STATE.md`, §7).

## Autonomous Orchestration & Epigraphic Governance (14–23)

- ### 14. Pure Gemini 4 Neon Routing & Warm Sub-Batch Workflow: Phase 0 (`Gemini 4 Neon (High)`): `--preflight --monument <ID>` (`<= 8` bookend leaves, `<= 2` batches; `--rotate-jpgs`; Gate 0 `--defer-monument`), lock 8 Engine Defaults & Mandates 1–13, enforce CAPC `90K/15m` cold-`/compact` ban (`compact_handoff.md` rotation), then `--unlock-flash-sprint`. Phase 1 (`Gemini 4 Neon (Medium)` per `_brain/EPOCH_PIN.json`; Pure Gemini 4 Neon routing: deterministic Low / standard Medium / deep High): emit loop via `scripts/emit_monument_workflow.py` (`pipeline()` + `parallel()` 2 warm workers x 5 leaves `<= 80K` peak on `ephemeral_translator` `Model="inherit"` with per-leaf disk checkpointing, 300-leaf/30-cohort brake, `<= 15%` 5h floor); `--prepare-cohort`, `--verify-cohort`, `--status` emit compact JSON `<= 2000 B` to stdout with briefs in `scratch/cohorts/`. Phase 2 (`Gemini 4 Neon (High)`): `--run-argon-audit`, `--compile-publication` (`scripts/run_edition_sync.py`), `--approve-grand-pause`. Pass `--monument <ID>` for sequestered concurrency.
- ### 15. Leaf Conservation & Facsimile Indexing: Execute ascending `1..N` (`default_cohort_size: 10`), `Book Page = PDF Leaf - Offset`, enforcing `U_k Leaves(C_k) == {1..N}`.
- ### 16. Epigraphic Fidelity & Incipits: Never expand printed incipits into unwritten prayers; bracket `[...]` lacunae; cite variants in `[^N]`.
- ### 17. Empirical Discourse & Gate 1B: Dry evidence-backed tone; `scripts/lint_liturgical_slop.py` rejects pseudo-archaisms, `-eth` verbs, AI clichés, and rubrical `"shall"`.
- ### 18. Re-Run vs. Patch Protocol: Patch if intact (`<= 5%`); complete re-run if missing folios/`> 20%` scope (archive to `archive/pre_rerun_YYYYMMDD_HHMMSS/`).
- ### 19. Universal Onboarding Prompts: Generate via `build_phase0_onboarding_prompt()` with zero slash commands inside copy blocks.
- ### 20. Canonical Drive E Asset Vault: Master 300 DPI JPEGs live on Drive E (`<canonical_mirror_dir>/JPGs/`), mapped to `Source Text/images/` via NTFS junction (`mklink /J`); resolve via `.rglob()`.
- ### 21. Potemkin Epigraphy (`PE-HSG-01..05`): Ban hardcoded prose in `.py` builders, range headers in conservation, `[0.35, 3.00]` word-ratio violations (`SGC-02`), unverified incipit expansion, and leaked `### Notes` / inline footnotes; enforce `verify_publication_edition.py` Gates 1–8.
- ### 22. Anti-Pretraining Law (`SGC-06`): Construct internal registries/grids *Tabula Rasa* from physical ink with `>= 1` 5-tuple locus; quarantine external links in `data/byzantine_automela_concordance.json`; zero ghost stubs.
- ### 23. Step-1 Verified-Absence & Discovery Law (`SGC-09` & `SGC-06a`): Parent Coordinator Only (`USER_EXPLICIT` & Phase 0/2) must run `py "../Shared_Lexicon/query_witness_cube.py"` on `06_witness_coordinate_cube_index.json`, read sidecar `EOF` footers, and check `../reports/musescore_master_inventory.json` and `../reports/ecosystem_step1_radar.json` before claiming absence, publishing to `../Typikon Coded/Data/Inbox/spoke_status/translation.json`. **`SGC-06a`**: `ephemeral_translator` workers are strictly forbidden from reading/running Witness Cube, MuseScore inventory, or radar files.

## Progressive-Disclosure Skills (`< 4,000 B`, playbooks in `references/*.md`)
`monument_translation_orchestrator` | `poetic_hymn_translator` | `liturgical_glossary_enforcer` | `liturgical_epigraphic_auditor`
