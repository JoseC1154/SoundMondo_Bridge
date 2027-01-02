# FILE: experiments/zone_evidence/test_audition.py
"""Only original GC and GQ diagnostic waveforms."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from . import audition as a, test_print19 as prior
from experiments.sample_kitchen import loop_qualification as gn

R = a.RATE
MID = bytes.fromhex("4d546864000000060000000101e04d54726b0000002000ff510307a120"
                    "8f00903c508b20803c00b060903c509e00803c008f00ff2f00")
EXPORT = MID.replace(b"\x80\x3c\x00",b"\x80\x3c\x50")


def stereo():
    x = np.zeros((152*R,2),"<f4")
    _,pcm = a.tags.signals(2)
    for j,(note,v) in enumerate(a.gv.PROBES[:17]):
        k = next(k for k in pcm if k[1]<=note<=k[2] and k[3]<=v<=k[4])
        source = np.frombuffer(pcm[k],"<i2").reshape(-1,2)/32768
        times = np.arange(0,R,2**((note-k[0])/12))
        start = (8*j+2)*R
        for side in (0,1):
            x[start:start+len(times),side] = .15*np.interp(times,np.arange(R),source[:,side])
    return x


def loop_print(delta=0):
    _,zones,_ = gn.fixture()
    pcm = zones[gn.CENTER]
    assert a.sha(pcm)=="404b48340815cd974048ca6a8bb5f59770093509bf42abdefd61cdc8b108db2b"
    y = np.frombuffer(pcm,"<i2").reshape(-1,2)/32768
    stop = a.STOP+delta
    signal = np.vstack([y[:stop],np.tile(y[a.START:stop],(7,1))])
    x = np.zeros((16*R,2),"<f4")
    for sec,hold in [(2,1.5),(10,4)]:
        t = np.arange(round((hold+.4)*R))/R
        env = np.minimum(1,t/.033)*np.clip((hold+.4-t)/.4,0,1)
        x[sec*R:sec*R+len(t)] = .2*env[:,None]*signal[:len(t)]
    return x


def wave(x):
    n = x.nbytes
    return struct.pack("<4sI8sIHHIIHHH4sII4sI",b"RIFF",50+n,b"WAVEfmt ",18,3,2,
                       R,R*8,8,32,0,b"fact",4,len(x),b"data",n) + x.tobytes()


def interruptions(x):
    gaps = x.copy()
    for start in (202,1002):
        gaps[start*441:(start+14)*441] = 0
    attack = x.copy()
    attack[388*441:438*441] = x[200*441:250*441]
    return gaps,attack


class Test(unittest.TestCase):
    def test_local_period_only(self):
        for delta in (0, -3, 7, -7, 16, -32, 32, 36):
            with self.subTest(delta=delta):
                r = a.loop(MID, EXPORT, wave(loop_print(delta)))
                self.assertEqual(r["status"], "review_required" if delta else "wrap_pattern_consistent")
                self.assertFalse(r["exact_loop_points_verified"] or r["release_verified"])
                fit = r["lag_advisory"]
                for c in r["slots"][1]["channels"]:
                    if abs(delta) <= 32:
                        self.assertEqual(c["lag_screen"]["delta_frames"], delta)
                # Larger phase steps can trip the original spectrum residual.
                if abs(delta) >= 32 or delta in (-7, 16):
                    self.assertEqual(fit["status"], "withheld")
                else:
                    self.assertEqual(fit.get("effective_frames"), 29721+delta, r)
                if delta == 7:
                    for c in r["slots"][1]["channels"]:
                        self.assertIn("cycle_variation", c["issues"])
                        self.assertAlmostEqual(c["lag_relative_error"], .27, delta=.01)
                        self.assertLess(c["lag_screen"]["relative_error"], .001)
                        for step in c["wrap_steps_rad"]:
                            self.assertAlmostEqual(step, -.24743, delta=.003)

    def test_carrier_cycle_aliases(self):
        # The near-nominal lag can fit phase steps even one carrier cycle out.
        for delta in (169, 176, -162, 175):
            r = a.loop(MID, EXPORT, wave(loop_print(delta)))
            self.assertEqual(r["status"], "review_required")
            self.assertEqual(r["lag_advisory"]["status"], "withheld")
            for c in r["slots"][1]["channels"]:
                fit = c["lag_screen"]
                self.assertLess(fit["relative_error"], .05)
                self.assertLess(fit["alias_error"], 1e-6)

    def test_lag_counterexamples(self):
        x = loop_print(7)
        other = loop_print()
        for y in (*interruptions(x), x[:,::-1], x*0, x*40,
                  np.column_stack([x[:,0],other[:,1]]), np.vstack([other[:8*R],x[8*R:]])):
            r = a.loop(MID, EXPORT, wave(y))
            self.assertEqual(r["lag_advisory"]["status"], "withheld")
        # An unlooped carrier at exactly 176 cycles per shifted lag.
        t = np.arange(4*R)[:,None]
        phase = 2*np.pi*176*t/29728 + [.3,.52]
        x[10*R:14*R] = .07*(np.sin(phase)+.17*np.sin(2*phase))*[1,.67]
        x[14*R:] = 0
        r = a.loop(MID, EXPORT, wave(x))
        for c in r["slots"][1]["channels"]:
            self.assertEqual(c["lag_screen"]["best_lag_frames"], 29728)
            self.assertLess(c["lag_screen"]["relative_error"], 1e-6)
        self.assertEqual(r["lag_advisory"]["status"], "withheld")

    def test_review_cases(self):
        gaps,attack = interruptions(loop_print())
        for y,issue,count in ((gaps,"held_dropout",2),(attack,"renewed_after_off",1)):
            report = a.loop(MID,EXPORT,wave(y))
            self.assertEqual(report["status"],"review_required")
            self.assertFalse(report["release_verified"])
            for slot in report["slots"][:count]:
                for c in slot["channels"]:
                    self.assertIn(issue,c["issues"])

    def test_single_channel_unaligned_gaps(self):
        x = loop_print()
        for slot,offset,side in ((0,1251,0),(1,6027,1),(1,3*R+73,0)):
            y = x.copy()
            i = (2+slot*8)*R+offset
            y[i:i+882,side] *= .01
            channels = a.loop(MID,EXPORT,wave(y))["slots"][slot]["channels"]
            self.assertIn("held_dropout",channels[side]["issues"])
            self.assertEqual(channels[1-side]["issues"],[])

    def test_late_return_and_quiet_tail(self):
        x = loop_print()
        x[14*R:,1] *= .1
        x[14*R+R//2:15*R,1] = .000001
        self.assertEqual(a.loop(MID,EXPORT,wave(x))["status"],"wrap_pattern_consistent")
        i = 14*R+R*9//10
        x[i:i+2000,1] = .1*x[11*R:11*R+2000,1]
        r = a.loop(MID,EXPORT,wave(x))
        self.assertEqual(r["status"],"review_required")
        self.assertIn("renewed_after_off",r["slots"][1]["channels"][1]["issues"])

    def test_smf(self):
        self.assertEqual(a.sha(MID),a.SMF)
        self.assertEqual(a.gv.compare_events(MID,EXPORT,(3,8))["off_velocity_changes"],[1,2])
        for bad in (MID,EXPORT[:-1],EXPORT.replace(b"\x9e",b"\x9d"),prior.smf()):
            self.assertRaises(ValueError,a.loop,MID,bad,b"")
        self.assertRaises(ValueError,a.assess,"loop",b"wrong",MID,EXPORT,b"")

    def test_loop(self):
        x = loop_print()
        def check(y):
            return a.loop(MID,EXPORT,wave(y))
        result = check(x)
        self.assertEqual(result["status"],"wrap_pattern_consistent",result)
        self.assertEqual(len(result["slots"][1]["channels"][0]["wrap_steps_rad"]),5)
        for y in (x[:,::-1],x[:,[0,0]],x*0,x*40):
            self.assertEqual(check(y)["status"],"review_required")
        for start,stop in [(12,16),(11,11.1),(13.75,14)]:
            z = x.copy()
            z[round(R*start):round(R*stop),1] = 0
            self.assertEqual(check(z)["status"],"review_required")
        z = x.copy()
        _,zones,_ = gn.fixture()
        z[10*R:16*R] = 0
        z[10*R:12*R] = np.frombuffer(zones[gn.CENTER],"<i2").reshape(-1,2)/32768
        self.assertEqual(check(z)["status"],"review_required")
        z = x.copy()
        z[:8*R] = x[8*R:]
        self.assertEqual(check(z)["status"],"review_required")
        z = x.copy()
        z[12*R:14*R] = x[10*R:12*R]
        self.assertEqual(check(z)["status"],"review_required")
        t = np.arange(4*R)/R
        for hz in (a.HZ,176*R/29721):
            for decay in (0,.8):
                z = x.copy()
                phase = 2*np.pi*hz*t[:,None]+[.3,.52]
                z[10*R:14*R] = (.07*np.exp(-decay*t[:,None])*
                                  (np.sin(phase)+.17*np.sin(2*phase)))
                z[14*R:] = 0
                self.assertEqual(check(z)["status"],"review_required")

    def test_stereo(self):
        refs,samples = a.gc.bank(a.tags.archive(2))
        x = stereo()
        def check(y):
            return a.gv.summarize(y,refs,samples,{},None,None,True)
        result = check(x)
        self.assertEqual(result["consistent_centers"],9)
        self.assertEqual(result["consistent_joins"],8)
        self.assertEqual(result["strict_tag_slots"],17)
        for y in (x[:,::-1],x[:,[0,0]],prior.fixture()):
            result = check(y)
            self.assertEqual(result["consistent_centers"]+result["consistent_joins"],0)
            self.assertEqual(result["status"],"review_required")

    @unittest.skipUnless(os.getenv("GY_STEREO") and os.getenv("GY_LOOP"),"requires pinned libraries")
    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            paths = [Path(t)/n for n in ("source.mid","return.mid","print.wav")]
            for mode,src,export,fixture in (("stereo",prior.smf(True),prior.smf(),stereo),
                                            ("loop",MID,EXPORT,loop_print)):
                paths[0].write_bytes(src)
                paths[1].write_bytes(export)
                command = [sys.executable,"-B","-m",a.__name__,mode,os.environ["GY_"+mode.upper()],*paths]
                x = fixture()
                cases = [(x,0),(x[:,::-1],1)]
                if mode=="loop":
                    shifted = loop_print(7)
                    cases.append((shifted,1))
                    cases.extend((bad,1) for bad in interruptions(x))
                for value,code in cases:
                    paths[2].write_bytes(wave(value))
                    cp = subprocess.run(command,capture_output=True,timeout=45)
                    self.assertEqual(cp.returncode,code,cp.stderr or cp.stdout[:300])
                    r = json.loads(cp.stdout)
                    self.assertFalse(r["source_authenticated"])
                    self.assertEqual(r["hashes"]["library"],a.PINS[mode])
                    if mode=="loop" and value is shifted:
                        self.assertEqual(r["lag_advisory"]["effective_frames"],29728)
                    if code==0:
                        print(mode,r["status"],r["hashes"],r["slots"][-1]["channels"][0].get("wrap_steps_rad"))
