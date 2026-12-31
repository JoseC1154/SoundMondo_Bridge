# FILE: experiments/sample_kitchen/test_mapping.py
import json
import subprocess
import sys
import unittest

from . import mapping as m, proof, resources


class NineMap(unittest.TestCase):
    def setUp(self):
        self.grid = proof.manifest(True)
        self.data = m.plan(self.grid)
        self.raw = proof.canonical(self.data)

    def test_exact_coverage(self):
        rows = self.data["slots"]
        cells = json.loads(self.grid)["cells"]
        self.assertEqual(len(rows), 9)
        for i, row in enumerate(rows):
            self.assertEqual(row["source_index"], i)
            self.assertEqual((row["root"], row["velocity"]),
                             (cells[i]["note"], cells[i]["velocity"]))
        for n in range(48, 73):
            for v in range(1, 128):
                hits = [i for i, r in enumerate(rows)
                        if r["notes"][0] <= n <= r["notes"][1]
                        and r["velocities"][0] <= v <= r["velocities"][1]]
                self.assertEqual(hits, [3*((n > 54)+(n > 66))+(v > 60)+(v > 100)])

    def test_limits(self):
        receipt = m.validate(self.raw)
        self.assertEqual(receipt["map_sha256"], proof.sha(self.raw))
        self.assertEqual(receipt["target_status"], "blocked_unverified")
        self.assertEqual(len(receipt["stops"]), 5)
        self.assertFalse(receipt["export_authorized"] or receipt["capture_authorized"])
        self.assertEqual(self.data["requirements"],
                         resources.estimate(resources.template("nine"))["requirements"])

    def test_row_mutations(self):
        for i in range(9):
            for key, value in (("root", True), ("velocity", 80.0), ("notes", [0, 127]),
                               ("notes", [60, 59]), ("velocities", [0, 127]),
                               ("source_index", (i+1)%9), ("gain", 1)):
                d = json.loads(self.raw)
                d["slots"][i][key] = value
                with self.assertRaises(ValueError):
                    m.validate(proof.canonical(d))

    def test_seams(self):
        for axis in ("notes", "velocities"):
            for delta in (-1, 1):
                d = json.loads(self.raw)
                d["slots"][0][axis][1] += delta
                with self.assertRaises(ValueError):
                    m.validate(proof.canonical(d))

    def test_policy_and_identity(self):
        s = self.data["slots"]
        for change in (dict(slots=s[:-1]), dict(slots=s+s[:1]), dict(slots=s[1:]+s[1:2]),
                       dict(slots=s[::-1]), dict(grid_sha256="0"*64), dict(stops=[]),
                       dict(target_status="verified"), dict(budgets={}), dict(requirements={}),
                       dict(normalization=0), dict(gain_change_db=False), dict(export_authorized=True)):
            with self.assertRaises(ValueError):
                m.validate(proof.canonical({**self.data, **change}))

    def test_malformed(self):
        for f, raw in ((m.plan, self.grid), (m.validate, self.raw)):
            for invalid in (b"\xff", b"[]", b"["*2000+b"]"*2000, b"null", b"NaN",
                            raw+b" "*m.LIMIT, b'{"schema":null,'+raw[1:], raw[:-2]):
                with self.assertRaises(ValueError):
                    f(invalid)

    def test_wrong_source(self):
        for raw in (proof.manifest(), self.grid.replace(b"false", b"0"),
                    self.grid.replace(b"48", b"49"), self.grid.replace(b"80", b"40"),
                    self.grid.replace(b"null", b'"file.wav"')):
            with self.assertRaises(ValueError):
                m.plan(raw)

    def test_cli(self):
        def run(path, mode, raw=b""):
            return subprocess.run([sys.executable, "-B", path, mode], input=raw,
                                  capture_output=True, timeout=10)
        grid = run(proof.__file__, "grid")
        self.assertEqual(grid.stdout, self.grid)
        generated = run(m.__file__, "plan", grid.stdout)
        self.assertEqual(generated.stdout, self.raw)
        checked = run(m.__file__, "validate", generated.stdout)
        self.assertEqual(checked.returncode, 0)
        self.assertEqual(json.loads(checked.stdout), m.validate(self.raw))
        for mode, raw in (("validate", self.raw.replace(b"54", b"55")),
                          ("plan", self.grid+b" "*m.LIMIT)):
            bad = run(m.__file__, mode, raw)
            self.assertEqual((bad.returncode, bad.stdout), (2, b""))
