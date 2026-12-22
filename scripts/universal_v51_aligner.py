#!/usr/bin/env python3
"""
Universal 5-Language Section-Anchored Aligner (`v5.1.0`), Quality Scorer,
S4 Adjacent-Shift Repair Pass, and Universal `unit_id_migration_map.json` Builder.

Supports all 5 corpus source languages:
  - `cu` (Church Slavonic, incl. pre-Nikonian titlo/superscript contractions)
  - `uk` (Ukrainian)
  - `ru` (Russian)
  - `grc` / `el` (Polytonic & Monotonic Greek)
  - `la` (Ecclesiastical Latin)

Strictly zero external LLM calls; relative `pathlib.Path`; UTF-8 I/O.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

# ---------------------------------------------------------------------------
# 5-Language Normalization & Bilingual Anchor Lexicons (aligned 1:1 with Audit)
# ---------------------------------------------------------------------------

SUPERSCRIPT_CYRILLIC_MAP: Dict[str, str] = {
    "\u2de0": "б", "\u2de1": "в", "\u2de2": "г", "\u2de3": "д",
    "\u2de4": "ж", "\u2de5": "з", "\u2de6": "к", "\u2de7": "л",
    "\u2de8": "м", "\u2de9": "н", "\u2dea": "о", "\u2deb": "п",
    "\u2dec": "р", "\u2ded": "с", "\u2dee": "т", "\u2def": "х",
    "\u2df0": "ц", "\u2df1": "ч", "\u2df2": "ш", "\u2df3": "щ",
    "\u2df4": "ѳ", "\u2df5": "ст", "\u2df6": "а", "\u2df7": "е",
    "\u2df8": "ꙋ", "\u2df9": "у", "\u2dfa": "ѣ", "\u2dfb": "ю",
    "\u2dfc": "я", "\u2dfd": "ѧ", "\u2dfe": "ѫ", "\u2dff": "ѭ",
}

OLD_CYRILLIC_FOLD: Dict[str, str] = {
    "і": "и", "ї": "и", "ѵ": "и", "ѷ": "и",
    "ѣ": "е", "є": "е", "ѥ": "е",
    "ω": "о", "ѡ": "о", "ѻ": "о", "ѽ": "о", "ѿ": "от",
    "ѕ": "з", "ѯ": "кс", "ѱ": "пс", "ѳ": "ф",
    "ѧ": "я", "ѩ": "я", "ꙗ": "я",
    "ѫ": "у", "ѭ": "у", "ꙋ": "у", "ѹ": "у",
    "ґ": "г", "ё": "е",
}

TITLO_EXPANSIONS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bбг([аеиоуыюя])?"), r"бог\1"),
    (re.compile(r"\bгс?д([аеиоуыюя])?"), r"господ\1"),
    (re.compile(r"\bбц([аеиоуыюя])?"), r"богородиц\1"),
    (re.compile(r"\bхр?с([аеиоуыюя])?"), r"христ\1"),
    (re.compile(r"\bст([аеиоуыюя])"), r"свят\1"),
    (re.compile(r"\bцр([аеиоуыюя])?"), r"цар\1"),
    (re.compile(r"\bапсл"), "апостол"),
    (re.compile(r"\bпррк"), "пророк"),
    (re.compile(r"\bмт([аеиоуыюя])"), r"матер\1"),
    (re.compile(r"\bдх([аеиоуыюя])?"), r"дух\1"),
    (re.compile(r"\bсн([аеиоуыюя])"), r"сын\1"),
    (re.compile(r"\bоц([аеиоуыюя])?"), r"отец\1"),
]

_CU_TRANS_TABLE = str.maketrans({**SUPERSCRIPT_CYRILLIC_MAP, **OLD_CYRILLIC_FOLD})
_COMBINING_RE = re.compile(r"[\u0300-\u036f\u0483-\u0489]+")
_TRAILING_YER_RE = re.compile(r"ъ\b")
_LATIN_TRANS_TABLE = str.maketrans({"æ": "ae", "œ": "oe", "j": "i"})

SLAVIC_ANCHORS: List[Tuple[str, re.Pattern[str], re.Pattern[str]]] = [
    ("vespers", re.compile(r"вечерн|вечирн"), re.compile(r"\bvespers\b")),
    ("matins", re.compile(r"утрен|утрн"), re.compile(r"\bmatins\b")),
    ("compline", re.compile(r"повечер|повечир"), re.compile(r"\bcompline\b")),
    ("midnight", re.compile(r"полунощ|пивничн"), re.compile(r"\bmidnight\b")),
    ("liturgy", re.compile(r"литург"), re.compile(r"\bliturgy\b")),
    ("presanctified", re.compile(r"преждеосвящ|напередосвяч"), re.compile(r"\bpresanctified\b")),
    ("kathisma", re.compile(r"кафизм|катизм|кафисм"), re.compile(r"\bkathism")),
    ("stichera", re.compile(r"стихир"), re.compile(r"\bsticher")),
    ("aposticha", re.compile(r"стиховн"), re.compile(r"\baposticha\b")),
    ("troparion", re.compile(r"тропар"), re.compile(r"\btropar")),
    ("kontakion", re.compile(r"кондак"), re.compile(r"\bkontak")),
    ("ikos", re.compile(r"\bикос"), re.compile(r"\bikos\b")),
    ("canon", re.compile(r"канон"), re.compile(r"\bcanon\b")),
    ("ode", re.compile(r"песн|писн"), re.compile(r"\bode\b|\bcanticle\b")),
    ("irmos", re.compile(r"ирмос"), re.compile(r"\bh?e?irm(?:os|oi)\b")),
    ("katavasia", re.compile(r"катавас"), re.compile(r"\bkatavas")),
    ("theotokion", re.compile(r"богородич|богородиц"), re.compile(r"\btheotok|\bmother of god\b")),
    ("prokimenon", re.compile(r"прокимен"), re.compile(r"\bprok(?:ei|ie|i|e)men")),
    ("dismissal", re.compile(r"отпуст|видпуст"), re.compile(r"\bdismissal\b")),
    ("polyeleos", re.compile(r"полиеле"), re.compile(r"\bpolyeleos\b")),
    ("vigil", re.compile(r"всенощ|всеничн"), re.compile(r"\bvigil\b")),
    ("fast", re.compile(r"пост[аеиу]?|пист|загальниц"), re.compile(r"\bfast|\babstinen|\bcompact\b")),
    ("litiya", re.compile(r"лити[ияю]"), re.compile(r"\blitiya\b|\blitia\b")),
    ("censing", re.compile(r"кади|кадил"), re.compile(r"\bcens")),
    ("sessional", re.compile(r"седал|сидал"), re.compile(r"\bsessional\b|\bkathisma hymn\b")),
    ("exapostilarion", re.compile(r"светилн|ексапостилар|екзапостилар"), re.compile(r"\bexapost|\bphotagog|\bhymn of light\b")),
    ("tone", re.compile(r"\bглас"), re.compile(r"\btone\b")),
    ("psalm", re.compile(r"псал[мо]"), re.compile(r"\bpsalm\b")),
    ("gospel", re.compile(r"евангел|євангел"), re.compile(r"\bgospel\b")),
    ("epistle", re.compile(r"апостол"), re.compile(r"\bepistle\b|\bapostle\b")),
    ("glory", re.compile(r"слава"), re.compile(r"\bglory\b")),
    ("lord", re.compile(r"господ"), re.compile(r"\blord\b")),
    ("christ", re.compile(r"христ"), re.compile(r"\bchrist\b")),
    ("spirit", re.compile(r"дух[аеиоу]?"), re.compile(r"\bspirit\b")),
    ("priest", re.compile(r"иере|священник|пресвитер"), re.compile(r"\bpriest\b|\bpresbyter\b")),
    ("deacon", re.compile(r"диакон|диякон"), re.compile(r"\bdeacon\b")),
    ("alleluia", re.compile(r"аллилу|алилу"), re.compile(r"\balleluia\b|\bhallelujah\b")),
]

GREEK_ANCHORS: List[Tuple[str, re.Pattern[str], re.Pattern[str]]] = [
    ("vespers", re.compile(r"εσπεριν"), re.compile(r"\bvespers\b")),
    ("matins", re.compile(r"ορθρ"), re.compile(r"\bmatins\b")),
    ("liturgy", re.compile(r"λειτουργ"), re.compile(r"\bliturgy\b")),
    ("troparion", re.compile(r"τροπαρ"), re.compile(r"\btropar")),
    ("kontakion", re.compile(r"κοντακ"), re.compile(r"\bkontak")),
    ("stichera", re.compile(r"στιχηρ"), re.compile(r"\bsticher")),
    ("aposticha", re.compile(r"αποστιχ"), re.compile(r"\baposticha\b")),
    ("canon", re.compile(r"κανον"), re.compile(r"\bcanon\b")),
    ("ode", re.compile(r"ωδη|ωδ[αεη]"), re.compile(r"\bode\b|\bcanticle\b")),
    ("irmos", re.compile(r"ειρμ"), re.compile(r"\bh?e?irm(?:os|oi)\b")),
    ("katavasia", re.compile(r"καταβασ"), re.compile(r"\bkatavas")),
    ("theotokion", re.compile(r"θεοτοκ"), re.compile(r"\btheotok|\bmother of god\b")),
    ("prokimenon", re.compile(r"προκειμ"), re.compile(r"\bprok(?:ei|ie|i|e)men")),
    ("dismissal", re.compile(r"απολυ"), re.compile(r"\bdismissal\b|\bapolytik")),
    ("polyeleos", re.compile(r"πολυελε"), re.compile(r"\bpolyeleos\b")),
    ("fast", re.compile(r"νηστ"), re.compile(r"\bfast")),
    ("tone", re.compile(r"ηχ[οω]"), re.compile(r"\btone\b")),
    ("psalm", re.compile(r"ψαλμ"), re.compile(r"\bpsalm\b")),
    ("reading", re.compile(r"αναγνωσ"), re.compile(r"\breading\b|\blection\b")),
    ("gospel", re.compile(r"ευαγγελ"), re.compile(r"\bgospel\b")),
    ("epistle", re.compile(r"αποστολ"), re.compile(r"\bepistle\b|\bapostle\b")),
    ("glory", re.compile(r"δοξα"), re.compile(r"\bglory\b")),
    ("christ", re.compile(r"χριστ"), re.compile(r"\bchrist\b")),
    ("lord", re.compile(r"κυρι"), re.compile(r"\blord\b")),
]

LATIN_ANCHORS: List[Tuple[str, re.Pattern[str], re.Pattern[str]]] = [
    ("bishop", re.compile(r"episcop"), re.compile(r"\bbishop\b|\bepiscop")),
    ("synod", re.compile(r"synod"), re.compile(r"\bsynod")),
    ("church", re.compile(r"ecclesi"), re.compile(r"\bchurch\b|\becclesi")),
    ("parish", re.compile(r"paroch"), re.compile(r"\bparish\b|\bpastor\b")),
    ("liturgy", re.compile(r"liturg|missa"), re.compile(r"\bliturg|\bmass\b")),
    ("sacrament", re.compile(r"sacrament"), re.compile(r"\bsacrament")),
    ("marriage", re.compile(r"matrimon"), re.compile(r"\bmarriag|\bmatrimon")),
    ("fast", re.compile(r"jejun|ieiun"), re.compile(r"\bfast")),
    ("feast", re.compile(r"fest"), re.compile(r"\bfeast\b|\bfestiv")),
    ("canon", re.compile(r"canon"), re.compile(r"\bcanon")),
    ("decree", re.compile(r"decret"), re.compile(r"\bdecree")),
    ("priest", re.compile(r"presbyter|sacerdot"), re.compile(r"\bpriest\b|\bpresbyter\b")),
    ("deacon", re.compile(r"diacon"), re.compile(r"\bdeacon\b")),
    ("monastery", re.compile(r"monast"), re.compile(r"\bmonast")),
    ("baptism", re.compile(r"baptism"), re.compile(r"\bbaptis")),
    ("eucharist", re.compile(r"eucharist"), re.compile(r"\beucharist")),
    ("confession", re.compile(r"confess|poenitent"), re.compile(r"\bconfess|\bpenance\b")),
    ("altar", re.compile(r"altar"), re.compile(r"\baltar\b")),
    ("chant", re.compile(r"cant"), re.compile(r"\bchant|\bsing")),
    ("rite", re.compile(r"\brit[eu]"), re.compile(r"\brite\b|\britual\b")),
    ("vespers", re.compile(r"vesper"), re.compile(r"\bvespers\b")),
    ("matins", re.compile(r"matutin"), re.compile(r"\bmatins\b")),
    ("title", re.compile(r"titul"), re.compile(r"\btitle\b")),
    ("chapter", re.compile(r"caput|capit"), re.compile(r"\bchapter\b")),
]

ARABIC_NUM_RE = re.compile(r"\b(\d{1,3})\b")
ROMAN_NUM_MAP: Dict[str, int] = {
    "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8,
    "ix": 9, "x": 10, "xi": 11, "xii": 12, "xiii": 13, "xiv": 14, "xv": 15,
    "xvi": 16, "xvii": 17, "xviii": 18, "xix": 19, "xx": 20,
}
ROMAN_NUM_RE = re.compile(r"\b(x{0,2}(?:ix|iv|v?i{1,3}|v|x))\b", re.I)

GREEK_NUM_MAP: Dict[str, int] = {
    "α": 1, "β": 2, "γ": 3, "δ": 4, "ε": 5, "στ": 6, "ϛ": 6, "ζ": 7, "η": 8, "θ": 9,
    "ι": 10, "ια": 11, "ιβ": 12,
}

FN_REF_STRIP_RE = re.compile(r"\[\^(\d+)\](?!:)")

NON_BODY_ALIGNMENT_METHODS: Set[str] = {
    "APPARATUS_STANDALONE",
    "EDITORIAL_GLOSSARY",
    "EDITORIAL_PARATEXT",
    "VACAT_OR_TITLE",
}


def _compile_combined(pairs: List[Tuple[str, re.Pattern[str], re.Pattern[str]]]) -> Tuple[re.Pattern[str], re.Pattern[str]]:
    src_pat = re.compile("|".join(f"(?P<{name}>{sp.pattern})" for name, sp, _ in pairs))
    eng_pat = re.compile("|".join(f"(?P<{name}>{ep.pattern})" for name, _, ep in pairs))
    return src_pat, eng_pat


_COMBINED_LEXICONS: Dict[str, Tuple[re.Pattern[str], re.Pattern[str]]] = {
    "slavic": _compile_combined(SLAVIC_ANCHORS),
    "greek": _compile_combined(GREEK_ANCHORS),
    "latin": _compile_combined(LATIN_ANCHORS),
}


def _lang_family(lang: str) -> str:
    ll = (lang or "cu").lower().strip()
    if ll in ("el", "grc", "greek"):
        return "greek"
    if ll in ("la", "lat", "latin"):
        return "latin"
    return "slavic"


def normalize_universal_source_text(text: str, lang: str = "cu") -> str:
    """5-language deterministic normalization (`cu`, `uk`, `ru`, `grc`/`el`, `la`)."""
    if not text:
        return ""
    fam = _lang_family(lang)
    if fam == "greek":
        decomposed = unicodedata.normalize("NFD", text.lower())
        return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    if fam == "latin":
        s = unicodedata.normalize("NFKD", text.lower())
        return _COMBINING_RE.sub("", s).translate(_LATIN_TRANS_TABLE)
    # Cyrillic family (cu, uk, ru)
    s = unicodedata.normalize("NFD", text.lower())
    s = _COMBINING_RE.sub("", s)
    if (lang or "cu").lower() in ("cu", "slavonic", "grc+cu+ru"):
        s = s.translate(_CU_TRANS_TABLE).replace("оу", "у")
        s = _TRAILING_YER_RE.sub("", s)
        for pat, repl in TITLO_EXPANSIONS:
            s = pat.sub(repl, s)
    else:
        s = s.translate(_CU_TRANS_TABLE)
    return s


def normalize_universal_english_text(text: str) -> str:
    if not text:
        return ""
    clean = FN_REF_STRIP_RE.sub("", text)
    return _COMBINING_RE.sub("", clean.lower())


def parse_greek_numeral(tok: str) -> Optional[int]:
    if not tok:
        return None
    norm = normalize_universal_source_text(tok, "grc")
    norm = re.sub(r"[^α-ωϛ]", "", norm)
    return GREEK_NUM_MAP.get(norm)


def parse_roman_numeral(tok: str) -> Optional[int]:
    if not tok:
        return None
    t = re.sub(r"[^ivx]", "", tok.lower())
    return ROMAN_NUM_MAP.get(t)


def extract_universal_anchors(norm_src: str, norm_eng: str, lang: str = "cu") -> Tuple[Set[str], Set[str]]:
    fam = _lang_family(lang)
    s_pat, e_pat = _COMBINED_LEXICONS[fam]
    s_set = {m.lastgroup for m in s_pat.finditer(norm_src) if m.lastgroup}
    e_set = {m.lastgroup for m in e_pat.finditer(norm_eng) if m.lastgroup}
    return s_set, e_set


def extract_universal_numerals(text: str) -> Set[int]:
    nums: Set[int] = set()
    for m in ARABIC_NUM_RE.finditer(text):
        v = int(m.group(1))
        if 1 <= v <= 150:
            nums.add(v)
    for m in ROMAN_NUM_RE.finditer(text):
        tok = m.group(1).lower()
        if tok in ROMAN_NUM_MAP and len(tok) >= 2:
            nums.add(ROMAN_NUM_MAP[tok])
    return nums


def pair_overlap_score_universal(
    s_anchors: Set[str],
    e_anchors: Set[str],
    s_nums: Set[int],
    e_nums: Set[int],
) -> float:
    a_union = s_anchors | e_anchors
    n_union = s_nums | e_nums
    a_jac = (len(s_anchors & e_anchors) / len(a_union)) if a_union else 0.0
    n_jac = (len(s_nums & e_nums) / len(n_union)) if n_union else 0.0
    return a_jac + 0.5 * n_jac


def score_bilingual_pair_universal(src_text: str, eng_text: str, lang: str = "cu") -> Dict[str, Any]:
    """Computes S1_ANCHOR_MISMATCH, S2_NUMERAL_MISMATCH, S3_LENGTH_OUTLIER, and overlap score."""
    norm_s = normalize_universal_source_text(src_text, lang)
    norm_e = normalize_universal_english_text(eng_text)
    s_anc, e_anc = extract_universal_anchors(norm_s, norm_e, lang)
    s_num = extract_universal_numerals(norm_s)
    e_num = extract_universal_numerals(norm_e)

    a_union = s_anc | e_anc
    a_inter = s_anc & e_anc
    a_jac = (len(a_inter) / len(a_union)) if a_union else 1.0
    s1 = (len(a_union) >= 2 and len(a_inter) == 0) or (len(a_union) >= 4 and a_jac < 0.15)

    n_union = s_num | e_num
    n_inter = s_num & e_num
    s2 = bool(s_num and e_num and len(n_union) >= 2 and len(n_inter) == 0)

    s_len = len(src_text.strip())
    e_len = len(eng_text.strip())
    ratio = (e_len / s_len) if s_len > 0 else 0.0
    s3 = s_len >= 40 and not eng_text.lstrip().startswith("|") and (ratio < 0.25 or ratio > 4.5)

    return {
        "s_anchors": s_anc,
        "e_anchors": e_anc,
        "s_nums": s_num,
        "e_nums": e_num,
        "s1_anchor_mismatch": s1,
        "s2_numeral_mismatch": s2,
        "s3_length_outlier": s3,
        "suspicious": bool(s1 or s2 or s3),
        "self_score": pair_overlap_score_universal(s_anc, e_anc, s_num, e_num),
        "ratio": round(ratio, 3),
    }


# ---------------------------------------------------------------------------
# Paratext / Source-Marker Classification & 1852 Footnote Segregation
# ---------------------------------------------------------------------------

RE_ENG_VACAT_OR_PAGE_MARKER = re.compile(
    r"^(?:"
    r"\*?\((?:Physical\s+Leaf|Printed\s+Page|Book\s+Page|Page|Fol\.?|Folio|Leaf|Vacat|Flyleaf|Blank\s+(?:page|leaf|folio|verso|recto)|Unnumbered\s+blank|Endpaper|Binding|Cover|Frontispiece|Woodcut|Engraving|Ornament|Headpiece|Tailpiece)[^)]*\)\*?"
    r"|\[(?:Book\s+Page|Page|Printed\s+Page|Physical\s+Leaf|Fol\.?|Folio|Leaf|Vacat|Blank\s+(?:page|leaf|folio)|Flyleaf|Endpaper|Binding|Outer\s+Hard\s+Binding|Frontispiece|Woodcut|Engraving|Ornament|Headpiece|Tailpiece|Catchword|Signature|Running\s+Header|Stamp|Library\s+Stamp)[^\]]*\]"
    r"|\*\*(?:Left|Right)\s+Page\s*[—–-]\s*Fol\.?[^*]*\*\*"
    r"|---+\s*(?:Page|Leaf|Folio)\s+\d+\s*---+"
    r")\s*\.?$",
    re.IGNORECASE,
)

RE_ENG_EDITORIAL_PARATEXT = re.compile(
    r"^(?:"
    r"\*?\[?(?:Translator'?s?\s+Note|Editorial\s+Note|Editor'?s?\s+Note|Archival\s+Note|Bibliographic\s+Note|Apparatus|Note\s+on\s+Translation)\s*:"
    r"|\*\((?:Translator'?s?\s+Note|Editorial\s+Note|Note:|Cont\.?\s+(?:on|from)|Continued\s+(?:on|from))"
    r")",
    re.IGNORECASE,
)

RE_SRC_MARKER_LINE = re.compile(
    r"^(?:"
    r"---+\s*(?:Page|Leaf|Folio)\s+\d+\s*---+"
    r"|\[(?:л\.|стр\.|с\.|Page|Leaf|Folio|Outer\s+Hard\s+Binding|Greek\s+Title\s+Page|English\s+Facing|Original\s+Greek|Apparatus|Half-Title|Hierarchical\s+Endorsement|Introduction|Woodcut|Headpiece|Tailpiece|Ornament|Blank|Vacat|Flyleaf|Stamp)[^\]]*\]"
    r")$",
    re.IGNORECASE,
)

RE_INLINE_FOOTNOTE_BLOCK = re.compile(r"^(?:\*{1,3}\)|\d{1,2}\))\s+\S")


def classify_english_paratext_tag(text: str) -> Optional[str]:
    """
    Returns an explicit non-body alignment tag (`VACAT_OR_TITLE` or `EDITORIAL_PARATEXT`)
    ONLY when an English block is purely a page/leaf marker, vacat/binding description,
    or standalone translator/editorial note with no primary liturgical text.
    """
    clean = FN_REF_STRIP_RE.sub("", (text or "").strip()).strip()
    if not clean:
        return "VACAT_OR_TITLE"
    if RE_ENG_VACAT_OR_PAGE_MARKER.match(clean):
        return "VACAT_OR_TITLE"
    if RE_ENG_EDITORIAL_PARATEXT.match(clean):
        return "EDITORIAL_PARATEXT"
    # Standalone short bracketed editorial/artifact description `[...]` with no primary prose
    if (clean.startswith("[") and clean.endswith("]") and len(clean) <= 180) or (
        clean.startswith("*[") and clean.endswith("]*") and len(clean) <= 180
    ):
        if not re.search(r"\b(?:Lord|God|Christ|Priest|Deacon|Troparion|Kontakion|Irmos|Ode|Tone|Psalm|Glory)\b", clean):
            return "EDITORIAL_PARATEXT"
    return None


def segregate_inline_footnote_blocks(
    s_blocks: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Separates bottom-of-page inline footnote markers (`*) ...`, `**) ...`, `1) ...`)
    from main text flow on 2-up spread typika (e.g. `1852_doskovsky_typikon`) so
    interleaved footnotes do not shift subsequent body paragraphs.
    """
    main_blocks: List[Dict[str, Any]] = []
    fn_blocks: List[Dict[str, Any]] = []
    for blk in s_blocks:
        txt = (blk.get("text") or "").strip()
        if RE_INLINE_FOOTNOTE_BLOCK.match(txt):
            fn_blocks.append(blk)
        else:
            main_blocks.append(blk)
    # Only segregate if we still have main blocks (never empty a footnote-only leaf)
    if not main_blocks:
        return s_blocks, []
    return main_blocks, fn_blocks


