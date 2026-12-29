# FILE: experiments/sound_match/test_repeat_precision.py
# SoundMondo Bridge | synthetic precision tests | source signature: smbridge-repeat-precision-tests-v1
"""Operator workflow simulation on generated tones and dummy sources only."""
import json
import subprocess
import sys
import unittest

import numpy as np

import repeat_precision as aj
import test_studio_one as studio
from test_compare import tone

SMALL = "precision-scale numerical difference"


class Precision(unittest.TestCase):
    def setUp(self):
        self.a = tone(.65)[:-2].astype(np.float32)

    def test_adjacent(self):
        a = self.a
        b = np.nextafter(a, np.zeros_like(a))
        result = aj.residual(a, b)
        self.assertEqual(result["classification"], SMALL)
        self.assertEqual(result["max_abs_difference"], 2**-24)
        self.assertEqual(result["max_float32_steps"], 1)
        self.assertAlmostEqual(result["residual_rms"], np.linalg.norm(
            a.astype(float) - b) / np.sqrt(a.size), places=18)

    def test_tail_and_spike(self):
        a = self.a
        b = a.copy()
        b[-1, 1] = np.nextafter(np.float32(0), np.float32(-1))
        self.assertEqual(aj.residual(a, b)["classification"], SMALL)
        for spike in (2**-148, 2**-24):
            b[-1, 1] = spike
            r = aj.residual(a, b)
            self.assertLess(r["residual_to_baseline_rms"], 2**-23)
            self.assertEqual(r["samples_beyond_one_step"], 1)
            self.assertNotEqual(r["classification"], SMALL)

    def test_phase_and_level(self):
        for b in (np.roll(self.a, 1, axis=0), self.a * np.float32(1.00001)):
            self.assertNotEqual(aj.residual(self.a, b)["classification"], SMALL)

    def test_invalid(self):
        a = self.a
        b = a.copy()
        b[0, 1] = -0.
        for x in (b, a[:-1], a.astype(float), a.astype(np.int16)):
            with self.assertRaises(ValueError):
                aj.residual(a, x)
        for value in (np.nan, np.inf, 1.):
            b[0, 1] = value
            with self.assertRaises(ValueError):
                aj.residual(a, b)

    def test_cli(self):
        fixture = studio.Studio()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        a = self.a
        b = a.copy()
        b[96000:120000, 0] = np.nextafter(b[96000:120000, 0], np.float32(0))
        for path, samples in zip(fixture.paths, (a, b, a * .8)):
            path.write_bytes(studio.export(samples))
        receipt = fixture.cli("measure")
        snapshot = {p: p.read_bytes() for p in fixture.directory.iterdir()}

        def run(code):
            proc = subprocess.run([sys.executable, "-B", aj.__file__, *fixture.args,
                                   "--plan-sha256", fixture.token, "--attest-manual-prints"],
                                  capture_output=True, timeout=20)
            self.assertEqual(proc.returncode, code, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertFalse(result["gain_authorized"])
            return result

        r = run(0)
        self.assertEqual(r["repeat_quality"], "indeterminate")
        self.assertEqual(r["warnings"], receipt["analysis"]["warnings"])
        self.assertEqual(r["residual"]["classification"], SMALL)
        self.assertFalse(r["authenticated"] or r["source_loaded_verified"])
        self.assertEqual(snapshot, {p: p.read_bytes() for p in fixture.directory.iterdir()})
        fixture.receipt.write_bytes(snapshot[fixture.receipt] + b" ")
        run(1)
        fixture.receipt.write_bytes(snapshot[fixture.receipt])
        for raw in (studio.export(b, bits=24), studio.export(b)[:-1],
                    studio.export(a), studio.export(a * .999)):
            fixture.paths[1].write_bytes(raw)
            run(1)

    def test_cli_peak_boundary(self):
        for peak, code in ((0.8912508487701416, 0), (0.8912509083747864, 0),
                           (0.8912509679794312, 1)):
            with self.subTest(peak=peak):
                fixture = studio.Studio()
                self.addCleanup(fixture.doCleanups)
                fixture.setUp()
                a = self.a.copy()
                a[120000, 0] = peak
                b = a.copy()
                b[120001, 0] = np.nextafter(b[120001, 0], np.float32(0))
                for path, samples in zip(fixture.paths, (a, b, a * .8)):
                    path.write_bytes(studio.export(samples))
                fixture.cli("measure", code)
                proc = subprocess.run([sys.executable, "-B", aj.__file__, *fixture.args,
                                       "--plan-sha256", fixture.token, "--attest-manual-prints"],
                                      capture_output=True, timeout=20)
                self.assertEqual(proc.returncode, code, proc.stdout)
                self.assertFalse(json.loads(proc.stdout)["gain_authorized"])
                if code:
                    with self.assertRaises(ValueError):
                        aj.residual(a, b)
                else:
                    self.assertEqual(aj.residual(a, b)["classification"], SMALL)
