#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tests/test_linters_and_gates.py

Hermetic unit tests for the Liturgical Linters & Small Pause Gate suites:
  1. scripts/lint_liturgical_slop.py
  2. scripts/hieratic_pronoun_audit.py
"""

import sys
import subprocess
import unittest
import tempfile
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TEST_DIR.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from lint_liturgical_slop import (
    lint_slop,
    lint_target,
    scan_text_for_ocr_hygiene,
    audit_ocr_utf8_file,
    PROHIBITED_CATEGORIES,
    SGC13_OCR_HYGIENE_CAN_FAIL,
)
from hieratic_pronoun_audit import audit_file
from structural_audit import audit_structure


class TestLintersAndGates(unittest.TestCase):
    def test_lint_liturgical_slop_clean_text(self):
        """Verifies clean liturgical translation passes without violations."""
        clean_text = (
            "# Divine Liturgy of Saint John Chrysostom\n\n"
            "The priest takes the censer and censes the Holy Table in a circle, "
            "proclaiming: Blessed is the kingdom of the Father and of the Son and of the Holy Spirit, "
            "now and forever, and unto the ages of ages.\n"
        )
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(clean_text)
            f_path = Path(f.name)

        try:
            res = lint_slop(f_path)
            self.assertTrue(res["passed"])
            self.assertEqual(res["violation_count"], 0)
        finally:
            if f_path.exists():
                f_path.unlink()

    def test_lint_liturgical_slop_catches_violations(self):
        """Verifies slop linter detects pseudo-archaisms, AI clichés, and rubrical shall-bombing."""
        dirty_text = (
            "Verily, this holy temple stands as a testament to our rich history. "
            "Betwixt the icons, the deacon shall bow before the Holy Doors.\n"
        )
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(dirty_text)
            f_path = Path(f.name)

        try:
            res = lint_slop(f_path)
            self.assertFalse(res["passed"])
            self.assertGreater(res["violation_count"], 0)
            violations = res["violations"]
            self.assertTrue(any("verily" in v.get("matched_text", "").lower() for v in violations))
            self.assertTrue(any("testament to" in v.get("matched_text", "").lower() for v in violations))
            self.assertTrue(any("shall bow" in v.get("matched_text", "").lower() for v in violations))
        finally:
            if f_path.exists():
                f_path.unlink()

    def test_hieratic_pronoun_audit_clean_text(self):
        """Verifies deity pronoun audit passes when divine pronouns are capitalized and clergy are lowercase."""
        text = (
            "Glory to Thee, our God, glory to Thee. O Heavenly King, Comforter, the Spirit of Truth, "
            "Who art everywhere and fillest all things. Have mercy on us, O Lord, and save us. "
            "The priest bows his head and the deacon departs to the sacristy.\n"
        )
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(text)
            f_path = Path(f.name)

        try:
            res = audit_file(f_path)
            self.assertTrue(res["passed"], f"Expected clean pass, got: {res['violations']}")
            self.assertEqual(res["violation_count"], 0)
        finally:
            if f_path.exists():
                f_path.unlink()

    def test_hieratic_pronoun_audit_catches_lowercase_deity(self):
        """Verifies deity pronoun audit flags lowercase pronouns directly associated with the Godhead."""
        dirty_prayer = "O Lord, hear us, for we worship thee.\n"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(dirty_prayer)
            f_path = Path(f.name)

        try:
            res = audit_file(f_path)
            self.assertFalse(res["passed"], "Expected audit to fail on lowercase 'thee'")
            self.assertGreater(res["violation_count"], 0)
        finally:
            if f_path.exists():
                f_path.unlink()

    def test_hieratic_pronoun_audit_catches_uppercase_non_deity_marian_and_sets_schema_valid(self):
        """v11B: Capitalized pronouns for Theotokos/saints must fail and report verification_tier='schema_valid'."""
        marian_prayer = "O Most Holy Theotokos, save us, for Thou art our refuge and we magnify Thee.\n"
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(marian_prayer)
            f_path = Path(f.name)

        try:
            res = audit_file(f_path)
            self.assertEqual(res.get("verification_tier"), "schema_valid")
            self.assertFalse(res["passed"], "Expected audit to fail on capitalized non-Deity pronoun for Theotokos")
            self.assertGreater(res["violation_count"], 0)
        finally:
            if f_path.exists():
                f_path.unlink()


class TestSGC13OcrUtf8HygieneGate(unittest.TestCase):
    """Deterministic hermetic tests for SGC-13 Sub-Gate 6I (can_fail=True) + FP exclusions."""

    def test_true_ocr_defects_rejected_by_lint_slop_and_cli(self):
        """Rejects U+FFFD, UTF-8/Latin-1 mojibake, Cyrillic-as-Latin OCR, border_noise, stray_ocr_I, broken_word, raw_pipe_table_leak."""
        cases = [
            ("replacement_char", ".md", "Blessed is the \ufffd kingdom.\n", "mojibake"),
            ("utf8_latin1_mojibake_accent", ".md", "The rubric cites Ã© in error.\n", "mojibake"),
            ("utf8_latin1_mojibake_quote", ".md", "He proclaimed â€œPeace to all.\n", "mojibake"),
            ("cyrillic_as_latin_bo", ".md", "Corrupted title Bo>KecTBCHHa Liturgia.\n", "mojibake"),
            ("cyrillic_as_latin_generic", ".md", "Corrupted heading Slava>Bogu in draft.\n", "mojibake"),
            ("border_noise_5x", ".md", "Margin noise K35a5a5H5m on leaf.\n", "border_noise"),
            ("border_noise_dhhs", ".md", "Header artifact DHHSasasa from scan.\n", "border_noise"),
            ("border_noise_repeat", ".md", "Scan artifact zzzzzzzzzzzz here.\n", "border_noise"),
            ("stray_ocr_I", ".md", "Lord have mercy and I his mercy endures.\n", "stray_ocr_I"),
            ("broken_word_section", ".md", "Let us be atten § tive to the reading.\n", "broken_word"),
            ("broken_word_refuge", ".md", "Thou art our re fuge and strength.\n", "broken_word"),
            ("raw_pipe_table_leak_pipe", ".txt", "Column A |\n| Column B\n", "raw_pipe_table_leak"),
            ("raw_pipe_table_leak_br", ".txt", "First clause<br>Second clause.\n", "raw_pipe_table_leak"),
        ]

        for label, suffix, content, expected_class in cases:
            with self.subTest(case=label):
                with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=suffix, delete=False) as f:
                    f.write(content)
                    f_path = Path(f.name)
                try:
                    res = lint_slop(f_path)
                    self.assertFalse(res["passed"], f"Expected failure for {label}")
                    self.assertTrue(res["can_fail"])
                    self.assertEqual(res["gate_id"], "SGC-13/Sub-Gate-6I")
                    self.assertGreater(res["ocr_hygiene_defect_count"], 0)
                    defect_classes = {d["defect_class"] for d in res["ocr_hygiene_defects"]}
                    self.assertIn(expected_class, defect_classes, f"Missing {expected_class} in {defect_classes}")

                    proc = subprocess.run(
                        [sys.executable, str(SCRIPTS_DIR / "lint_liturgical_slop.py"), "--target", str(f_path), "--json"],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                    )
                    self.assertEqual(proc.returncode, 1, f"CLI must exit 1 on {label}")
                finally:
                    if f_path.exists():
                        f_path.unlink()

    def test_encoding_drift_utf16le_and_invalid_utf8_blocked_without_crash(self):
        """Both lint_slop and structural_audit block UTF-16LE BOM and invalid UTF-8 bytes cleanly (exit 1)."""
        raw_payloads = [
            ("utf16le_bom", "Blessed is the kingdom.\n".encode("utf-16")),
            ("invalid_utf8_bytes", b"Liturgical line with invalid byte \xff\xfe\x80 here.\n"),
        ]
        for label, payload in raw_payloads:
            with self.subTest(case=label):
                with tempfile.NamedTemporaryFile("wb", suffix=".txt", delete=False) as f:
                    f.write(payload)
                    f_path = Path(f.name)
                try:
                    slop_res = lint_slop(f_path)
                    self.assertFalse(slop_res["passed"])
                    self.assertTrue(slop_res["can_fail"])
                    self.assertTrue(any(d["defect_class"] == "encoding_drift" for d in slop_res["ocr_hygiene_defects"]))

                    struct_res = audit_structure(f_path)
                    self.assertFalse(struct_res["passed"])
                    self.assertTrue(struct_res["can_fail"])
                    self.assertTrue(any("SGC13_OCR_HYGIENE" in a and "encoding_drift" in a for a in struct_res["anomalies"]))

                    proc_struct = subprocess.run(
                        [sys.executable, str(SCRIPTS_DIR / "structural_audit.py"), "--target", str(f_path), "--json"],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                    )
                    self.assertEqual(proc_struct.returncode, 1, f"structural_audit CLI must exit 1 on {label}")
                finally:
                    if f_path.exists():
                        f_path.unlink()

    def test_false_positive_exclusions_hex_and_html_xml_tags_pass(self):
        """Pure hexadecimal strings (^[0-9a-fA-F]{6,}$) and HTML/XML <tag>word markup pass with 0 OCR defects."""
        clean_with_hex_and_html = (
            "=== LEAF p1 ===\n\n"
            "# PREFACE\n\n"
            '<a id="sec-1">Section</a> references <span>Theotokos</span> and '
            '<em class="rubric">Priest</em> proclaiming <b>Blessed</b> is the kingdom.\n'
            "Checksums and hex tokens: a5a5a5a5a5a5 ffffff 1a1a1a1a1a1a 0xdeadbeef "
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.\n"
        )
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(clean_with_hex_and_html)
            f_path = Path(f.name)
        try:
            slop_res = lint_slop(f_path)
            self.assertTrue(slop_res["passed"], f"Unexpected violations: {slop_res['violations']}")
            self.assertEqual(slop_res["ocr_hygiene_defect_count"], 0)
            self.assertEqual(slop_res["violation_count"], 0)

            struct_res = audit_structure(f_path)
            self.assertTrue(struct_res["passed"], f"Unexpected anomalies: {struct_res['anomalies']}")
            self.assertEqual(len(struct_res["ocr_hygiene_defects"]), 0)

            proc_slop = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "lint_liturgical_slop.py"), "--target", str(f_path), "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_slop.returncode, 0, f"CLI should pass with 0, stderr={proc_slop.stderr}")
        finally:
            if f_path.exists():
                f_path.unlink()

    def test_structural_audit_blocks_text_ocr_defects(self):
        """Verifies structural_audit.audit_structure blocks text-level OCR defects with SGC13_OCR_HYGIENE anomaly."""
        dirty_md = (
            "=== LEAF p1 ===\n\n"
            "# PREFACE\n\n"
            "The text contains Bo>KecTBCHHa and K35a5a5H5m artifacts.\n"
        )
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write(dirty_md)
            f_path = Path(f.name)
        try:
            res = audit_structure(f_path)
            self.assertFalse(res["passed"])
            self.assertTrue(res["can_fail"])
            self.assertGreaterEqual(len(res["ocr_hygiene_defects"]), 2)
            self.assertTrue(any("SGC13_OCR_HYGIENE" in a for a in res["anomalies"]))
        finally:
            if f_path.exists():
                f_path.unlink()


if __name__ == "__main__":
    unittest.main()
