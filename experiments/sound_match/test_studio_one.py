# FILE: experiments/sound_match/test_studio_one.py
# SoundMondo Bridge | synthetic Studio One boundaries | source signature: smbridge-studio-one-tests-v1
"""Dummy sources and generated test tones only, including operator CLI simulations."""
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import compare
import daw_handoff as daw
from match import block_rms
from test_compare import tone, wav


def export(x, fact=383998, copies=1, bits=32):
    raw = wav(x, bits)
    extra = struct.pack("<4sII", b"fact", 4, fact) * copies
    extra += struct.pack("<4sI", b"JUNK", 638) + bytes(638)
    return raw[:4] + struct.pack("<I", len(raw)-8+len(extra)) + raw[8:36] + extra + raw[36:]


class Studio(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.directory = root / "prints"
        self.args = [self.directory, root / "a", root / "b"]
        for path in self.args[1:]:
            path.write_bytes(path.name.encode())
        plan = self.cli("prepare", flags=("--operator-plan",))
        self.token = plan["plan_sha256"]
        self.paths = [self.directory / item["file"] for item in plan["plan"]["prints"]]
        self.receipt = self.directory / "receipt-studio-one-383998.json"

    def cli(self, action, code=0, flags=("--attest-manual-prints", "--studio-one-383998")):
        args = [sys.executable, "-B", daw.__file__, action, *self.args, *flags]
        if action != "prepare":
            args += ["--plan-sha256", self.token]
        process = subprocess.run(args, capture_output=True, timeout=20)
        self.assertEqual(process.returncode, code, process.stderr)
        return json.loads(process.stdout)

    def prints(self):
        for path, gain in zip(self.paths, (.3, .30000005, .3001)):
            path.write_bytes(export(tone(gain)[:-2]))

    def test_preserved_operator_plan(self):
        self.prints()
        original = [path.read_bytes() for path in self.paths]
        self.cli("measure", 1, ("--attest-manual-prints",))
        self.cli("measure", 1, ("--synthetic", "--studio-one-383998"))
        self.assertFalse(self.receipt.exists())
        old = self.directory / "receipt.json"
        old.write_bytes(b"leave untouched")
        r = self.cli("measure")
        self.assertEqual(r["schema"], "daw-studio-one-receipt/1")
        self.assertEqual(r["plan_sha256"], self.token)
        self.assertEqual(daw.digest((self.directory / "plan.json").read_bytes()), self.token)
        self.assertFalse(any(r[k] for k in ("authenticated", "source_loaded_verified",
                         "event_timing_verified", "gain_authorized", "fresh_capture_verified")))
        analysis = r["analysis"]
        self.assertEqual((analysis["declared_frames"], analysis["declared_seconds"]), (384000, 8))
        self.assertAlmostEqual(analysis["B_minus_A"]["sustain_db"], .002895, places=5)
        for role, raw in zip(daw.ORDER, original):
            row = analysis["passes"][role]
            self.assertEqual((row["actual_frames"], row["fact_frames"]), (383998, 383998))
            self.assertEqual(row["actual_seconds"], 383998/48000)
            self.assertEqual(row["final_block_frames"], 478)
            self.assertEqual(row["wav_sha256"], daw.digest(raw))
            self.assertEqual(row["pcm_sha256"], daw.digest(raw[702:]))
            self.assertEqual(len(raw[702:]), 3071984)
        self.assertEqual(self.cli("verify")["status"], "remeasured_match")
        self.assertEqual([path.read_bytes() for path in self.paths], original)
        self.assertEqual(old.read_bytes(), b"leave untouched")
        self.cli("measure", 1)
        changed = bytearray(original[0])
        changed[705] ^= 128
        self.paths[0].write_bytes(changed)
        self.cli("verify", 1)

    def test_lengths_and_metadata(self):
        x = tone()[:-2]
        good = export(x)
        for n in (383997, 383999, 384000, 384001):
            for count in (383998, n):
                with self.assertRaises(ValueError):
                    daw.decode_studio_one(export(np.zeros((n, 2)), count))
        for raw in (good[:-1], export(x, copies=0), export(x, copies=2), export(x, 384000),
                    export(x, bits=24), good[:40]+struct.pack("<I", 3)+good[44:],
                    good[:698]+struct.pack("<I", 3071983)+good[702:]):
            with self.assertRaises(ValueError):
                daw.decode_studio_one(raw)
        with self.assertRaises(ValueError):
            compare.decode(good)
        with self.assertRaises(ValueError):
            compare.measure(x)
        with self.assertRaises(ValueError):
            compare.compare_studio_one(self.paths, "synthetic-test")
        self.prints()
        self.paths[1].write_bytes(export(tone(), 384000))
        self.cli("measure", 1)
        self.assertFalse(self.receipt.exists())

    def test_reject_audio(self):
        self.prints()
        for where, value in ((-1, np.nan), (-1, np.inf), (-1, .99), (-1, .2),
                             (-4800, .2), (95999, .02), (slice(115200, 116160), 0),
                             (slice(143520, None), 0), (slice(None), 0)):
            x = tone()[:-2]
            x[where] = value
            self.paths[0].write_bytes(export(x))
            with self.subTest(where=where, value=value), self.assertRaisesRegex(ValueError, "audio rejected"):
                daw.measure(*self.args, self.token, "operator-attested", studio=True)

    def test_signed_zero_and_plan_binding(self):
        self.prints()
        raw = bytearray(self.paths[0].read_bytes())
        raw[705] ^= 128
        self.paths[2].write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "identical decoded"):
            daw.measure(*self.args, self.token, "operator-attested", studio=True)
        self.prints()
        self.token = "0"*64
        self.cli("measure", 1)
        self.assertFalse(self.receipt.exists())

    def test_partial_rms_and_complete_spectra(self):
        x = tone()[:-2]
        x[-478:] = .0001
        self.assertAlmostEqual(block_rms(x, 480, partial=True)[-1], .0001)
        summary, features = compare._measure(x, True)
        self.assertEqual(len(features["envelope"]), 600)
        self.assertGreater(features["envelope"][-1], 0)
        self.assertEqual(len(features["power"]), 595)
        self.assertAlmostEqual(summary["rms_dbfs"], 20*np.log10(np.sqrt(np.mean(x[96000:]**2))))
