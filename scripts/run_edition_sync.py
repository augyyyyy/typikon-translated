#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified Post-Extraction Edition, Corpus, Vault & Hub-Sync CLI
=============================================================
Consolidates post-extraction compilation, corpus/primitives/Podoben extraction,
Drive E vault synchronization, Hub Step M->S status sync, and LCPE verification
behind a single argparse CLI with --dry-run and <= 2,000 B single-line JSON stdout.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

MAX_RECEIPT_BYTES = 2000


def _emit_receipt(payload: Dict[str, Any]) -> None:
    """Emit a single-line JSON receipt strictly <= 2,000 bytes to stdout."""
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    encoded = line.encode("utf-8")
    if len(encoded) > MAX_RECEIPT_BYTES:
        trimmed = {
            "status": payload.get("status", "OK"),
            "subcommand": payload.get("subcommand", ""),
            "dry_run": bool(payload.get("dry_run", False)),
            "truncated": True,
        }
        line = json.dumps(trimmed, ensure_ascii=False, separators=(",", ":"))
    print(line)


def _handle_compile(args: argparse.Namespace) -> int:
    if args.dry_run:
        _emit_receipt({
            "status": "DRY_RUN",
            "subcommand": "compile",
            "dry_run": True,
            "monument": args.monument or "NONE_SPECIFIED",
            "modules": [
                "compile_final_edition.py",
                "compile_liturgical_pdf.py",
                "build_monument_plates_and_concordance.py",
            ],
            "pdf_input": args.pdf_input or "",
            "plates": bool(args.plates),
        })
        return 0

    if not args.monument:
        raise ValueError("compile requires --monument <ID> when not using --dry-run")

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        from scripts.compile_final_edition import UniversalPublicationEngine

        engine = UniversalPublicationEngine(args.monument)
        engine.run()

        pdf_built = False
        if args.pdf_input:
            from scripts.compile_liturgical_pdf import compile_markdown_to_pdf

            in_path = Path(args.pdf_input)
            out_path = Path(args.pdf_output) if args.pdf_output else in_path.with_suffix(".pdf")
            compile_markdown_to_pdf(in_path, out_path, monument_id=args.monument)
            pdf_built = True

        plates_built = False
        if args.plates:
            from scripts.build_monument_plates_and_concordance import build_plates_and_concordance

            build_plates_and_concordance(args.monument, max_plates=args.max_plates)
            plates_built = True

    _emit_receipt({
        "status": "OK",
        "subcommand": "compile",
        "dry_run": False,
        "monument": args.monument,
        "pdf_built": pdf_built,
        "plates_built": plates_built,
    })
    return 0


def _handle_corpus(args: argparse.Namespace) -> int:
    if args.dry_run:
        _emit_receipt({
            "status": "DRY_RUN",
            "subcommand": "corpus",
            "dry_run": True,
            "monument": args.monument or ("ALL_COMPLETED" if args.all_completed else "NONE_SPECIFIED"),
            "modules": [
                "universal_corpus_extractor.py",
                "generate_podoben_grid.py",
                "generate_liturgical_primitives_registry.py",
                "ucs_span_decoder.py",
            ],
            "podoben_grid": bool(args.podoben_grid),
            "primitives_registry": bool(args.primitives_registry),
            "ucs_decode_pdf": args.ucs_decode_pdf or "",
        })
        return 0

    actions: List[str] = []
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if args.all_completed:
            from scripts.universal_corpus_extractor import batch_extract_all_completed

            batch_extract_all_completed(sync_hub=args.sync_hub, emit_event=args.emit_event)
            actions.append("batch_extract_all_completed")
        elif args.monument:
            from scripts.universal_corpus_extractor import extract_monument_atomic_corpus

            extract_monument_atomic_corpus(args.monument, sync_hub=args.sync_hub, emit_event=args.emit_event)
            actions.append("extract_monument_atomic_corpus")
            if args.emit_event:
                from scripts.sync_spoke_status import auto_sync_if_live_production

                auto_sync_if_live_production(PROJECT_ROOT / "Liturgical Monuments" / "codex_registry.json")

        if args.podoben_grid and args.monument:
            from scripts.generate_podoben_grid import emit_podoben_grid

            emit_podoben_grid(args.monument)
            actions.append("emit_podoben_grid")

        if args.primitives_registry:
            from scripts.generate_liturgical_primitives_registry import build_primitives_registry

            build_primitives_registry()
            actions.append("build_primitives_registry")

        if args.ucs_decode_pdf:
            from scripts.ucs_span_decoder import decode_pdf_pages

            pages = [int(p.strip()) for p in args.ucs_pages.split(",") if p.strip().isdigit()] or [1]
            decode_pdf_pages(Path(args.ucs_decode_pdf), pages)
            actions.append("decode_pdf_pages")

    if not actions:
        raise ValueError("corpus requires --monument, --all-completed, --primitives-registry, or --ucs-decode-pdf")

    _emit_receipt({
        "status": "OK",
        "subcommand": "corpus",
        "dry_run": False,
        "monument": args.monument or "",
        "actions": actions,
    })
    return 0