def calibrate_greek_facing_page_map(
    eng_units_by_leaf: Dict[int, List[Dict[str, Any]]],
    slavonic_blocks_by_leaf: Dict[int, List[Dict[str, Any]]],
    greek_col_by_leaf: Dict[int, List[Dict[str, Any]]],
    is_greek_dominant_fn: Callable[[str], bool],
) -> Dict[int, List[Dict[str, Any]]]:
    """
    For bilingual facing-page Greek/English editions (`1888_violakis_typikon`),
    resolves each English leaf's Greek witness by selecting the best Greek-dominant
    source list among offsets `(0, -1, +1)` maximizing Greek-English anchor overlap.
    """
    def _list_is_greek(blks: List[Dict[str, Any]]) -> bool:
        if not blks:
            return False
        g_cnt = sum(1 for b in blks if is_greek_dominant_fn(b.get("text", "")))
        return g_cnt > 0 and (g_cnt / len(blks)) >= 0.30

    def _overlap_leaf(s_blks: List[Dict[str, Any]], e_blks: List[Dict[str, Any]]) -> float:
        s_all = normalize_universal_source_text(" ".join(b.get("text", "") for b in s_blks), "grc")
        e_all = normalize_universal_english_text(" ".join(b.get("text", "") for b in e_blks))
        sa, ea = extract_universal_anchors(s_all, e_all, "grc")
        sn, en = extract_universal_numerals(s_all), extract_universal_numerals(e_all)
        return pair_overlap_score_universal(sa, ea, sn, en)

    # Build a clean map of Greek-dominant source blocks by leaf
    greek_sources: Dict[int, List[Dict[str, Any]]] = {}
    all_src_leaves = set(slavonic_blocks_by_leaf.keys()) | set(greek_col_by_leaf.keys())
    for lf in all_src_leaves:
        sb = slavonic_blocks_by_leaf.get(lf, [])
        gb = greek_col_by_leaf.get(lf, [])
        if _list_is_greek(sb):
            greek_sources[lf] = sb
        elif gb:
            greek_sources[lf] = gb

    updated = dict(slavonic_blocks_by_leaf)
    for lf, e_blks in eng_units_by_leaf.items():
        if not e_blks:
            continue
        cur_s = updated.get(lf, [])
        if _list_is_greek(cur_s):
            continue
        # Facing page: evaluate offsets (-1, +1, 0) preferring -1 (left Greek -> right English) on ties
        best_cand: Optional[List[Dict[str, Any]]] = None
        best_sc = -1.0
        for off in (-1, 1, 0):
            cand = greek_sources.get(lf + off)
            if not cand:
                continue
            sc = _overlap_leaf(cand, e_blks) + (0.05 if off == -1 else 0.0)
            if sc > best_sc:
                best_sc = sc
                best_cand = cand
        if best_cand is not None:
            updated[lf] = best_cand
    return updated


