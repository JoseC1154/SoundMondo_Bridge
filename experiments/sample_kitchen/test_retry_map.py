# FILE: experiments/sample_kitchen/test_retry_map.py
"""Synthetic GC retry receipts. No device or converter."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np

from . import retry_map as m, test_print_map as hg

R = m.R


class Checks(unittest.TestCase):
    def test_audio(self):
        x = hg.mono.fixture()[:8*R].copy()
        self.assertRaises(ValueError,m.crop,hg.encode(x,16),(48,40),24,False)
        for cell in [(60,40),(48,80)]:
            self.assertRaises(ValueError,m.crop,hg.encode(x,24),cell,24,False)
        for value in (0,1):
            y = x.copy()
            y[2*R:3*R] = value
            self.assertRaises(ValueError,m.crop,hg.encode(y,24),(48,40),24,False)
        for at in (R,2*R,3*R,6*R):
            y = x.copy()
            y[at:at+330,0] += .002*np.sin(2*np.pi*392*np.arange(330)/R)
            self.assertRaises(ValueError,m.crop,hg.encode(y,24),(48,40),24,False)
        self.assertRaises(ValueError,m.crop,hg.encode(x[:-1],24),(48,40),24,False)
        y = hg.stereo.stereo()[:8*R]
        m.crop(hg.encode(y,24),(48,40),24,True)
        self.assertRaises(ValueError,m.crop,hg.encode(y[:,::-1],24),(48,40),24,True)
        self.assertRaises(ValueError,m.crop,hg.encode(y,24),(48,40),24,False)

    def test_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertRaises(ValueError,m.save_version,folder,"../escape.zip",b"x")
            m.save_version(folder,"HM-1.zip",b"first")
            self.assertRaises(FileExistsError,m.save_version,folder,"HM-1.zip",b"new")
            self.assertEqual((folder/"HM-1.zip").read_bytes(),b"first")
            (folder/"HM-2.zip").symlink_to(folder/"HM-1.zip")
            self.assertRaises(FileExistsError,m.save_version,folder,"HM-2.zip",b"new")


@unittest.skipUnless(os.getenv("HG_LIBRARIES"),"needs original GC diagnostic pin")
class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = Path(os.environ["HG_LIBRARIES"])/"SK_GCM1.X7L"
        cls.original = hg.encode(hg.quiet_strikes(),24)
        cls.inputs = ("SK_GCM1",cls.lib.read_bytes(),hg.mono.smf(True),hg.mono.smf(),cls.original)
        cls.archive,r = m.hg.recover(*cls.inputs,authorized=True)
        cls.receipt = json.dumps(dict(r,file=f"HG-partial_review-{m.sha(cls.archive)}.zip")).encode()+b"\n"
        cls.args = (*cls.inputs,cls.receipt,cls.archive,"a"*64)
        cls.initial = m.start(*cls.args,authorized=True)
        x = hg.mono.fixture()
        cls.wav = [hg.encode(x[i*8*R:(i+1)*8*R],24) for i in range(0,9,3)]

    def test_original(self):
        self.assertRaises(ValueError,m.start,*self.args,authorized=1)
        for index in [1,2,3,4,5,6]:
            args = list(self.args)
            args[index] = args[index][:-2]+b"xx"
            self.assertRaises(ValueError,m.start,*args,authorized=True)
        other = m.start(*self.args[:-1],"b"*64,authorized=True)
        self.assertRaises(ValueError,m.propose,other,self.initial["head"],48,40,"a"*32,self.wav[0])

    def test_chain(self):
        state = self.initial
        for i,root in enumerate((48,60,72)):
            raw = self.wav[i]
            args = state["head"],root,40,str(i)*32,raw
            nxt,receipt,archive = m.propose(state,*args)
            self.assertEqual(m.propose(state,*args)[1:],(receipt,archive))
            self.assertRaises(ValueError,m.propose,nxt,*args)
            self.assertRaises(ValueError,m.propose,nxt,nxt["head"],root,40,"d"*32,raw)
            self.assertRaises(ValueError,m.propose,nxt,nxt["head"],72,40,"0"*32,self.wav[2])
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                self.assertFalse(any(n.endswith(".sfz") for n in z.namelist()))
                self.assertEqual(json.loads(receipt)["head"],nxt["head"])
                self.assertFalse(json.loads(z.read("Review.json"))["export_authorized"])
                rows = json.loads(z.read("Project.json"))["slots"]
                self.assertEqual(len(rows),7+i)
                for row in rows:
                    name = row["name"]
                    if name==f"SK{root}v40.wav":
                        cut = nxt["history"][-1]["cut"]
                        self.assertEqual(z.read(name)[44:],raw[44+6*cut["start_frame"]:44+6*cut["stop_exclusive"]])
                    else:
                        self.assertEqual(z.read(name),state["files"][name])
                if i in (0,2):
                    with tempfile.TemporaryDirectory() as tmp:
                        paths = [Path(tmp)/n for n in ["Project.json"]+[r["name"] for r in rows]]
                        for p in paths:
                            p.write_bytes(z.read(p.name))
                        script = hg.REOPEN.replace("if(!el('zip').disabled){","if(false){")
                        subprocess.run(["node","-e",script,*paths],check=True,timeout=90)
            state = nxt

    def test_refused(self):
        s = self.initial
        for root,v,nonce in [(48,120,"f"*32),(49,40,"e"*32),(48,41,"a"*32),(48,40,"bad")]:
            self.assertRaises(ValueError,m.propose,s,s["head"],root,v,nonce,self.wav[0])
        quiet = hg.encode(hg.mono.fixture()[:8*R]*.09,24)
        self.assertRaises(ValueError,m.propose,s,s["head"],48,40,"b"*32,quiet)
        self.assertEqual(len(s["missing"]),3)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root/"versions"
            out.mkdir(mode=0o700)
            paths = [root/n for n in ("source","returned","original","receipt","archive","retry")]
            for p,b in zip(paths,(*self.args[2:7],self.wav[0]),strict=True):
                p.write_bytes(b)

            def call(action,*args,code=0):
                cp = subprocess.run([sys.executable,"-B","-m",m.__name__,action,
                        "--authorized-original-diagnostic","SK_GCM1",self.lib,*paths[:5],
                        out,"--settings","a"*64,*args],capture_output=True,timeout=90)
                self.assertEqual(cp.returncode,code,cp.stderr)
                return cp.stdout

            take = ["--head",self.initial["head"],"--take","48","40","b"*32,paths[-1]]
            review = call("review",*take)
            self.assertFalse(list(out.iterdir()))
            approved = ["--approve",json.loads(review)["head"]]
            paths[-1].write_bytes(hg.encode(hg.mono.fixture()[:8*R]*.8,24))
            call("save",*take,*approved,code=2)
            paths[-1].write_bytes(self.wav[0])
            self.assertEqual(call("save",*take,*approved),review)
            r = root/"review"
            r.write_bytes(review)
            prev = ["--previous",r,paths[-1]]
            self.assertEqual(json.loads(call("status",*prev))["head"],approved[1])
            call("save",*take,*approved,code=2)
            r.write_bytes(review.replace(b'"assigned": 7',b'"assigned": 9'))
            call("status",*prev,code=2)
            self.assertEqual(m.sha((out/"HM-1.zip").read_bytes()),json.loads(review)["archive_sha256"])
