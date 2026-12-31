# FILE: experiments/pressure_response/test_diagnostic.py
import json
import math
import subprocess
import sys
import unittest

from . import diagnostic as d


def run_case(case):
    return d.diagnose(d.fixture(case, 0), d.fixture(case, 1))


class TestResponse(unittest.TestCase):
    def test_shapes_and_metrics(self):
        for case, shape in (("rising", "rising"), ("falling", "falling"), ("turn", "nonmonotonic")):
            result = run_case(case)
            self.assertEqual(result["status"], "measurable_level_response")
            self.assertEqual(result["shape"], shape)
            for i, stage in enumerate(result["passes"][0]["stages"]):
                expected = 20*math.log10(.15) + d.CASES[case][i]
                self.assertAlmostEqual(stage["peak_dbfs"], expected, delta=.004)
                self.assertAlmostEqual(stage["rms_dbfs"], expected-10*math.log10(2), delta=.002)
                self.assertEqual(stage["window"], [57600+i*48000, 86400+i*48000])
                self.assertAlmostEqual(result["repeat_spread_db"][i], .02, delta=.002)
            self.assertFalse(result["midi_verified"])
            self.assertFalse(any(v for k, v in result.items() if k.endswith("_authorized")))

    def test_flat(self):
        self.assertEqual(run_case("flat")["status"], "no_detectable_level_response")

    def test_uncertainty(self):
        for case, reason in [("small", "below"), ("unstable", "repeat"), ("drift", "return")]:
            out = run_case(case)
            self.assertEqual(out["status"], "inconclusive")
            self.assertIn(reason, out["reason"])
            self.assertNotIn("shape", out)

    def test_invalid(self):
        for case in ("silent", "clipped", "mistimed"):
            self.assertEqual(run_case(case)["status"], "invalid")
        first = d.fixture("flat", 0)
        self.assertEqual(d.diagnose(first, first)["status"], "invalid")

    def test_declarations(self):
        first = d.fixture("rising", 0)
        for key, value in [("initial_velocity", 81), ("note", 69.0), ("midi_verified", True),
                           ("stages", []), ("note_off", 335999)]:
            plan, blob = d.fixture("rising", 1)
            plan[key] = value
            self.assertEqual(d.diagnose(first, (plan, blob))["status"], "invalid")
        for index, value in [(0, 64), (1, 96001), (2, 144001)]:
            plan, blob = d.fixture("rising", 1)
            plan["stages"][1][index] = value
            self.assertEqual(d.diagnose(first, (plan, blob))["status"], "invalid")

    def test_pcm_over_labels(self):
        first = d.fixture("flat", 0)
        plan, blob = d.fixture("flat", 1)
        index = 44 + 4*60000
        for bad in (blob[:-4], b"bad!"+blob[4:], blob[:44]+b"abcd"+blob[48:],
                    blob[:index]+b"ab"+blob[index+2:],
                    blob[:index]+bytes(4800*4)+blob[index+4800*4:]):
            self.assertEqual(d.diagnose(first, (plan, bad))["status"], "invalid")
        self.assertEqual(d.diagnose(first, d.fixture("rising", 1))["status"], "inconclusive")

    def test_window_instability(self):
        first = d.fixture("flat", 0)
        plan, blob = d.fixture("flat", 1)
        _, louder = d.fixture("rising", 1)
        a = 44 + 4*110400
        b = a + 4800*4
        changed = (plan, blob[:a]+louder[a:b]+blob[b:])
        _, baseline = first
        changed_first = (plan, baseline[:a]+louder[a:b]+baseline[b:])
        self.assertEqual(d.diagnose(changed_first, changed)["reason"], "unstable window")

    def test_cli(self):
        for case, code in (("turn", 0), ("drift", 0), ("silent", 2), ("mistimed", 2)):
            run = subprocess.run([sys.executable, "-B", "-m", d.__name__, case],
                                 capture_output=True, timeout=15)
            self.assertEqual(run.returncode, code)
            self.assertEqual(json.loads(run.stdout), dict(run_case(case), case=case))