# ---------------------------------------------------------------------------
# Universal Structural Barrier Extraction & Section-Anchored Multi-Card DP
# ---------------------------------------------------------------------------

def _extract_universal_barrier_key(
    text: str,
    is_source: bool,
    source_language: str,
    classify_anchor_fn: Callable[..., Dict[str, Any]],
    preceding_headers: str = "",
) -> Optional[str]:
    """
    Extracts hard cross-lingual structural barrier keys shared between source and English:
    - `ODE:<1..9>`
    - `TONE:<1..8>`
    - `SEC:<N>` (chapter / article / canon / paragraph § N)
    - `OFFICE:<name>` (short standalone office rubrics)
    """
    t = (text or "").strip()
    if not t:
        return None
    comb = f"{preceding_headers}\n{t}".strip() if preceding_headers else t
    info = classify_anchor_fn(t, is_slavonic=is_source, source_language=source_language)

    if info.get("ode_num") is not None:
        return f"ODE:{info['ode_num']}"
    if info.get("tone_num") is not None and (info.get("kind") == "RUBRIC" or len(t) < 110):
        return f"TONE:{info['tone_num']}"

    # Section / Chapter / Canon / Paragraph number barrier
    if is_source:
        norm = normalize_universal_source_text(t, source_language)
        m_sec = re.match(
            r"^(?:глава|роздил|раздел|отдел|часть|частина|канон|caput|capitulum|titulus|articulus|canon|decretum|κεφαλαιον|κεφ\.?|§)\s*([0-9]{1,3}|[ivx]{1,5})\b",
            norm,
        )
        if m_sec and len(t) < 150:
            raw_n = m_sec.group(1)
            n_val = int(raw_n) if raw_n.isdigit() else parse_roman_numeral(raw_n)
            if n_val is not None:
                return f"SEC:{n_val}"
        m_lead = re.match(r"^(?:§\s*)?(\d{1,3})\.\s+", t)
        if m_lead and 1 <= int(m_lead.group(1)) <= 300:
            return f"PARA:{int(m_lead.group(1))}"
    else:
        m_sec_e = re.search(
            r"(?:^|\n)(?:#{1,4}\s+|\*{1,2})?(?:chapter|part|section|title|article|canon|decree|§)\s*([0-9]{1,3}|[ivx]{1,5})\b",
            comb,
            re.IGNORECASE,
        )
        if m_sec_e and len(t) < 180:
            raw_n = m_sec_e.group(1)
            n_val = int(raw_n) if raw_n.isdigit() else parse_roman_numeral(raw_n)
            if n_val is not None:
                return f"SEC:{n_val}"
        m_lead_e = re.match(r"^(?:\*{1,2})?(?:§\s*)?(\d{1,3})\.(?:\*{1,2})?\s+", t)
        if m_lead_e and 1 <= int(m_lead_e.group(1)) <= 300:
            return f"PARA:{int(m_lead_e.group(1))}"

    # Standalone short office headings
    if len(t) < 75 and info.get("kind") == "RUBRIC":
        norm_check = normalize_universal_source_text(t, source_language) if is_source else normalize_universal_english_text(t)
        sa, ea = extract_universal_anchors(norm_check if is_source else "", "" if is_source else norm_check, source_language)
        ancs = sa if is_source else ea
        for off in ("vespers", "matins", "compline", "midnight", "liturgy"):
            if off in ancs:
                return f"OFFICE:{off.upper()}"
    return None