def _handle_vault(args: argparse.Namespace) -> int:
    if args.dry_run:
        _emit_receipt({
            "status": "DRY_RUN",
            "subcommand": "vault",
            "dry_run": True,
            "monument": args.monument or ("ALL" if args.all else "NONE_SPECIFIED"),
            "verify_all": bool(args.verify_all),
            "modules": ["sync_drive_e_asset_mirror.py"],
        })
        return 0

    from scripts.sync_drive_e_asset_mirror import (
        REGISTRY_FILE,
        is_junction,
        resolve_vault_root,
        sync_monument_mirror,
        verify_all_mirrors,
    )

    if not REGISTRY_FILE.is_file():
        raise FileNotFoundError(f"Registry not found: {REGISTRY_FILE}")
    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    vault_root = resolve_vault_root()

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if args.verify_all:
            rc = verify_all_mirrors(registry, vault_root)
            mode = "verify_all"
        else:
            targets: List[str] = []
            if args.monument:
                if args.monument not in registry.get("monuments", {}):
                    raise KeyError(f"Unknown monument: {args.monument}")
                targets.append(args.monument)
            elif args.all:
                for m_id, m_info in registry.get("monuments", {}).items():
                    w_dir = PROJECT_ROOT / m_info.get("workspace_dir", "")
                    img_dir = w_dir / "Source Text" / "images"
                    if m_info.get("status") in ("completed", "ready") or img_dir.exists() or is_junction(img_dir):
                        targets.append(m_id)
            for m_id in targets:
                sync_monument_mirror(
                    monument_id=m_id,
                    mon_info=registry["monuments"][m_id],
                    vault_root=vault_root,
                    dry_run=False,
                    create_junction=args.create_junction,
                    cleanup_backup=args.cleanup_backup,
                )
            rc = 0
            mode = f"sync:{len(targets)}"

    _emit_receipt({
        "status": "OK" if rc == 0 else "FAIL",
        "subcommand": "vault",
        "dry_run": False,
        "mode": mode,
        "exit_code": rc,
    })
    return rc


def _handle_hub_sync(args: argparse.Namespace) -> int:
    if args.dry_run:
        _emit_receipt({
            "status": "DRY_RUN",
            "subcommand": "hub-sync",
            "dry_run": True,
            "monument": args.monument or "",
            "cohort": args.cohort,
            "skip_spoke_status": bool(args.skip_spoke_status),
            "modules": ["assemble_and_sync_hub.py", "sync_spoke_status.py"],
        })
        return 0

    buf = io.StringIO()
    ingest_rc = 0
    sync_summary: Dict[str, Any] = {}
    with contextlib.redirect_stdout(buf):
        if args.monument and args.cohort is not None:
            from scripts.assemble_and_sync_hub import ingest_and_sync

            ingest_rc = ingest_and_sync(args.monument, args.cohort)
        if not args.skip_spoke_status:
            from scripts.sync_spoke_status import sync_spoke_status

            sync_summary = sync_spoke_status()

    _emit_receipt({
        "status": "OK" if ingest_rc == 0 else "FAIL",
        "subcommand": "hub-sync",
        "dry_run": False,
        "monument": args.monument or "",
        "deliverables_indexed": sync_summary.get("deliverables_indexed", 0),
        "spoke_status_artifacts_sealed": sync_summary.get("spoke_status_artifacts_sealed", 0),
    })
    return ingest_rc


