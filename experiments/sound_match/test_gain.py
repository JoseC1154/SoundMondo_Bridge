# FILE: experiments/sound_match/test_gain.py
# SoundMondo Bridge | gain decision tests | source signature: smbridge-gain-tests-v1
import json
import unittest

from gain import run


def reading(name, v, rms):
    return dict(id=name, session="Mock1", evidence="synthetic-test", volume=v, readback=v,
                verified=True, clean=True, rms_dbfs=rms, peak_dbfs=rms+6, shape=0)


def fixture(target=-6):
    return dict(session="Mock1", evidence="synthetic-test", parameter="performance_volume",
                target_db=target, peak_limit_dbfs=-3,
                readings=[reading("A", 127, -12), reading("Repeat", 127, -12),
                          reading("Low", 63, -25)])


def check(job):
    return run(json.dumps(job).encode())


class GainTests(unittest.TestCase):
    def test_nonlinear(self):
        job = fixture()
        for volume, rms in [(95, -20), (111, -16), (103, -18)]:
            result = check(job)
            self.assertEqual(result["proposed_volume"], volume)
            self.assertNotIn("observed_delta_db", result)
            job["readings"].append(reading(f"M{volume}", volume, rms))
        result = check(job)
        self.assertEqual(result["status"], "observed_in_tolerance")
        self.assertEqual(result["volume"], 103)
        self.assertEqual(result["headroom_db"], 12)
        self.assertFalse(result["independently_verified"])

    def test_budget_and_no_exact_match(self):
        job = fixture(-1)
        for v, level in zip([95, 111, 119, 123, 125, 126], range(-19, -13)):
            self.assertEqual(check(job)["proposed_volume"], v)
            job["readings"].append(reading(f"M{v}", v, level))
        self.assertEqual(check(job)["status"], "unresolved")
        job["readings"].append(reading("Extra", 126, -14))
        self.assertEqual(check(job)["status"], "invalid")

    def test_endpoints_and_bracket(self):
        for delta, volume in [(0, 127), (-13, 63)]:
            self.assertEqual(check(fixture(delta))["volume"], volume)
        for delta in [-13.01, .01, True, None, float("inf"), float("nan")]:
            self.assertEqual(check(fixture(delta))["status"], "invalid")

    def test_bad_controls(self):
        for key, val in [("id", "A"), ("id", "../x"), ("id", "x\n"), ("id", "a"*33),
                         ("session", "Other"), ("evidence", "user-authorized-render"),
                         ("volume", 127.), ("readback", 126), ("verified", 1), ("clean", False),
                         ("shape", .32886), ("rms_dbfs", -12.08), ("peak_dbfs", -6.08),
                         ("peak_dbfs", 0), ("peak_dbfs", -13), ("rms_dbfs", float("nan"))]:
            job = fixture()
            job["readings"][1][key] = val
            with self.subTest(key=key, val=val):
                self.assertEqual(check(job)["status"], "invalid")

    def test_history(self):
        for patch in [dict(volume=96, readback=96), dict(readback=63), dict(shape=.02),
                      dict(rms_dbfs=-26, peak_dbfs=-20), dict(rms_dbfs=-12, peak_dbfs=-6),
                      dict(peak_dbfs=-8), dict(verified=False)]:
            job = fixture()
            job["readings"].append(reading("M", 95, -20) | patch)
            self.assertEqual(check(job)["status"], "invalid")
        job = fixture(0)
        job["readings"].append(reading("M", 95, -20))
        self.assertEqual(check(job)["status"], "invalid")

    def test_schema_and_bounds(self):
        for patch in [dict(peak_limit_dbfs=-7), dict(peak_limit_dbfs=0), dict(readings=[]),
                      dict(parameter="part_volume"), dict(script="x"), dict(evidence="live")]:
            self.assertEqual(check(fixture() | patch)["status"], "invalid")
        for raw in [b'{"a":1,"a":2}', b' '*8193, b'\xff', b'[ '*2000, b'null']:
            self.assertEqual(run(raw)["status"], "invalid")

    def test_inclusive_repeat_and_crest(self):
        for rms, expected in [(-12.05, 95), (-11.95, 95), (-12.050001, None), (-11.949999, None)]:
            job = fixture()
            job["readings"][1].update(rms_dbfs=rms, peak_dbfs=round(rms+6, 6))
            self.assertEqual(check(job).get("proposed_volume"), expected)
        for peak, status in [(-19.1, "needs_render_and_readback"), (-19.100001, "invalid")]:
            job = fixture()
            job["readings"][2]["peak_dbfs"] = peak
            self.assertEqual(check(job)["status"], status)

    def test_target_edges_and_tie(self):
        for level, expected in [(-18.1, 95), (-17.9, 95), (-18.100001, 111), (-17.899999, 79)]:
            job = fixture()
            job["readings"].append(reading("M", 95, level))
            result = check(job)
            self.assertEqual(result.get("volume", result.get("proposed_volume")), expected)
        job = fixture(-.08)
        job["readings"][2] = reading("L", 63, -12.16)
        self.assertEqual(check(job)["volume"], 63)

    def test_no_numeric_slack(self):
        raw = json.dumps(fixture()).encode()
        for token in (b"1e-999", b"-1e-999", b"1e999", b"1e-41", b"1e-40"):
            self.assertEqual(run(raw.replace(b'"shape": 0', b'"shape": '+token, 1))["status"], "invalid")
        job = fixture() | dict(peak_limit_dbfs=-6)
        self.assertEqual(check(job)["proposed_volume"], 95)
        raw = json.dumps(job).encode()
        self.assertEqual(run(raw.replace(b'"peak_dbfs": -6', b'"peak_dbfs": -5.999999999999999999', 1))
                         ["status"], "invalid")

    def test_repeat_ambiguity(self):
        for level in (-19.999999, -19.96, -19.959999):
            job = fixture()
            job["readings"][1].update(rms_dbfs=-12.04, peak_dbfs=-6.04)
            job["readings"] += [reading("M", 95, -20), reading("N", 111, level)]
            result = check(job)
            if level <= -19.96:
                self.assertEqual(result["status"], "indeterminate")
                self.assertNotIn("proposed_volume", result)
                job["readings"].append(reading("Extra", 119, -18))
                self.assertEqual(check(job)["status"], "invalid")
            else:
                self.assertEqual(result["proposed_volume"], 119)
        # The second trial enters target tolerance but barely differs from the first.
        job = fixture()
        job["readings"][1].update(rms_dbfs=-12.04, peak_dbfs=-6.04)
        job["readings"] += [reading("M", 95, -18.11), reading("N", 111, -18.09)]
        self.assertEqual(check(job)["status"], "indeterminate")

    def test_nonlinear_sweeps(self):
        def smooth(v):
            return -25 + 13 * ((v - 63) / 64)**1.1

        def plateau(v):
            if v <= 95:
                return -25 + 5 * (v - 63) / 32
            if v <= 111:
                return -20 + .02 * (v - 95) / 16
            return -19.98 + 7.98 * (v - 111) / 16

        for level, variation in [(smooth, 0), (plateau, .04)]:

            counts = {"observed_in_tolerance": 0, "indeterminate": 0}
            for v in range(63, 128):
                job = fixture(level(v) + 12)
                job["readings"][1].update(rms_dbfs=-12-variation, peak_dbfs=-6-variation)
                for _ in range(7):
                    result = check(job)
                    if "proposed_volume" not in result:
                        break
                    mid = result["proposed_volume"]
                    job["readings"].append(reading(f"M{mid}", mid, level(mid)))
                counts[result["status"]] += 1
                self.assertLessEqual(result["intermediate_count"], 6)
                if result["status"] == "observed_in_tolerance":
                    self.assertAlmostEqual(result["observed_delta_db"], job["target_db"], delta=.1)
            if variation:
                self.assertEqual(counts["indeterminate"], 15)
            else:
                self.assertEqual(counts["observed_in_tolerance"], 65)
