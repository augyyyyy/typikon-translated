# Eye-4 Sovereign Spot-Check Dossier — `2010_lviv_typikon` Seam-1 Track A (`v5.1.0`)

- **Generated (UTC)**: `2026-12-22T04:51:34.446995+00:00`
- **Monument**: `2010_lviv_typikon` (Typikon of the Ukrainian Greek-Catholic Church, Lviv 2010)
- **Remediation Scope**: Full 100% ground-up UKR→ENG re-translation of all 8 Ukrainian-backed files + surgical Glossary patch + Monument-0-scoped `v5.1.0` section-anchored corpus aligner + blocking Gate 9 (`universal_corpus_extractor.py`, `verify_publication_edition.py`)
- **Inbound Advisory Closed**: `TC-TR-2026-12-21-SEAM1-2010-LVIV-UKR-ENG-REMEDIATION`
- **Closure Ledger**: [seam1_trackA_remediation_ledger.json](seam1_trackA_remediation_ledger.json) (`360 / 360` defects closed; `0` unresolved)

---

## 1. Verified Gate 1–9 & Corpus `v5.1.0` Telemetry

| Metric | Pre-Track-A Baseline (`v5.0.0`) | Post-Track-A Verified (`v5.1.0`) | Status |
|---|---|---|---|
| **Line-Level UKR→ENG Defects (`D1`–`D7`)** | `360` (`125 P0`, `139 P1`, `96 P2`; `66` live engine impact) | **`0` unresolved (`360/360` closed)** (`FIXED=270`, `BRACKETED_D6=90`, `OCR_ERRATUM_FIXED=0`) | **PASS** |
| **Native Gemini Vision Spot-Checks** | `9` initial arbitrations | **`17` unique defect-level Vision verifications** (`w1` + `w2` + initial) | **PASS** |
| **Footnote Symmetry (`Final_footnotes.md`)** | `3` dropped, `1` merged, `2` overwrites, `61` live defects | **`788 / 788` bijective parity** (`0` missing, `0` orphans, `0` body footers) + `footnote_id_migration_map.json` | **PASS** |
| **Total Atomic Corpus Units** | `5,829` (`v5.0.0`) | **`5,624`** (`v5.1.0`, engine `mon0_section_anchored_v2`) | **PASS** |
| **Body `UNALIGNED` Units (Cohorts 1–61)** | `1,119 / 5,829` (`19.2%`) | **`0 / 4,702` (`0.0%`)** | **PASS** |
| **Editorial Glossary (Cohort 71)** | Misclassified as `UNALIGNED` | **`134` units tagged `EDITORIAL_GLOSSARY`** | **PASS** |
| **Apparatus Standalone (Cohort 0)** | `785` | **`788` units tagged `APPARATUS_STANDALONE`** | **PASS** |
| **Paired Cyrillic Suspicious Misaligned** | `2,542 / 3,901` (`65.16%`) | **`79 / 4,677` (`1.689%`, Gate 9 `< 2.0%`)** | **PASS** |
| **`S4_ADJACENT_SHIFT_PROOF` Runs (`>= 3`)** | Systemic cascading drift | **`0` (must be `0`)** | **PASS** |
| **SGC-10 Dot-Alias Parity** | — | **`5,624 / 5,624` (`100.0%`, verified=`True`)** | **PASS** |
| **`02l` Ceremonial Index Migration** | `2,477 / 2,484` (`99.72%`) stale | **`2,484 / 2,484` (`100%`)** mapped in `unit_id_migration_map.json` | **PASS** |
| **Terminology & Hygiene Linters** | Mixed legacy / slop / Latinisms | **`0` slop, `0` pronoun violations, `0` forbidden UGCC terms (`Heirmos`/`Tropar`/`Kondak`/`Good Friday`/`Lauds`/`Prokimenon`/`UCC`), `0` `royaldoors` lint hits** | **PASS** |
| **Publication Gates 1–9** | Failed Gate 9 & Footnote/D8a | **ALL QUALITY GATES (1–9) PASSED** | **PASS** |

---

## 2. Eye-4 Spot-Check Excerpts — 5 Live-Engine-Impact Rubrics

1. **`W2A4-02` — Palm Sunday (`без посвяття` → without Post-feast / preserving Litiya)**:
   - `Final_Dolnytsky_part4_triodion.md:L895` — Everything – according to the general rubric of a feast of the Lord with an All-Night Vigil without Post-feast. It has everything proper to itself, and at the Liturgy – Antiphons and Entrance Hymn. However, before the Troparion of Flowery [Sunday] we sing yesterday's Troparion of Lazarus; only after the Great Doxology we sing the Troparion of Lazarus alone.
2. **`W2B4-03` — Pre-Lenten Temple Great Vespers Litiya (`з хвалитних стихир` → from the Praises stichera)**:
   - `Final_Dolnytsky_part5_temple.md:L121` — 2. **At Great Vespers:** At the Litiya we sing the stichera of the *Triodion* from the Praises stichera, then—of the temple; Glory: of the temple, Both now: one of the Praises stichera of the *Triodion*; only on Meatfare and Cheesefare Sundays, since the Theotokion of the *Triodion* is proper, we conclude the Doxastikon with it. Aposticha of Sunday, Glory: of the temple, Both n
