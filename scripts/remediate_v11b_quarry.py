#!/usr/bin/env python3
"""Campaign v11B Translation Quarry Remediation CLI.

Executes deterministic, SHA-256-verified cold evictions, quarantine ledgering,
atomic monument directory modularization, Draft/Cohorts/Final convergence,
and SGC-11 corpus coordinate re-emission across Translation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
HUB_SCRIPTS_DIR = PROJECT_ROOT.parent / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(HUB_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(HUB_SCRIPTS_DIR))

from concurrency_lock import atomic_write_json, atomic_write_text

REGISTRY_FILE = PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json"
DEFAULT_QUARANTINE_REL = Path("_antigravity_cold_evictions") / "translation_v11_quarantine"

ORPHAN_BARE_SLUG_DIRS: Tuple[str, ...] = (
    "1581_ostroh_bible_trebnyk_supplement",
    "1581_ostroh_horologion",
    "1619_kyiv_anthologion",
    "1619_kyiv_lavra_anthologion",
    "1625_kyiv_akathists",
    "1625_kyiv_lavra_akathistnik",
    "1627_kyiv_lavra_triod_postnaya",
    "1627_kyiv_triodion",
    "1631_kyiv_lavra_triod_tsvetnaya",
    "1631_kyiv_pentecostarion",
)

DEEPSEEK_EMPTY_STUBS: Tuple[str, ...] = (
    "docs/historical_artifacts/92dae9b2_branch_triage_backup_before_rewrite.md",
    "docs/historical_artifacts/92dae9b2_branch_triage_main.md",
)


def _clear_win_readonly(path_str: str) -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(path_str, 0x80)
        except OSError:
            pass
    try:
        os.chmod(path_str, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
    except OSError:
        pass


def _force_rmtree(path: Path) -> None:
    def _onexc(func: Any, p: str, _exc: Any) -> None:
        _clear_win_readonly(p)
        func(p)

    _clear_win_readonly(str(path))
    shutil.rmtree(path, onexc=_onexc)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _load_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _resolve_monument_ws(reg: Dict[str, Any], monument_id: str) -> Path:
    mon_info = reg.get("monuments", {}).get(monument_id, {})
    ws_rel = mon_info.get("workspace_dir", f"Liturgical Monuments/{monument_id}")
    cand = PROJECT_ROOT / ws_rel
    if cand.is_dir():
        return cand
    alt = PROJECT_ROOT / "Liturgical Monuments" / monument_id
    return alt


def _copy_with_sha256(src: Path, dst: Path, category: str) -> Dict[str, Any]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_sha = _sha256_file(src)
    shutil.copy2(src, dst)
    dst_sha = _sha256_file(dst)
    if src_sha != dst_sha:
        raise RuntimeError(f"QUARANTINE_SHA_MISMATCH: {src} != {dst}")
    return {
        "source_rel_path": src.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix(),
        "quarantine_rel_path": dst.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix(),
        "sha256": src_sha,
        "size_bytes": dst.stat().st_size,
        "category": category,
    }


def _strip_synthetic_footnotes_from_body(text: str, *, preserve_complete_header: bool = False) -> str:
    # Remove appended ### Notes or # FOOTNOTES AND SCHOLARLY COMMENTARY sections
    if preserve_complete_header:
        parts = re.split(r"\n#\s*FOOTNOTES AND SCHOLARLY COMMENTARY\b", text, maxsplit=1, flags=re.IGNORECASE)
        body = parts[0]
    else:
        parts = re.split(
            r"\n(?:---\s*\n\s*### Notes\b|#\s*FOOTNOTES AND SCHOLARLY COMMENTARY\b)",
            text,
            maxsplit=1,
            flags=re.IGNORECASE,
        )
        body = parts[0]
    cleaned_lines: List[str] = []
    for ln in body.splitlines():
        if re.match(r"^\s*\[\^\d+\]:", ln):
            continue
        cleaned_lines.append(re.sub(r"[ \t]*\[\^\d+\]", "", ln))
    out = "\n".join(cleaned_lines).rstrip() + "\n"
    if preserve_complete_header:
        out += "\n# FOOTNOTES AND SCHOLARLY COMMENTARY\n"
    return out


def evict_octoechos_synthetic_scaffolds(quarantine_dir: Path) -> Dict[str, Any]:
    """Evict the 11,218 synthetic unprinted footnote scaffolds from 1895_lviv_octoechos."""
    reg = _load_json(REGISTRY_FILE, {"monuments": {}})
    ws = _resolve_monument_ws(reg, "1895_lviv_octoechos")
    if not ws.is_dir():
        raise FileNotFoundError(f"1895_lviv_octoechos workspace not found at {ws}")

    fn_quarantine_dir = quarantine_dir / "1895_lviv_octoechos_synthetic_footnotes"
    manifest_entries: List[Dict[str, Any]] = []

    fn_files_to_evict: List[Path] = []
    draft_dir = ws / "Draft"
    if draft_dir.is_dir():
        fn_files_to_evict.extend(sorted(draft_dir.glob("*_footnotes.txt")))
    for rel_fn in (
        Path("Final") / "1895_lviv_octoechos_footnotes.txt",
        Path("Final") / "Final_footnotes.txt",
        Path("Final MD") / "1895_lviv_octoechos_footnotes.md",
    ):
        cand = ws / rel_fn
        if cand.is_file():
            fn_files_to_evict.append(cand)

    draft_scaffold_count = 0
    final_md_scaffold_count = 0
    for fpath in fn_files_to_evict:
        rel_inside = fpath.relative_to(ws)
        dst_q = fn_quarantine_dir / rel_inside
        txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
        def_count = sum(1 for ln in txt.splitlines() if re.match(r"^\s*\[\^\d+\]:", ln))
        if def_count == 0 and dst_q.is_file():
            # Preserve already-quarantined original if workspace copy was stripped in an earlier partial pass
            q_txt = dst_q.read_text(encoding="utf-8-sig", errors="replace")
            q_def_count = sum(1 for ln in q_txt.splitlines() if re.match(r"^\s*\[\^\d+\]:", ln))
            if q_def_count > 0:
                def_count = q_def_count
                rec = {
                    "source_rel_path": fpath.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix(),
                    "quarantine_rel_path": dst_q.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix(),
                    "sha256": _sha256_file(dst_q),
                    "size_bytes": dst_q.stat().st_size,
                    "category": "synthetic_unprinted_footnote_scaffold",
                }
            else:
                rec = _copy_with_sha256(fpath, dst_q, "synthetic_unprinted_footnote_scaffold")
        else:
            rec = _copy_with_sha256(fpath, dst_q, "synthetic_unprinted_footnote_scaffold")
        rec["footnote_definitions_count"] = def_count
        manifest_entries.append(rec)
        if "Draft" in rel_inside.parts:
            draft_scaffold_count += def_count
        if fpath.name == "1895_lviv_octoechos_footnotes.md":
            final_md_scaffold_count = def_count

        if fpath.suffix == ".md":
            if txt != "# FOOTNOTES AND SCHOLARLY COMMENTARY\n":
                atomic_write_text(fpath, "# FOOTNOTES AND SCHOLARLY COMMENTARY\n")
        elif txt != "":
            atomic_write_text(fpath, "")

    stripped_body_files = 0
    for sub_dir, pat, is_complete in (
        (ws / "Draft", "*_raw_draft.md", False),
        (ws / "Cohorts", "*_cohort*.md", False),
        (ws / "Final", "*_cohort*.txt", False),
        (ws / "Final", "*_part*.txt", False),
        (ws / "Final", "*_complete.txt", False),
        (ws / "Final MD", "*_part*.md", False),
        (ws / "Final MD", "*_complete.md", True),
    ):
        if not sub_dir.is_dir():
            continue
        for bf in sorted(sub_dir.glob(pat)):
            raw_b = bf.read_text(encoding="utf-8-sig")
            if re.search(r"\[\^\d+\]", raw_b) or "### Notes" in raw_b or "FOOTNOTES AND SCHOLARLY COMMENTARY" in raw_b:
                cleaned = _strip_synthetic_footnotes_from_body(raw_b, preserve_complete_header=is_complete)
                if cleaned != raw_b:
                    atomic_write_text(bf, cleaned)
                    stripped_body_files += 1

    return {
        "evicted_scaffold_count": max(draft_scaffold_count, final_md_scaffold_count),
        "draft_scaffold_count": draft_scaffold_count,
        "final_md_scaffold_count": final_md_scaffold_count,
        "stripped_body_files": stripped_body_files,
        "manifest_entries": manifest_entries,
    }


def _extract_leaf_blocks_map(folder: Path, glob_pat: str) -> Dict[int, str]:
    blocks: Dict[int, str] = {}
    if not folder.is_dir():
        return blocks
    leaf_re = re.compile(r"^===\s*LEAF\s+p?(\d+)(?:\s*\([^=\n]*\))?\s*===", re.IGNORECASE)
    for fp in sorted(folder.glob(glob_pat)):
        cur_leaf: int | None = None
        cur_lines: List[str] = []
        for ln in fp.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = leaf_re.match(ln.strip())
            if m:
                if cur_leaf is not None:
                    blocks[cur_leaf] = "\n".join(cur_lines).strip()
                cur_leaf = int(m.group(1))
                cur_lines = []
            elif cur_leaf is not None:
                cur_lines.append(ln)
        if cur_leaf is not None:
            blocks[cur_leaf] = "\n".join(cur_lines).strip()
    return blocks


def quarantine_unresolved_and_stubs(quarantine_dir: Path) -> Dict[str, Any]:
    """Quarantine 1,236 QUEUED_FOR_ARGON leaves, 10 orphan bare-slug dirs, 2 DeepSeek stubs, and raster backups."""
    reg = _load_json(REGISTRY_FILE, {"monuments": {}})
    manifest_entries: List[Dict[str, Any]] = []
    redo_items: List[Dict[str, Any]] = []

    # 1. Quarantine 1,236 QUEUED_FOR_ARGON leaves
    q_leaves_dir = quarantine_dir / "queued_for_argon_leaves"
    q_leaves_dir.mkdir(parents=True, exist_ok=True)
    total_queued_leaves = 0

    for mon_id, mon_info in sorted(reg.get("monuments", {}).items()):
        ws = _resolve_monument_ws(reg, mon_id)
        aq_path = ws / "Audit_Reports" / "argon_review_queue.json"
        if not aq_path.is_file():
            continue
        aq_data = _load_json(aq_path, {})
        items = [
            it
            for it in (aq_data.get("items") or [])
            if isinstance(it, dict) and it.get("status") in ("QUEUED_FOR_ARGON", "QUARANTINED_FOR_ARGON")
        ]
        if not items:
            continue

        snap_aq = q_leaves_dir / f"{mon_id}_argon_review_queue.json"
        manifest_entries.append(_copy_with_sha256(aq_path, snap_aq, "argon_review_queue_snapshot"))

        src_map = _extract_leaf_blocks_map(ws / "Source Text", "*_source.txt")
        coh_map = _extract_leaf_blocks_map(ws / "Cohorts", "*_cohort*.md")
        drf_map = _extract_leaf_blocks_map(ws / "Draft", "*_raw_draft.md")

        bundle_leaves: List[Dict[str, Any]] = []
        for it in sorted(items, key=lambda x: int(x.get("leaf_num", 0))):
            lf = int(it.get("leaf_num", 0))
            bundle_leaves.append(
                {
                    "leaf_num": lf,
                    "cohort": it.get("cohort"),
                    "status": it.get("status"),
                    "reasons": it.get("reasons", []),
                    "source_text": src_map.get(lf, ""),
                    "cohorts_text": coh_map.get(lf, ""),
                    "draft_text": drf_map.get(lf, ""),
                }
            )
            total_queued_leaves += 1

        bundle_path = q_leaves_dir / f"{mon_id}_queued_leaves.json"
        atomic_write_json(
            bundle_path,
            {
                "monument_id": mon_id,
                "quarantined_count": len(bundle_leaves),
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "leaves": bundle_leaves,
            },
        )
        bundle_sha = _sha256_file(bundle_path)
        bundle_rel = bundle_path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
        manifest_entries.append(
            {
                "source_rel_path": aq_path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix(),
                "quarantine_rel_path": bundle_rel,
                "sha256": bundle_sha,
                "size_bytes": bundle_path.stat().st_size,
                "category": "queued_for_argon_leaf_bundle",
                "leaf_count": len(bundle_leaves),
            }
        )
        for bl in bundle_leaves:
            redo_items.append(
                {
                    "redo_type": "QUEUED_FOR_ARGON_LEAF",
                    "monument_id": mon_id,
                    "leaf_num": bl["leaf_num"],
                    "cohort": bl["cohort"],
                    "status": bl["status"],
                    "reasons": bl["reasons"],
                    "quarantine_artifact": bundle_rel,
                    "quarantine_sha256": bundle_sha,
                }
            )

        # Demote ready_for_comparison_ingest in codex_registry.json
        pss = mon_info.get("pipeline_sync_state")
        if isinstance(pss, dict):
            pss["ready_for_comparison_ingest"] = False
            pss["stage"] = "QUARANTINED_UNRESOLVED_ARGON"
            pss["verification_tier"] = "schema_valid"

    atomic_write_json(REGISTRY_FILE, reg)

    # 2. Quarantine 10 orphan bare-slug skeleton directories (deprecated flash state stubs)
    orphan_dir_root = quarantine_dir / "orphan_bare_slug_stubs"
    evicted_orphans = 0
    for slug in ORPHAN_BARE_SLUG_DIRS:
        cand = PROJECT_ROOT / "Liturgical Monuments" / slug
        if not cand.is_dir() or slug in reg.get("monuments", {}):
            continue
        files = [f for f in cand.rglob("*") if f.is_file()]
        for f in files:
            rel_sub = f.relative_to(cand)
            rec = _copy_with_sha256(f, orphan_dir_root / slug / rel_sub, "orphan_bare_slug_stub")
            manifest_entries.append(rec)
            if f.name == "orchestrator_state.json":
                redo_items.append(
                    {
                        "redo_type": "ORPHAN_BARE_SLUG_STUB",
                        "monument_id": slug,
                        "quarantine_artifact": rec["quarantine_rel_path"],
                        "quarantine_sha256": rec["sha256"],
                    }
                )
        _force_rmtree(cand)
        evicted_orphans += 1

    # 3. Quarantine 2 empty 39-byte DeepSeek-V4-Pro stubs
    ds_root = quarantine_dir / "deepseek_empty_stubs"
    evicted_ds = 0
    for rel_stub in DEEPSEEK_EMPTY_STUBS:
        cand = PROJECT_ROOT / rel_stub
        if cand.is_file():
            rec = _copy_with_sha256(cand, ds_root / cand.name, "deepseek_empty_stub")
            manifest_entries.append(rec)
            cand.unlink()
            evicted_ds += 1

    # 4. Quarantine duplicate raster backup folders inside Source Text/
    raster_root = quarantine_dir / "raster_backup_folders"
    evicted_raster_dirs = 0
    lm_dir = PROJECT_ROOT / "Liturgical Monuments"
    for pat in ("*legacy_backup*", "*temp_old*"):
        for d in sorted(lm_dir.rglob(pat)):
            if not d.is_dir():
                continue
            rel_from_lm = d.relative_to(lm_dir)
            for f in sorted(d.rglob("*")):
                if f.is_file():
                    rec = _copy_with_sha256(f, raster_root / rel_from_lm / f.relative_to(d), "duplicate_raster_backup")
                    manifest_entries.append(rec)
            _force_rmtree(d)
            evicted_raster_dirs += 1

    return {
        "total_queued_leaves": total_queued_leaves,
        "evicted_orphan_dirs": evicted_orphans,
        "evicted_deepseek_stubs": evicted_ds,
        "evicted_raster_backup_dirs": evicted_raster_dirs,
        "manifest_entries": manifest_entries,
        "redo_items": redo_items,
    }


def _rewrite_path_strings_in_obj(obj: Any, replacements: List[Tuple[str, str]]) -> Any:
    if isinstance(obj, dict):
        return {k: _rewrite_path_strings_in_obj(v, replacements) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rewrite_path_strings_in_obj(v, replacements) for v in obj]
    if isinstance(obj, str):
        out = obj
        for old_s, new_s in replacements:
            if old_s in out:
                out = out.replace(old_s, new_s)
        return out
    return obj


def modularize_monuments_and_converge_tiers(quarantine_dir: Path) -> Dict[str, Any]:
    """Rename legacy Monument dirs to <monument_id>, update 136 registry pointers, and converge Draft/Cohorts/Final."""
    reg = _load_json(REGISTRY_FILE, {"monuments": {}})
    mons = reg.get("monuments", {})
    lm_dir = PROJECT_ROOT / "Liturgical Monuments"

    renames: List[Dict[str, str]] = []
    replacements: List[Tuple[str, str]] = []

    for mon_id, mon_info in mons.items():
        old_ws_rel = str(mon_info.get("workspace_dir") or f"Liturgical Monuments/{mon_id}")
        new_ws_rel = f"Liturgical Monuments/{mon_id}"
        old_ws = PROJECT_ROOT / old_ws_rel
        new_ws = lm_dir / mon_id

        if old_ws.is_dir() and old_ws.resolve() != new_ws.resolve():
            if new_ws.exists():
                raise FileExistsError(f"Target canonical workspace already exists: {new_ws}")
            old_dir_name = old_ws.name
            img_dir_before = (old_ws / "Source Text" / "images").exists()
            old_ws.rename(new_ws)
            img_dir_after = (new_ws / "Source Text" / "images").exists()
            if img_dir_before and not img_dir_after:
                raise RuntimeError(f"NTFS junction lost during rename: {old_ws} -> {new_ws}")
            renames.append(
                {
                    "monument_id": mon_id,
                    "old_workspace_dir": old_ws_rel,
                    "new_workspace_dir": new_ws_rel,
                }
            )
            replacements.append((f"Liturgical Monuments/{old_dir_name}", new_ws_rel))
            replacements.append((old_dir_name, mon_id))

        mon_info["workspace_dir"] = new_ws_rel
        pss = mon_info.get("pipeline_sync_state")
        if isinstance(pss, dict):
            mon_info["pipeline_sync_state"] = _rewrite_path_strings_in_obj(pss, replacements)

    # Sort replacements longest-first to avoid partial prefix collisions
    replacements.sort(key=lambda pair: len(pair[0]), reverse=True)
    for mon_id, mon_info in mons.items():
        pss = mon_info.get("pipeline_sync_state")
        if isinstance(pss, dict):
            mon_info["pipeline_sync_state"] = _rewrite_path_strings_in_obj(pss, replacements)

    atomic_write_json(REGISTRY_FILE, reg)
    rename_manifest_path = quarantine_dir / "monument_rename_manifest.json"
    atomic_write_json(
        rename_manifest_path,
        {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "renamed_count": len(renames),
            "total_registry_entries_standardized": len(mons),
            "renames": renames,
        },
    )

    # Resolve Draft/Cohorts/Final divergence across all cohort-based monuments
    tier_backup_dir = quarantine_dir / "tier_divergence_backups"
    manifest_entries: List[Dict[str, Any]] = []
    synced_drafts = 0
    synced_finals = 0

    for mon_id, mon_info in mons.items():
        if mon_info.get("status") != "completed":
            continue
        ws = PROJECT_ROOT / mon_info["workspace_dir"]
        coh_dir = ws / "Cohorts"
        drf_dir = ws / "Draft"
        fin_dir = ws / "Final"
        if not coh_dir.is_dir():
            continue
        for cf in sorted(coh_dir.glob("*_cohort*.md")):
            m_c = re.search(r"cohort(\d+)", cf.name, re.I)
            if not m_c:
                continue
            c_num = int(m_c.group(1))
            c_bytes = cf.read_bytes()
            c_sha = hashlib.sha256(c_bytes).hexdigest()

            df = drf_dir / f"{mon_id}_cohort{c_num}_raw_draft.md"
            if drf_dir.is_dir():
                if df.is_file() and hashlib.sha256(df.read_bytes()).hexdigest() != c_sha:
                    manifest_entries.append(
                        _copy_with_sha256(df, tier_backup_dir / mon_id / "Draft" / df.name, "diverged_draft_backup")
                    )
                    shutil.copy2(cf, df)
                    synced_drafts += 1

            ff = fin_dir / f"{mon_id}_cohort{c_num}.txt"
            if fin_dir.is_dir():
                if ff.is_file() and hashlib.sha256(ff.read_bytes()).hexdigest() != c_sha:
                    manifest_entries.append(
                        _copy_with_sha256(ff, tier_backup_dir / mon_id / "Final" / ff.name, "diverged_final_txt_backup")
                    )
                    shutil.copy2(cf, ff)
                    synced_finals += 1

    # Update telemetry ledger JSON/MD pointers if they reference renamed folders
    for rel_ledger in (
        "Audit_Reports/CROSS_MONUMENT_TELEMETRY_LEDGER.json",
        "Audit_Reports/CROSS_MONUMENT_TELEMETRY_LEDGER.md",
        "Audit_Reports/ARTIFACT_REGISTRY.md",
    ):
        lp = PROJECT_ROOT / rel_ledger
        if not lp.is_file() or not replacements:
            continue
        txt = lp.read_text(encoding="utf-8-sig")
        new_txt = txt
        for old_s, new_s in replacements:
            if old_s in new_txt:
                new_txt = new_txt.replace(old_s, new_s)
        if new_txt != txt:
            atomic_write_text(lp, new_txt)

    return {
        "renamed_directories": len(renames),
        "registry_entries_standardized": len(mons),
        "synced_draft_files": synced_drafts,
        "synced_final_txt_files": synced_finals,
        "rename_manifest_path": str(rename_manifest_path.relative_to(PROJECT_ROOT)),
        "manifest_entries": manifest_entries,
    }


def _merge_quarantine_manifests(
    quarantine_dir: Path,
    *,
    new_evictions: List[Dict[str, Any]],
    new_redo: List[Dict[str, Any]],
    summary_updates: Dict[str, Any],
) -> None:
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    ev_path = quarantine_dir / "eviction_manifest.json"
    rq_path = quarantine_dir / "redo_queue.json"

    ev_doc = _load_json(
        ev_path,
        {
            "schema_version": "11.0",
            "campaign_id": "campaign_v11b_spine_and_modular_standard_freeze",
            "spoke": "Translation",
            "entries": [],
        },
    )
    rq_doc = _load_json(
        rq_path,
        {
            "schema_version": "11.0",
            "campaign_id": "campaign_v11b_spine_and_modular_standard_freeze",
            "spoke": "Translation",
            "items": [],
        },
    )

    existing_ev_keys = {(e.get("quarantine_rel_path"), e.get("sha256")) for e in ev_doc.get("entries", [])}
    for e in new_evictions:
        k = (e.get("quarantine_rel_path"), e.get("sha256"))
        if k not in existing_ev_keys:
            ev_doc.setdefault("entries", []).append(e)
            existing_ev_keys.add(k)

    existing_rq_keys = {(r.get("redo_type"), r.get("monument_id"), r.get("leaf_num")) for r in rq_doc.get("items", [])}
    for r in new_redo:
        k = (r.get("redo_type"), r.get("monument_id"), r.get("leaf_num"))
        if k not in existing_rq_keys:
            rq_doc.setdefault("items", []).append(r)
            existing_rq_keys.add(k)

    now_iso = datetime.now(timezone.utc).isoformat()
    ev_doc["updated_at_utc"] = now_iso
    ev_doc["total_entries"] = len(ev_doc["entries"])
    ev_doc.setdefault("summary", {}).update(summary_updates)
    rq_doc["updated_at_utc"] = now_iso
    rq_doc["total_items"] = len(rq_doc["items"])
    rq_doc["queued_for_argon_leaves_count"] = sum(
        1 for r in rq_doc["items"] if r.get("redo_type") == "QUEUED_FOR_ARGON_LEAF"
    )
    rq_doc["orphan_bare_slug_stubs_count"] = sum(
        1 for r in rq_doc["items"] if r.get("redo_type") == "ORPHAN_BARE_SLUG_STUB"
    )

    atomic_write_json(ev_path, ev_doc)
    atomic_write_json(rq_path, rq_doc)


def main() -> None:
    parser = argparse.ArgumentParser(description="Campaign v11B Translation Quarry Remediation CLI")
    parser.add_argument("--evict-octoechos-scaffolds", action="store_true")
    parser.add_argument("--quarantine-unresolved", action="store_true")
    parser.add_argument("--quarantine-dir", default=str(DEFAULT_QUARANTINE_REL))
    parser.add_argument("--fix-audit-and-genome", action="store_true")
    parser.add_argument("--reemit-coordinates", action="store_true")
    parser.add_argument("--modularize-monuments", action="store_true")
    parser.add_argument("--update-eda4-governance", action="store_true")
    args = parser.parse_args()

    q_dir = Path(args.quarantine_dir)
    if not q_dir.is_absolute():
        q_dir = (PROJECT_ROOT / q_dir).resolve()
    q_dir.mkdir(parents=True, exist_ok=True)

    new_evictions: List[Dict[str, Any]] = []
    new_redo: List[Dict[str, Any]] = []
    summary_updates: Dict[str, Any] = {}
    out: Dict[str, Any] = {"status": "OK"}

    if args.evict_octoechos_scaffolds:
        ev_res = evict_octoechos_synthetic_scaffolds(q_dir)
        new_evictions.extend(ev_res.pop("manifest_entries"))
        summary_updates["octoechos_synthetic_footnotes_evicted"] = ev_res["evicted_scaffold_count"]
        out["octoechos_scaffolds"] = ev_res

    if args.quarantine_unresolved:
        q_res = quarantine_unresolved_and_stubs(q_dir)
        new_evictions.extend(q_res.pop("manifest_entries"))
        new_redo.extend(q_res.pop("redo_items"))
        summary_updates["queued_for_argon_leaves_quarantined"] = q_res["total_queued_leaves"]
        summary_updates["orphan_bare_slug_dirs_evicted"] = q_res["evicted_orphan_dirs"]
        summary_updates["deepseek_stubs_evicted"] = q_res["evicted_deepseek_stubs"]
        out["quarantine"] = q_res

    if args.modularize_monuments:
        m_res = modularize_monuments_and_converge_tiers(q_dir)
        new_evictions.extend(m_res.pop("manifest_entries"))
        summary_updates["monuments_renamed"] = m_res["renamed_directories"]
        summary_updates["registry_entries_standardized"] = m_res["registry_entries_standardized"]
        out["modularize"] = m_res

    if new_evictions or new_redo or summary_updates:
        _merge_quarantine_manifests(
            q_dir,
            new_evictions=new_evictions,
            new_redo=new_redo,
            summary_updates=summary_updates,
        )

    if args.fix_audit_and_genome or args.reemit_coordinates:
        from scripts.universal_corpus_extractor import batch_extract_all_completed

        ledger = batch_extract_all_completed(sync_hub=True, emit_event=True)
        out["reemit_coordinates"] = {
            "total_monuments_extracted": ledger.get("total_monuments_extracted"),
            "total_atomic_units_extracted": ledger.get("total_atomic_units_extracted"),
            "propers_bearing_monuments_count": ledger.get("propers_bearing_monuments_count"),
        }

    if args.update_eda4_governance:
        ep_path = PROJECT_ROOT / "_brain" / "EPOCH_PIN.json"
        ep_obj = _load_json(ep_path, {})
        if ep_obj.get("subagent_dispatch_model") != "inherit":
            ep_obj["subagent_dispatch_model"] = "inherit"
            atomic_write_json(ep_path, ep_obj)
        out["eda4_governance"] = {
            "subagent_dispatch_model": ep_obj.get("subagent_dispatch_model"),
            "hooks_consolidated": (PROJECT_ROOT / ".agents" / "hooks.json").is_file(),
        }

    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
