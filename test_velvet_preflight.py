# FILE: test_velvet_preflight.py
# SoundMondo Bridge | source signature: smbridge-cm-tests-v1
"""Only synthetic preset stand-ins and test tones. No plugin."""
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from experiments.sound_match import velvet_preflight as cm
from test_audition_web import wav
from test_designer_velvet import ORIGINAL, EXPECTED, BASE, DRAFT


class Preflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.d = self.root / "job"
        self.d.mkdir(mode=0o700)
        self.a = self.d / "A.vstpreset"
        self.b = self.d / "B.vstpreset"
        self.a.write_bytes(ORIGINAL)
        self.b.write_bytes(EXPECTED)
        self.pair = tuple(map(cm.af.digest, (ORIGINAL, EXPECTED)))
        self.header = bytes.fromhex("".join(self.pair))
        out = json.loads(cm.web_audition.process(self.header))
        self.job = out["plan"]["job"]
        self.token = out["token"]
        html = Path("index.html").read_text()
        guide = [re.search('id="ay-'+key+'">([^<]+)', html)[1] for key in ("load","note","export")]
        guide.append("Render A, fresh A2 and B in order using the exact print names.")
        self.plan = self.d / (self.job+"-plan.json")
        self.plan.write_text(json.dumps(dict(plan=out["plan"], plan_sha256=self.token,
                                             instructions=guide), indent=2))
        self.note = self.d / cm.kit.NOTE
        self.note.write_bytes(bytes.fromhex(out["midi"]))

    def call(self, *args):
        with patch.object(cm,"PAIR",self.pair):
            return cm.inspect(self.d,self.job,*args)

    def test_cli_real_pins_reject_dummy(self):
        self.assertEqual(cm.PAIR,(BASE,DRAFT))
        p = subprocess.run([sys.executable,"-B","-m",cm.__name__,"preflight",self.d,self.job],
                           capture_output=True,timeout=15)
        self.assertEqual(p.returncode,1)
        self.assertFalse(json.loads(p.stdout)["automatic_render_allowed"])

    def test_binding(self):
        self.assertEqual(self.call()["status"],"files_only")
        for path in (self.a,self.b,self.plan,self.note):
            data = path.read_bytes()
            for bad in (data[:-1],data+b" ",bytes([data[0]^1])+data[1:]):
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    self.call()
            path.write_bytes(data)
        self.a.write_bytes(EXPECTED)
        self.b.write_bytes(ORIGINAL)
        with self.assertRaises(ValueError):
            self.call()

    def test_paths(self):
        link = self.root/"link"
        link.symlink_to(self.d)
        with self.assertRaises((OSError, ValueError)), patch.object(cm,"PAIR",self.pair):
            cm.inspect(link,self.job)
        dest = self.root/"outside"
        self.a.rename(dest)
        self.a.symlink_to(dest)
        with self.assertRaises(ValueError):
            self.call()
        self.a.unlink()
        self.a.hardlink_to(dest)
        with self.assertRaises(ValueError):
            self.call()

    def verify(self, short):
        waves = [wav(g,383998 if short else 384000) for g in (.25,.251,.15)]
        for k,w in zip(cm.af.ORDER,waves):
            (self.d/(self.job+"-"+k+".wav")).write_bytes(w)
        header = self.header+bytes.fromhex(self.job+self.token)+bytes([int(short),2])
        reply = json.loads(cm.web_audition.process(header+struct.pack(">III",*map(len,waves))+b"".join(waves)))
        receipt = self.d/(self.job+"-receipt.json")
        receipt.write_text(reply["receipt"])
        snapshot = {p:p.read_bytes() for p in self.d.iterdir()}
        self.assertEqual(self.call(self.token,short)["receipt_sha256"],reply["sha256"])
        self.assertEqual(snapshot,{p:p.read_bytes() for p in self.d.iterdir()})
        for args in [(),("0"*64,short),(self.token,not short)]:
            with self.assertRaises(ValueError):
                self.call(*args)
        receipt.write_text(reply["receipt"].replace('"authenticated":false','"authenticated":true'))
        with self.assertRaises(ValueError):
            self.call(self.token,short)
        (self.d/(self.job+"-B.wav")).write_bytes(waves[0])
        with self.assertRaises(ValueError):
            self.call(self.token,short)

    def test_standard(self):
        self.verify(False)

    def test_short(self):
        self.verify(True)