3. **`W2B4-06` — Part `5.3b` Oct 28 St. Paraskeva 1901 Metropolitan Decree (preserved Markdown table format)**:
   - `Final_Dolnytsky_part5_temple.md:L491` — * **14** **[4 A+G]** Martyrs Nazarius, Gervasius, Protasius, and Celsus; Ven. Paraskeva[^707] (By decision of the Metropolitan in 1901 – Great Doxology).
4. **`W2B4-04` — Cross-Veneration Print Typo (`Page_0214.jpg`, `[sic]` bracketed)**:
   - `Final_Dolnytsky_part5_temple.md:L237` — **12. Temple of a Saint on Cross-Veneration Sunday [sic; 1899 Dolnytsky reads: Wednesday]**
5. **`W2B4-02` & `W2B4-01` — Temple Leave-taking Vespers (`Page_0209.jpg`, `[sic]` bracketed)**:
   - `Final_Dolnytsky_part5_temple.md:L39` — 2. The feast of a temple saint, even if of lower rank, surpasses even the feast of a saint with an All-Night Vigil, above all in that, when it falls on a Sunday, it includes [sic; 1899 Dolnytsky reads: *виключає* / excludes] at Matins before the Canon the Prokeimenon, the Gospel, and the Sunday sticheron, exactly as a Feast of the Theotokos; likewise, the Gospel sticheron is tr

---

## 3. Eye-4 Spot-Check Excerpts — Wave-1 Pilot & Ordo Celebrationis (`Appendix`)

- **Intro §6.2 (1966 Fasting Norms — `W2A1-01` dative plural restored)**:
  - `Final_Dolnytsky_intro.md:L224` — 2. The rubrics concerning various fasts presented in Fr. Dolnytsky's Typikon are no longer in force today, because in 1966 the Episcopate of the UGCC, under the leadership of Major Archbishop and Cardinal Josyf Slipyj, issued new norms in which it obliged all clergy, monastics, and faithful in conscience to observe the fast, namely: a) on all Fridays of the entire year, with th
- **Part 1 (`W2A1-33` Deacons prohibition & `W2A1-17` Jan 26 `[sic]`)**:
  - `Final_Dolnytsky_part1_structure.md:L318` — The deacons, if there are any, begin to minister from the Prokeimenon, although it is not forbidden for them to minister also from the beginning of Matins and to sing the litanies. At the Prokeimenon they exclaim everything just as at the Prokeimenon of Vespers; they themselves cense, but let them not dare to read the Gospel. The first deacon exclaims: "Let us pray to the Lord"
- **Appendix `§135` (Epiclesis restored — `W2C2-07`)**:
  - `Final_Dolnytsky_appendix.md:L670` — **§135.** The priest recites quietly the prayer "Remembering therefore," and the deacon, crossing his hands, taking the holy Diskos with his right hand and slightly lifting the holy chalice upward with his left, makes the sign of the cross over the eiliton. The priest exclaims: "Thine own of Thine own." Choir: "We praise Thee, we bless Thee."
- **Appendix `§§160–163` (Copy-paste overwrite repaired — `W2C2-12`)**:
  - `Final_Dolnytsky_appendix.md:L857` — **§160.** During the singing of "It is truly meet," the deacons cense the Holy Table from the sides, each from his own side, and from the east, and commemorate the deceased whom they wish.
  - `Final_Dolnytsky_appendix.md:L875` — **§161.** The priest invites the deacons to Holy Communion with the words: "Deacons, approach," and gives Holy Communion to the deacons as prescribed.
- **Footnotes (`Final_footnotes.md` — restored `[^515]`, `[^551]`, `[^734]`, `[^741]`)**:
  - `Final_footnotes.md:L517` — [^515]: Thus in the Moscow Typikon, in accordance with the Greek Typikon; whereas *Tserkovne Oko* and our Pochaiv *Triodion*, on odes that have no Triode, prescribe not only the canon of the saint, but also both canons of the *Octoechos*, just as outside the Forty-Day Fast. "In our Ruthenian lands," it is written in the Pochaiv *Triodion*, "from ancient times it has been establ
  - `Final_footnotes.md:L553` — [^551]: According to the rubric of the *Triodion*, this veneration during the following week takes place only on Monday, Wednesday, and Friday, and only at the 1st Hour. Instead of "Direct my steps," the troparion "Before Thy Cross" is sung.
  - `Final_footnotes.md:L743` — [^741]: *Tserkovne Oko* prescribes for him only on 6, without the [Great] Doxology; our manuscript Typikon, only on 4.

---

## 4. Hub Inbox Publication & SHA-256 Parity

- **Local `2010_lviv_typikon_atomic_corpus.json` SHA-256**: `b37d87567f9b1bc4d10ee6067607d847825ce9d6f72965718fa208123f913e71`
- **Hub Inbox `2010_Lviv_Typikon/2010_lviv_typikon_atomic_corpus.json` SHA-256**: `b37d87567f9b1bc4d10ee6067607d847825ce9d6f72965718fa208123f913e71` (`match=True`)
- **Hub Inbox Event `translation_2010_lviv_typikon.ready.json` SHA-256**: `40d70ee121d5146e2eb77d356b9799e50abb120a7b520674cec07d581e4a57ba`
- **Pre-Rerun Archive Snapshot**: `Liturgical Monuments/2010_lviv_typikon/archive/pre_rerun_20261221_seam1_trackA/` (26 files + `pre_rerun_sha256_manifest.json`)
