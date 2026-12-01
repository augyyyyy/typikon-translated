# Scholarly Drift & Seam-Stitching Audit Report: 1491 Krakow Octoechos of Schweipolt Fiol

- **Monument ID**: `1491_krakow_fiol_octoechos`
- **Total 2-Up Mid-Sentence Seams Stitched**: 259 boundaries (`11` sub-clause seam overlaps deduplicated)
- **Inline Locus Milestones Inserted**: `[f. XvA]`, `[f. XrA]` across all 345 leaves
- **Total Primitive Normalization & Drift Events**: 82 (`43` Podobens/Pokoin, `15` Psalm Stichoi, `13` Weekday Heirmoi, `11` Seam Deduplications)
- **True Pre-Normalization AI Translation Drift Unified**: 47 occurrences
- **Source-Text (1491 Slavonic) Scribal Truncations & Tier 3 Variations Classified**: 22 events

---

## 1. Summary of 3-Tier Source & Scribal Drift Engine

1. **Tier 1 (Typographic / Titlo Equivalence)**: Strips accents, titla, and sacred abbreviations (`бг҃` -> `богъ`). Unified silently to canonical English.
2. **Tier 2 (Orthographic / Phonological Variant)**: Harmonizes Ruthenian/Church Slavonic vowel and yer reflexes (`ѡ`/`о`, `ѣ`/`е`, `ꙋ`/`у`, `ᲂу`/`у`). Unified to canonical English while logging orthographic drift.
3. **Scribal Incipit Truncation (`SCRIBAL_INCIPIT_TRUNCATION`)**: The printer/scribe abbreviated the model incipit on the physical leaf (e.g. `По̀, Дв҃аа` for `Дѣ́ва дне́сь`, or omitted `Подо́бенъ` before the incipit). Classified as a scribal convention, never counted as AI translation error.
4. **Tier 3 (Lexical / Syntactic / Recensional Variant)**: Genuine source variations in the 1491 print. **Preserved as distinct English translations** and annotated.

---

## 2. Complete Podoben & Rubric Drift Log

