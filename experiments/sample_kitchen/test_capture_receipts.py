# FILE: experiments/sample_kitchen/test_capture_receipts.py
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import auto_sampler as fh, capture_receipts as service, proof
from .test_capture_validation import tone, encode


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = proof.signal()
        cls.b = encode(tone(note=48))
        cls.other = encode(tone(note=60))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.initial = fh.save("init", proof.canonical(fh.defaults()), None)
        token = json.loads(self.initial)["takes"][4]["token"]
        self.active = fh.save("start", self.initial, token)
        self.state = json.loads(self.active)
        self.head = self.state["revision"]
        self.start_head = self.head
        self.token = token

    def args(self, data=None, index=4):
        data = self.a if data is None else data
        return dict(head=self.head, token=self.state["takes"][index]["token"],
                    blob=data, expected_sha256=proof.sha(data), root=(48,60,72)[index//3],
                    velocity=(40,80,120)[index%3], authorized=True)

    def advance(self, action, index=4, data=None):
        args = self.args(data,index) if action == "submit" else dict(
            token=self.state["takes"][index]["token"], head=self.head)
        result = service.process(action, **args)
        self.state = result["rehearsal"]
        self.head = result["head"]
        return result["record"]

    def test_two_imports_verify_original_history(self):
        a = self.advance("submit")
        self.assertEqual(a["report"]["wav_sha256"],proof.PIN)
        self.assertEqual(a["report"]["pcm_sha256"],proof.sha(self.a[44:]))
        self.assertEqual(self.state["takes"][4]["evidence"],{"kind":"mock-only"})
        self.advance("start",1)
        b = self.advance("submit",1,self.b)
        self.assertEqual(b["report"]["status"],"pcm_pass")
        self.assertFalse(self.state["audio_validated"])
        self.assertFalse(b["captured"] or b["export_ready"] or b["report"]["velocity_verified"])
        check = service.process("verify",**self.args())
        self.assertEqual(check["verified_receipt"],a)
        self.assertEqual(Path("auto-00.json").read_bytes(),self.initial)
        self.assertEqual(Path("auto-01.json").read_bytes(),self.active)
        self.assertEqual(len(list(Path(".").iterdir())),5)
        self.assertRaises(ValueError,fh.save,"resume",self.active,None)

    def test_binding_and_denials(self):
        for key,value in [("authorized",1),("authorized",False),("token","bad"),
                          ("token",self.state["takes"][3]["token"]),("root",48),
                          ("velocity",120),("velocity",80.0),("head","0"*64),
                          ("blob",self.other),("expected_sha256","0"*64)]:
            with self.subTest(key=key):
                self.assertRaises(ValueError,service.process,"submit",**{**self.args(),key:value})
        for blob in [self.a[:-1],b"",self.a+b"x",encode(tone(),bits=24)]:
            self.assertRaises(ValueError,service.process,"submit",**self.args(blob))
        self.assertFalse(Path("import-01.json").exists())

    def test_substitution_duplicate_replay(self):
        args = self.args()
        self.advance("submit")
        self.assertRaises(ValueError,service.process,"submit",**args)
        self.assertRaises(ValueError,service.process,"submit",**self.args())
        self.assertRaises(ValueError,service.process,"verify",**self.args(self.other))
        self.advance("start",5)
        self.assertRaises(ValueError,service.process,"submit",**self.args(index=5))
        self.assertFalse(Path("import-03.json").exists())

    def test_retry_and_stale(self):
        for x,reason in [(self.b,"rejected"),(encode(tone(note=60.16)),"uncertain")]:
            prev = self.args()
            self.assertEqual(self.advance("submit",data=x)["report"]["status"],reason)
            self.assertEqual(self.state["takes"][4]["status"],"failed")
            self.advance("retry")
            self.advance("start")
            self.assertRaises(ValueError,service.process,"submit",**{**prev,"head":self.head})
            self.assertRaises(ValueError,service.process,"submit",**self.args(x))
        self.assertEqual(self.advance("submit")["binding"]["attempt"],3)

    def test_cancellation(self):
        self.advance("cancel")
        self.assertRaises(ValueError,service.process,"submit",**self.args())
        self.advance("retry")
        self.advance("start")
        with patch.object(service.pcm,"validate",return_value={"status":"cancelled"}):
            self.assertRaises(ValueError,service.process,"submit",**self.args())
        self.assertFalse(Path("import-04.json").exists())

    def test_tamper_and_gap(self):
        self.advance("submit")
        self.advance("start",1)
        path=Path("import-01.json")
        original=path.read_bytes()
        path.unlink()
        self.assertRaises(ValueError,service.process,"submit",**self.args(self.b,1))
        for data in [b"{}",b"[]",original.replace(b"261.62557",b"261.62558"),original+b" "]:
            path.write_bytes(data)
            path.chmod(0o400)
            self.assertRaises((ValueError,TypeError,KeyError),service.process,"submit",
                              **self.args(self.b,1))
            path.unlink()
        path.symlink_to("auto-00.json")
        self.assertRaises(ValueError,service.process,"submit",**self.args(self.b,1))

    def test_interruption(self):
        with patch.object(service.os,"link",side_effect=OSError):
            self.assertRaises(OSError,service.process,"submit",**self.args())
        self.assertFalse(Path("import-01.json").exists())
        with patch.object(service.os,"fsync",side_effect=[None,OSError()]):
            self.assertRaises(OSError,service.process,"submit",**self.args())
        p=Path("import-01.json")
        old=p.read_bytes()
        self.assertEqual(p.stat().st_mode & 0o777,0o400)
        self.assertRaises(ValueError,service.process,"submit",**self.args())
        self.assertRaises(ValueError,service.process,"submit",recover=True,**self.args(self.other))
        res=service.process("submit",recover=True,**self.args())
        self.assertEqual(res["head"],proof.sha(old))
        self.assertEqual(p.read_bytes(),old)
        self.assertFalse(Path("import-02.json").exists())

    def test_profile(self):
        for modified in ("timing","notes","velocities"):
            c=fh.defaults()
            if modified=="timing":
                c["timing_ms"].update(hold=1000,release=800)
            else:
                c[modified][0]+=1
            with tempfile.TemporaryDirectory() as d:
                here=os.getcwd()
                try:
                    os.chdir(d)
                    s=json.loads(fh.save("init",proof.canonical(c),None))
                    self.assertRaises(ValueError,service.process,"start",
                                      head=s["revision"],token=s["takes"][4]["token"])
                finally:
                    os.chdir(here)

    def test_cli(self):
        cmd=[sys.executable,"-B",service.__file__,"submit","--head",self.head,
             "--token",self.token,"--expected-sha256",proof.PIN,"--root","60","--velocity","80"]
        for args,blob,code in [(cmd,self.a,2),(cmd+["--authorized"],self.a[:-3],2),
                               (cmd+["--authorized"],self.a,0),(cmd+["--authorized"],self.a,2)]:
            p=subprocess.run(args,input=blob,capture_output=True,timeout=10)
            self.assertEqual(p.returncode,code,p.stderr)
            if code:
                self.assertFalse(p.stdout)
            else:
                result=json.loads(p.stdout)
                self.assertEqual(result["record"]["report"]["status"],"pcm_pass")
                self.assertEqual(result["head"],proof.sha(Path("import-01.json").read_bytes()))
