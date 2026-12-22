# Universal Atomic Liturgical Corpus Ledger (Propers + Non-Propers + Apparatus)

- **Generated At**: `2026-12-22T14:55:25.617772+00:00`
- **Corpus Schema**: `5.1.0`
- **Total Monuments Extracted**: `40` (`37` v5.1.0, `3` v5.0.0)
- **Total Atomic Units Extracted**: `216,632`

## Global Distribution by 6 Atomic Unit Classes

| Unit Class | Total Atomic Units | Target `Shared_Lexicon` Shard(s) |
| :--- | :---: | :--- |
| **`PROPER_HYMN`** | `79,218` | `02_sticherarion.json`, `03_irmologion.json`, `04_kanonnik.json` |
| **`SACERDOTAL_PRAYER`** | `801` | `01_ordinarium_primitives.json` |
| **`LITANY_OR_DIALOGUE`** | `3,474` | `01_ordinarium_primitives.json` |
| **`FIXED_ORDINARY_OR_LECTION`** | `17,857` | `01_ordinarium_primitives.json` |
| **`RUBRIC_OR_STATUTE`** | `74,361` | `01_ordinarium_primitives.json`, `05_typikon_and_statutes.json`, `07_scholarly_...` |
| **`FOOTNOTE_CRITICAL_APPARATUS`** | `40,921` | `07_scholarly_commentary_and_concordance_index.json` |

## Global Distribution by `Shared_Lexicon` 6-Shard Routing

| Target Shard | Domain | Total Atomic Units |
| :--- | :--- | :---: |
| `01_ordinarium_primitives.json` | `ORDINARIUM_PRIMITIVES` | `69,928` |
| `02_sticherarion.json` | `STICHERARION` | `32,091` |
| `03_irmologion.json` | `IRMOLOGION` | `656` |
| `04_kanonnik.json` | `KANONNIK` | `46,471` |
| `05_typikon_and_statutes.json` | `STATUTES_AND_LEXICA` | `20,876` |
| `07_scholarly_commentary_and_concordance_index.json` | `SCHOLARLY_COMMENTARY_AND_APPARATUS` | `46,610` |

## Per-Monument Atomic Decomposition