def _extract_v51_block_features(
    text: str,
    is_source: bool,
    source_language: str,
    classify_anchor_fn: Callable[..., Dict[str, Any]],
) -> Dict[str, Any]:
    clean = FN_REF_STRIP_RE.sub("", (text or "").strip()).strip()
    norm = normalize_universal_source_text(clean, source_language) if is_source else normalize_universal_english_text(clean)
    sa, ea = extract_universal_anchors(norm if is_source else "", "" if is_source else norm, source_language)
    anchors = sa if is_source else ea
    nums = extract_universal_numerals(norm)
    anc_info = classify_anchor_fn(clean, is_slavonic=is_source, source_language=source_language)
    m_lead = re.match(r"^(?:[\*>\s]*)(?:§\s*)?(\d{1,3})\.(?:\s|\*|$)", clean)
    lead_num = int(m_lead.group(1)) if m_lead else None
    is_marker = bool(is_source and RE_SRC_MARKER_LINE.match(clean))
    return {
        "anchors": anchors,
        "nums": nums,
        "lead_num": lead_num,
        "len": len(clean),
        "kind": anc_info.get("kind", "BODY"),
        "ode_num": anc_info.get("ode_num"),
        "tone_num": anc_info.get("tone_num"),
        "doxology": anc_info.get("doxology"),
        "role_tag": anc_info.get("role_tag"),
        "is_stichos": bool(anc_info.get("is_stichos")),
        "is_podoben": bool(anc_info.get("is_podoben")),
        "is_tbl": clean.startswith("|"),
        "is_marker": is_marker,
    }


def _comb_v51_feat(f1: Dict[str, Any], f2: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "anchors": f1["anchors"] | f2["anchors"],
        "nums": f1["nums"] | f2["nums"],
        "lead_num": f1["lead_num"] if f1["lead_num"] is not None else f2["lead_num"],
        "len": f1["len"] + f2["len"] + 1,
        "kind": "BODY" if ("BODY" in (f1["kind"], f2["kind"])) else f1["kind"],
        "ode_num": f1["ode_num"] if f1["ode_num"] is not None else f2["ode_num"],
        "tone_num": f1["tone_num"] if f1["tone_num"] is not None else f2["tone_num"],
        "doxology": f1["doxology"] if f1["doxology"] is not None else f2["doxology"],
        "role_tag": f1["role_tag"] if f1["role_tag"] is not None else f2["role_tag"],
        "is_stichos": f1["is_stichos"] or f2["is_stichos"],
        "is_podoben": f1["is_podoben"] or f2["is_podoben"],
        "is_tbl": f1["is_tbl"] or f2["is_tbl"],
        "is_marker": False,
    }


def _v51_pair_score(sf: Dict[str, Any], ef: Dict[str, Any]) -> float:
    if sf["is_marker"]:
        return -45.0
    if sf["kind"] == "EDITORIAL_SKIP" or ef["kind"] == "EDITORIAL_SKIP":
        return -40.0

    s_len = max(1, sf["len"])
    e_len = max(1, ef["len"])
    ratio = e_len / s_len

    a_ov = len(sf["anchors"] & ef["anchors"])
    a_un = len(sf["anchors"] | ef["anchors"])
    n_ov = len(sf["nums"] & ef["nums"])
    n_un = len(sf["nums"] | ef["nums"])

    score = 10.0

    # Anchor overlap (strongest signal, aligned with S1 & S4)
    if a_ov > 0:
        a_jac = a_ov / max(1, a_un)
        score += 36.0 * a_ov + 28.0 * a_jac
    elif a_un >= 2:
        score -= 34.0

    # Numeral overlap (aligned with S2 & S4)
    if n_ov > 0:
        score += 24.0 * min(n_ov, 4)
    elif n_un >= 2 and sf["nums"] and ef["nums"]:
        score -= 22.0

    # Leading paragraph/section number match
    if sf["lead_num"] is not None and ef["lead_num"] is not None:
        if sf["lead_num"] == ef["lead_num"]:
            score += 48.0
        else:
            score -= 22.0

    # Structural liturgical tags
    if sf["ode_num"] is not None and ef["ode_num"] is not None:
        score += 55.0 if sf["ode_num"] == ef["ode_num"] else -60.0
    if sf["tone_num"] is not None and ef["tone_num"] is not None:
        score += 28.0 if sf["tone_num"] == ef["tone_num"] else -24.0
    if sf["doxology"] is not None and ef["doxology"] is not None:
        score += 35.0 if sf["doxology"] == ef["doxology"] else -25.0
    if sf["role_tag"] is not None and ef["role_tag"] is not None:
        score += 32.0 if sf["role_tag"] == ef["role_tag"] else -18.0
    if sf["is_stichos"] and ef["is_stichos"]:
        score += 35.0
    if sf["is_podoben"] and ef["is_podoben"]:
        score += 30.0

    # Length-ratio alignment (aligned with S3)
    if ef["is_tbl"]:
        score += 14.0 if s_len >= 40 else 2.0
    elif 0.45 <= ratio <= 2.40:
        score += 20.0
    elif 0.25 <= ratio <= 3.80:
        score += 7.0
    elif s_len >= 40 and (ratio < 0.25 or ratio > 4.5):
        score -= 36.0
    else:
        score -= 8.0

    return score


def _merge_source_blocks(
    s_blocks: List[Dict[str, Any]],
    method: str,
    anchor_key: Optional[str],
) -> Dict[str, Any]:
    first = s_blocks[0]
    last = s_blocks[-1]
    text = "\n".join(b["text"] for b in s_blocks).strip()
    prov = dict(first.get("provenance") or {})
    if last.get("provenance"):
        prov["end_line"] = last["provenance"].get("end_line", prov.get("end_line"))
    prov["verbatim_source"] = text[:1200]
    return {
        "leaf": first.get("leaf"),
        "text": text,
        "is_header": False,
        "provenance": prov,
        "alignment_method": method,
        "alignment_anchor_key": anchor_key,
    }


_SUBSLICE_SPLIT_RE = re.compile(
    r"([\.!\?:;\u00b7\u0387]|:[~\-–\.])(?:\s*\[\^\d+\]|\*)*\s+(?=[А-ЯІЇЄҐѢѴѠꙊѦѪѮѰѲΑ-ΩA-Z\*])"
)


