# FILE: experiments/sound_match/test_latency.py
# SoundMondo Bridge | repeat delay tests | source signature: smbridge-latency-tests-v1
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from latency import diagnose, shift
from test_compare import F0, RATE, tone, wav


class DelayTests(unittest.TestCase):
    def cli(self, x, y, code):
        with TemporaryDirectory() as tmp:
            paths = [Path(tmp) / name for name in ("A.wav", "repeat.wav")]
            for path, samples in zip(paths, (x, y)):
                path.write_bytes(wav(samples))
            run = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("latency.py")),
                                  *paths, "--evidence", "synthetic-test"], timeout=30,
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, code, run.stderr + run.stdout)
            self.assertNotIn(tmp, run.stdout)
            result = json.loads(run.stdout)
            self.assertFalse(result["gain_authorized"])
            return result

    def test_reference_shifts(self):
        x = tone()
        for n, env in [(31, .00407456), (47, .00467167)]:
            d = self.cli(x, shift(x, n), 0)
            self.assertEqual(d["status"], "exact_shift_consistent")
            self.assertEqual(d["lag_samples"], n)
            self.assertEqual(d["raw"]["onset_delta_ms"], 0)
            self.assertAlmostEqual(d["raw"]["normalized"]["envelope"], env)
            self.assertEqual(max(d["aligned"]["normalized"].values()), 0)
            self.assertEqual(d["max_abs_residual"], 0)

    def test_boundaries(self):
        x = tone(harmonic=.4)
        x[:, 1] *= .7
        self.assertEqual(diagnose(x, x)["status"], "identical_pcm")
        self.assertEqual(diagnose(x, shift(x, -48))["lag_samples"], -48)
        self.assertEqual(diagnose(x, shift(x, 49))["reason"], "outside_search_limit")

    def test_ambiguous(self):
        x = tone()
        d = self.cli(x, (shift(x, 31)+shift(x, 32))/2, 1)
        self.assertEqual(d["reason"], "ambiguous_correlation")
        self.assertNotIn("aligned", d)

    def test_stereo(self):
        x = tone()
        y = shift(x, 31)
        y[:, 1] = shift(x, 47)[:, 1]
        self.assertEqual(diagnose(x, y)["reason"], "channel_disagreement")
        x[:, 1] = 0
        self.assertEqual(diagnose(x, x)["reason"], "silent_channel")

    def test_changed_signals(self):
        x = tone()
        phase = shift(x, 31)
        phase[:2*RATE+1000] = x[:2*RATE+1000]
        dynamics = x.copy()
        dynamics[110000:120000] *= .98
        for name, y in [("phase", phase), ("pitch", tone(pitch=F0+.1)),
                        ("attack", tone(attack=.011)), ("polarity", -x),
                        ("pan", x * [1, .99]), ("dynamics", dynamics),
                        ("gain", x*.999), ("harmonic", tone(harmonic=.05))]:
            with self.subTest(name=name):
                self.assertEqual(diagnose(x, y)["status"], "indeterminate")

    def test_edges_and_clipping(self):
        x = tone()
        y = shift(x, 31)
        y[0] = 1e-6
        d = diagnose(x, y)
        self.assertEqual(d["reason"], "residual_or_edge_loss")
        self.assertGreater(d["reverse_max_abs_residual"], 0)
        y[0] = 1
        self.assertEqual(self.cli(x, y, 2)["status"], "invalid")
