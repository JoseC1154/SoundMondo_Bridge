# FILE: experiments/expression_designer/test_acceptance.py
import json
import subprocess
import sys
import unittest

from . import acceptance as a


class Acceptance(unittest.TestCase):
    def test_wire(self):
        for mode in ("cat", "pat"):
            for ch in range(16):
                spec = a.plan(mode, ch+1)
                self.assertEqual(a.validate(a.encode(spec), mode, ch+1)["status"], "exact_plan_only")
                self.assertEqual(len(spec["trials"]), 2 if mode == "cat" else 3)
                self.assertEqual(spec["example"]["destination_id"], 60 if mode == "cat" else 2)
                for trial in spec["trials"]:
                    events = trial["events"]
                    self.assertEqual(events[:2], [[48000, [144+ch, n, 80]] for n in (62, 69)])
                    self.assertEqual(events[-2:], [[336000, [128+ch, n, 0]] for n in (62, 69)])
                    pressure = events[2:-2]
                    target = trial["target"]
                    for frame, data in pressure:
                        self.assertEqual(data[0], (208 if mode == "cat" else 160)+ch)
                        self.assertEqual(len(data), 2 if mode == "cat" else 3)
                        self.assertTrue(all(0 <= x <= 127 for x in data[1:]))
                        if trial["role"] == "zero":
                            self.assertEqual(data[-1], 0)
                        if mode == "pat" and data[-1]:
                            self.assertEqual(data[1], target)
                    if trial["role"] == "steps":
                        seq = [(f, d[-1]) for f, d in pressure if mode == "cat" or d[1] == target]
                        self.assertEqual(seq, [(i*48000, v) for i, v in enumerate((0,32,64,96,127,0), 1)])
                self.assertEqual(spec["abort_plan"][-2:], [[176+ch,123,0], [176+ch,120,0]])
                self.assertTrue(all(m[-1] == 0 for m in spec["abort_plan"]))

    def test_mutations(self):
        for mode in ("cat", "pat"):
            spec = a.plan(mode, 1)
            original = a.encode(spec)
            for t in spec["trials"]:
                for i, (frame, data) in enumerate(t["events"]):
                    for j in range(len(data)):
                        data[j] ^= 1
                        self.assertRaises(ValueError, a.validate, a.encode(spec), mode, 1)
                        data[j] ^= 1
                    t["events"][i][0] += 1
                    self.assertRaises(ValueError, a.validate, a.encode(spec), mode, 1)
                    t["events"][i][0] = frame
            self.assertEqual(a.encode(spec), original)
            for events in [spec["abort_plan"], spec["trials"][1]["events"]]:
                last = events.pop()
                self.assertRaises(ValueError, a.validate, a.encode(spec), mode, 1)
                events.append(last)
                events.insert(1, [48001, [144,62,80]])
                self.assertRaises(ValueError, a.validate, a.encode(spec), mode, 1)
                events.pop(1)

    def test_contract(self):
        spec = a.plan("cat", 2)
        raw = a.encode(spec)
        for mode, ch in [("pat",2), ("cat",1), ("cat",0), ("cat",17), ("cat",True),
                         ("cat",2.), ("velocity",2), ("m6_poly",2)]:
            self.assertRaises(ValueError, a.validate, raw, mode, ch)
        for bad in [b'{"mode":"cat",'+raw[1:], raw+b' '*a.LIMIT, b'\xff', b'['*2000,
                    raw.replace(b'false', b'0'), raw.replace(b'48000', b'48000.0'),
                    a.encode(dict(spec, midi_authorized=True)), a.encode(dict(spec, port=4))]:
            self.assertRaises(ValueError, a.validate, bad, "cat", 2)

    def test_controls(self):
        for mode in ("cat", "pat"):
            for axis in ("level", "brightness"):
                for case in ("expected", "flat", "leak", "drift"):
                    result = a.controls(mode, 1, axis, case)
                    self.assertEqual(result["evidence"], "synthetic_only")
                    self.assertTrue(result["trials"][0]["synthetic_pattern_matches"])
                    self.assertEqual(result["eh_single_note"], dict(flat="no_detectable_level_response",
                                                                    rising="measurable_level_response"))
                    for t in result["trials"][1:]:
                        self.assertEqual(t["synthetic_pattern_matches"], case == "expected")
                        if case == "expected":
                            for o in t["observations"]:
                                changed = mode == "cat" or o["note"] == t["target"]
                                key = "level_delta_db" if axis == "level" else "harmonic_ratio_delta_db"
                                for repeat in o[key]:
                                    self.assertEqual(repeat, [0,1,2,3,4,0] if changed else [0]*6)
                        if case == "drift":
                            self.assertIn("inconclusive", [o["response"] for o in t["observations"]])
                    self.assertFalse(any(v for k,v in result.items() if k.endswith(("_authorized","_verified"))))

    def test_cli(self):
        def run(*args, raw=b"", code=0):
            r = subprocess.run([sys.executable, "-B", "-m", a.__name__, *args], input=raw,
                               capture_output=True, timeout=20)
            self.assertEqual(r.returncode, code, r.stderr)
            return r.stdout
        raw = run("plan", "pat", "16")
        self.assertEqual(json.loads(run("validate","pat","16",raw=raw))["status"],"exact_plan_only")
        self.assertFalse(run("validate","cat","16",raw=raw,code=2))
        self.assertFalse(run("plan","pat","1","level",code=2))
        self.assertFalse(run("validate","pat","16",raw=b" "*16385,code=2))
