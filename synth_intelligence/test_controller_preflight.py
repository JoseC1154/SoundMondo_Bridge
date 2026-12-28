# FILE: synth_intelligence/test_controller_preflight.py
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

from .controller_preflight import REVISIONS, inspect_capture, screen


def browser_summaries():
    script = (Path(__file__).resolve().parents[1] / "builder.js").read_text(encoding="utf8")
    return json.loads(re.search(r"const controllerSummaries = (\{.*?\n  \});", script, re.S)[1])


class ControllerTests(unittest.TestCase):
    def test_browser_coverage(self):
        rows = browser_summaries()
        self.assertEqual({k: v["revision"] for k, v in rows.items()}, REVISIONS)
        for key, row in rows.items():
            original = REVISIONS[key] == "original"
            clean = REVISIONS[key] == "grid-clean"
            checks = screen(grid=(0, 16, 1, 0, 0, 0, 0, 0) if clean else (2, 6, 16, 0, 0, 1, 0, 0),
                            effect="G Chorus", nickname="Assign 7" if clean else "Organ",
                            organ_links_disabled=True, start=1023 if original else 512, depth=-64)
            self.assertEqual(row["warnings"], checks["warnings"])
            self.assertEqual((row["start"], row["depth"]), (1023 if original else 512, -64))

    def test_inherited_grid_separate_from_part_cutoff(self):
        report = screen(grid=(2, 6, 16, 0, 0, 1, 0, 0), effect="G Chorus",
                        nickname="Organ", organ_links_disabled=True, cutoff_enabled=True,
                        start=1023, depth=-64)
        self.assertEqual(report["warnings"], ["stale-insert-a-16", "stale-organ-label",
                                              "maximum-negative-volume"])
        route = report["checks"]["part7.ribbon_cutoff"]
        self.assertTrue(route["enabled"])
        self.assertEqual(route["status"], "unverified")
        self.assertEqual(report["audibility"], "unverified")

    def test_reference_does_not_clear_other_routes(self):
        report = screen(grid=(0, 16, 1, 0, 0, 0, 0, 0), nickname="Assign 7",
                        organ_links_disabled=True, start=512, depth=-64,
                        cutoff_enabled=True, intend_cutoff=True)
        self.assertFalse(report["warnings"])
        checks = report["checks"]
        self.assertEqual(checks["common.grid"]["status"], "unassigned")
        self.assertEqual(checks["common.knob7_label"]["status"], "unassigned")
        self.assertEqual(checks["part7.ribbon_cutoff"]["status"], "intentional")
        self.assertEqual(checks["part7.knob1_volume"]["signed_depth"], -64)
        self.assertTrue(report["review_required"])

    def test_unknown_never_implies_unassigned(self):
        for info in ({}, dict(grid=(2, 6, 16, 0, 0, 1, 0, 0), effect="unknown"),
                     dict(nickname="Organ", intend_cutoff=True), dict(grid=(0,)*8)):
            report = screen(**info)
            self.assertTrue(all(c["status"] == "unverified" for c in report["checks"].values()))
        with self.assertRaises(ValueError):
            screen(grid=(False, 16, 1, 0, 0, 0, 0, 0))

    def test_signed_bounds(self):
        for depth in (-128, 127):
            self.assertEqual(bool(screen(start=1023, depth=depth)["warnings"]), depth < 0)
        for depth in (-129, 128, False):
            with self.assertRaises(ValueError):
                screen(start=512, depth=depth)

    def test_unknown_capture_rejected(self):
        for raw in (bytes(82025), b"", bytearray(82025)):
            with self.assertRaises(ValueError):
                inspect_capture(raw)

    @unittest.skipUnless(os.getenv("SMBRIDGE_CONTROLLER_FIXTURES"), "Private fixtures optional")
    def test_private_cli_preserves_each_revision(self):
        root = Path(os.environ["SMBRIDGE_CONTROLLER_FIXTURES"])
        expected = {"original": (1023, 3), "player-edit": (512, 2), "grid-clean": (512, 0)}
        for path in root.glob("*.syx"):
            before = path.read_bytes()
            result = subprocess.run([sys.executable, "-B", "-m",
                                     "synth_intelligence.controller_preflight", path],
                                    capture_output=True, timeout=10)
            self.assertEqual(path.read_bytes(), before)
            report = json.loads(result.stdout)
            start, count = expected.pop(report["revision"])
            self.assertEqual(result.returncode, int(count > 0))
            self.assertEqual(len(report["warnings"]), count)
            knob = report["checks"]["part7.knob1_volume"]
            self.assertEqual((knob["start"], knob["signed_depth"]), (start, -64))
            self.assertTrue(report["checks"]["part7.ribbon_cutoff"]["enabled"])
            summary = next(v for v in browser_summaries().values() if v["revision"] == report["revision"])
            self.assertEqual(summary, dict(revision=report["revision"], start=knob["start"],
                                           depth=knob["signed_depth"], warnings=report["warnings"]))
            with self.assertRaises(ValueError):
                inspect_capture(before[:-1] + b"\0")
        self.assertFalse(expected)