def _subslice_one_to_k(
    s_blk: Dict[str, Any],
    e_slice: List[Dict[str, Any]],
    anchor_key: Optional[str],
) -> List[Dict[str, Any]]:
    """
    Attempts clean punctuation-anchored 1-to-K sub-slicing of a single source block
    across K consecutive English blocks; falls back gracefully to shared `SECTION_ANCHORED_NW`
    witness slices if punctuation boundaries are insufficient.
    """
    k = len(e_slice)
    if k <= 1:
        return [_merge_source_blocks([s_blk], "SECTION_ANCHORED_NW", anchor_key)]

    s_txt = (s_blk.get("text") or "").strip()
    e_lens = [max(1, len((eb.get("text") or "").strip())) for eb in e_slice]
    total_e = sum(e_lens)

    cand_splits = [m.end(1) for m in _SUBSLICE_SPLIT_RE.finditer(s_txt)]
    if len(cand_splits) >= k - 1 and len(s_txt) >= 16 * k:
        chosen: List[int] = []
        prev_cut = 0
        cum_e = 0
        ok = True
        for cut_idx in range(k - 1):
            cum_e += e_lens[cut_idx]
            target_r = cum_e / total_e
            best_cut: Optional[int] = None
            best_d = 999.0
            for sp in cand_splits:
                if sp <= prev_cut + 10 or (len(s_txt) - sp) < 10 * (k - 1 - cut_idx):
                    continue
                d = abs((sp / len(s_txt)) - target_r)
                if d <= 0.38 and d < best_d:
                    best_d = d
                    best_cut = sp
            if best_cut is None:
                ok = False
                break
            chosen.append(best_cut)
            prev_cut = best_cut
        if ok:
            cuts = [0] + chosen + [len(s_txt)]
            pieces = [s_txt[cuts[idx] : cuts[idx + 1]].strip() for idx in range(k)]
            if all(len(pc) >= 8 for pc in pieces):
                out: List[Dict[str, Any]] = []
                for idx, pc in enumerate(pieces, start=1):
                    prov = dict(s_blk.get("provenance") or {})
                    prov["slice_index"] = idx
                    prov["slice_total"] = k
                    prov["verbatim_source"] = pc[:1200]
                    out.append({
                        "leaf": s_blk.get("leaf"),
                        "text": pc,
                        "is_header": False,
                        "provenance": prov,
                        "alignment_method": "SUB_SLICED_1_TO_K",
                        "alignment_anchor_key": anchor_key,
                    })
                return out

    # Fallback: attach the shared parent source block with explicit SECTION_ANCHORED_NW
    return [_merge_source_blocks([s_blk], "SECTION_ANCHORED_NW", anchor_key) for _ in range(k)]


def _align_v51_bucket(
    s_sub: List[Dict[str, Any]],
    e_sub: List[Dict[str, Any]],
    anchor_key: Optional[str],
    source_language: str,
    classify_anchor_fn: Callable[..., Dict[str, Any]],
) -> List[Optional[Dict[str, Any]]]:
    n_s = len(s_sub)
    n_e = len(e_sub)
    if n_e == 0:
        return []
    if n_s == 0:
        return [None] * n_e

    if n_e == 1:
        meth = "SECTION_ANCHORED_TABLE" if e_sub[0]["text"].lstrip().startswith("|") else (
            "MERGED_K_TO_1" if n_s > 1 else "SECTION_ANCHORED_NW"
        )
        # Filter pure page markers if real content exists alongside them
        non_markers = [b for b in s_sub if not RE_SRC_MARKER_LINE.match((b.get("text") or "").strip())]
        use_s = non_markers if non_markers else s_sub
        return [_merge_source_blocks(use_s, meth, anchor_key)]

    s_feats = [_extract_v51_block_features(b["text"], True, source_language, classify_anchor_fn) for b in s_sub]
    e_feats = [_extract_v51_block_features(b["text"], False, source_language, classify_anchor_fn) for b in e_sub]

    band = max(40, abs(n_s - n_e) + 25) if (n_s * n_e > 60000) else max(n_s, n_e) + 5
    neg_inf = -1e15
    dp: List[Dict[int, float]] = [{} for _ in range(n_s + 1)]
    back: List[Dict[int, Tuple[int, int]]] = [{} for _ in range(n_s + 1)]
    dp[0][0] = 0.0

    for i in range(n_s + 1):
        row = dp[i]
        if not row:
            continue
        expected_j = int(i * n_e / max(1, n_s))
        for j, cur in list(row.items()):
            if abs(j - expected_j) > band:
                continue
            # Skip source block (cheap for markers/rubrics/short headers)
            if i < n_s:
                if s_feats[i]["is_marker"] or s_feats[i]["kind"] in ("EDITORIAL_SKIP", "APPARATUS"):
                    skip_s = -1.0
                elif s_feats[i]["kind"] == "RUBRIC" or s_feats[i]["len"] < 45:
                    skip_s = -4.0
                else:
                    skip_s = -14.0
                nv = cur + skip_s
                if nv > dp[i + 1].get(j, neg_inf):
                    dp[i + 1][j] = nv
                    back[i + 1][j] = (i, j)
            # Skip English block (heavily penalized for BODY so bucket aligns cleanly)
            if j < n_e:
                skip_e = -2.0 if e_feats[j]["kind"] in ("EDITORIAL_SKIP", "APPARATUS") else -34.0
                nv = cur + skip_e
                if nv > dp[i].get(j + 1, neg_inf):
                    dp[i][j + 1] = nv
                    back[i][j + 1] = (i, j)
            # 1:1
            if i < n_s and j < n_e:
                sc = _v51_pair_score(s_feats[i], e_feats[j])
                nv = cur + sc
                if nv > dp[i + 1].get(j + 1, neg_inf):
                    dp[i + 1][j + 1] = nv
                    back[i + 1][j + 1] = (i, j)
            # 2:1 (merge 2 source blocks -> 1 English block)
            if i + 2 <= n_s and j < n_e:
                cf2 = _comb_v51_feat(s_feats[i], s_feats[i + 1])
                sc = _v51_pair_score(cf2, e_feats[j]) - 3.0
                nv = cur + sc
                if nv > dp[i + 2].get(j + 1, neg_inf):
                    dp[i + 2][j + 1] = nv
                    back[i + 2][j + 1] = (i, j)
            # 3:1 (merge 3 source blocks -> 1 English block)
            if i + 3 <= n_s and j < n_e:
                cf3 = _comb_v51_feat(_comb_v51_feat(s_feats[i], s_feats[i + 1]), s_feats[i + 2])
                sc = _v51_pair_score(cf3, e_feats[j]) - 8.0
                nv = cur + sc
                if nv > dp[i + 3].get(j + 1, neg_inf):
                    dp[i + 3][j + 1] = nv
                    back[i + 3][j + 1] = (i, j)
            # 1:K (1 source block -> K=2..5 English blocks)
            if i < n_s and j + 2 <= n_e and not s_feats[i]["is_marker"]:
                ce_k = e_feats[j]
                for k_span in range(2, min(6, n_e - j + 1)):
                    ce_k = _comb_v51_feat(ce_k, e_feats[j + k_span - 1])
                    penalty = 4.0 * (k_span - 1)
                    sc = _v51_pair_score(s_feats[i], ce_k) - penalty
                    nv = cur + sc
                    if nv > dp[i + 1].get(j + k_span, neg_inf):
                        dp[i + 1][j + k_span] = nv
                        back[i + 1][j + k_span] = (i, j)

    if n_e not in dp[n_s]:
        best_j = max(dp[n_s].items(), key=lambda kv: kv[1])[0] if dp[n_s] else 0
        ci, cj = n_s, best_j
    else:
        ci, cj = n_s, n_e

    res: List[Optional[Dict[str, Any]]] = [None] * n_e
    while ci > 0 or cj > 0:
        if cj not in back[ci]:
            break
        pi, pj = back[ci][cj]
        di, dj = ci - pi, cj - pj
        if di > 0 and dj == 1:
            if e_sub[pj]["text"].lstrip().startswith("|"):
                meth = "SECTION_ANCHORED_TABLE"
            elif di > 1:
                meth = "MERGED_K_TO_1"
            else:
                meth = "SECTION_ANCHORED_NW"
            non_m = [b for b in s_sub[pi:ci] if not RE_SRC_MARKER_LINE.match((b.get("text") or "").strip())]
            res[pj] = _merge_source_blocks(non_m or s_sub[pi:ci], meth, anchor_key)
        elif di == 1 and dj >= 2:
            sliced = _subslice_one_to_k(s_sub[pi], e_sub[pj:cj], anchor_key)
            for off, sb in enumerate(sliced):
                res[pj + off] = sb
        ci, cj = pi, pj

    # Rescue any skipped English BODY block inside a non-empty bucket via best local source match
    valid_s_indices = [idx for idx in range(n_s) if not s_feats[idx]["is_marker"]] or list(range(n_s))
    for j in range(n_e):
        if res[j] is None and e_feats[j]["kind"] not in ("EDITORIAL_SKIP",):
            exp_i = min(n_s - 1, max(0, int(j * n_s / max(1, n_e))))
            cand_indices = [idx for idx in valid_s_indices if abs(idx - exp_i) <= 4] or [valid_s_indices[min(len(valid_s_indices) - 1, max(0, int(j * len(valid_s_indices) / max(1, n_e))))]]
            best_i = max(cand_indices, key=lambda idx: _v51_pair_score(s_feats[idx], e_feats[j]))
            if _v51_pair_score(s_feats[best_i], e_feats[j]) >= -15.0:
                res[j] = _merge_source_blocks([s_sub[best_i]], "SECTION_ANCHORED_NW", anchor_key)

    return res


