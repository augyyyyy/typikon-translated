#!/usr/bin/env python3
"""
Universal Hieratic Deity Pronoun Auditor
========================================
Audits English liturgical translations to enforce 100% mandatory capitalization
of pronouns referring to the Persons of the Holy Trinity (He, Him, His, Thou,
Thee, Thy, Thine) while ensuring human participants (clergy, saints, singers),
Marian addresses (Birthgiver of God, Mother of God, Theotokos), and adversary
nouns (serpent, enemy, devil, death, hades) remain correctly lowercase.

Usage:
    python scripts/hieratic_pronoun_audit.py --target path/to/draft.md
    python scripts/hieratic_pronoun_audit.py --monument 1891_lviv_synod --cohort 3
"""

import sys
import re
import os
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
HUB_SCRIPTS_DIR = PROJECT_ROOT.parent / "scripts"
if str(HUB_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(HUB_SCRIPTS_DIR))
REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"

try:
    from ecosystem_genome import (
        HIERATIC_ENGLISH_PRONOUNS,
        VerificationTier,
        extract_hieratic_pronouns,
    )
except ImportError:
    HIERATIC_ENGLISH_PRONOUNS = frozenset({"thou", "thee", "thy", "thine", "thyself", "ye"})
    class VerificationTier:  # type: ignore[no-redef]
        SCHEMA_VALID = "schema_valid"
        JOIN_VERIFIED = "join_verified"
        HUMAN_VERIFIED = "human_verified"
    def extract_hieratic_pronouns(text: str) -> List[str]:
        if not text:
            return []
        return [m.group(1).lower() for m in re.finditer(r"\b(thou|thee|thy|thine|thyself|ye)\b", text, re.IGNORECASE)]

