# FILE: experiments/sample_kitchen/test_resources.py
import json
import subprocess
import sys
import unittest

from . import proof, resources as r


class Resources(unittest.TestCase):
    def test_profiles(self):
        for name, count in zip(("one", "nine", "15x3", "30x6", "88x12"), (1, 9, 45, 180, 1056)):
            plan = r.template(name)
            out = r.estimate(plan)
            self.assertEqual(out, r.parse(json.dumps(plan).encode()))
            self.assertEqual(out["samples"], count)
            self.assertEqual(out["original_pcm_bytes"], count*176400)
            self.assertEqual(out["requirements"]["session_ms"], count*2500)
            self.assertEqual(out["voices"]["montage_m_3_00"]["user_awm2"]["demand"], 1)
            self.assertEqual(len(out["budget_or_mapping_stops"]), 5)
            self.assertFalse(out["capture_authorized"] or out["export_authorized"])
            for axis in ("key_coverage", "velocity_coverage"):
                self.assertEqual(out[axis], dict(maximum=1, gaps=[], overlaps=[]))

    def test_proof_alignment(self):
        for grid in (False, True):
            plan = r.template("nine" if grid else "one")
            manifest = json.loads(proof.manifest(grid))
            self.assertEqual([(k[0], v[0]) for k in plan["keys"] for v in plan["velocities"]],
                             [(c["note"], c["velocity"]) for c in manifest["cells"]])
            self.assertEqual(r.estimate(plan)["frames_each"], manifest["frames"])

    def test_partition_and_variants(self):
        plan = dict(r.template("nine"), round_robin=2, articulations=3, pedals=2,
                    pressures=4, banks_per_group=4, copies=2, rate=48000, bits=24, channels=2)
        out = r.estimate(plan)
        self.assertEqual(out["partition"], dict(groups_per_variant=3, last_group_banks=1))
        self.assertEqual(out["requirements"], dict(waveforms=144, banks_per_waveform=4,
                         key_banks=432, session_ms=1080000, pcm_bytes=432*96000*6*3))
        self.assertEqual(out["derived_pcm_bytes"], 2*out["original_pcm_bytes"])
        self.assertEqual(out["voices"]["esp_3_0_1_montage_m"]["awm2"]["demand"], 1)

    def test_round_once(self):
        plan = r.template("one")
        plan["timing_ms"] = dict(pre=1, hold=1001, release=1, post=1, overhead=17)
        out = r.estimate(plan)
        self.assertEqual(out["frames_each"], 44277)
        self.assertEqual(out["requirements"]["session_ms"], 1021)

    def test_coverage(self):
        plan = r.template("nine")
        plan["keys"][0][2] = 55
        plan["velocities"][1][1] = 60
        out = r.estimate(plan)
        self.assertEqual(out["key_coverage"]["overlaps"], [55])
        self.assertEqual(out["velocity_coverage"]["overlaps"], [60])
        self.assertEqual(out["voices"]["montage_m_3_00"]["user_awm2"]["demand"], 4)
        plan["keys"][0][2] = 53
        plan["velocities"][1][1] = 62
        out = r.estimate(plan)
        self.assertEqual(out["key_coverage"]["gaps"], [54])
        self.assertEqual(out["velocity_coverage"]["gaps"], [61])
        self.assertIn("keys gaps", out["budget_or_mapping_stops"])

    def test_hybrid(self):
        plan = r.template("88x12")
        plan["sounding"].update(held=8, sustained=5, releasing=3)
        plan["layers"].update(preset_awm2=5, user_awm2=4, fm_x=8, an_x=1)
        voices = r.estimate(plan)["voices"]
        hw = voices["montage_m_3_00"]
        self.assertFalse(any(v["exceeded"] for v in hw.values()))
        self.assertEqual(voices["esp_3_0_1_montage_m"]["awm2"],
                         dict(demand=144, ceiling=128, exceeded=True))
        plan["sounding"]["releasing"] += 1
        hw = r.estimate(plan)["voices"]["montage_m_3_00"]
        self.assertTrue(hw["an_x"]["exceeded"] and hw["fm_x"]["exceeded"])

    def test_budgets(self):
        plan = r.template("nine")
        plan["budgets"] = r.estimate(plan)["requirements"]
        out = r.estimate(plan)
        self.assertEqual(out["budget_or_mapping_stops"], [])
        self.assertEqual(out["target_status"], "blocked_unverified")
        for k in plan["budgets"]:
            plan["budgets"][k] -= 1
            self.assertEqual(r.estimate(plan)["budget_or_mapping_stops"], ["over budget: "+k])
            plan["budgets"][k] += 1

    def test_invalid(self):
        for change in (dict(keys=[]), dict(keys=[[60,59,60],[60,60,63]]),
                       dict(keys=[[61,60,60]]), dict(velocities=[[80,0,127]]),
                       dict(key_span=[60,59]), dict(rate=45000), dict(channels=True),
                       dict(bits=20), dict(copies=-1), dict(round_robin=0),
                       dict(pressures=17), dict(articulations=1.0), dict(pedals=3),
                       dict(timing_ms={}), dict(budgets=None), dict(layers=[]),
                       dict(banks_per_group=2), dict(approve=True), dict(schema="v2")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                r.estimate(dict(r.template("one"), **change))
        with self.assertRaises(ValueError):
            r.estimate(dict(r.template("88x12"), round_robin=16, pressures=16, articulations=16))
        raw = json.dumps(r.template("one")).encode()
        for bad in (b'{"bits":16,'+raw[1:], raw+b' '*16385, b'['*5000, b'\xff', b'null',
                    raw.replace(b'"pre": 100', b'"pre": 1, "pre": 100')):
            with self.assertRaises(ValueError):
                r.parse(bad)

    def test_cli(self):
        def cli(*args, data=b''):
            return subprocess.run([sys.executable, '-B', r.__file__, *args], input=data,
                                  timeout=5, capture_output=True)
        source = cli('template', 'nine')
        receipt = cli('estimate', data=source.stdout)
        self.assertEqual(receipt.returncode, 0)
        self.assertEqual(receipt.stdout, cli('profile', 'nine').stdout)
        bad = cli('estimate', data=b'{}')
        self.assertEqual((bad.returncode, bad.stdout), (2, b''))