def repair_s4_adjacent_shifts(
    e_blocks: List[Dict[str, Any]],
    aligned_s: List[Optional[Dict[str, Any]]],
    source_language: str,
    window: int = 3,
    min_run_len: int = 2,
) -> List[Optional[Dict[str, Any]]]:
    """
    Deterministic post-alignment `S4_ADJACENT_SHIFT_PROOF` local repair pass.
    Whenever `>= min_run_len` consecutive paired units score strictly higher against
    `eng[i + k]` (for uniform `k in {-3..-1, +1..+3}` with `cand >= 0.35` and `gain >= 0.25`),
    re-assigns the local source blocks by shift `k` so contiguous shifted runs `>= 3`
    are eliminated deterministically.
    """
    out = list(aligned_s)
    for _pass in range(3):
        # Collect indices of paired units
        paired_idx: List[int] = []
        feats: List[Tuple[Set[str], Set[str], Set[int], Set[int], float]] = []
        for idx, (eb, sb) in enumerate(zip(e_blocks, out)):
            if sb is None:
                continue
            am = str(sb.get("alignment_method") or "")
            if am in NON_BODY_ALIGNMENT_METHODS:
                continue
            src_t = (sb.get("text") or "").strip()
            eng_t = (eb.get("text") or "").strip()
            if not src_t or not eng_t:
                continue
            sc = score_bilingual_pair_universal(src_t, eng_t, source_language)
            paired_idx.append(idx)
            feats.append((sc["s_anchors"], sc["e_anchors"], sc["s_nums"], sc["e_nums"], sc["self_score"]))

        n = len(paired_idx)
        if n < min_run_len:
            break

        best_shifts = [0] * n
        for i in range(n):
            sa, _, sn, _, base = feats[i]
            best_k = 0
            best_gain = 0.0
            for k in range(-window, window + 1):
                if k == 0:
                    continue
                j = i + k
                if 0 <= j < n:
                    _, ea_o, _, en_o, _ = feats[j]
                    cand = pair_overlap_score_universal(sa, ea_o, sn, en_o)
                    gain = cand - base
                    if gain > best_gain and cand >= 0.35 and gain >= 0.25:
                        best_gain = gain
                        best_k = k
            best_shifts[i] = best_k

        # Find contiguous runs of identical non-zero shift k
        repaired_any = False
        pos = 0
        while pos < n:
            k = best_shifts[pos]
            if k == 0:
                pos += 1
                continue
            end = pos + 1
            while end < n and best_shifts[end] == k:
                end += 1
            run_len = end - pos
            if run_len >= min_run_len:
                # Apply shift: src[r] belongs to eng[r+k]; simultaneously resolve each r's own
                # eng[r] to its best local source in [r-window..r+window] so stale src[r] is not stranded.
                orig_out = list(out)
                updates: Dict[int, Dict[str, Any]] = {}
                total_gain = 0.0
                for r in range(pos, end):
                    tgt_p = r + k
                    if 0 <= tgt_p < n:
                        src_orig_idx = paired_idx[r]
                        tgt_orig_idx = paired_idx[tgt_p]
                        sa, _, sn, _, _ = feats[r]
                        _, ea_t, _, en_t, base_t = feats[tgt_p]
                        cand_t = pair_overlap_score_universal(sa, ea_t, sn, en_t)
                        if cand_t >= base_t:
                            cand_blk = dict(orig_out[src_orig_idx] or {})
                            cand_blk["alignment_method"] = "SECTION_ANCHORED_S4_REPAIRED"
                            updates[tgt_orig_idx] = cand_blk
                            total_gain += (cand_t - base_t)
                # Fill any vacated positions in [pos..end) that were not themselves overwritten
                for r in range(pos, end):
                    r_orig = paired_idx[r]
                    if r_orig not in updates:
                        _, ea_r, _, en_r, _ = feats[r]
                        best_cand_i = None
                        best_cand_sc = -1.0
                        for c_i in range(max(0, r - window), min(n, r + window + 1)):
                            if c_i == r:
                                continue
                            sa_c, _, sn_c, _, _ = feats[c_i]
                            sc_c = pair_overlap_score_universal(sa_c, ea_r, sn_c, en_r)
                            if sc_c > best_cand_sc:
                                best_cand_sc = sc_c
                                best_cand_i = c_i
                        if best_cand_i is not None and best_cand_sc >= feats[r][4]:
                            cand_blk = dict(orig_out[paired_idx[best_cand_i]] or {})
                            cand_blk["alignment_method"] = "SECTION_ANCHORED_S4_REPAIRED"
                            updates[r_orig] = cand_blk
                if updates and total_gain > 0.0:
                    for u_idx, new_sb in updates.items():
                        out[u_idx] = new_sb
                    repaired_any = True
            pos = end

        if not repaired_any:
            break
    return out


def align_section_anchored_v51(
    s_blocks: List[Dict[str, Any]],
    e_blocks: List[Dict[str, Any]],
    leaf_num: int,
    source_language: str,
    classify_anchor_fn: Callable[..., Dict[str, Any]],
    monument_id: str = "",
) -> List[Optional[Dict[str, Any]]]:
    """
    Generalized 5-language `v5.1.0` section-anchored barrier LCS + multi-cardinality DP
    aligner with paratext tagging, `1852_doskovsky` footnote segregation, and local S4 repair.
    """
    n_e = len(e_blocks)
    if n_e == 0:
        return []

    out: List[Optional[Dict[str, Any]]] = [None] * n_e

    # 1. Segregate genuine English editorial paratext / vacat / page-marker blocks upfront
    active_e_indices: List[int] = []
    active_e_blocks: List[Dict[str, Any]] = []
    for idx, eb in enumerate(e_blocks):
        ptag = classify_english_paratext_tag(eb.get("text", ""))
        if ptag is not None:
            out[idx] = {
                "leaf": leaf_num,
                "text": "",
                "is_header": False,
                "provenance": None,
                "alignment_method": ptag,
                "alignment_anchor_key": f"LEAF_{leaf_num}_{ptag}",
            }
        else:
            active_e_indices.append(idx)
            active_e_blocks.append(eb)

    if not active_e_blocks or not s_blocks:
        return out

    # 2. Segregate interleaved bottom-of-page inline footnotes (`*)`, `1)`) on 2-up spread typika
    work_s = list(s_blocks)
    if "doskovsky" in monument_id:
        work_s, _fn_s = segregate_inline_footnote_blocks(work_s)

    # 3. Stage 1 — Hard Synchronization Barriers via Monotonic LCS
    s_anc: List[Tuple[int, str]] = []
    for i, sb in enumerate(work_s):
        ak = _extract_universal_barrier_key(sb.get("text", ""), True, source_language, classify_anchor_fn)
        if ak:
            s_anc.append((i, ak))

    e_anc: List[Tuple[int, str]] = []
    for j, eb in enumerate(active_e_blocks):
        ak = _extract_universal_barrier_key(
            eb.get("text", ""),
            False,
            source_language,
            classify_anchor_fn,
            eb.get("preceding_headers", ""),
        )
        if ak:
            e_anc.append((j, ak))

    m, n = len(s_anc), len(e_anc)
    barriers: List[Tuple[int, int, str]] = []
    if m > 0 and n > 0:
        lcs = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(m - 1, -1, -1):
            sk = s_anc[i][1]
            for j in range(n - 1, -1, -1):
                if sk == e_anc[j][1]:
                    lcs[i][j] = 1 + lcs[i + 1][j + 1]
                else:
                    lcs[i][j] = max(lcs[i + 1][j], lcs[i][j + 1])
        i = j = 0
        while i < m and j < n:
            if s_anc[i][1] == e_anc[j][1]:
                barriers.append((s_anc[i][0], e_anc[j][0], s_anc[i][1]))
                i += 1
                j += 1
            elif lcs[i + 1][j] >= lcs[i][j + 1]:
                i += 1
            else:
                j += 1

    # 4. Stage 2 — Align each barrier-bounded bucket via bilingual multi-cardinality DP
    active_aligned: List[Optional[Dict[str, Any]]] = [None] * len(active_e_blocks)
    pts = [(0, 0, f"LEAF_{leaf_num}_START")] + barriers + [(len(work_s), len(active_e_blocks), f"LEAF_{leaf_num}_END")]
    for b_idx in range(len(pts) - 1):
        s0, e0, ak = pts[b_idx]
        s1, e1, _ = pts[b_idx + 1]
        if e1 <= e0:
            continue
        s_slice = work_s[s0:s1]
        if not s_slice:
            ref_i = min(len(work_s) - 1, max(0, s0))
            s_slice = [work_s[ref_i]]
        aligned_b = _align_v51_bucket(s_slice, active_e_blocks[e0:e1], ak, source_language, classify_anchor_fn)
        for k, sb in enumerate(aligned_b):
            active_aligned[e0 + k] = sb

    # 5. Stage 3 — Deterministic leaf-level S4 adjacent-shift local repair pass
    active_aligned = repair_s4_adjacent_shifts(active_e_blocks, active_aligned, source_language, window=3, min_run_len=2)

    for orig_idx, sb in zip(active_e_indices, active_aligned):
        out[orig_idx] = sb
    return out


# ---------------------------------------------------------------------------
# Universal v5.1.0 Alignment Quality Telemetry (5-Language, Audit-Parity)
# ---------------------------------------------------------------------------

