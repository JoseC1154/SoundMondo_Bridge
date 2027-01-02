# FILE: experiments/sample_kitchen/test_layout_receipt.py
"""Original isolated analytical signals. No recording or playback."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from . import layout_receipt as go
from . import layout_session as g
from .test_loop_advisory import wave

ROOT = Path(__file__).resolve().parents[2]


def config(root=96, ms=3000, bits=24, channels=2, rate=44100):
    return dict(g.guide("88x12"), roots=[root], strikes=[80], bits=bits, channels=channels,
                rate=rate, bands=[g.band(21, 108, ms)])


def signal(cfg, *, note=None, change=None, amplitude=.25):
    rate = cfg["rate"]
    frames = (cfg["bands"][0]["record_ms"]*rate+999)//1000
    data = np.zeros((frames, cfg["channels"]))
    body = data[rate//10:-rate//10]
    n = len(body)
    i = np.arange(n)
    gain = amplitude*np.exp(-3*i/n)
    gain[:rate//50] *= np.arange(rate//50)/(rate//50)
    gain[-rate//10:] *= np.arange(rate//10, 0, -1)/(rate//10)
    frequency = 440*2**(((note or cfg["roots"][0])-69)/12)
    for k in range(cfg["channels"]):
        body[:, k] = gain*(.7 if k else 1)*np.sin(i*(2*np.pi*frequency/rate)+.35*k)
    if change:
        change(data)
    return wave(data, cfg["bits"], rate)


def step(s, action):
    return g.session(action, s["revision"], s["token"])


def begin(cfg):
    return step(g.session("init", config=cfg), "start")


def args(s, blob):
    return dict(authorized=True, plan_id=s["plan_id"], token=s["token"], revision=s["revision"],
                root=s["slot"]["root"], velocity=s["slot"]["velocity"], wav_sha256=g.sha(blob))


def cli(s, blob, flag="--authorized"):
    cmd = [sys.executable, "-B", "-m", "experiments.sample_kitchen.layout_receipt", flag]
    for k,v in args(s,blob).items():
        if k != "authorized":
            cmd.extend(["--"+k.replace("_","-"), str(v)])
    return subprocess.run(cmd, input=blob, capture_output=True, timeout=20,
                          env=dict(os.environ, PYTHONPATH=str(ROOT)))


class Receipt(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(self.enterContext(tempfile.TemporaryDirectory())))

    def result(self, s, blob):
        raw = go.receipt(blob, **args(s,blob))
        report = json.loads(raw)["report"]
        for k in ("velocity_verified","capture_authorized","source_authenticated","captured",
                  "checkpoint_updated","assignment_authorized","export_authorized",
                  "normalization","freshness_verified"):
            self.assertIs(report[k], False)
        self.assertEqual(g.session("status"), s)
        return report

    def test_upper_cli(self):
        cfg = config()
        s, b = begin(cfg), signal(cfg)
        original = g.sha(b)
        run = cli(s,b)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, go.receipt(b, **args(s,b)))
        self.assertEqual(go.verify(run.stdout,b,**args(s,b)), "diagnostic_match")
        report = self.result(s,b)
        self.assertEqual(report["frames"],132300)
        self.assertAlmostEqual(report["per_channel"][0]["pitch_hz"],2093.00452,places=2)
        self.assertAlmostEqual(report["per_channel"][1]["spectral_hz"],2093.00452,places=2)
        self.assertEqual(g.sha(b),original)
        self.assertEqual(cli(s,b,"--auth").returncode,2)
        self.assertEqual(cli(s,b[:-1]).returncode,2)
        self.assertEqual(cli(s,signal(cfg,note=84)).returncode,1)

    def test_low_c_cli(self):
        cfg = config(24,24000)
        s,b = begin(cfg),signal(cfg)
        run = cli(s,b)
        self.assertEqual(run.returncode,0,run.stderr)
        r = self.result(s,b)
        self.assertEqual(r["frames"],1058400)
        self.assertEqual(len(b),6350444)
        a,z = r["per_channel"]
        self.assertNotEqual(a["pcm_sha256"],z["pcm_sha256"])
        for c in (a,z):
            self.assertAlmostEqual(c["pitch_hz"],32.7032,places=3)
            self.assertAlmostEqual(c["recurrence_hz"],32.7032,places=3)
        self.assertEqual(self.result(s,signal(cfg,note=36))["status"],"rejected")

    def test_formats_and_odd_pad(self):
        for bits in (16,24):
            for rate in (44100,48000):
                for count in (1,2):
                    with tempfile.TemporaryDirectory() as d, contextlib.chdir(d):
                        cfg=config(60,1001,bits,count,rate)
                        b=signal(cfg)
                        s=begin(cfg)
                        r=self.result(s,b)
                        self.assertEqual(r["status"],"diagnostic_match",r)
                        self.assertEqual(r["pcm_sha256"],g.sha(b[44:44+s["slot"]["pcm_bytes"]]))
                        if s["slot"]["pcm_bytes"]%2:
                            bad=b[:-1]+b'x'
                            self.assertRaises(ValueError,go.receipt,bad,**args(s,bad))

    def test_too_short(self):
        cfg=config(ms=800)
        self.assertEqual(self.result(begin(cfg),signal(cfg))["status"],"uncertain")

    def test_guards(self):
        cfg=config()
        s=begin(cfg)
        for changes in (dict(note=95),dict(amplitude=0),dict(amplitude=.003),
                        dict(amplitude=.93),dict(note=84)):
            self.assertNotEqual(self.result(s,signal(cfg,**changes))["status"],"diagnostic_match")
        for index in (0,100,10000,65000,-12000,-5000,-1):
            b=signal(cfg,change=lambda x:x.__setitem__((index,1),-1 if index==100 else .006))
            self.assertNotEqual(self.result(s,b)["status"],"diagnostic_match")
        for where in (slice(4400,6000),slice(-18000,-4400),slice(70000,80000)):
            b=signal(cfg,change=lambda x:x.__setitem__(where,0))
            self.assertNotEqual(self.result(s,b)["status"],"diagnostic_match")

    def test_stereo(self):
        cfg=config()
        s=begin(cfg)
        for transform in (lambda x:x[:,::-1].copy(), lambda x:x*[1,0],
                          lambda x:x*[1,-1], lambda x:x*[1,.8],
                          lambda x:x[:,[0,0]], lambda x:x[:,[1,0]]*[1/.7,.7]):
            b=signal(cfg,change=lambda x:x.__setitem__(slice(None),transform(x)))
            self.assertNotEqual(self.result(s,b)["status"],"diagnostic_match")

    def test_identity_format_bounds(self):
        cfg=config()
        s,b=begin(cfg),signal(cfg)
        for bad in (b[:-6],b+b'xx',b[:4]+bytes(4)+b[8:],signal(config(rate=48000)),
                    signal(config(bits=16)),signal(config(ms=2999)),bytes(go.audio.LIMIT+1)):
            self.assertRaises(ValueError,go.receipt,bad,**args(s,bad))
        for key in args(s,b):
            for val in (False,1,"forged"):
                self.assertRaises(ValueError,go.receipt,b,**dict(args(s,b),**{key:val}))
        self.assertEqual(g.session("status"),s)

    def test_retry_and_forgery(self):
        cfg=config()
        s,b=begin(cfg),signal(cfg)
        old=go.receipt(b,**args(s,b))
        forged=json.loads(old)
        forged["report"]["velocity_verified"]=True
        forged["receipt_sha256"]=g.sha(g.canonical(forged["report"]))
        self.assertRaises(ValueError,go.verify,g.canonical(forged),b,**args(s,b))
        failed=step(s,"fail")
        retry=step(failed,"retry")
        for state in (s,failed,retry):
            self.assertRaises(ValueError,go.receipt,b,**args(state,b))
        active=step(retry,"start")
        self.assertRaises(ValueError,go.verify,old,b,**args(active,b))
        self.assertRaises(ValueError,go.receipt,b,**dict(args(active,b),token=s["token"]))
        self.assertEqual(self.result(active,b)["binding"]["attempt"],2)
        step(active,"cancel")
        self.assertRaises(ValueError,go.receipt,b,**args(active,b))

    def test_cancel_during_check(self):
        cfg=config(channels=1)
        s,b=begin(cfg),signal(cfg)
        original=go.measure
        def interrupt(*a):
            step(s,"cancel")
            return original(*a)
        with patch.object(go,"measure",interrupt):
            self.assertRaises(ValueError,go.receipt,b,**args(s,b))
        self.assertEqual(g.session("status")["current"]["status"],"cancelled")

    def test_corrupt_history(self):
        cfg=config()
        s,b=begin(cfg),signal(cfg)
        for name in (g.name(0),g.name(1)):
            f=Path(name)
            old=f.read_bytes()
            f.chmod(0o600)
            f.write_bytes(old.replace(b'24000',b'24001')[:-2]+b'!!')
            f.chmod(0o400)
            self.assertRaises(ValueError,go.receipt,b,**args(s,b))
            f.chmod(0o600)
            f.write_bytes(old)
            f.chmod(0o400)

    def test_full_layout_one_file(self):
        cfg=g.guide("88x12")
        cfg.update(rate=48000,bands=[g.band(21,108,30000)])
        s=begin(cfg)
        self.assertGreater(s["one_pass_remaining_wav_bytes"],1_000_000_000)
        self.assertEqual(s["slot"]["wav_bytes"],go.audio.LIMIT)
        self.assertEqual(self.result(s,signal(cfg))["status"],"uncertain")
        self.assertEqual(s["mock_passed"],0)

    def test_different_bands_one_plan(self):
        cfg = dict(config(), roots=[24,96], bands=[g.band(21,44,24000),g.band(45,108,3000)])
        low = begin(cfg)
        bass, top = signal(config(24,24000)), signal(config(96,3000))
        self.assertEqual(self.result(low,bass)["status"],"diagnostic_match")
        self.assertRaises(ValueError,go.receipt,top,**args(low,top))
        # Only the rehearsal itself can move the cursor, always as a mock.
        high = step(step(low,"mock-pass"),"start")
        self.assertEqual(high["plan_id"],low["plan_id"])
        self.assertRaises(ValueError,go.receipt,bass,**args(low,bass))
        self.assertRaises(ValueError,go.receipt,bass,**args(high,bass))
        self.assertEqual(self.result(high,top)["status"],"diagnostic_match")
        self.assertFalse(g.session("status")["audio_validated"])

    def test_uncertain_estimate_cannot_pass(self):
        cfg=config(24,24000)
        s,b=begin(cfg),signal(cfg)
        with patch.object(go.audio,"period",return_value=None):
            self.assertEqual(self.result(s,b)["status"],"uncertain")

    def test_wrong_format_same_size(self):
        cfg=config()
        s,b=begin(cfg),bytearray(signal(cfg))
        b[24:28]=(48000).to_bytes(4,"little")
        b[28:32]=(48000*6).to_bytes(4,"little")
        self.assertRaises(ValueError,go.receipt,bytes(b),**args(s,b))