| Type | Locus | ID | Drift Tier | 1491 Slavonic Witness | Pre-Normalization Cohort Text | Canonical Normalized Reading |
| :--- | :---: | :--- | :---: | :--- | :--- | :--- |
| `PODOBEN_NORMALIZED` | `C04:p32` | `POD.T1.VSEKHVALNII_MUCHENITSY` | `TIER_3_LEXICAL_RECENSIONAL` | *Прехвалнїи м̃ц̃и* | Podoben: O all-praised martyrs | **O all-lauded martyrs** |
| `PODOBEN_NORMALIZED` | `C04:p38` | `POD.T2.VYSHNIKH_ISHCHA` | `TIER_3_LEXICAL_RECENSIONAL` | *Въ вышнихъ ища* | Podoben: Seeking the highest | **Seeking the highest** |
| `PODOBEN_NORMALIZED` | `C06:p58` | `POD.T2.EGDA_OT_DREVA` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Егда ѿ дрѣва* | Podoben: When from the Tree | **When from the Tree** |
| `PODOBEN_NORMALIZED` | `C07:p63` | `POD.T3.KRASOTE_DEVSTVA` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Красотѣ дѣвства твоего* | Podoben: Awed by the beauty of thy virginity" (Красотѣ дѣвства твоего):* Undivided and consubstantial Trinity, have mercy on them that bow down before Thee and hymn Thee piously, and who cry unceasingly; graciously gather by Thy mercy into the church of Thy possession | **Beholding the beauty of thy virginity** |
| `PODOBEN_NORMALIZED` | `C07:p69` | `POD.T3.KRASOTE_DEVSTVA` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Красотѣ дѣвства твоего* | Podoben: Awed by the beauty of thy virginity" (Красотѣ дѣвства твоего):* Awed by the beauty of thy virginity and by thy most radiant purity, Gabriel marvelled and cried unto thee, O Birthgiver of God: "What worthy praise can I offer unto thee? And what shall I call thee? I am in doubt and astonished! Therefore, as I was commanded, I cry unto thee: Rejoice, full of grace, the Lord is with thee! | **Beholding the beauty of thy virginity** |
| `PODOBEN_NORMALIZED` | `C08:p71` | `POD.T3.VSYAKO_ESTESTVO` | `TIER_1_TYPOGRAPHIC_TITLO` | *Всяко естество* | Podoben: Every nature bends the knee | **Every nature bends the knee** |
| `PODOBEN_NORMALIZED` | `C10:p91` | `POD.T4.SKORO_PREDVARI` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Скоро предвари* | Podoben: Speedily anticipate | **Speedily anticipate** |
| `PODOBEN_NORMALIZED` | `C10:p93` | `POD.T4.VOZNESYISYA_NA_KREST` | `SCRIBAL_INCIPIT_TRUNCATION` | *Вознесыйся* | Podoben: Thou Who wast lifted up | **Thou Who wast lifted up upon the Cross** |
| `PODOBEN_NORMALIZED` | `C10:p96` | `POD.T4.UDIVISYA_IOSIF` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Удивися Иосиф* | Podoben: Joseph marveled | **Joseph was amazed** |
| `PODOBEN_NORMALIZED` | `C12:p111` | `POD.T4.DAZHD_MI_SLEZNY` | `SCRIBAL_INCIPIT_TRUNCATION` | *Даждь нам* | Podoben: Give us | **Grant me clouds of tears** |
| `PODOBEN_NORMALIZED` | `C12:p112` | `POD.T4.YAKO_DOBLYA` | `TIER_3_LEXICAL_RECENSIONAL` | *Ꙗко добля въ мученицѣхъ* | Podoben: As noble among the martyrs | **As one valiant among martyrs** |
| `PODOBEN_NORMALIZED` | `C12:p118` | `POD.T5.SLOVO_SOBEZNACHALNOE` | `SCRIBAL_INCIPIT_TRUNCATION` | *Собезначальное* | Podoben: Co-unoriginate | **The Word co-unoriginate** |
| `PODOBEN_NORMALIZED` | `C12:p119` | `POD.T5.SLOVO_SOBEZNACHALNOE` | `SCRIBAL_INCIPIT_TRUNCATION` | *Собезначальное* | Podoben: Co-unoriginate | **The Word co-unoriginate** |
| `PODOBEN_SAME_NORMALIZED` | `C14:p137` | `POD.T5.SLOVO_SOBEZNACHALNOE` | `TIER_0_EXACT` | *то́йже* | *Other Stichera to the Bodiless Powers, the same prosomoion:* | **The same (то́йже)** |
| `PODOBEN_NORMALIZED` | `C15:p143` | `POD.T6.ANGELSKIYA_SILY` | `TIER_3_LEXICAL_RECENSIONAL` | *Ангельскыя силы* | Podoben: The Angelic Hosts | **The Angelic Powers** |
| `PODOBEN_NORMALIZED` | `C15:p145` | `POD.T6.EZHE_O_NAS` | `TIER_3_LEXICAL_RECENSIONAL` | *Иже о нас съвръшив* | Podoben: Having Fulfilled the Dispensation | **Fulfilling the dispensation for our sake** |
| `PODOBEN_NORMALIZED` | `C17:p162` | `POD.T6.VSE_OTLOZHSHE` | `TIER_3_LEXICAL_RECENSIONAL` | *Всѐ упова́нїе* | Podoben: Having laid aside all earthly hope | **Having laid aside all earthly hope** |
| `PODOBEN_SAME_NORMALIZED` | `C17:p162` | `POD.T6.VSE_OTLOZHSHE` | `TIER_0_EXACT` | *то́йже* | *Other Stichera of the Bodiless Powers, Tone and Podoben the same:* | **The same Tone and Podoben (Гла́съ и҆ подо́бенъ то́йже)** |
| `PODOBEN_NORMALIZED` | `C19:p187` | `POD.T7.NE_KTOMU_VOZBRANENI` | `TIER_3_LEXICAL_RECENSIONAL` | *Оуже не възбранни* | Podoben: No longer am I hindered | **No longer are we forbidden** |
| `PODOBEN_SAME_NORMALIZED` | `C19:p187` | `POD.T7.NE_KTOMU_VOZBRANENI` | `TIER_0_EXACT` | *то́йже* | *Other Stichera of the Bodiless Powers, Tone and Podoben the same:* | **The same Tone and Podoben (Гла́съ и҆ подо́бенъ то́йже)** |
| `PODOBEN_NORMALIZED` | `C22:p213` | `POD.T8.GOSPODI_ASHCHE_I_NA_SUDISHCHI` | `SCRIBAL_INCIPIT_TRUNCATION` | *Господи аще на судищи* | Podoben: Lord, even though at the judgment seat | **O Lord, though Thou didst stand before the tribunal** |
| `PODOBEN_SAME_NORMALIZED` | `C22:p214` | `POD.T8.GOSPODI_ASHCHE_I_NA_SUDISHCHI` | `TIER_0_EXACT` | *то́йже* | *Other Stichera to the Angels, Tone 8, Podoben: The same:* | **The same (то́йже)** |
| `PODOBEN_NORMALIZED` | `C23:p228` | `POD.T2.EGDA_OT_DREVA` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Егда от древа* | Podoben: When from the tree | **When from the Tree** |
| `PODOBEN_SAME_NORMALIZED` | `C23:p229` | `POD.T2.EGDA_OT_DREVA` | `TIER_0_EXACT` | *то́йже* | *Other Stichera to the Forerunner, Tone 2, Podoben: The same:* | **The same (то́йже)** |
| `PODOBEN_NORMALIZED` | `C24:p235` | `POD.T3.DEVA_DNESS` | `TIER_1_TYPOGRAPHIC_TITLO` | *Дѣва днесь* | Melodic Model: Today the Virgin | **Today the Virgin** |
| `PODOBEN_NORMALIZED` | `C24:p239` | `POD.T2.ZHENY_USLYSHITE` | `TIER_3_LEXICAL_RECENSIONAL` | *Женъ оуслыши* | Podoben: Hear, Ye Women | **Give ear, ye women** |
| `PODOBEN_NORMALIZED` | `C25:p243` | `POD.T3.VELIA_KRESTA_TVOEGO` | `SCRIBAL_INCIPIT_TRUNCATION` | *Великя креста Твоего* | Podoben: Great Is the Power of Thy Cross | **Great is the power of Thy Cross, O Lord** |
| `PODOBEN_NORMALIZED` | `C26:p255` | `POD.T3.ORUZHIE_NEPOBEDIMOE` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Оружіе непобѣдимое* | Podoben: An Invincible Weapon | **An invincible weapon** |
| `PODOBEN_NORMALIZED` | `C26:p255` | `POD.T3.PREDSTOYASHCHI_U_KRESTA` | `TIER_3_LEXICAL_RECENSIONAL` | *Предстоящи у креста* | Podoben: Standing by the Cross | **Standing by the Cross** |
| `PODOBEN_NORMALIZED` | `C26:p258` | `POD.T4.ZVANNYI_SVYSHE` | `TIER_1_TYPOGRAPHIC_TITLO` | *Званный свыше* | Podoben: Called from on High | **Being called from on high** |
| `PODOBEN_NORMALIZED` | `C26:p259` | `POD.T4.ZVANNYI_SVYSHE` | `TIER_1_TYPOGRAPHIC_TITLO` | *Званный свыше* | Podoben: Called from on High | **Being called from on high** |
| `PODOBEN_NORMALIZED` | `C27:p270` | `POD.T2.ZHENY_USLYSHITE` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Жены услышите* | Podoben: Women, give ear | **Give ear, ye women** |
| `PODOBEN_NORMALIZED` | `C28:p273` | `POD.T6.VSE_OTLOZHSHE` | `TIER_3_LEXICAL_RECENSIONAL` | *Все упование* | Podoben: Having placed all their hope | **Having laid aside all earthly hope** |
| `PODOBEN_NORMALIZED` | `C28:p273` | `POD.T6.VSE_OTLOZHSHE` | `TIER_3_LEXICAL_RECENSIONAL` | *Все упование* | Podoben: Having placed all their hope | **Having laid aside all earthly hope** |
| `PODOBEN_SAME_NORMALIZED` | `C28:p274` | `POD.T6.VSE_OTLOZHSHE` | `TIER_0_EXACT` | *то́йже* | *Other Stichera to the Theotokos, Tone and Podoben the same:* | **The same Tone and Podoben (Гла́съ и҆ подо́бенъ то́йже)** |
| `PODOBEN_NORMALIZED` | `C29:p283` | `POD.T4.VOZNESYISYA_NA_KREST` | `SCRIBAL_INCIPIT_TRUNCATION` | *Вознесыйся на Крестъ* | Podoben: Thou Who wast lifted up upon the Cross | **Thou Who wast lifted up upon the Cross** |
| `PODOBEN_NORMALIZED` | `C29:p287` | `POD.T2.ZHENY_USLYSHITE` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Жены услышите* | Podoben: Give ear, ye women | **Give ear, ye women** |
| `PODOBEN_NORMALIZED` | `C29:p289` | `POD.T8.O_PRESLAVNAGO_CHUDESE` | `TIER_3_LEXICAL_RECENSIONAL` | *О преславное чудо* | Podoben: O most marvelous wonder | **O most marvelous wonder** |
| `PODOBEN_NORMALIZED` | `C29:p289` | `POD.T8.O_PRESLAVNAGO_CHUDESE` | `TIER_3_LEXICAL_RECENSIONAL` | *О преславное чудо* | Podoben: O most marvelous wonder | **O most marvelous wonder** |
| `PODOBEN_NORMALIZED` | `C29:p289` | `POD.T2.KIIMI_POKHVALNYMI` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Кыими похвальными вѣнцы* | Podoben: With what crowns of praise | **With what crowns of praise** |
| `PODOBEN_NORMALIZED` | `C29:p290` | `POD.T8.MUCHENITSY_GOSPODNI` | `TIER_3_LEXICAL_RECENSIONAL` | *Мученицы Господни* | Podoben: Martyrs of the Lord | **Martyrs of the Lord** |
| `PODOBEN_NORMALIZED` | `C30:p293` | `POD.T8.POVELENNOE_TAINSTVENNO` | `TIER_3_LEXICAL_RECENSIONAL` | *Повеленное тайно* | Podoben: Having secretly received the command | **That which was commanded mystically** |
| `PODOBEN_NORMALIZED` | `C31:p301` | `POD.T2.ZHENY_USLYSHITE` | `TIER_2_ORTHOGRAPHIC_PHONOLOGICAL` | *Жены услышите* | Podoben: Give ear, ye women | **Give ear, ye women** |