def compute_alignment_quality_summary(
    units: List[Dict[str, Any]],
    source_language: str = "cu",
) -> Dict[str, Any]:
    """
    Universal 5-language `v5.1.0` alignment quality summary.
    Computes `body_unaligned_pct` (excluding explicitly tagged paratext/apparatus/glossary),
    `s1_anchor_mismatch_count`, `s2_numeral_mismatch_count`, `s3_length_outlier_count`,
    `paired_suspicious_misaligned_pct`, and `s4_contiguous_runs_ge3`.
    """
    method_counts: Dict[str, int] = {}
    body_units = 0
    body_unaligned = 0
    non_body_counts: Dict[str, int] = {k: 0 for k in NON_BODY_ALIGNMENT_METHODS}
    paired_records: List[Dict[str, Any]] = []

    for u in units:
        am = str(u.get("alignment_method") or "UNKNOWN")
        method_counts[am] = method_counts.get(am, 0) + 1
        if am in NON_BODY_ALIGNMENT_METHODS:
            non_body_counts[am] = non_body_counts.get(am, 0) + 1
            continue
        body_units += 1
        if am == "UNALIGNED":
            body_unaligned += 1
            continue
        src = str(u.get("verbatim_source_text") or u.get("slavonic_text") or "").strip()
        eng = str(u.get("english_text") or "").strip()
        if src and eng:
            sc = score_bilingual_pair_universal(src, eng, source_language)
            sc["uid"] = str(u.get("physical_unit_id") or "")
            paired_records.append(sc)

    n = len(paired_records)
    s1_cnt = sum(1 for r in paired_records if r["s1_anchor_mismatch"])
    s2_cnt = sum(1 for r in paired_records if r["s2_numeral_mismatch"])
    s3_cnt = sum(1 for r in paired_records if r["s3_length_outlier"])
    suspicious_cnt = sum(1 for r in paired_records if r["suspicious"])

    best_shifts = [0] * n
    s4_units = 0
    for i in range(n):
        cur = paired_records[i]
        base = cur["self_score"]
        best_k = 0
        best_gain = 0.0
        for k in (-3, -2, -1, 1, 2, 3):
            j = i + k
            if 0 <= j < n:
                other = paired_records[j]
                cand = pair_overlap_score_universal(
                    cur["s_anchors"], other["e_anchors"],
                    cur["s_nums"], other["e_nums"],
                )
                gain = cand - base
                if gain > best_gain and cand >= 0.35 and gain >= 0.25:
                    best_gain = gain
                    best_k = k
        if best_k != 0:
            best_shifts[i] = best_k
            s4_units += 1

    s4_runs_ge3 = 0
    s4_sample_runs: List[Dict[str, Any]] = []
    idx = 0
    while idx < n:
        k = best_shifts[idx]
        if k == 0:
            idx += 1
            continue
        end = idx + 1
        while end < n and best_shifts[end] == k:
            end += 1
        if end - idx >= 3:
            s4_runs_ge3 += 1
            if len(s4_sample_runs) < 10:
                s4_sample_runs.append({
                    "shift_k": k,
                    "length": end - idx,
                    "start_uid": paired_records[idx]["uid"],
                    "end_uid": paired_records[end - 1]["uid"],
                })
        idx = end

    return {
        "source_language": source_language,
        "total_units": len(units),
        "body_units": body_units,
        "body_unaligned_count": body_unaligned,
        "body_unaligned_pct": round(100.0 * body_unaligned / max(1, body_units), 3),
        "editorial_glossary_count": non_body_counts.get("EDITORIAL_GLOSSARY", 0),
        "apparatus_standalone_count": non_body_counts.get("APPARATUS_STANDALONE", 0),
        "editorial_paratext_count": non_body_counts.get("EDITORIAL_PARATEXT", 0),
        "vacat_or_title_count": non_body_counts.get("VACAT_OR_TITLE", 0),
        "paired_units_checked": n,
        "s1_anchor_mismatch_count": s1_cnt,
        "s2_numeral_mismatch_count": s2_cnt,
        "s3_length_outlier_count": s3_cnt,
        "paired_suspicious_misaligned_count": suspicious_cnt,
        "paired_suspicious_misaligned_pct": round(100.0 * suspicious_cnt / max(1, n), 3),
        "s4_adjacent_shift_units": s4_units,
        "s4_contiguous_runs_ge3": s4_runs_ge3,
        "s4_sample_runs": s4_sample_runs,
        "alignment_method_counts": dict(sorted(method_counts.items())),
    }


def repair_monument_level_s4_runs(
    atomic_units: List[Dict[str, Any]],
    source_language: str,
) -> int:
    """
    Monument-level safety net after unit assembly: if any contiguous S4 shifted run `>= 3`
    spans across bucket or leaf boundaries, swaps the local `verbatim_source_text` +
    `slavonic_provenance` across the shifted run (strictly within the same or adjacent leaf)
    when doing so strictly increases total bilingual anchor+numeral score.
    Returns the number of S4 runs repaired.
    """
    repaired_runs = 0
    for _pass in range(4):
        paired_indices: List[int] = []
        records: List[Dict[str, Any]] = []
        for idx, u in enumerate(atomic_units):
            am = str(u.get("alignment_method") or "")
            if am in NON_BODY_ALIGNMENT_METHODS or am == "UNALIGNED":
                continue
            src = str(u.get("verbatim_source_text") or "").strip()
            eng = str(u.get("english_text") or "").strip()
            if src and eng:
                sc = score_bilingual_pair_universal(src, eng, source_language)
                paired_indices.append(idx)
                records.append(sc)

        n = len(records)
        if n < 3:
            break
        best_shifts = [0] * n
        for i in range(n):
            cur = records[i]
            base = cur["self_score"]
            best_k = 0
            best_gain = 0.0
            for k in (-3, -2, -1, 1, 2, 3):
                j = i + k
                if 0 <= j < n:
                    other = records[j]
                    cand = pair_overlap_score_universal(
                        cur["s_anchors"], other["e_anchors"],
                        cur["s_nums"], other["e_nums"],
                    )
                    gain = cand - base
                    if gain > best_gain and cand >= 0.35 and gain >= 0.25:
                        best_gain = gain
                        best_k = k
            best_shifts[i] = best_k

        changed = False
        pos = 0
        while pos < n:
            k = best_shifts[pos]
            if k == 0:
                pos += 1
                continue
            end = pos + 1
            while end < n and best_shifts[end] == k:
                end += 1
            if end - pos >= 3:
                def _src_payload(u_obj: Dict[str, Any]) -> Dict[str, Any]:
                    return {
                        "verbatim_source_incipit": u_obj.get("verbatim_source_incipit", ""),
                        "verbatim_source_text": u_obj.get("verbatim_source_text", ""),
                        "slavonic_incipit": u_obj.get("slavonic_incipit", ""),
                        "slavonic_stem_tier2": u_obj.get("slavonic_stem_tier2", ""),
                        "slavonic_diplomatic": u_obj.get("slavonic_diplomatic", ""),
                        "slavonic_text": u_obj.get("slavonic_text", ""),
                        "slavonic_provenance": u_obj.get("slavonic_provenance"),
                        "alignment_method": "SECTION_ANCHORED_S4_REPAIRED",
                    }

                def _leaf_int(u_obj: Dict[str, Any]) -> int:
                    return int(re.sub(r"\D", "", str(u_obj.get("leaf", "0"))) or "0")

                snap: Dict[int, Dict[str, Any]] = {}
                for r in range(pos, end):
                    tgt = r + k
                    if 0 <= tgt < n:
                        u_src = atomic_units[paired_indices[r]]
                        u_tgt = atomic_units[paired_indices[tgt]]
                        if abs(_leaf_int(u_src) - _leaf_int(u_tgt)) <= 1:
                            snap[paired_indices[tgt]] = _src_payload(u_src)
                # Resolve any vacated position r in [pos..end) without ping-ponging into shifted sources
                shifted_src_set = set(range(pos, end))
                shifted_tgt_set = {r + k for r in range(pos, end) if 0 <= r + k < n}
                for r in range(pos, end):
                    r_idx = paired_indices[r]
                    if r_idx in snap:
                        continue
                    u_r = atomic_units[r_idx]
                    lf_r = _leaf_int(u_r)
                    cur_r = records[r]
                    best_c = None
                    best_sc = -1.0
                    for c_i in range(max(0, r - 4), min(n, r + 5)):
                        if c_i in shifted_src_set or c_i in shifted_tgt_set:
                            continue
                        u_c = atomic_units[paired_indices[c_i]]
                        if abs(_leaf_int(u_c) - lf_r) > 1:
                            continue
                        sc_c = pair_overlap_score_universal(
                            records[c_i]["s_anchors"], cur_r["e_anchors"],
                            records[c_i]["s_nums"], cur_r["e_nums"],
                        )
                        if sc_c > best_sc:
                            best_sc = sc_c
                            best_c = c_i
                    if best_c is not None and best_sc > 0.0:
                        snap[r_idx] = _src_payload(atomic_units[paired_indices[best_c]])
                    else:
                        # Clean rotation: pull source from r - k if on same/adjacent leaf
                        rot_i = r - k
                        if 0 <= rot_i < n and rot_i not in shifted_src_set and abs(_leaf_int(atomic_units[paired_indices[rot_i]]) - lf_r) <= 1:
                            snap[r_idx] = _src_payload(atomic_units[paired_indices[rot_i]])
                if snap:
                    for uidx, payload in snap.items():
                        atomic_units[uidx].update(payload)
                    repaired_runs += 1
                    changed = True
            pos = end
        if not changed:
            break
    return repaired_runs


# ---------------------------------------------------------------------------
# Universal `unit_id_migration_map.json` Builder (Idempotent + 02l Coverage)
# ---------------------------------------------------------------------------

# Module-level cache for 02l_monument_ceremonial_index.json entries grouped by uppercase monument_id
_C02L_INDEX_CACHE: Dict[str, Dict[str, Dict[str, str]]] = {}
_C02L_CACHE_LOADED_PATH: Optional[str] = None


