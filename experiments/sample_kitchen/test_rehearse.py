# FILE: experiments/sample_kitchen/test_rehearse.py
"""Disposable offline journals, only original single-tone probes."""
import contextlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import rehearse as r

ROOT = Path(__file__).resolve().parents[2]


def stage(state, signal="decay"):
    return r.run("stage", head=state["head"], signal=signal)


def decide(state, accept=True):
    return r.run("simulate-accept" if accept else "simulate-reject",
                 head=state["head"], receipt_sha256=state["review"]["receipt_sha256"])


def cli(*args):
    return subprocess.Popen([sys.executable, "-B", "-P", "-m",
                             "experiments.sample_kitchen.rehearse", *args],
                            env=dict(os.environ, PYTHONPATH=str(ROOT)),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def done(*args):
    p = cli(*args)
    data, err = p.communicate(timeout=60)
    if p.returncode:
        raise AssertionError(err)
    return json.loads(data)


def files():
    return {p.name:r.sha(p.read_bytes()) for p in Path(".").iterdir()}


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(self.enterContext(tempfile.TemporaryDirectory())))

    def test_nine(self):
        s = r.run("init", profile="nine")
        before = files()
        for n in range(9):
            pending = stage(s)
            self.assertEqual(pending["simulated_accepted"], n)
            self.assertEqual(pending["current"]["status"],"awaiting_simulation_decision")
            self.assertEqual(pending["review"]["status"], "diagnostic_match")
            self.assertEqual(r.run("status"), pending)
            record = Path(r.filename(2*n+1))
            header, wav = record.read_bytes().split(b"\n", 1)
            row = json.loads(header)
            report = row["receipt"]["report"]
            self.assertEqual(report["frames"], 52920)
            self.assertEqual((report["declared_root"], report["declared_velocity"]),
                             ((48,60,72)[n//3], (40,80,120)[n%3]))
            self.assertEqual(report["wav_sha256"], r.sha(wav))
            self.assertEqual(row["receipt_sha256"], r.sha(r.canonical(row["receipt"])))
            binding = report["binding"]
            self.assertEqual(binding["token"], binding["session_id"]+"-"+pending["current"]["id"]+"-a1")
            s = decide(pending)
            self.assertTrue(before.items() <= files().items())
            before = files()
            self.assertFalse(any(v for k,v in s.items() if k.endswith("_authorized")))
            self.assertFalse(s["captured"] or s["audio_validated"])
        self.assertEqual((len(before),s["remaining"],s["simulated_accepted"]), (19,0,9))
        self.assertRaises(ValueError,stage,s)

    def test_pair_cli(self):
        s = done("init","--profile","pair")
        for i,(frames,hz) in enumerate(((1058400,32.7032),(132300,2093.0045))):
            t = done("stage","--head",s["head"],"--signal","decay")
            self.assertEqual(t,done("status"))
            h, wav = Path(r.filename(2*i+1)).read_bytes().split(b"\n",1)
            report = json.loads(h)["receipt"]["report"]
            self.assertEqual(len(wav), 44+6*frames)
            self.assertAlmostEqual(report["per_channel"][0]["pitch_hz"], hz, places=2)
            s = done("simulate-accept","--head",t["head"],
                     "--receipt-sha256",t["review"]["receipt_sha256"])
        self.assertEqual(s["simulated_accepted"],2)

    def test_failed_then_retry(self):
        for signal in ("wrong-note","silence","reversed"):
            with tempfile.TemporaryDirectory() as d, contextlib.chdir(d):
                t = stage(r.run("init",profile="nine"),signal)
                before = files()
                self.assertNotEqual(t["review"]["status"],"diagnostic_match")
                self.assertRaises(ValueError,decide,t)
                self.assertRaises(ValueError,stage,t)
                self.assertEqual(before,files())
                retry = stage(decide(t,False))
                self.assertEqual(retry["current"]["attempt"],2)
                self.assertRaises(ValueError,decide,t,False)
                self.assertRaises(ValueError,decide,dict(retry,review=t["review"]))
                self.assertEqual(decide(retry)["simulated_accepted"],1)
                self.assertTrue(before.items() <= files().items())

    def test_explicit_even_for_good_pcm(self):
        s = stage(r.run("init",profile="nine"))
        self.assertRaises(ValueError,r.run,"simulate-accept",head=s["head"])
        self.assertRaises(ValueError,r.run,"accept",head=s["head"])
        self.assertEqual(r.run("status"),s)
        retry = stage(decide(s,False))
        self.assertNotEqual(s["review"]["wav_sha256"],retry["review"]["wav_sha256"])
        self.assertRaises(ValueError,decide,dict(retry,review=s["review"]))
        final = decide(retry)
        self.assertRaises(ValueError,decide,retry)
        self.assertEqual(r.run("status"),final)

    def test_exhaustion(self):
        s = r.run("init",profile="nine")
        for _ in range(3):
            s = decide(stage(s,"silence"),False)
        self.assertTrue(s["exhausted"])
        self.assertRaises(ValueError,stage,s)
        self.assertEqual(s["simulated_accepted"],0)

    def test_cross_session(self):
        a = stage(r.run("init",profile="nine"))
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d):
            b = stage(r.run("init",profile="nine"))
            self.assertEqual(a["plan_id"],b["plan_id"])
            self.assertNotEqual(a["session"],b["session"])
            self.assertRaises(ValueError,decide,dict(b,review=a["review"]))
            self.assertRaises(ValueError,decide,a)
            self.assertEqual(r.run("status"),b)

    def test_tamper(self):
        t = stage(r.run("init",profile="nine"))
        decide(t)
        p=Path(r.filename(1))
        orig=p.read_bytes()
        header,wav=orig.split(b"\n",1)
        obj=json.loads(header)
        obj["receipt"]["report"]["export_authorized"]=True
        obj["receipt"]["receipt_sha256"]=r.sha(r.canonical(obj["receipt"]["report"]))
        obj["receipt_sha256"]=r.sha(r.canonical(obj["receipt"]))
        for bad in [r.canonical(obj)+wav, orig[:-1]+b'x',orig[:-16],
                    orig.replace(b'"status":',b'"status":"x","status":')]:
            p.chmod(0o600)
            p.write_bytes(bad)
            p.chmod(0o400)
            self.assertRaises(ValueError,r.run,"status")
        p.unlink()
        self.assertRaises(ValueError,r.run,"status")

    def test_recover_before_and_after_commit(self):
        s = r.run("init",profile="nine")
        with patch.object(os,"link",side_effect=OSError):
            self.assertRaises(OSError,stage,s)
        self.assertEqual(r.run("status"),s)
        t = stage(s)
        original=r.append
        def lost_reply(*args):
            original(*args)
            raise OSError
        with patch.object(r,"append",lost_reply):
            self.assertRaises(OSError,decide,t)
        resumed=r.run("status")
        self.assertEqual(resumed["simulated_accepted"],1)
        self.assertRaises(ValueError,decide,t)

    def test_concurrent_cli_decisions(self):
        t = stage(r.run("init",profile="nine"))
        procs = [cli("simulate-accept","--head",t["head"],
                     "--receipt-sha256",t["review"]["receipt_sha256"]) for _ in range(2)]
        for p in procs:
            p.communicate(timeout=30)
        self.assertEqual(sorted(p.returncode for p in procs),[0,2])
        self.assertEqual(r.run("status")["simulated_accepted"],1)
        self.assertEqual(len(files()),3)

    def test_no_overwrite(self):
        s=r.run("init",profile="nine")
        self.assertRaises(ValueError,r.run,"init",profile="nine")
        p=Path(r.filename(0))
        original=p.read_bytes()
        fd=os.open(".",os.O_DIRECTORY)
        try:
            self.assertRaises(FileExistsError,r.append,fd,0,b"other")
        finally:
            os.close(fd)
        self.assertEqual(p.read_bytes(),original)
        p.chmod(0o600)
        self.assertRaises(ValueError,stage,s)
        p.chmod(0o400)
        with tempfile.TemporaryDirectory() as d:
            os.link(p,Path(d)/"link")
            self.assertRaises(ValueError,stage,s)

    def test_foreign_session_untouched(self):
        r.layout.session("init",config=r.configuration("nine"))
        original=files()
        self.assertRaises(ValueError,r.run,"init",profile="nine")
        self.assertRaises(ValueError,r.run,"status")
        self.assertEqual(files(),original)