| Monument ID | Schema | Type | Rank/Foil | Leaves | Stitched | Total Units | `PROPER_HYMN` | `SACERDOTAL` | `LITANY` | `ORDINARY` | `RUBRIC` | `FOOTNOTES` |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `2010_lviv_typikon` | `5.1.0` | `typikon` | `R2` | 8 | 0 | **5,624** | 0 | 1 | 58 | 3 | 4,774 | 788 |
| `1891_lviv_synod` | `5.1.0` | `juridical_synodal` | `R2` | 278 | 0 | **2,509** | 0 | 0 | 10 | 0 | 2,221 | 278 |
| `1899_dolnytsky_typikon` | `5.1.0` | `typikon` | `R2` | 578 | 144 | **4,991** | 0 | 2 | 30 | 7 | 4,207 | 745 |
| `1901_mikita_typikon` | `5.0.0` | `typikon` | `R2` | 307 | 135 | **2,262** | 0 | 0 | 12 | 67 | 1,837 | 346 |
| `1852_doskovsky_typikon` | `5.1.0` | `typikon` | `R2` | 141 | 0 | **2,765** | 0 | 0 | 85 | 15 | 2,363 | 302 |
| `1888_violakis_typikon` | `5.1.0` | `typikon` | `FOIL` | 1128 | 1 | **5,904** | 0 | 2 | 57 | 314 | 4,811 | 720 |
| `1910_skaballanovich_typikon` | `5.0.0` | `lexicon_scholarly` | `FOIL` | 950 | 629 | **8,523** | 0 | 0 | 12 | 24 | 5,653 | 2,834 |
| `1630_lviv_octoechos` | `5.1.0` | `octoechos` | `R1` | 267 | 92 | **9,429** | 4,699 | 0 | 0 | 224 | 4,155 | 351 |
| `1629_kyiv_octoechos` | `5.1.0` | `octoechos` | `R1` | 295 | 147 | **3,157** | 2,059 | 0 | 0 | 180 | 619 | 299 |
| `1905_lviv_nativity_theophany` | `5.1.0` | `anthologion` | `R2` | 294 | 71 | **3,932** | 633 | 9 | 191 | 945 | 1,059 | 1,095 |
| `1906_lviv_triodion_lenten` | `5.1.0` | `lenten_triodion` | `R2` | 532 | 56 | **10,436** | 4,085 | 0 | 137 | 1,314 | 3,415 | 1,485 |
| `1907_lviv_pentecostarion` | `5.1.0` | `pentecostarion` | `R2` | 668 | 65 | **13,547** | 4,257 | 18 | 221 | 1,947 | 4,098 | 3,006 |
| `1642_lviv_slozka_pentecostarion` | `5.1.0` | `pentecostarion` | `R1` | 439 | 180 | **9,207** | 3,997 | 11 | 211 | 1,231 | 2,691 | 1,066 |
| `1640_kyiv_triodion` | `5.1.0` | `lenten_triodion` | `R1` | 891 | 302 | **12,262** | 4,145 | 1 | 76 | 1,558 | 3,113 | 3,369 |
| `1895_lviv_octoechos` | `5.1.0` | `octoechos` | `R2` | 1029 | 384 | **13,920** | 9,260 | 3 | 41 | 1,532 | 3,084 | 0 |
| `1491_krakow_fiol_horologion` | `5.1.0` | `horologion` | `R1` | 565 | 332 | **4,719** | 746 | 9 | 65 | 781 | 1,753 | 1,365 |
| `1491_krakow_fiol_octoechos` | `5.1.0` | `octoechos` | `R1` | 345 | 248 | **2,965** | 2,031 | 3 | 10 | 101 | 437 | 383 |
| `1600s_prykarpattia_ms_octoechos` | `5.1.0` | `octoechos` | `R1` | 222 | 1 | **3,551** | 2,237 | 0 | 0 | 280 | 798 | 236 |
| `1604_striatyn_balaban_liturgikon` | `5.1.0` | `euchologion_liturgikon` | `R1` | 293 | 34 | **3,427** | 12 | 228 | 1,127 | 18 | 1,091 | 951 |
| `1606_striatyn_balaban_trebnyk` | `5.0.0` | `trebnyk_euchologion` | `R1` | 1295 | 477 | **9,224** | 647 | 493 | 933 | 494 | 2,293 | 4,364 |
| `1773_pochaiv_general_menaion` | `5.1.0` | `anthologion` | `R2` | 152 | 53 | **4,210** | 1,822 | 0 | 0 | 364 | 1,116 | 908 |
| `1738_univ_festal_offices` | `5.1.0` | `anthologion` | `R2` | 23 | 4 | **542** | 244 | 0 | 0 | 122 | 145 | 31 |
| `1741_pochaiv_festal_offices` | `5.1.0` | `anthologion` | `R2` | 30 | 0 | **656** | 257 | 0 | 0 | 117 | 229 | 53 |
| `1757_pochaiv_festal_offices` | `5.1.0` | `anthologion` | `R2` | 22 | 11 | **606** | 254 | 0 | 0 | 87 | 191 | 74 |
| `1763_kyiv_caves_fathers_services` | `5.1.0` | `anthologion` | `R3` | 135 | 2 | **4,034** | 1,715 | 0 | 0 | 665 | 923 | 731 |
| `1785_kyiv_caves_fathers_services` | `5.1.0` | `anthologion` | `R3` | 157 | 0 | **5,024** | 2,253 | 0 | 0 | 747 | 1,207 | 817 |
| `1716_kyiv_marian_canons_octoechos` | `5.1.0` | `octoechos` | `R1` | 245 | 66 | **4,210** | 2,410 | 8 | 40 | 788 | 520 | 444 |
| `1617_kyiv_kopystensky_horologion` | `5.1.0` | `horologion` | `R1` | 211 | 18 | **3,050** | 540 | 8 | 75 | 591 | 1,291 | 545 |
| `1761_pochaiv_minea_01_sep` | `5.1.0` | `anthologion` | `R2` | 365 | 220 | **6,662** | 2,844 | 0 | 1 | 399 | 1,123 | 2,295 |
| `1761_pochaiv_minea_02_oct` | `5.1.0` | `anthologion` | `R2` | 343 | 181 | **5,507** | 2,847 | 0 | 0 | 273 | 1,102 | 1,285 |
| `1761_pochaiv_minea_03_nov` | `5.1.0` | `anthologion` | `R2` | 371 | 167 | **6,158** | 3,312 | 0 | 0 | 323 | 1,285 | 1,238 |
| `1761_pochaiv_minea_04_dec` | `5.1.0` | `anthologion` | `R2` | 448 | 237 | **6,500** | 2,849 | 0 | 0 | 413 | 2,306 | 932 |
| `1761_pochaiv_minea_05_jan` | `5.1.0` | `anthologion` | `R2` | 450 | 199 | **8,706** | 3,487 | 2 | 44 | 558 | 1,578 | 3,037 |
| `1761_pochaiv_minea_06_feb` | `5.1.0` | `anthologion` | `R2` | 277 | 149 | **3,906** | 2,049 | 0 | 0 | 175 | 1,143 | 539 |
| `1761_pochaiv_minea_07_mar` | `5.1.0` | `anthologion` | `R2` | 230 | 121 | **3,027** | 1,597 | 0 | 0 | 88 | 864 | 478 |
| `1761_pochaiv_minea_08_apr` | `5.1.0` | `anthologion` | `R2` | 222 | 132 | **3,034** | 1,783 | 0 | 0 | 118 | 891 | 242 |
| `1761_pochaiv_minea_09_may` | `5.1.0` | `anthologion` | `R2` | 236 | 150 | **3,163** | 2,015 | 0 | 0 | 217 | 500 | 431 |
| `1761_pochaiv_minea_10_jun` | `5.1.0` | `anthologion` | `R2` | 269 | 151 | **4,612** | 2,129 | 0 | 0 | 214 | 1,153 | 1,116 |
| `1761_pochaiv_minea_11_jul` | `5.1.0` | `anthologion` | `R2` | 339 | 174 | **4,963** | 2,981 | 0 | 0 | 265 | 1,019 | 698 |
| `1761_pochaiv_minea_12_aug` | `5.1.0` | `anthologion` | `R2` | 347 | 157 | **5,708** | 3,022 | 3 | 38 | 298 | 1,303 | 1,044 |