def _get_cached_02l_entries(project_root: Path, mon_upper: str) -> Dict[str, Dict[str, str]]:
    global _C02L_CACHE_LOADED_PATH
    c02l_path = project_root.parent / "Typikon Coded" / "json_db" / "02l_monument_ceremonial_index.json"
    key_p = str(c02l_path)
    if _C02L_CACHE_LOADED_PATH != key_p:
        _C02L_INDEX_CACHE.clear()
        _C02L_CACHE_LOADED_PATH = key_p
        if c02l_path.is_file():
            try:
                c02l_raw = c02l_path.read_text(encoding="utf-8")
                c02l_data = json.loads(c02l_raw)

                def _collect_all(obj: Any) -> None:
                    if isinstance(obj, dict):
                        cid = obj.get("corpus_id")
                        if isinstance(cid, str) and "." in cid:
                            parts = cid.split(".")
                            if len(parts) >= 3:
                                m_key = parts[1]
                                _C02L_INDEX_CACHE.setdefault(m_key, {}).setdefault(cid, {
                                    "rite": str(obj.get("rite") or ""),
                                    "structural_slot": str(obj.get("structural_slot") or ""),
                                    "english_excerpt": str(obj.get("english_excerpt") or ""),
                                })
                        for v in obj.values():
                            _collect_all(v)
                    elif isinstance(obj, list):
                        for it in obj:
                            _collect_all(it)

                _collect_all(c02l_data)
                for m_id_match in re.finditer(r"[A-Z]{2,5}\.([0-9]{4}[A-Z0-9_]+)\.[A-Za-z0-9_.]+", c02l_raw):
                    rid = m_id_match.group(0)
                    m_key = m_id_match.group(1)
                    _C02L_INDEX_CACHE.setdefault(m_key, {}).setdefault(rid, {"rite": "", "structural_slot": "", "english_excerpt": ""})
            except (OSError, json.JSONDecodeError):
                pass
    return dict(_C02L_INDEX_CACHE.get(mon_upper, {}))


def build_universal_unit_id_migration_map(
    monument_id: str,
    book_prefix: str,
    ws_dir: Path,
    project_root: Path,
    new_units: List[Dict[str, Any]],
    prior_corpus_data: Optional[Dict[str, Any]] = None,
    prior_migration_map: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Universal `unit_id_migration_map.json` builder for any `v5.1.0` monument.
    Maps:
      1. All prior `v5.0.0` (or prior-run) `physical_unit_id`s to new `v5.1.0` `physical_unit_id`s
         via `(cohort, leaf, English token fingerprint)`.
      2. All `Typikon Coded/json_db/02l_monument_ceremonial_index.json` IDs matching this
         monument's prefix (`<BOOK_PREFIX>.<MONUMENT_ID_UPPER>.*`).
    Chains cleanly across repeated `v5.1.0` rebuilds so original `v5.0.0` IDs are never lost.
    Attaches `legacy_v50_unit_ids` onto matched units in-place.
    """
    _STOP = {"the", "and", "for", "with", "that", "from", "this", "are", "unto", "thy", "thee", "thou"}

    def _toks(txt: str) -> Set[str]:
        return {w for w in re.findall(r"[a-z0-9]{3,}", (txt or "").lower()) if w not in _STOP}

    new_by_id: Dict[str, Dict[str, Any]] = {}
    new_by_cohort_leaf: Dict[Tuple[int, str], List[Tuple[str, Set[str]]]] = {}
    new_by_cohort: Dict[int, List[Tuple[str, Set[str]]]] = {}
    new_fn_by_num: Dict[int, str] = {}

    for u in new_units:
        pid = str(u.get("physical_unit_id") or "")
        if not pid:
            continue
        new_by_id[pid] = u
        coh = int(u.get("cohort", 0) or 0)
        lf = str(u.get("leaf") or "")
        tks = _toks(str(u.get("english_text") or ""))
        new_by_cohort_leaf.setdefault((coh, lf), []).append((pid, tks))
        new_by_cohort.setdefault(coh, []).append((pid, tks))
        if coh == 0:
            m_fn = re.search(r"\.FN\.(\d+)$", pid)
            if m_fn:
                new_fn_by_num[int(m_fn.group(1))] = pid

    def _best_match(coh: int, lf: str, query_text: str, rel_pos: float) -> Tuple[str, float]:
        pool = new_by_cohort_leaf.get((coh, lf)) or new_by_cohort.get(coh)
        if not pool:
            # Fallback to any cohort
            if not new_units:
                return "", 0.0
            idx_fb = min(len(new_units) - 1, max(0, int(rel_pos * len(new_units))))
            return str(new_units[idx_fb].get("physical_unit_id") or ""), 0.0
        q_toks = _toks(query_text)
        n_pool = max(1, len(pool))
        best_pid = pool[min(n_pool - 1, max(0, int(rel_pos * n_pool)))][0]
        best_score = -1.0
        for idx, (pid, p_toks) in enumerate(pool):
            pos_bonus = max(0.0, 0.12 - 0.12 * abs((idx / n_pool) - rel_pos))
            if q_toks and p_toks:
                ov = len(q_toks & p_toks)
                if ov == 0 and best_score > 0.25:
                    continue
                sc = (ov / max(1, len(q_toks | p_toks))) + pos_bonus
            else:
                sc = pos_bonus
            if sc > best_score:
                best_score = sc
                best_pid = pid
        return best_pid, round(max(0.0, best_score), 4)

    legacy_to_new: Dict[str, str] = {}
    new_to_legacy: Dict[str, List[str]] = {}
    prior_units_mapped = 0

    # 1. Map prior on-disk corpus units (preferring exact ID match when unchanged!)
    if isinstance(prior_corpus_data, dict):
        prior_units = prior_corpus_data.get("units", [])
        prior_units_mapped = len(prior_units)
        coh_totals: Dict[int, int] = {}
        for pu in prior_units:
            c = int(pu.get("cohort", 0) or 0)
            coh_totals[c] = coh_totals.get(c, 0) + 1
        coh_seen: Dict[int, int] = {}
        for pu in prior_units:
            old_pid = str(pu.get("physical_unit_id") or "")
            if not old_pid:
                continue
            c = int(pu.get("cohort", 0) or 0)
            lf = str(pu.get("leaf") or "")
            idx_c = coh_seen.get(c, 0)
            coh_seen[c] = idx_c + 1
            if old_pid in new_by_id:
                tgt = old_pid
            elif c == 0:
                m_fn = re.search(r"\.FN\.(\d+)$", old_pid)
                if m_fn and int(m_fn.group(1)) in new_fn_by_num:
                    tgt = new_fn_by_num[int(m_fn.group(1))]
                else:
                    tgt, _ = _best_match(0, lf, str(pu.get("english_text") or ""), idx_c / max(1, coh_totals[c]))
            else:
                tgt, _ = _best_match(c, lf, str(pu.get("english_text") or ""), idx_c / max(1, coh_totals[c]))
            if tgt:
                legacy_to_new[old_pid] = tgt
                if old_pid != tgt:
                    new_to_legacy.setdefault(tgt, []).append(old_pid)

    # Chain any existing prior_migration_map entries so repeated v5.1.0 runs stay idempotent
    if isinstance(prior_migration_map, dict):
        old_chain = prior_migration_map.get("legacy_to_v51_map", {})
        if isinstance(old_chain, dict):
            for orig_id, prev_tgt in old_chain.items():
                if orig_id not in legacy_to_new:
                    chained = legacy_to_new.get(prev_tgt, prev_tgt if prev_tgt in new_by_id else "")
                    if chained:
                        legacy_to_new[orig_id] = chained
                        if orig_id != chained:
                            new_to_legacy.setdefault(chained, []).append(orig_id)

    # 2. Fetch cached Typikon Coded 02l_monument_ceremonial_index.json IDs for this monument
    mon_upper = monument_id.upper()
    c02l_entries = _get_cached_02l_entries(project_root, mon_upper)

    matched_02l_ids: Dict[str, Dict[str, Any]] = {}
    for cid, meta in sorted(c02l_entries.items()):
        if cid in new_by_id:
            legacy_to_new[cid] = cid
            matched_02l_ids[cid] = {"v51_unit_id": cid, "source": "exact_id_match"}
            continue
        if cid in legacy_to_new:
            tgt = legacy_to_new[cid]
            matched_02l_ids[cid] = {"v51_unit_id": tgt, "source": "prior_v50_direct"}
            continue
        m_c = re.search(r"\.C(\d+)\.", cid)
        m_p = re.search(r"\.(P\d+)\.", cid, re.I)
        m_u = re.search(r"\.U(\d+)$", cid)
        coh_guess = int(m_c.group(1)) if m_c else 1
        lf_guess = f"p{int(m_p.group(1)[1:])}" if m_p else ""
        u_num = int(m_u.group(1)) if m_u else 1
        rel_p = min(0.99, u_num / max(1, len(new_by_cohort.get(coh_guess, [])) or 50))
        q_txt = f"{meta.get('structural_slot', '')} {meta.get('english_excerpt', '')}".strip()
        tgt, conf = _best_match(coh_guess, lf_guess, q_txt, rel_p)
        if tgt:
            legacy_to_new[cid] = tgt
            if cid != tgt:
                new_to_legacy.setdefault(tgt, []).append(cid)
            matched_02l_ids[cid] = {
                "v51_unit_id": tgt,
                "cohort": coh_guess,
                "confidence": conf,
                "source": "02l_excerpt_match",
            }

    # Attach legacy_v50_unit_ids onto matched units (and preserve any existing legacy_v45_unit_ids)
    for pid, old_ids in new_to_legacy.items():
        if pid in new_by_id:
            new_by_id[pid]["legacy_v50_unit_ids"] = sorted(set(old_ids))

    return {
        "schema_version": "5.1.0",
        "monument_id": monument_id,
        "book_prefix": book_prefix,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_v51_units": len(new_units),
        "prior_v50_units_mapped": prior_units_mapped,
        "ceremonial_02l_ids_total": len(c02l_entries),
        "ceremonial_02l_ids_mapped": len(matched_02l_ids),
        "legacy_to_v51_map": legacy_to_new,
        "ceremonial_02l_resolution": matched_02l_ids,
    }
