# FILE: experiments/sound_match/test_timbre.py
# SoundMondo Bridge | timbre tests | source signature: smbridge-timbre-tests-v1
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from test_compare import tone, wav, RATE, F0
from timbre import analyze, fingerprint, validate


def plan(n=2, velocities=(80,)):
    roles = ["ref"] + [f"c{i+1}" for i in range(n)]
    return dict(mode="standard", evidence="synthetic", effects="dry", matched=True,
                isolated=True, candidates=n, prints=[[r, 60, v, "dry"] for r in roles for v in velocities])


class Ranking(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, x):
        (self.root / (name+".wav")).write_bytes(wav(x))

    def cli(self, data, code=0):
        result = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("timbre.py").resolve())],
                                cwd=self.root, input=data, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stdout)
        self.assertNotIn(str(self.root).encode(), result.stdout)
        report = json.loads(result.stdout)
        self.assertFalse(report["gain_authorized"])
        return report

    def test_cli_filter_and_level(self):
        self.write("ref-80", tone(harmonic=.6))
        self.write("c1-80", tone(harmonic=.05))
        self.write("c2-80", tone(gain=.15, harmonic=.6))
        report = self.cli(json.dumps(plan()).encode())
        self.assertEqual(report["planner"]["audition_first"], "c2")
        self.assertLess(report["ranking"][0]["distance"], 1e-8)
        self.assertGreater(report["ranking"][1]["components"][0]["harmonics"], .2)
        levels = [report["summaries"][r]["cells"][0]["raw"]["sustain_dbfs"] for r in ("ref","c2")]
        self.assertAlmostEqual(levels[1]-levels[0], -6.0206, places=4)
        self.assertIsNone(report["planner"]["velocity_response"])

    def test_tie_without_preference(self):
        for r, g in zip(("ref","c1","c2"), (.3,.15,.075)):
            self.write(r+"-80", tone(gain=g))
        result = analyze(plan(), self.root)
        self.assertEqual(result["status"], "ambiguous")
        self.assertIsNone(result["planner"]["audition_first"])

    def test_attack_decay_tail_and_modulation(self):
        t = np.arange(8*RATE)/RATE-2
        self.write("ref-80", tone())
        self.write("c1-80", tone(attack=.12)*np.exp(-np.maximum(t,0)*.8)[:,None])
        self.write("c2-80", tone()*(1+.2*np.sin(2*np.pi*5*t))[:,None])
        self.write("c3-80", tone() + tone()*.05)
        tail = tone()
        idx = (t>=1) & (t<2)
        tail[idx] = (.3*np.sin(2*np.pi*F0*t[idx])*(2-t[idx]))[:,None]
        self.write("c4-80", tail)
        result = analyze(plan(4), self.root)
        shapes = [result["summaries"][r]["cells"][0]["shape"] for r in ("ref","c1","c2","c4")]
        a,b,c,d = shapes
        self.assertGreater(b["attack90_ms"], a["attack90_ms"])
        self.assertLess(b["late_minus_early_db"], -2)
        self.assertGreater(c["movement_db"], a["movement_db"]+.5)
        self.assertGreater(d["tail20_ms"], a["tail20_ms"]+500)
        self.assertEqual(result["planner"]["audition_first"], "c3")

    def test_velocity_response(self):
        for name,g in zip(("ref-40","ref-80","c1-40","c1-80"),(.1,.2,.12,.36)):
            self.write(name,tone(gain=g))
        result = analyze(plan(1,(40,80)),self.root)
        self.assertEqual(result["status"], "comparison_only")
        self.assertAlmostEqual(result["planner"]["velocity_response"]["held_db"], 6.0206, places=4)
        self.assertAlmostEqual(result["summaries"]["c1"]["velocity_response"]["held_db"], 9.5424, places=4)

    def test_mixed_and_wrong_pitch(self):
        x = tone()
        other = tone(pitch=F0*1.5)
        left = x.copy()
        left[:,0] = other[:,0]
        attack = x.copy()
        attack[96000:100800] += other[96000:100800]
        for signal in (other,x+other,left,attack,x+tone(pitch=F0+7),tone(pitch=F0+3),
                       x+np.random.default_rng(8).normal(0,.1,x.shape)*(x!=0)):
            with self.assertRaises(ValueError):
                fingerprint(signal,False)

    def test_bad_audio(self):
        for x in (tone(gain=0),tone(gain=.98),tone(gain=np.nan),tone()[:-1]):
            with self.assertRaises(ValueError):
                fingerprint(x,False)

    def test_bad_metadata(self):
        for index,bad in enumerate(("../x",61,80.0,"wet")):
            job = plan()
            job["prints"][1][index] = bad
            with self.assertRaises(ValueError):
                validate(job)
        for key,bad in (("matched",1),("isolated",False),("mode","unknown"),("candidates",True),
                        ("evidence","verified"),("candidates",5)):
            with self.assertRaises(ValueError):
                validate(dict(plan(),**{key:bad}))

    def test_cli_rejections(self):
        for data in (b"["*9000,b'{"matched":true,"matched":true}',json.dumps(plan()).encode()):
            self.assertEqual(self.cli(data,1)["status"],"rejected")
        self.write("ref-80",tone())
        self.write("c1-80",tone())
        self.assertIn("duplicate",self.cli(json.dumps(plan(1)).encode(),1)["reason"])
        f=self.root/"c1-80.wav"
        f.write_bytes(b"RIFF")
        self.assertEqual(self.cli(json.dumps(plan(1)).encode(),1)["status"],"rejected")
        f.unlink()
        f.symlink_to("ref-80.wav")
        self.assertIn("invalid file",self.cli(json.dumps(plan(1)).encode(),1)["reason"])

    def test_velocity_conflict(self):
        for v in (40,80):
            self.write(f"ref-{v}",tone(gain=v/400))
            self.write(f"c1-{v}",tone(gain=v/300, harmonic=.75 if v==40 else 0))
            self.write(f"c2-{v}",tone(gain=v/350, harmonic=.3 if v==80 else 0))
        result = analyze(plan(2,(40,80)), self.root)
        self.assertEqual(result["status"], "ambiguous")
        self.assertIsNone(result["planner"]["audition_first"])

    def test_studio_cli(self):
        from test_studio_one import export
        job = json.dumps(dict(plan(1), mode="studio")).encode()
        for role,h in (("ref",0),("c1",.15)):
            (self.root/f"{role}-80.wav").write_bytes(export(tone(harmonic=h)[:-2]))
        self.assertEqual(self.cli(job)["status"], "comparison_only")
        (self.root/"c1-80.wav").write_bytes(export(tone()[:-2],fact=384000))
        self.assertIn("fact", self.cli(job,1)["reason"])

    def test_detached_second_strike(self):
        x = tone()
        with self.assertRaisesRegex(ValueError, "disconnected"):
            fingerprint(x+np.roll(x,2*RATE,axis=0), False)
