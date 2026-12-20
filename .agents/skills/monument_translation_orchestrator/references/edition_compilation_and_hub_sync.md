# Post-Extraction Edition Compilation, Corpus Extraction & Hub-Sync Playbook

## 1. Unified CLI Wrapper (`scripts/run_edition_sync.py`)
All post-extraction compilation, corpus/Podoben/primitives extraction, Drive E vault verification, Hub Step M->S synchronization, and LCPE verification are consolidated behind `scripts/run_edition_sync.py`:
```powershell
py scripts/run_edition_sync.py compile --monument <ID> [--pdf-input <md>] [--plates] [--dry-run]
py scripts/run_edition_sync.py corpus --monument <ID> [--podoben-grid] [--primitives-registry] [--sync-hub] [--emit-event] [--dry-run]
py scripts/run_edition_sync.py vault --verify-all [--monument <ID>] [--dry-run]
py scripts/run_edition_sync.py hub-sync [--monument <ID> --cohort <N>] [--dry-run]
py scripts/run_edition_sync.py verify --monument <ID> [--all-completed] [--dry-run]
```
Every subcommand supports `--dry-run` and emits a compact single-line JSON receipt (`<= 2,000 B`) to stdout per `_brain/EPOCH_PIN.json` while keeping all underlying `.py` modules 100% import-intact for `autonomous_orchestrator.py` and `pytest`.

---

## 2. Subcommand Module Mapping & Invariants
1. **`compile` (`compile_final_edition.py`, `compile_liturgical_pdf.py`, `build_monument_plates_and_concordance.py`)**:
   - `compile_final_edition.py` strips raw cohort scaffolding (`=== LEAF pN ===`, draft headers), slices canonical Parts `0..K`, validates TOC slug anchors, and writes `Final MD/<monument>_complete.md` + `Final MD/<monument>_footnotes.md` using external templates (`data/templates/`).
   - `compile_liturgical_pdf.py` renders publication-grade Vector PDFs with hierarchical `pypdf` outline bookmarks.
   - `build_monument_plates_and_concordance.py` extracts selective 300 DPI facsimile plates and Stage 2-Beta editorial concordances.
2. **`corpus` (`universal_corpus_extractor.py`, `generate_podoben_grid.py`, `generate_liturgical_primitives_registry.py`, `ucs_span_decoder.py`)**:
   - `universal_corpus_extractor.py` emits `v5.0.0` atomic corpora (`*_atomic_corpus.json` and `*_propers_corpus.json`) with 1:1 `SGC-02` `FOOTNOTE_CRITICAL_APPARATUS` conservation, 3-rank native hierarchy, and `SGC-06b` foil segregation, updating `Audit_Reports/ATOMIC_CORPUS_LEDGER.{json,md}`.
   - `generate_podoben_grid.py` builds bottom-up physical Podoben attestation concordances (`*_podoben_grid.{json,md}`).
   - `generate_liturgical_primitives_registry.py` (supporting `--dry-run` and `--json`) rebuilds `data/liturgical_primitives_registry.json` (`POD.T1..8.*`, 64 Sunday Heirmoi, Psalm Stichoi) with `len(attested_loci) > 0` enforcement.
   - `ucs_span_decoder.py` decodes legacy 8-bit UCS Church Slavonic PDF font spans (`Hirmos-ieUcs`, `Irmologion UCS`, `MPD-EvangelieUCS`) via `data/dictionaries/ucs_dialect_charmaps.json`.
   - `archival_sigla_normalizer.py` normalizes repository archival sigla across apparatus and registry records.
3. **`vault` (`sync_drive_e_asset_mirror.py`)**:
   - Verifies or repairs Drive E master raster mirrors (`Page_0001.jpg..Page_N.jpg`) and NTFS directory junctions.
4. **`hub-sync` (`assemble_and_sync_hub.py`, `sync_spoke_status.py`, `chronicle_manager.py`)**:
   - `assemble_and_sync_hub.py` ingests cohort deliverables and updates `../Typikon Coded/Data/Inbox/<monument>/handoff_note.md`.
   - `sync_spoke_status.py` executes acyclic Step M (`_brain/deliverables_manifest.json`) -> Step S (`../Typikon Coded/Data/Inbox/spoke_status/translation.json`) SHA-256 parity sealing.
   - `chronicle_manager.py` synchronizes lab bench state and milestone commits in `CHRONICLE.md`.
5. **`verify` (`verify_publication_edition.py`)**:
   - Runs the 8-Gate Liturgical Canonical Publication Edition (LCPE) audit (`verification_tier: "schema_valid"`).