def _handle_verify(args: argparse.Namespace) -> int:
    if args.dry_run:
        _emit_receipt({
            "status": "DRY_RUN",
            "subcommand": "verify",
            "dry_run": True,
            "monument": args.monument or ("ALL_COMPLETED" if args.all_completed else "NONE_SPECIFIED"),
            "modules": ["verify_publication_edition.py"],
        })
        return 0

    from scripts.verify_publication_edition import REGISTRY_FILE, verify_monument_publication

    buf = io.StringIO()
    passed = True
    checked = 0
    with contextlib.redirect_stdout(buf):
        if args.all_completed:
            registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
            for m_id, cfg in registry.get("monuments", {}).items():
                if cfg.get("status") == "completed":
                    checked += 1
                    if not verify_monument_publication(m_id):
                        passed = False
        elif args.monument:
            checked = 1
            passed = verify_monument_publication(args.monument)
        else:
            raise ValueError("verify requires --monument <ID> or --all-completed when not using --dry-run")

    _emit_receipt({
        "status": "OK" if passed else "FAIL",
        "subcommand": "verify",
        "dry_run": False,
        "checked": checked,
        "passed": passed,
    })
    return 0 if passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Unified Translation post-extraction edition, corpus, vault, and Hub-sync CLI."
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_comp = sub.add_parser("compile", help="Compile final edition, optional PDF, and optional plates.")
    p_comp.add_argument("--monument", help="Monument ID")
    p_comp.add_argument("--pdf-input", help="Optional Markdown file to compile to PDF")
    p_comp.add_argument("--pdf-output", help="Optional output PDF path")
    p_comp.add_argument("--plates", action="store_true", help="Also build selective 300 DPI plates")
    p_comp.add_argument("--max-plates", type=int, default=8, help="Max plates per monument")
    p_comp.add_argument("--dry-run", action="store_true", help="Preview without modifying files")
    p_comp.set_defaults(func=_handle_compile)

    p_corp = sub.add_parser("corpus", help="Extract atomic corpus, Podoben grid, primitives, or UCS PDF spans.")
    p_corp.add_argument("--monument", help="Monument ID")
    p_corp.add_argument("--all-completed", action="store_true", help="Batch-extract all completed monuments")
    p_corp.add_argument("--podoben-grid", action="store_true", help="Also emit Podoben grid for --monument")
    p_corp.add_argument("--primitives-registry", action="store_true", help="Rebuild liturgical_primitives_registry.json")
    p_corp.add_argument("--ucs-decode-pdf", help="Optional PDF path for span-scoped UCS decoding")
    p_corp.add_argument("--ucs-pages", default="1", help="Comma-separated 1-based PDF pages for UCS decoding")
    p_corp.add_argument("--sync-hub", action="store_true", help="Sync extracted corpora to Hub Inbox")
    p_corp.add_argument("--emit-event", action="store_true", help="Emit pipeline_events/*.ready.json")
    p_corp.add_argument("--dry-run", action="store_true", help="Preview without modifying files")
    p_corp.set_defaults(func=_handle_corpus)

    p_vault = sub.add_parser("vault", help="Verify or synchronize Drive E master asset mirror and junctions.")
    p_vault.add_argument("--monument", help="Monument ID")
    p_vault.add_argument("--all", action="store_true", help="Sync all active/completed monuments")
    p_vault.add_argument("--verify-all", action="store_true", help="Verify all Drive E mirrors")
    p_vault.add_argument("--create-junction", action="store_true", help="Create NTFS directory junction")
    p_vault.add_argument("--cleanup-backup", action="store_true", help="Remove local backup after junction check")
    p_vault.add_argument("--dry-run", action="store_true", help="Preview without modifying files")
    p_vault.set_defaults(func=_handle_vault)

    p_hub = sub.add_parser("hub-sync", help="Run cohort Hub ingestion and Step M->S spoke_status sync.")
    p_hub.add_argument("--monument", help="Optional Monument ID for cohort Hub ingest")
    p_hub.add_argument("--cohort", type=int, default=None, help="Optional cohort number for Hub ingest")
    p_hub.add_argument("--skip-spoke-status", action="store_true", help="Skip Step M->S sync_spoke_status")
    p_hub.add_argument("--dry-run", action="store_true", help="Preview without modifying files")
    p_hub.set_defaults(func=_handle_hub_sync)

    p_ver = sub.add_parser("verify", help="Run 8-Gate LCPE verification on publication editions.")
    p_ver.add_argument("--monument", help="Monument ID")
    p_ver.add_argument("--all-completed", action="store_true", help="Verify all completed monuments")
    p_ver.add_argument("--dry-run", action="store_true", help="Preview without executing verification")
    p_ver.set_defaults(func=_handle_verify)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, KeyError, FileNotFoundError, OSError, json.JSONDecodeError) as exc:
        _emit_receipt({
            "status": "ERROR",
            "subcommand": getattr(args, "subcommand", ""),
            "dry_run": bool(getattr(args, "dry_run", False)),
            "error": str(exc)[:300],
        })
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
