---
name: liturgical_epigraphic_auditor
description: Audits Slavonic/Ukrainian liturgical translations against 300 DPI scans via Native Gemini Vision, enforcing structural alignment, SGC-02 parity, leaf conservation, H1/H2 discipline, cinnabar italics, 1:1 footnote bijectivity, and epistemic bibliography provenance.
---

# Liturgical Epigraphic Auditor Skill Guidelines

Use when executing bilingual text alignment, visual page-scan audits against 300 DPI rasters (`Source Text/images/Page_{p:04d}.jpg`), or publication verification across `Source Text/`, `Draft/`, `Cohorts/`, and `Final MD/`.

## 1. Native Gemini Vision & Witness Hierarchy (`Rule 1`, `Rule 3`, `Rule 16`)
* Operate exclusively via **Native Gemini Vision** (`read_file` on 300 DPI scans) and deterministic Python validators; never infer missing entries or fabricate coordinates (`Rule 6`).
* All external third-party LLM/OCR APIs (DeepSeek, OpenAI, Anthropic) are permanently prohibited (`Rule 1`).
* Resolve image paths via relative `pathlib.Path` or monument NTFS junction (`Source Text/images/`).
* Verify each monument against its physical 300 DPI facsimile (`SGC-06`), using `data/dictionaries/source_ink_recension_grid.json` and `py scripts/recension_detector.py --monument <ID>` to document recensional variants in `[^N]`.

## 2. Logical Chunking & Automated Gate Suite (`Rule 2`, `SGC-02`, `PE-HSG-03`)
* Align `Source Text/` and `Cohorts/` by structural keys (`=== LEAF pN ===`, `**[Left/Right Page — Fol. Xr]**`, `#`/`##`, Roman/Arabic numerals), keeping chunks `< 15,000` chars and splitting only at sentence boundaries.
* **Validators** (machine checks carry `verification_tier: "schema_valid"` until `"human_verified"`):
  * `py scripts/structural_audit.py --monument <ID> --cohort <K>` — Monotonic leaf continuity and `SGC-02` density (`>= 50` alnum chars, `>= 10` words, `[0.35, 3.00]` word-ratio).
  * `py scripts/chromatic_rubric_verifier.py` — Red cinnabar rubrics in italics (`*...*`), black ink in Roman.
  * `py ../Shared_Lexicon/lint_vocabulary.py` & `py scripts/hieratic_pronoun_audit.py` — Canonical UGCC terms and 100% Deity pronoun capitalization.
  * `py scripts/reconcile_footnotes.py --text <body.md> --footnotes <fn.txt>` — 1:1 `[^N]` <-> `[^N]:` symmetry.
  * `py scripts/lint_epistemic_bibliography.py --file <fn.txt>` — Audits footnotes for unanchored dogmatism without registered bibliography keys.
  * `py scripts/verify_publication_edition.py --monument <ID>` & `py scripts/audit_transcript_trajectory.py --monument <ID>` — 8-Gate LCPE audit and Vectors 5C/7/11/12 trajectory autopsy.

## 3. Epigraphic Typography & Footnote Placement (`Rule 4`, Mandates 7, 8, 10, 12)
* **`H1 & H2` Only**: Reserve `#` for Part landmarks and `##` for primary day/service headpieces; render sub-services, odes, troparia, and rubrics as inline italics (`*...*`), never `###`/`####`.
* Never attach `[^N]` to `=== LEAF pN ===` or `**[Left/Right Page — Fol. Xr]**` milestones; preserve tables as GFM Markdown, blank leaves as `*(Vacat — Fol. Xv: Unnumbered blank verso)*`, and inline Cyrillic as `(*...*)`.

## 4. On-Demand Reference Playbooks
* [`references/chunking_and_alignment_rules.md`](references/chunking_and_alignment_rules.md) — Structural-key alignment, `SGC-02` parity, `structural_audit.py`, `recension_detector.py`.
* [`references/footnote_bijectivity_and_layout.md`](references/footnote_bijectivity_and_layout.md) — `reconcile_footnotes.py`, `chromatic_rubric_verifier.py`, `lint_epistemic_bibliography.py`, `archival_sigla_normalizer.py`.
* [`references/sgc_potemkin_and_publication_gates.md`](references/sgc_potemkin_and_publication_gates.md) — `PE-HSG-01`..`05`, 8-Gate `verify_publication_edition.py`, 7-shard Spine-v2 corpus consumption.