HUMAN_INDICATORS = re.compile(
    r'\b(?:Priest|priest|priests|Deacon|deacon|Reader|reader|readers|Bishop|bishop|bishops|Metropolitan|metropolitans|'
    r'Patriarch|patriarch|patriarchs|Patriarchal|patriarchal|Archimandrite|archimandrite|Hierodeacon|hierodeacon|Primikirios|primikirios|'
    r'Archbishop|Archpriest|Protodeacon|Hierarch|Superior|Abbot|Ecclesiarch|ecclesiarch|Canonarch|canonarch|taper-bearer|taper-bearers|celebrant|'
    r'saint|saints|Saint|Saints|Prophet|prophet|Forerunner|forerunner|Baptist|baptist|Apostle|apostle|Martyr|martyr|Hieromartyr|passion-bearer|passion-bearers|'
    r'Monk|monk|Father|fathers|Synod|Dolnytsky|Mark|Sabbas|Basil|Chrysostom|'
    r'Nicholas|George|Theodore|Joannicius|Athanasius|Gregory|Neilos|Nilus|Bartholomew|'
    r'Peter|Paul|John|Luke|Matthew|Thomas|Andrew|James|Philip|Simon|Jude|Matthias|Timothy|Titus|Lazarus|Martha|Mary|Cornelius|'
    r'Euthymius|Anthony|Maximus|Theodosius|Macarius|Agathangelus|Xenia|Ephraim|Ignatius|Simeon|Anna|Tryphon|Agatha|Parthenius|Charalampus|Blase|Meletius|Auxentius|Onesimus|Flavian|Porphyrius|Procopius|Cassian|Eudocia|Gerasimus|Conon|Sophronius|Theophanes|Benedict|Alexius|Cyril|Daria|Chrysanthus|Gabriel|Archangel|Michael|Zosimas|Eutychius|Antipas|Martin|Irene|Acacius|Stephen|Pachomius|Modestus|Constantine|Helena|Helen|Nicetas|Onuphrius|Amos|Tychon|Leontius|Sampson|Cyrus|Cosmas|Damian|Hyacinth|Pancratius|Euphemia|Vladimir|Olga|Marina|Macrina|Elijah|Elias|Ezekiel|Christina|Panteleimon|Callinicus|Eudocimus|Maccabees|Eleazar|Solomonia|Eusignius|Ananias|Azariah|Mishael|Daniel|Habakkuk|Jonah|Isaiah|Jeremiah|Zacharias|Zechariah|Elizabeth|Joachim|'
    r'Cyprian|Alphonsus|Augustine|Jerome|Ambrose|Damascene|Barbara|Sozon|Symeon|Triphyllius|Lysimachus|Febronia|'
    r'Leo|Allatius|Benjamin|Clement|confessor|author|editor|publisher|writer|'
    r'composer|choir|choirs|Khagan|enemy|enemies|Emperor|king|kings|Arius|Nestorius|Adam|Eve|Cain|Abel|Seth|Enos|Cainan|Mahalalel|Jared|Enoch|Methuselah|Lamech|Noah|David|Joseph|Moses|Balaam|Israel|Egyptians|Egyptian|Abraham|Abram|Isaac|Jacob|Solomon|Christians|brother|'
    r'brethren|first deacon|second deacon|first choir|the saint|to the saint|'
    r'of the saint|if he has|if he does|nor is he|candle-bearer|sacristan|'
    r'pastor|parishioner|administrator|trustee|trustees|vicar|decan|cantor|chanter|chanters|singer|singers|'
    r'deacons|concelebrant|concelebrants|celebrants|priestly|communicant|candidate|novice|paralytic|hierarchs|venerable one|burning bush|in a flame of fire|'
    r'curate|curates|assistant|assistant|Disciples|disciple|disciples|rector|rectors|prefect|prefects|'
    r'student|students|cleric|clerics|seminarian|seminarians|celebrating|celebrated|'
    r'preacher|preachers|preaching|'
    r'man|men|mankind|creature|creatures|human|humanity|person|persons|soul|souls|'
    r'heretic|heretics|schismatic|schismatics|deceiver|deceivers|sinner|sinners|ungodly|tormentor|apostate|lawless one|impiety|'
    r'Judas|Iscariot|betrayer|betrayers|thief|thieves|robber|robbers|Eliphaz|Job|friend|friends|'
    r'Satan|devil|demon|demons|Lucifer|adversary|evil one|serpent|dragon|foe|corrupter|one who held them fast|O Death|O Hades|death|hades|grave|tomb|hell|pit|O (?:three-part |precious |most precious |life-giving )?Cross|'
    r'O Jordan|Jordan|O sea|O Cave|O Manger|O Desert|O Earth|O Heaven|O Paradise|O Eden|O Ark|O Temple|O City|Mount Horeb|Forsaken|Desolate|'
    r'Matrona|Xenophon|Porphyrios|Eusebius|Naaman|Phocas|angel|angels|teacher|teachers|primate|president|herald|our prince|initiate|imitator|sufferer|bodiless|gold-flowing Euphrates|pattern of piety|heresies thou|bestowed upon thee|performer of divine wonders|'
    r'O (?:all-|most )?glorious one|O wise one|O all-valiant one|O God-wise|O God-receiver|O divinely revealed one|O exceedingly rich one|all-comely citizen|impassable gate|bridal chamber|full of grace|full of God\'s grace|Queen of all|pure boast|all-honorable|All-holy Lady|most pure womb|thy womb|thine arm|thine arms|'
    r'martyrdom|banishments|chrism of priesthood|thy course|by adoption|lusts of the flesh|strict fasting|faint from fasting|thine abstinence|thine alms|his tears|his complete|see me again|'
    r'all-blessed|thrice-blessed|most blessed|divinely wise|all-wise|all-praised|all-honored|hieromartyr|hieromartyrs|Andrew|ever-memorable|wonderworker|god-bearer|god-bearing|myrrh-bearer|myrrh-bearers|virgin-martyr|archpastor|ascetic|faster|fasters|anchorite|stylite|unmercenary|unmercenaries|'
    r'household|family|parent|parents|husband|wife|woman|women|maiden|maidens|Samaritan|intercessor|intercessors|children|child|son|daughter|ewe-lamb|'
    r'servant|servants|handmaid|handmaids|serving|served|'
    r'righteous|blessed|blessed one|departed|deceased|reposed|'
    r'flock|sheep|lay down|striketh|striking|repeateth|repeating|breast|'
    r'thyself|oneself|himself|herself|themselves|'
    r'hear\s*/?\s*thee|give ear unto thee|declare unto thee|preserve thy|thy heart|unto Christ thou|glory of God thou|Take up thy bed|with thee|encompass thee|compassion on thee|have mercy on (?:him|thee)|grant thee|deliver thee|teach thee|give thee|forgive thee|lead thee|open unto thee|glorified thee|glorify thee|vouchsafed thee|robed thee|strengthened thy|thy God|thy Creator|thy Bridegroom|thy Lord|God his Savior|born of thee|flesh from thee|forth from thee|incarnate within thee|sacerdotal|martyric|revival|Pasa he ktisis|'
    r'bow|bows|bowing|boweth|shall bow|foldeth|setteth|lowereth|raiseth|'
    r'hands|his hands|his head|head|lips|my lips|mouth|eyes|ears|feet|knees|'
    r'kneeleth|kneeling|kneels|standeth|stands|prostrateth|prostrates|censing|reciteth|recites|taketh|takes|speaks|saying|signs|'
    r'everyone that|every one that|they that|he that|him that|he who|him who|those who|whosoever|whoever|God speed|bid him|biddeth|'
    r'Theotokos|O Theotokos|Theotokion|Stavrotheotokion|Mother of God|O Mother of God|Mother of my God|Birthgiver of God|O Birthgiver of God|Birthgiver|O Birthgiver|Birth-giver of God|Bride of God|Virgin Mary|Ever-Virgin|Most Holy Lady|Our Lady|O Lady|Virgin|O Virgin|All-Immaculate|all-immaculate|All-Spotless|all-spotless|O All-Spotless|Spotless One|spotless one|O Spotless One|All-Pure|all-pure|Pure One|protectress|Immaculate|immaculate|Sion|Zion|Jerusalem|Bethlehem|Ephratha|all-pure Mother|pure Mother|Sovereign Lady|all-lauded|incarnate of|incarnate from)\b',
    re.IGNORECASE
)

