# SoundMondo Bridge | offline audio tests | source signature: smbridge-sound-match-tests-v1
import unittest

import numpy as np

from match import RATE, demo, distances, features, probe


class MatchTests(unittest.TestCase):
    def test_control(self):
        result = demo()
        self.assertEqual(max(result["identical"]["distance"].values()), 0)
        gain = result["half_gain"]["distance"].copy()
        self.assertAlmostEqual(gain.pop("level_db"), 6.0206, places=4)
        self.assertLess(max(gain.values()), 1e-10)

    def test_matched_levels(self):
        result = demo()
        for name, metric, threshold in [
            ("third_harmonic", "spectrum", .25),
            ("slow_attack", "envelope", .12),
            ("long_release", "envelope", .10),
            ("right_at_half", "stereo", .09),
        ]:
            d = result[name]["distance"]
            self.assertLess(d["level_db"], 1e-10)
            self.assertGreater(d[metric], threshold)
        self.assertGreater(result["third_harmonic"]["upper_harmonic_power_share"], .25)
        self.assertGreater(result["slow_attack"]["attack90_ms"], 250)
        self.assertGreater(result["long_release"]["tail_above_minus20_ms"], 300)

    def test_spectral_motion(self):
        # Equal total spectrum, different timing of the bright burst.
        early = probe()
        early[1600:3200] = probe(harmonic=.6)[1600:3200]
        late = probe()
        late[6400:8000] = early[1600:3200]
        d = distances(features(early), features(late))
        self.assertLess(d["spectrum"], 1e-10)
        self.assertGreater(d["time_frequency"], .04)

    def test_unreliable(self):
        noise = np.random.default_rng(0).uniform(-.2, .2, (RATE, 2))
        self.assertIn("weak_expected_fundamental", features(noise)["flags"])
        impulse = np.zeros_like(noise)
        impulse[400] = 1
        self.assertIn("near_full_scale", features(impulse)["flags"])
        self.assertIn("tail_at_boundary", features(probe(release=.6))["flags"])

    def test_invalid(self):
        for x in [np.zeros_like(probe()), probe()[:, 0], probe() * np.nan,
                  probe() * 4, probe() * 1e-6, probe().astype(int)]:
            with self.assertRaises(ValueError):
                features(x)
