# Anti-Potemkin Laws (`PE-HSG-01`..`05`) & 8-Gate Publication Verification (`Rule 21`)

## 1. Potemkin Epigraphy & Header-Span Goodhart Gaming (`PE-HSG-01`..`05`)
Nested under `GLOBAL_SYSTEM_RULES.md` §8 (`SGC-01`..`SGC-05`):

| Rule Code | Violation Vector | Enforcement Gate & Mandate |
| :--- | :--- | :--- |
| **`PE-HSG-01`** | **Synthetic Transcription & Hardcoded Prose Builders** | Python scripts must never embed hardcoded multiline liturgical prose, synthetic Slavonic/Greek reconstructions, or programmatic placeholder injections (`[INSERT DIAGRAM/TABLE HERE FROM ORIGINAL PDF]`, `(Translator's Note:...)`). All document templates must reside in external `.md` files under `data/templates/`. Enforced by `../scripts/verify_ecosystem_integrity.py` Gate 3 and `governance_gate.py` (`SGC-01A`). |
| **`PE-HSG-02`** | **Range-Interpolated Leaf Conservation** | Range-spanning headers (`## ... (pp. X-Y)` or `Regex #5` interpolation) are permanently prohibited from satisfying leaf conservation in `scripts/assemble_and_sync_hub.py` or `scripts/structural_audit.py`. Every physical leaf `pN` (`1..Total_Pages`) must possess an explicit individual `=== LEAF pN ===` boundary banner. |
| **`PE-HSG-03`** | **3-Tier `SGC-02` Ground-Truth & Primary-Source Bijection** | Every non-blank leaf block in `Source Text/`, `Draft/`, `Cohorts/`, and `Final/` must satisfy per-leaf character and word density thresholds (`>= 50` alphanumeric characters and `>= 10` words) and `Source Text/` ↔ `Cohorts/` word-ratio parity (`[0.35, 3.00]`), enforced by `scripts/structural_audit.py` and Gate 6 of `scripts/verify_publication_edition.py`. |
| **`PE-HSG-04`** | **Unverified Incipit Expansion** | Translators and scripts are prohibited from replacing printed incipits (`**"God is the Lord"**`, `**"Glory..."**`, *titlo* shorthand) with unverified external full-text maps or silent liturgical interpolations (`Rule 16`). |
| **`PE-HSG-05`** | **Apparatus & Summary Block Isolation** | Leaked `### Notes` headers, inline footnote definitions (`[^N]:`) inside body prose, and pre-written summary blocks or agent internal reasoning notes are prohibited inside canonical publication files and enforced by Gates 1 and 5 of `scripts/verify_publication_edition.py`. |

---

## 2. The 8-Gate Liturgical Canonical Publication Edition (LCPE) Verifier (`scripts/verify_publication_edition.py`)
Run during Phase 2 (`--compile-publication` and `--approve-grand-pause`, or via `py scripts/run_edition_sync.py verify --monument <ID>`):
```powershell
py scripts/verify_publication_edition.py --monument <ID>
```
Automated gate passes carry `verification_tier: "schema_valid"` until human philological sign-off (`"human_verified"`).

| Gate | Name | Verification Checks |
| :-: | :--- | :--- |
| **Gate 1** | **Scaffolding & Cyrillic Leak Audit** | Zero raw `=== LEAF pN ===` banners in compiled `Final MD/` Parts; zero leaked `### Notes` headers; zero `[Page N]` / `[Leaf pN]` / `[Blank leaf]` brackets; zero placeholder tags. |
| **Gate 2** | **Bijective Footnote Parity** | Asserts 100% 1:1 bidirectional symmetry (`[^N]` in `*_complete.md` / Part body ↔ `[^N]:` in apparatus) with monotonic numbering. |
| **Gate 3** | **Interactive TOC & Service Headings** | Verifies Master TOC anchors, Part 0 relative links, and Gate 3B/3C Tone/Weekday Part balance. |
| **Gate 4** | **MTS-1 Vocabulary, Slop, `-eth` & Pronoun Compliance** | Runs `BANNED_PHRASES`, `scripts/lint_liturgical_slop.py` (Gate 1B), and `scripts/hieratic_pronoun_audit.py` across all compiled Part and footnote files. |
| **Gate 5** | **Typography, Language Purity & Apparatus Isolation** | Zero unparenthesized Cyrillic outside `(*...*)`, zero repeated master titles, zero continuation scaffolding headers, and zero leaked footnote definitions in Part bodies. |
| **Gate 6** | **Closed Leaf Conservation & `SGC-02` 3-Tier Bijection** | Asserts $\bigcup_k \mathbf{Leaves}(C_k) \equiv \{1, \dots, N\}$ across `Source Text/` and `Cohorts/`, non-blank leaf density, and word conservation. |
| **Gate 7** | **Hymnographic Normalization & 7-Shard Spine-v2 Atomic Corpus (`7G`)** | Verifies 3-layer `Podoben:` headings, `liturgical_primitives_registry.json`, `*_propers_corpus.json`, `*_podoben_grid.{json,md}`, and `*_atomic_corpus.json` (`v5.0.0`, 7-shard Spine-v2 SGC-02/SGC-06). |
| **Gate 8** | **Process, Hallucination & Trajectory Autopsy (`PHI v3.0`)** | Runs `scripts/audit_transcript_trajectory.py` (Vectors 5C, 7, 11, 12); 0-transcript monuments score `0/35` Pillar II and unresolved `QUEUED_FOR_ARGON` / `QUARANTINED_FOR_ARGON` items fail certification. |

---

## 3. Shared Atomic Liturgical Corpus Integration (`GLOBAL_SYSTEM_RULES.md` §7)
When referencing fixed liturgical prayers or psalmody in `../Shared_Lexicon/atomic_corpus/`, scripts and validators must consume the canonical 7-shard Spine-v2 files (`01_ordinarium_primitives.json`, `02_sticherarion.json`, `03_irmologion.json`, `04_kanonnik.json`, `05_typikon_and_statutes.json`, `06_witness_coordinate_cube_index.json`, `07_scholarly_commentary_and_concordance_index.json`) strictly **read-only** via `../Shared_Lexicon/query_witness_cube.py`, and never write to `Shared_Lexicon/`.