MARIAN_GENITIVE_SCRUB_RE = re.compile(
    r'\b(?:Mother|Birthgiver|Birth-giver|Bride|Handmaid|Servant|Ark|Tabernacle|Temple)\s+of\s+(?:my\s+|our\s+|the\s+)?God\b',
    re.IGNORECASE,
)

DEITY_KEYWORDS = re.compile(
    r'\b(?:God|Lord|Christ|Jesus|Saviour|Savior|Holy Spirit|'
    r'Almighty|Comforter|Redeemer|the Son|the Father|'
    r'Holy Trinity|Trinity|Divine|Creator|Lord God|Word of God)\b',
    re.IGNORECASE
)

DEITY_CONTEXT_PATTERNS = [
    r'\b(?:God|Christ|Lord|Holy Spirit|Savior|Saviour|Redeemer|Creator)\b[^.\n]*?\b(his|him|he)\b',
    r'\b(?:Thee|Thou|Thy|Thine)\b[^.\n]*?\b(thee|thou|thy|thine)\b',
    r'\b(?:Body of Christ|Blood of Christ|in His blood|His gift|His holy|His mercy|His grace)\b',
]


def audit_file(filepath: Path) -> Dict[str, Any]:
    if not filepath.exists():
        raise FileNotFoundError(f"File not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()
    violations: List[Dict[str, Any]] = []

    window = 180

    pronoun_patterns = [
        (re.compile(r'\b(he)\b', re.IGNORECASE), 'he'),
        (re.compile(r'\b(him)\b', re.IGNORECASE), 'him'),
        (re.compile(r'\b(his)\b', re.IGNORECASE), 'his'),
        (re.compile(r'\b(himself)\b', re.IGNORECASE), 'himself'),
        (re.compile(r'\b(who)\b', re.IGNORECASE), 'who'),
        (re.compile(r'\b(whom)\b', re.IGNORECASE), 'whom'),
        (re.compile(r'\b(whose)\b', re.IGNORECASE), 'whose'),
        (re.compile(r'\b(thee)\b', re.IGNORECASE), 'thee'),
        (re.compile(r'\b(thou)\b', re.IGNORECASE), 'thou'),
        (re.compile(r'\b(thy)\b', re.IGNORECASE), 'thy'),
        (re.compile(r'\b(thine)\b', re.IGNORECASE), 'thine'),
        (re.compile(r'\b(thyself)\b', re.IGNORECASE), 'thyself'),
    ]

    vocative_deity_re = re.compile(
        r'\bO\s+(?:my\s+|our\s+|most\s+|all-)?(?:Lord|God|Christ|Jesus|Savior|Saviour|Holy\s+Spirit|Comforter|Trinity|Holy\s+Trinity|Creator|Redeemer|Master|Word|Almighty|Good\s+One|Merciful\s+One|Immortal\s+One|Compassionate\s+God|Champion\s+Leader\s+and\s+Lord)\b(?!-)',
        re.IGNORECASE,
    )
    second_person_human_re = re.compile(
        r'\b(?:Theotokos|Mother of God|Bride of God|Birthgiver|Virgin|Lady|holy Mother|Most Pure Mother|Champion Leader|Pure One|Spotless One|all-pure|all-immaculate|all-honorable|All-holy Lady|full of grace|Queen of all|pure boast|gate of Thy condescension|wise one|Cross|Jordan|Sion|Zion|Jerusalem|Bethlehem|Ephratha|martyr|saint|apostle|prophet|hierarch|father|monk|king|passion-bearer|forerunner|baptist|brother|servant|handmaid|woman|maiden|child|son|daughter|soul|sinner|publican|harlot|statue|spirit|Phocas|Philip|Matthew)\b',
        re.IGNORECASE,
    )
    non_deity_vocative_re = re.compile(
        r'(?<!\bof\s)(?<!\bof\sThe\s)(?<!\bof\sthe\s)(?<!\bThy\s)(?<!\bthy\s)(?<!\bfrom\s)(?<!\bby\s)(?<!\bthan\s)(?<!\bdown\s)(?<!\bfor\s)(?<!\bto\s)(?<!\bthe\s)\b(?:O\s+(?:Most\s+Holy\s+|All-Holy\s+|Pure\s+)?)(?:Theotokos|Mother of God|Birthgiver of God|Virgin Mary|Ever-Virgin|Most Pure Mother|All-holy Lady|Queen of all|serpent|devil|Satan|adversary|enemy|Hades|Death)\b',
        re.IGNORECASE,
    )

    for line_num, line in enumerate(lines, 1):
        if re.match(r"^\s*\[\^\d+\]:", line):
            continue
        if line.lstrip().startswith("#"):
            continue
        line_hieratic_tokens = extract_hieratic_pronouns(line)
        has_2p_hieratic = bool(line_hieratic_tokens)
        sent_spans = [(m_s.start(), m_s.end(), m_s.group(0)) for m_s in re.finditer(r"[^.!?\n]+", line)]
        if not sent_spans:
            continue
        for pat, p_name in pronoun_patterns:
            is_2p = p_name in HIERATIC_ENGLISH_PRONOUNS
            if is_2p and not has_2p_hieratic:
                continue
            for match in pat.finditer(line):
                matched_str = match.group(1)
                start = match.start()
                sent_idx = 0
                for idx_s, (ss, se, _stxt) in enumerate(sent_spans):
                    if ss <= start <= se:
                        sent_idx = idx_s
                        break
                sent_start, _sent_end, local_sent = sent_spans[sent_idx]
                local_before = line[sent_start:start]
                open_quotes_before = local_before.count('"') % 2 == 1
                unquoted_local_before = (
                    local_before
                    if open_quotes_before
                    else re.sub(r'\"[^\"]*\"|“[^”]*”', '""', local_before)
                )
                scrubbed_local_before = MARIAN_GENITIVE_SCRUB_RE.sub("Theotokos", unquoted_local_before)
                speech_subclause = re.split(r"[:;\"“”]+", local_sent[0 : start - sent_start])[-1]
                immediate_subclause_before = re.split(r"[,:;—–\(\)]+", scrubbed_local_before)[-1]

                # Active uppercase violation check for Marian, saint, clergy, and adversary addressees
                if matched_str[0].isupper():
                    is_sentence_or_quote_start = not re.sub(r'^[\s\*"“\'(\[]+', '', local_before) or bool(
                        re.search(r'[:;—–"“]\s*\*?$', local_before)
                    )
                    if is_sentence_or_quote_start:
                        continue
                    if is_2p and non_deity_vocative_re.search(speech_subclause) and not vocative_deity_re.search(local_sent):
                        violations.append({
                            "line": line_num,
                            "pronoun": matched_str,
                            "violation_type": "uppercase_non_deity_pronoun",
                            "context": local_sent.strip(),
                            "position": start,
                        })
                    elif p_name in ("he", "him", "his", "himself") and not DEITY_KEYWORDS.search(speech_subclause) and not re.search(r'\bthy\s+Son\b', speech_subclause) and HUMAN_INDICATORS.search(speech_subclause):
                        if re.search(r'\b(?:serpent|devil|satan|adversary|enemy|priest|deacon|bishop|reader|cantor|saint|martyr)\b', speech_subclause, re.IGNORECASE):
                            violations.append({
                                "line": line_num,
                                "pronoun": matched_str,
                                "violation_type": "uppercase_non_deity_pronoun",
                                "context": local_sent.strip(),
                                "position": start,
                            })
                    continue

                # Direct doxological address ('glory to thee') overrides nearby rubric clergy nouns
                # unless human king/Marian/saint addressee is in the sentence or preceding sentence
                if p_name == "thee" and re.search(r"\bglory\s+(?:be\s+)?(?:to|unto)\s+$", local_before, re.IGNORECASE):
                    prev_sent_ctx = " ".join(s_item[2] for s_item in sent_spans[:sent_idx]) if sent_idx > 0 else ""
                    if not second_person_human_re.search(f"{prev_sent_ctx} {local_sent}"):
                        violations.append({
                            "line": line_num,
                            "pronoun": matched_str,
                            "violation_type": "lowercase_deity_pronoun",
                            "context": local_sent.strip(),
                            "position": start
                        })
                        continue

                if is_2p:
                    # 2nd-person pronoun only refers to Deity when vocative Deity address occurs
                    # in the same speech-clause (not across ':' or '"' quotation shifts or single-quoted incipits)
                    raw_speech_seg = re.split(r"[:;\"“”]+", local_sent)[
                        len(re.split(r"[:;\"“”]+", local_sent[0 : start - sent_start])) - 1
                    ]
                    raw_speech_seg = re.sub(r"'O\s+[^'\n]+(?:'|$)", "''", raw_speech_seg)
                    scrubbed_speech = MARIAN_GENITIVE_SCRUB_RE.sub("Theotokos", raw_speech_seg)
                    if not vocative_deity_re.search(scrubbed_speech):
                        continue
                    if (
                        second_person_human_re.search(local_sent)
                        or HUMAN_INDICATORS.search(speech_subclause)
                        or re.search(r"\bappear\s+before\s+Thee\b", local_sent)
                    ):
                        continue
                    violations.append({
                        "line": line_num,
                        "pronoun": matched_str,
                        "violation_type": "lowercase_deity_pronoun",
                        "context": local_sent.strip(),
                        "position": start
                    })
                    continue

                # Relative pronouns ('who', 'whom', 'whose') immediately following a Deity noun/vocative
                if p_name in ("who", "whom", "whose"):
                    if re.search(
                        r'\b(?:God|Lord|Christ|Jesus|Savior|Saviour|Holy\s+Spirit|Comforter|Creator|Redeemer|Trinity)\s*,?\s+$',
                        scrubbed_local_before,
                        re.IGNORECASE,
                    ):
                        # Skip parenthetical vocatives after human nouns ('Thy servants, O Christ, who...'),
                        # genitive phrases ('Forerunner of the Lord, who...', 'faithful of God who...'),
                        # Psalm 129 interrogative ('O Lord, who will stand'), and 'pleased the Lord, whose souls'
                        is_human_rel_fp = bool(
                            re.search(r'\b(?:servants?|ones?|faithful|Forerunner|Baptist|saints?|martyrs?|priests?|deacons?)\b', scrubbed_local_before, re.IGNORECASE)
                            or re.search(r'\bof\s+(?:the\s+)?(?:Lord|God|Christ)\s*,?\s+$', scrubbed_local_before, re.IGNORECASE)
                            or re.search(r'\bwho\s+will\s+stand\b', local_sent, re.IGNORECASE)
                        )
                        if not is_human_rel_fp:
                            violations.append({
                                "line": line_num,
                                "pronoun": matched_str,
                                "violation_type": "lowercase_deity_pronoun",
                                "context": local_sent.strip(),
                                "position": start,
                            })
                    continue

                # 3rd-person pronoun ('he', 'him', 'his', 'himself')
                has_fresh_deity_subject = bool(
                    re.search(r'\b(?:God|Christ|Lord|Savior|Jesus|Holy Spirit)\b', immediate_subclause_before, re.IGNORECASE)
                    and p_name == "he"
                    and not re.search(r'\bin\s+God\s+$', immediate_subclause_before, re.IGNORECASE)
                )
                if sent_idx > 0 and not has_fresh_deity_subject:
                    prev_joined = " ".join(s_item[2] for s_item in sent_spans[:sent_idx])
                    clause_ctx = f"{prev_joined} {local_sent}"
                else:
                    clause_ctx = local_sent

                if HUMAN_INDICATORS.search(clause_ctx) or re.search(r'\b(?:let\s+him|days\s+of\s+his\s+life)\b', clause_ctx, re.IGNORECASE):
                    continue

                unquoted_clause_ctx = (
                    clause_ctx
                    if open_quotes_before
                    else re.sub(r'\"[^\"]*\"|“[^”]*”', '""', clause_ctx)
                )
                scrubbed_context = MARIAN_GENITIVE_SCRUB_RE.sub("Theotokos", unquoted_clause_ctx)
                if DEITY_KEYWORDS.search(scrubbed_context):
                    is_human_object_of_deity = bool(
                        p_name in ("him", "his")
                        and re.search(
                            r'\b(?:God|Christ|Jesus|Lord|Savior|Saviour|Spirit)(?:\s+(?:our|my|the|God|Lord|may|will|shall|can|doth|does|hath|has|had|did|is\s+able\s+to))*\s+[a-z]+(?:\s+in|\s+unto|\s+to|\s+upon|\s+on)?\s+$',
                            immediate_subclause_before,
                            re.IGNORECASE,
                        )
                    )
                    if (
                        not is_human_object_of_deity
                        and not re.search(r'\bin\s+God\s+$', immediate_subclause_before, re.IGNORECASE)
                        and re.search(
                            r'\b(?:God|Christ|Lord|Savior|Jesus|Holy Spirit)\b',
                            immediate_subclause_before,
                            re.IGNORECASE,
                        )
                    ):
                        violations.append({
                            "line": line_num,
                            "pronoun": matched_str,
                            "violation_type": "lowercase_deity_pronoun",
                            "context": local_sent.strip(),
                            "position": start
                        })

    passed = len(violations) == 0
    return {
        "file": str(filepath.name),
        "verification_tier": VerificationTier.SCHEMA_VALID,
        "audit_scope": "heuristic_pronoun_capitalization_lint",
        "passed": passed,
        "violations": violations,
        "violation_count": len(violations)
    }


def main():
    parser = argparse.ArgumentParser(description="Universal Hieratic Deity Pronoun Auditor")
    parser.add_argument("--target", help="Specific text or markdown file to audit")
    parser.add_argument("--monument", help="Monument ID")
    parser.add_argument("--cohort", type=int, help="Cohort number")
    parser.add_argument("--json", action="store_true", help="Output JSON results")

    args = parser.parse_args()

    target_path = None
    if args.target:
        target_path = Path(args.target)
    elif args.monument and args.cohort:
        with open(REGISTRY_FILE, "r", encoding="utf-8") as f:
            registry = json.load(f)
        mon_info = registry.get("monuments", {}).get(args.monument, {})
        ws = PROJECT_ROOT / mon_info.get("workspace_dir", f"Liturgical Monuments/{args.monument}")
        draft_cand = ws / "Draft" / f"{args.monument}_cohort{args.cohort}_raw_draft.md"
        final_cand = ws / "Final MD" / f"{args.monument}_cohort{args.cohort}.md"
        if final_cand.exists():
            target_path = final_cand
        elif draft_cand.exists():
            target_path = draft_cand
        else:
            print(f"ERROR: Could not find candidate draft or final file for {args.monument} cohort {args.cohort}", file=sys.stderr)
            sys.exit(1)

    if not target_path:
        print("ERROR: Specify --target or --monument and --cohort", file=sys.stderr)
        sys.exit(1)

    res = audit_file(target_path)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"Hieratic Pronoun Audit for: {res['file']} [verification_tier={res['verification_tier']}]")
        print(f"Status: {'PASSED (schema_valid heuristic pronoun lint)' if res['passed'] else 'FAILED'}")
        if not res['passed']:
            print(f"Violations ({res['violation_count']}):")
            for v in res['violations']:
                print(f"  Line {v['line']} [{v.get('violation_type', 'pronoun')}]: '{v['pronoun']}' in context: ...{v['context']}...")

    sys.exit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
