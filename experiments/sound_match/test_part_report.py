# FILE: experiments/sound_match/test_part_report.py
# SoundMondo Bridge | layer report tests | source signature: smbridge-part-report-tests-v1
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from compare import PROTOCOL, RATE
from part_report import report
from test_compare import tone, wav


class PartReport(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.meta = self.root / "report.json"
        self.job = dict(evidence="synthetic-test", parts=[1, 4],
                        stock=dict(PROTOCOL, setup=7), candidate=dict(PROTOCOL, setup=7))
        self.save()
        data = wav(tone())
        for role in ("stock", "candidate"):
            for label in ("part1", "part4", "performance"):
                (self.root / f"{role}-{label}.wav").write_bytes(data)
        self.part = self.root / "candidate-part4.wav"

    def save(self):
        self.meta.write_text(json.dumps(self.job))

    def cli(self, code):
        proc = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("part_report.py")),
                               str(self.root)], capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn(str(self.root), proc.stdout)
        self.assertEqual(proc.stderr, "")
        return json.loads(proc.stdout, parse_constant=self.fail)

    def test_equal_and_gain(self):
        result = self.cli(0)
        self.assertFalse(result["gain_authorized"])
        self.assertEqual(result["repeatability"], "unassessed")
        for pair in result["rows"].values():
            self.assertTrue(all(d == 0 for d in pair["candidate_minus_stock"].values()))
        (self.root / "candidate-performance.wav").write_bytes(wav(tone(.15)))
        changed = report(self.root)
        self.assertIn("performance.hold_rms_dbfs.level_difference", changed["warnings"])
        delta = changed["rows"]["performance"]["candidate_minus_stock"]
        self.assertAlmostEqual(delta["hold_rms_dbfs"], -6.0206, places=4)
        self.assertAlmostEqual(delta["headroom_db"], 6.0206, places=4)

    def test_silence_and_missing(self):
        self.part.write_bytes(wav(tone(0)))
        (self.root / "stock-performance.wav").unlink()
        (self.root / "candidate-part1.wav").unlink()
        r = self.cli(1)
        self.assertIn("part4.candidate.silent_or_weak_hold", r["warnings"])
        self.assertIn("part1.candidate.missing", r["warnings"])
        self.assertIsNone(r["rows"]["performance"]["candidate_minus_stock"])
        self.assertIsNone(r["rows"]["part4"]["candidate_minus_stock"]["hold_rms_dbfs"])
        self.assertIsNone(r["solo_overlap"]["candidate"])

    def test_peak(self):
        for level, rail in ((.95, False), (1.1, True)):
            self.part.write_bytes(wav(tone(level)))
            row = report(self.root)["rows"]["part4"]["candidate"]
            self.assertIn("insufficient_headroom", row["flags"])
            self.assertEqual("at_or_over_rail" in row["flags"], rail)
            self.assertLess(row["headroom_db"], 1)

    def test_delay_attack_tail_overlap(self):
        self.part.write_bytes(wav(np.roll(tone(attack=.3), RATE // 10, axis=0)))
        (self.root / "candidate-part1.wav").write_bytes(wav(np.roll(tone(), RATE//5, axis=0)))
        result = self.cli(1)
        d = result["rows"]["part4"]["candidate_minus_stock"]
        self.assertGreaterEqual(d["onset_ms"], 100)
        self.assertGreater(d["attack_ms"], 180)
        self.assertGreaterEqual(d["release_ms"], 100)
        self.assertIn("increased_solo_overlap", result["warnings"])

    def test_long_and_unfinished_release(self):
        for end in (6, 8):
            x = tone()
            x[3*RATE:end*RATE] = np.tile(x[2*RATE:3*RATE], (end-3, 1))
            self.part.write_bytes(wav(x))
            row = report(self.root)["rows"]["part4"]["candidate"]
            if end == 6:
                self.assertEqual(row["release_ms"], 3000)
            else:
                self.assertIsNone(row["release_ms"])
                self.assertIn("open_tail", row["flags"])

    def test_noise(self):
        x = tone()
        x[:RATE] = .01
        self.part.write_bytes(wav(x))
        row = report(self.root)["rows"]["part4"]["candidate"]
        self.assertIsNone(row["onset_ms"])
        self.assertIn("early_or_noisy", row["flags"])

    def test_bad_manifest(self):
        for key, value in (("note", 61), ("velocity", 79), ("setup", 6),
                           ("sustain_pedal", 0), ("start_ms", 2001), ("note", 60.0)):
            self.job["candidate"] = dict(self.job["stock"], **{key: value})
            self.save()
            with self.assertRaises(ValueError):
                report(self.root)
        self.job["candidate"] = self.job["stock"]
        for parts in ([1, 1], [True], [], [17], ["../x"]):
            self.job["parts"] = parts
            self.save()
            with self.assertRaises(ValueError):
                report(self.root)
        self.meta.write_text('{"parts":[],' + json.dumps(self.job)[1:])
        self.assertEqual(self.cli(2)["status"], "invalid")

    def test_bad_inputs(self):
        for blob in (b"bad", wav(tone(), 16), wav(tone() * np.nan)):
            self.part.write_bytes(blob)
            with self.assertRaises(ValueError):
                report(self.root)
        self.part.unlink()
        self.part.hardlink_to(self.root / "stock-part4.wav")
        self.cli(2)
        self.part.unlink()
        self.part.symlink_to(self.root / "stock-part4.wav")
        self.cli(2)
