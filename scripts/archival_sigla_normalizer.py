#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Idempotent Archival Repositories & Shelfmark Sigla Normalizer
=================================================================
Backed by data/dictionaries/archival_repositories_authority.json (36 repositories
across Slavic/Central-European and Byzantine/Eastern-Mediterranean/Western tiers).
Guarantees idempotency: normalize_archival_sigla(normalize_archival_sigla(s)) == normalize_archival_sigla(s).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_AUTHORITY_PATH = PROJECT_ROOT / "data" / "dictionaries" / "archival_repositories_authority.json"

_BRACKETED_FORMERLY_RE = re.compile(r"\[(?:formerly|раніше|ранее)[^\]]*\]|\([^)]*(?:formerly|раніше|ранее)[^)]*\)", re.IGNORECASE)


def load_archival_authority(path: Optional[Path] = None) -> Dict[str, Any]:
    target = path or DEFAULT_AUTHORITY_PATH
    if not target.is_file():
        return {"version": "2.0", "repositories": []}
    return json.loads(target.read_text(encoding="utf-8"))


def _build_alias_rules(authority: Dict[str, Any]) -> List[Tuple[re.Pattern[str], str, str]]:
    rules: List[Tuple[re.Pattern[str], str, str]] = []
    for repo in authority.get("repositories", []):
        canon_short = str(repo.get("canonical_short") or "").strip()
        repo_id = str(repo.get("id") or "").strip()
        for alias in repo.get("idempotent_short_aliases", []):
            a_str = str(alias or "").strip()
            if not a_str or a_str == canon_short:
                continue
            pat = re.compile(rf"(?<!\[formerly )(?<![A-Za-z0-9_]){re.escape(a_str)}(?![A-Za-z0-9_])")
            rules.append((pat, canon_short, repo_id))
    return rules


def normalize_archival_sigla(text: str, authority: Optional[Dict[str, Any]] = None) -> str:
    """
    Idempotently normalizes legacy archival abbreviations (e.g. TsNB -> NBUV,
    DIM/SHM -> GIM, DBR/RSL/GBL -> RGB, GPB -> RNB [NLR], LNB -> LNNBU Stefanyk)
    outside '[formerly ...]' or '(..., formerly ...)' historical glosses.
    """
    if not text:
        return text
    auth = authority if authority is not None else load_archival_authority()
    rules = _build_alias_rules(auth)
    if not rules:
        return text

    protected_spans: List[str] = []

    def _mask(match: re.Match[str]) -> str:
        idx = len(protected_spans)
        protected_spans.append(match.group(0))
        return f"__ARCH_MASK_{idx}__"

    masked = _BRACKETED_FORMERLY_RE.sub(_mask, text)
    for pat, canon_short, _ in rules:
        # Also avoid rewriting if the canonical prefix immediately precedes it
        def _repl(m: re.Match[str], cs: str = canon_short) -> str:
            start = m.start()
            prefix = masked[max(0, start - len(cs) - 4) : start]
            if cs in prefix:
                return m.group(0)
            return cs

        masked = pat.sub(_repl, masked)

    for idx, orig in enumerate(protected_spans):
        masked = masked.replace(f"__ARCH_MASK_{idx}__", orig)
    return masked


def detect_cited_repositories(text: str, authority: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Returns deduplicated repository records matched inside `text`."""
    if not text:
        return []
    auth = authority if authority is not None else load_archival_authority()
    hits: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for repo in auth.get("repositories", []):
        repo_id = str(repo.get("id") or "")
        tokens = [repo.get("canonical_short", "")] + list(repo.get("aliases", []))
        for tok in tokens:
            t = str(tok or "").strip()
            if len(t) < 2:
                continue
            if re.search(rf"(?<![A-Za-zА-Яа-яІіЇїЄєҐґ0-9_]){re.escape(t)}(?![A-Za-zА-Яа-яІіЇїЄєҐґ0-9_])", text):
                if repo_id not in seen:
                    seen.add(repo_id)
                    hits.append(
                        {
                            "id": repo_id,
                            "tier": repo.get("tier", ""),
                            "canonical_short": repo.get("canonical_short", ""),
                            "first_mention_en": repo.get("first_mention_en", ""),
                            "matched_token": t,
                        }
                    )
                break
    return hits
