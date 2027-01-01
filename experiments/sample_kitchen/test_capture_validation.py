# FILE: experiments/sample_kitchen/test_capture_validation.py
import hashlib
import io
import json
import subprocess
import sys
import unittest
import wave

import numpy as np

from . import capture_validation as cv, proof


def tone(rate=44100, note=60, amplitude=.25):
    t = np.arange(2*rate)/rate
    env = np.clip((t-.1)*100, 0, 1)*np.clip((1.8-t)/.6, 0, 1)
    return amplitude*env*np.sin(2*np.pi*(440*2**((note-69)/12))*t)


def encode(*signals, rate=44100, bits=16):
    s = 2**(bits-1)
    data = np.clip(np.rint(np.stack(signals, axis=1)*s), -s, s-1).astype("<i4")
    pcm = data.reshape(-1).view("u1").reshape(-1,4)[:, :bits//8].tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setparams((len(signals), bits//8, rate, 0, "NONE", ""))
        f.writeframes(pcm)
    return buf.getvalue()


def run(b, **opts):
    config = dict(rate=44100, bits=16, channels=1, root=60, velocity=80, authorized=True)
    config.update(opts)
    return cv.validate(b, **config)


class Validation(unittest.TestCase):
    def test_formats(self):
        for rate in (44100,48000):
            for bits in (16,24):
                for channels in (1,2):
                    for root in (48,60,72):
                        with self.subTest(rate=rate,bits=bits,channels=channels,root=root):
                            b = encode(*[tone(rate,root,.25/(i+1)) for i in range(channels)],
                                       rate=rate,bits=bits)
                            w = hashlib.sha256(b).hexdigest()
                            out = run(b,rate=rate,bits=bits,channels=channels,root=root)
                            self.assertEqual(out["status"],"pcm_pass")
                            self.assertEqual(out["frames"],rate*2)
                            self.assertEqual(w,out["wav_sha256"])
                            self.assertEqual(hashlib.sha256(b[44:]).hexdigest(),out["pcm_sha256"])
                            for i,row in enumerate(out["per_channel"]):
                                self.assertAlmostEqual(row["cents"],0,delta=.01)
                                self.assertAlmostEqual(row["whole"]["peak_dbfs"],
                                                       -12.0412-6.0206*i,delta=.01)
                                self.assertIsNone(row["pre"]["rms_dbfs"])
                            self.assertAlmostEqual(out["whole"]["rms_dbfs"],
                                10*np.log10(np.mean(np.stack([tone(rate,root,.25/(i+1))
                                    for i in range(channels)])**2)),delta=.002)

    def test_reference(self):
        b = proof.signal()
        result = run(b)
        self.assertEqual(result["status"],"pcm_pass")
        self.assertEqual(result["wav_sha256"],proof.PIN)
        self.assertAlmostEqual(result["per_channel"][0]["pitch_hz"],proof.inspect(b)["pitch_hz"],3)

    def test_levels(self):
        for bits in (16,24):
            for val in (-1,1,.94):
                x = tone()
                x[44100] = val
                out = run(encode(x,bits=bits),bits=bits)
                self.assertIn("rail" if abs(val)==1 else "headroom",out["reasons"])
                self.assertEqual(out["status"],"rejected")
        self.assertEqual(run(encode(tone()*0))["status"],"rejected")
        self.assertEqual(run(encode(tone()*.02))["status"],"uncertain")

    def test_windows(self):
        for lo,hi in [(0,.1),(1.91,2)]:
            x = tone()
            x[int(lo*44100):int(hi*44100)] = .01
            self.assertIn("occupied_guard",run(encode(x))["reasons"])
        for lo,hi in [(.1,.2),(.4,.6),(1.2,1.9)]:
            x = tone()
            x[int(lo*44100):int(hi*44100)] = 0
            self.assertNotEqual(run(encode(x))["status"],"pcm_pass")
        for lo,hi in [(.1,.15),(.92,.94),(1.2,1.6)]:
            x = tone()
            sl = slice(round(lo*44100),round(hi*44100))
            x[sl] = tone(note=72)[sl]
            self.assertNotEqual(run(encode(x))["status"],"pcm_pass")

    def test_pitch(self):
        for n in (59,61,72):
            out = run(encode(tone(note=n)))
            self.assertIn("wrong_pitch",out["reasons"])
            self.assertAlmostEqual(out["per_channel"][0]["cents"],100*(n-60),delta=.01)
        for x in (tone(note=60.16),tone()+.3*tone(note=72),tone()+tone(note=61),
                  tone()*np.random.default_rng(1).uniform(-1,1,88200)):
            self.assertEqual(run(encode(x))["status"],"uncertain")

    def test_stereo(self):
        x = tone()
        for y in (-x,x*0,tone(note=60.06),tone(note=72)):
            self.assertNotEqual(run(encode(x,y),channels=2)["status"],"pcm_pass")

    def test_input(self):
        b = encode(tone())
        for k in (0,4,8,12,16,20,22,24,28,32,34,36,40):
            self.assertRaises(ValueError,run,b[:k]+bytes([b[k]^1])+b[k+1:])
        for bad in (b"",b[:-2],b+b"\0",encode(tone()[:-1]),encode(tone(),tone())):
            self.assertRaises(ValueError,run,bad)
        for k,v in [("authorized",1),("authorized",False),("velocity",0),("velocity",80.),
                    ("root",True),("root",61),("rate",48000),("bits",24),("channels",2)]:
            self.assertRaises(ValueError,run,b,**{k:v})

    def test_declarations(self):
        b = encode(tone())
        for v in (40,80,120):
            result = run(b,velocity=v)
            self.assertEqual(result["declared_velocity"],v)
            for k in ("velocity_verified","source_authenticated","capture_authorized",
                      "export_authorized","checkpoint_updated","normalization"):
                self.assertFalse(result[k])
            self.assertEqual(result["routing_test"],"pending")
            self.assertEqual(result["live_audio_test"],"pending")

    def test_cancel(self):
        for n in range(4):
            checks = iter([False]*n+[True])
            result = run(encode(tone(),tone()),channels=2,cancelled=lambda:next(checks))
            self.assertEqual(result["status"],"cancelled")
            self.assertNotIn("wav_sha256",result)

    def test_cli(self):
        cmd = [sys.executable,"-B",cv.__file__,"--root","60","--velocity","80",
               "--rate","44100","--bits","16","--channels","1"]
        for b,status in [(encode(tone()),"pcm_pass"),(encode(tone()*0),"rejected"),
                         (encode(tone(note=60.17)),"uncertain"),(bytes(cv.LIMIT+1),"invalid_input")]:
            r = subprocess.run(cmd+["--authorized"],input=b,capture_output=True,timeout=10)
            self.assertEqual(r.returncode,0 if status=="pcm_pass" else 2)
            self.assertEqual(json.loads(r.stdout)["status"],status)
        r = subprocess.run(cmd,input=encode(tone()),capture_output=True,timeout=10)
        self.assertEqual(r.returncode,2)
        self.assertFalse(r.stdout)


class ReleaseValidation(unittest.TestCase):
    @staticmethod
    def probe(rate, root, case):
        x = tone(rate, root)
        t = np.arange(2*rate)/rate
        sl = t >= 1.2
        elapsed = t[sl]-1.2
        phase = 2*np.pi*440*2**((root-69)/12)*t[sl]
        if case == "fifth":
            x[sl] = .75*x[sl]+.47*tone(rate, root+7)[sl]
        elif case == "ratio":
            x[sl] = .75*x[sl]+.47*tone(rate, root+12*np.log2(1.5))[sl]
        elif case == "shift":
            x[sl] = tone(rate, root-.75)[sl]
        elif case == "harmonic":
            # Constant period, wrong spectrum.
            x[sl] += .25*tone(rate, root+12)[sl]
        elif case == "exponential":
            x[sl] = .25*np.sin(phase)*np.exp(-elapsed/.08)
        elif case == "short":
            x[sl] = .25*np.sin(phase)*np.maximum(0,1-elapsed/.1)
        elif case == "quiet_tail":
            quiet = (t >= 1.8) & (t < 1.9)
            x[quiet] = .0001*np.sin(2*np.pi*330*t[quiet])
        else:
            raise ValueError("unknown probe")
        return x

    def test_release_matrix(self):
        for rate in (44100,48000):
            for bits in (16,24):
                for root in (48,60,72):
                    for case in ("fifth","ratio","shift","harmonic","exponential","short","quiet_tail"):
                        with self.subTest(rate=rate,bits=bits,root=root,case=case):
                            b = encode(self.probe(rate,root,case),rate=rate,bits=bits)
                            out = run(b,rate=rate,bits=bits,root=root)
                            self.assertEqual(out["wav_sha256"],hashlib.sha256(b).hexdigest())
                            self.assertEqual(out["pcm_sha256"],hashlib.sha256(b[44:]).hexdigest())
                            data = out["per_channel"][0]["release_check"]
                            if case in ("short","exponential","quiet_tail"):
                                self.assertEqual(out["status"],"pcm_pass",out)
                                self.assertEqual(data["pitch_windows"],data["active_windows"])
                            else:
                                self.assertEqual(out["status"],"uncertain")
                                reason = "release_pitch" if case=="shift" else "release_spectrum"
                                self.assertIn(reason,out["reasons"])
                                if case=="shift":
                                    self.assertAlmostEqual(data["max_abs_cents"],75,delta=2)

    def test_stereo_one_bad_release(self):
        out = run(encode(tone(),self.probe(44100,60,"fifth")),channels=2)
        self.assertEqual(out["status"],"uncertain")
        self.assertIn("release_spectrum",out["reasons"])
        self.assertFalse(out["checkpoint_updated"])

    def test_release_cli(self):
        for root,case in [(60,"fifth"),(48,"shift")]:
            b = encode(self.probe(48000,root,case),rate=48000,bits=24)
            cmd = [sys.executable,"-B",cv.__file__,"--root",str(root),"--velocity","80",
                   "--rate","48000","--bits","24","--channels","1","--authorized"]
            result = subprocess.run(cmd,input=b,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,2)
            self.assertEqual(json.loads(result.stdout)["status"],"uncertain")
