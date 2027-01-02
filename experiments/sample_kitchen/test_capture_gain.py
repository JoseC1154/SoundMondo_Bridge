# FILE: experiments/sample_kitchen/test_capture_gain.py
"""Only synthetic summaries and original, in-memory single-frequency signals."""
from copy import deepcopy
import json
import math
import subprocess
import sys
import unittest

import numpy as np

from . import auto_sampler, capture_gain as g, capture_validation as pcm


def level(rms, peak):
    return dict(active=True,clipped=False,rms_dbfs=rms,peak_dbfs=peak)


def example():
    return dict(schema="sk-capture-gain/1",source="synthetic",roots=[60],strikes=[40,80,120],
                floor_dbfs=-54,reserve_db=12,trial_db=10,
                measurements=[dict(root=60,velocity=v,setup=1,rate=44100,bits=24,frames=55125,
                                   channels=[level(r,p)])
                              for v,r,p in [(40,-63.3,-59),(80,-45,-38),(120,-35,-29.47)]])


def encode(job):
    return json.dumps(job).encode()


def check(job):
    return g.report(encode(job))


class Gain(unittest.TestCase):
    def test_example(self):
        job = example()
        before = deepcopy(job)
        r = check(job)
        self.assertEqual(job,before)
        self.assertEqual(r["status"],"trial_inside")
        self.assertEqual((r["minimum_db"],r["maximum_db"]),(9.3,17.47))
        rows = r["measurements"]
        self.assertEqual(rows[0]["estimated_rms_dbfs"],-53.3)
        self.assertEqual(rows[2]["estimated_peak_dbfs"],-19.47)
        self.assertTrue(rows[0]["limits_floor"] and rows[2]["limits_peak"])
        job["measurements"].reverse()
        self.assertEqual(check(job),r)

    def test_real_level_function(self):
        job = example()
        cfg = auto_sampler.defaults()
        plan = auto_sampler.plan(cfg)
        self.assertEqual(plan["frames_each"],88200)
        job["roots"] = cfg["notes"]
        job["measurements"] = []
        for n in cfg["notes"]:
            x = np.sin(2*np.pi*440*2**((n-69)/12)*np.arange(plan["frames_each"])/cfg["rate"])
            for v in cfg["velocities"]:
                row = dict(root=n,velocity=v,setup=5,rate=44100,bits=16,frames=len(x),channels=[])
                for amp in (.03,.015):
                    samples = np.rint(x*32768*amp*v/120)/32768
                    levels = pcm.levels(samples)
                    row["channels"].append(level(math.floor(1000*levels["rms_dbfs"])/1000,
                                                 math.ceil(1000*levels["peak_dbfs"])/1000))
                job["measurements"].append(row)
        report = check(job)
        self.assertEqual(report["status"],"trial_inside")
        self.assertEqual(len(report["measurements"]),18)
        for r in report["measurements"]:
            self.assertAlmostEqual(r["estimated_peak_dbfs"]-r["peak_dbfs"],10)
            self.assertAlmostEqual(r["estimated_rms_dbfs"]-r["rms_dbfs"],10)
            self.assertGreaterEqual(r["estimated_rms_dbfs"],-54)
            self.assertLessEqual(r["estimated_peak_dbfs"],-12)
            if r["limits_floor"]:
                self.assertEqual((r["velocity"],r["channel"]),(40,"R"))
            if r["limits_peak"]:
                self.assertEqual((r["velocity"],r["channel"]),(120,"L"))

    def test_exact_bounds_and_gap(self):
        job = example()
        for db,fit in [(9.299,False),(9.3,True),(17.47,True),(17.471,False)]:
            r = check(dict(job,trial_db=db))
            self.assertEqual(r["status"],"trial_inside" if fit else "trial_outside")
            self.assertEqual("estimated_peak_dbfs" in r["measurements"][0],fit)
        job.update(reserve_db=20.17,trial_db=9.3)
        self.assertEqual(check(job)["status"],"trial_inside")
        r = check(dict(job,reserve_db=20.171))
        self.assertEqual((r["status"],r["gap_db"]),("infeasible",.001))
        self.assertNotIn("estimated_rms_dbfs",r["measurements"][0])

    def test_attenuation(self):
        job = example()
        for row in job["measurements"]:
            row["channels"]=[level(-27,-8)]
        r = check(dict(job,trial_db=-4))
        self.assertEqual(r["maximum_db"],-4)
        self.assertTrue(all(c["limits_peak"] and c["limits_floor"] for c in r["measurements"]))

    def test_uncertain(self):
        for edits in [dict(clipped=True),dict(active=False),dict(peak_dbfs=0),dict(peak_dbfs=-.99),
                      dict(active=False,peak_dbfs=None,rms_dbfs=None),dict(rms_dbfs=-81,peak_dbfs=-70),
                      dict(rms_dbfs=-72,peak_dbfs=-38)]:
            job = example()
            job["measurements"][-1]["channels"][0].update(edits)
            if "peak_dbfs" in edits and edits["peak_dbfs"] is not None and edits["peak_dbfs"]>=-1:
                job["measurements"][-1]["channels"][0]["rms_dbfs"]=-12
            r = check(job)
            self.assertEqual(r["status"],"withheld")
            self.assertNotIn("minimum_db",r)
        job = dict(example(),source="uncertain")
        self.assertEqual(check(job)["status"],"withheld")
        job = example()
        for row in job["measurements"]:
            row["channels"].append(level(-30,-20))
        self.assertIn("large stereo imbalance",check(job)["reasons"])

    def test_malformed(self):
        for raw in [b'',b' '*32769,b'[]',b'{"a":1,"a":2}',b'['*5000,
                    encode(example()).replace(b'"active": true',b'"active": false,"active": true'),
                    encode(example()).replace(b"-63.3",b"-63.3000000000000001")]:
            self.assertRaises(ValueError,g.report,raw)
        for field,value in [("trial_db",True),("floor_dbfs",-60.01),("reserve_db",0),("reserve_db",25),
                            ("source","verified"),("roots",[60,60]),("strikes",[120,80,40]),
                            ("measurements",[]),("normalize",True),("trial_db",1.0001)]:
            self.assertRaises(ValueError,check,dict(example(),**{field:value}))
        for value in (True,None,"-60",np.inf,-np.inf,np.nan,1,-140,-58):
            job = example()
            job["measurements"][0]["channels"][0]["rms_dbfs"]=value
            self.assertRaises(ValueError,check,job)

    def test_mixed(self):
        for key,value in [("setup",2),("velocity",120),("root",48),("rate",48000),("bits",16),
                          ("rate",45000),("bits",32),("frames",50000),("channels",[]),
                          ("frames",True),("channels",[level(-62,-53)]*2),("gain",10)]:
            job = example()
            job["measurements"][0][key]=value
            self.assertRaises(ValueError,check,job)

    def test_cli(self):
        for job,code in [(example(),0),(dict(example(),trial_db=1),1),
                         (dict(example(),source="uncertain"),1),(dict(example(),reserve_db=False),2)]:
            cp = subprocess.run([sys.executable,"-B","-m",g.__name__],input=encode(job),
                                capture_output=True,timeout=10)
            self.assertEqual(cp.returncode,code,cp.stderr)
            r = json.loads(cp.stdout)
            for field in g.POLICY:
                self.assertIs(r[field],False)
