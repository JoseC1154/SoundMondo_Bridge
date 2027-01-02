# FILE: experiments/zone_evidence/test_print19.py
"""Original isolated diagnostic fixtures only."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from . import print19 as p


def smf(original=False):
    def track(body):
        return b"MTrk"+struct.pack(">I",len(body))+body
    def dt(n):
        return bytes([128+n//128,n%128])
    ppq = 480 if original else 960
    data = bytearray.fromhex("00ff510307a120") if original else bytearray()
    for i,(n,v) in enumerate(p.PROBES):
        data += dt(ppq*(13 if i else 4))+bytes([144,n,v])
        data += dt(ppq*3)+bytes([128,n,0 if original else v])
    data += dt(ppq*9)+bytes.fromhex("ff2f00")
    extra = b"" if original else track(bytes.fromhex("00ff58040402180800ff2f00"))
    return struct.pack(">4sIHHH",b"MThd",6,int(not original),1+bool(extra),ppq)+extra+track(data)


def fixture():
    stereo = np.zeros((p.FRAMES,2),"<f4")
    _,pcm = p.tags.signals(1)
    for j,(note,v) in enumerate(p.PROBES[:17]):
        key = next(k for k in pcm if k[1]<=note<=k[2] and k[3]<=v<=k[4])
        source = np.frombuffer(pcm[key],"<i2")/32768
        step = 2**((note-key[0])/12)
        y = np.interp(np.arange(0,len(source),step),np.arange(len(source)),source)
        start = (8*j+2)*p.RATE
        stereo[start:start+len(y)] = y[:,None]*[.12,.10]
    return stereo


def header():
    return struct.pack("<4sI8sIHHIIHH4sII4sI",b"RIFF",48+p.FRAMES*8,b"WAVEfmt ",16,
                       3,2,p.RATE,8*p.RATE,8,32,b"fact",4,p.FRAMES,b"data",p.FRAMES*8)


class Probe(unittest.TestCase):
    def test_midi(self):
        s,t = smf(True),smf()
        self.assertEqual(p.sha(s),p.SOURCE)
        self.assertEqual(p.midi(s,t)["off_velocity_changes"],list(range(1,20)))
        self.assertIsNone(p.parse(t)["tempo_bpm"])
        for bad in (s,t[:-1],t+b"x",t.replace(b"\x90",b"\x91",1),
                    t.replace(b"\x90",b"\xb0",1),t.replace(b"\x90\x30\x28",b"\x90\x30\x29"),
                    t.replace(b"\x90\x30",b"\x90\x31"),t.replace(b"\x96\x40\x80",b"\x96\x41\x80"),
                    t.replace(b"\x9e\x00\x90",b"\x9e\x01\x90"),s.replace(b"\xa1",b"\xa2",1)):
            self.assertRaises(ValueError,p.midi,s,bad)
        self.assertRaises(ValueError,p.midi,t,s)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            src,exp,wav = [Path(d)/x for x in ("source.mid","export.mid","print.wav")]
            src.write_bytes(smf(True))
            exp.write_bytes(smf())
            def run(code):
                cp = subprocess.run([sys.executable,"-B","-m",p.__name__,src,exp,wav],
                                    text=True,capture_output=True,timeout=40)
                self.assertEqual(cp.returncode,code,cp.stderr or cp.stdout[:160])
                return json.loads(cp.stdout)
            x = fixture()
            with wav.open("xb") as f:
                f.write(header())
                x.tofile(f)
            digest = p.sha(wav.read_bytes())
            result = run(0)
            self.assertEqual(digest,p.sha(wav.read_bytes()))
            self.assertFalse(result["strict_dry_pass"])
            self.assertFalse(result["source_authenticated"])
            expected = ["23","24","25","26","27","28","29","34","35","24","27","27",
                        "34","26","27","27","28"]
            self.assertEqual(len(result["slots"]),19)
            for slot,pair in zip(result["slots"],expected):
                for c in slot["channels"]:
                    self.assertEqual(c["pairs"],[list(map(int,pair))]*3)
                    self.assertLess(abs(c["cents"]),1)
            self.assertTrue(all(c["strict_tag_agreement"] for slot in result["slots"][:9]
                                for c in slot["channels"]))
            # Each fault on the right only. Preserve unmodified left controls.
            y = x[:,1].reshape(19,-1)
            y[0] = y[1]
            y[1] = 0
            y[2,0] = -1
            y[3] = np.roll(y[3],3000)
            y[4] = y[8]
            y[5,3*p.RATE:4*p.RATE] = .03
            y[6,2*p.RATE:3*p.RATE] = .02*np.sin(2*np.pi*523.25*np.arange(p.RATE)/p.RATE)
            y[7] = y[8]
            y[8,100000:106000] = 0
            y[17] = y[10]
            y[18] = 1e-8
            with wav.open("wb") as f:
                f.write(header())
                x.tofile(f)
            slots = run(1)["slots"]
            self.assertEqual([s["slot"] for s in slots if not s["consistent"]],list(range(1,10))+[18])
            self.assertTrue(all(not s["channels"][0]["issues"] for s in slots))
            with wav.open("r+b") as f:
                f.seek(56)
                f.write(struct.pack("<f",float("nan")))
            run(2)
            wav.write_bytes(header())
            run(2)

    def test_malformed_wave(self):
        raw = header()+bytes(p.FRAMES*8)
        for i in (4,20,22,24,32,34,44,52):
            self.assertRaises(ValueError,p.decode,raw[:i]+bytes([raw[i]^1])+raw[i+1:])
        self.assertRaises(ValueError,p.decode,raw[:-8])

    def test_distinguish_dips(self):
        refs,samples = p.references()
        y = np.zeros(8*p.RATE)
        a = np.arange(p.RATE)*2*np.pi*p.gc.frequency(72)/p.RATE
        y[2*p.RATE:3*p.RATE] = .1*(np.sin(a)+.12*np.sin(2*a)+.09*np.sin(9*a))
        obs = p.channel(y,72,(72,40),refs,samples)
        self.assertEqual(obs["issues"],[])
        self.assertFalse(obs["strict_tag_agreement"])
