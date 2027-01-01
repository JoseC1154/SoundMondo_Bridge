# FILE: experiments/sample_kitchen/test_layout_session.py
"""No audio, capture, or device access. All journals are disposable."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import layout_session as g


class Plans(unittest.TestCase):
    def test_profiles(self):
        for key, count in zip(g.GUIDES,(45,180,528,1056)):
            config = g.guide(key)
            plan = g.manifest(config)
            takes = plan["takes"]
            self.assertEqual(len({t["id"] for t in takes}),count)
            self.assertEqual(plan,g.manifest(dict(reversed(list(config.items())))))
            self.assertNotEqual(plan["plan_id"],g.manifest(dict(config,batch=1))["plan_id"])
            cursor = 0
            for i,t in enumerate(takes):
                ms = [24000,14000,7000,3000][(t["root"]-21)//24]
                self.assertEqual(t["start_ms"],cursor)
                self.assertEqual(t["record_ms"],ms)
                self.assertEqual(t["group"],i//90+1)
                self.assertEqual(t["frames"],44100*ms//1000)
                self.assertEqual(t["pcm_bytes"],t["frames"]*6)
                cursor += ms+2000
            s = plan["summary"]
            self.assertEqual(cursor,s["session_ms"])
            self.assertEqual(s["plain_wav_bytes"],s["raw_pcm_bytes"]+44*count)
            self.assertEqual(s["worst_wav_bytes"],3*s["plain_wav_bytes"])
            self.assertIsNone(s["hardware_memory_bytes"])
            self.assertFalse(s["separate_release_samples"])
            if count >= 528:
                self.assertEqual(s["raw_pcm_bytes"],1790812800*(count//528))
                self.assertEqual(s["session_ms"],7824000*(count//528))

    @unittest.skipUnless(shutil.which("node"),"Node needed for browser model parity")
    def test_js_adapter(self):
        module = Path(__file__).resolve().parents[2]/"sample_layout.js"
        script = """
const {guide,plan}=require(process.argv[1]);
console.log(JSON.stringify([1,9,45,180,1056].map(n=>{
 const d={...guide(n),ms:201,batch:47,count:null,bits:24,rate:44100,channels:1};
 return [d,plan(d)];
})));
"""
        cases = json.loads(subprocess.check_output(["node","-e",script,str(module)],timeout=10))
        for layout,js in cases:
            plan = g.manifest(g.adapt(layout))
            for row,expected in zip(plan["takes"],js["slots"],strict=True):
                self.assertEqual({k:row[k] for k in expected},expected)
                self.assertEqual(row["frames"],8865)
                self.assertEqual(row["wav_bytes"],8865*3+45)
            self.assertEqual(plan["summary"]["session_ms"],js["sessionMs"])
            self.assertEqual(plan["summary"]["plain_wav_bytes"],js["wavBytes"])
            self.assertRaises(ValueError,g.adapt,dict(layout,count=0))

    def test_crossing_zone(self):
        cfg=dict(g.guide("15x3"),low=1,high=127,roots=[3,46,79],strikes=[20,31],
                 bands=[g.band(1,5,201,3,2),g.band(6,127,1111,31,1)],
                 rate=48000,bits=16,channels=2)
        plan=g.manifest(cfg)
        self.assertEqual(plan["takes"][0]["notes"],[1,24])
        self.assertEqual(plan["takes"][2]["start_ms"],412)
        self.assertEqual(plan["takes"][2]["frames"],53328)
        self.assertEqual(plan["takes"][-1]["notes"],[63,127])
        self.assertEqual(plan["takes"][-1]["velocities"],[26,127])

    def test_bad_bands(self):
        cfg=g.guide("88x6")
        for change in (dict(low=22),dict(high=45),dict(high=43),dict(high=20),
                       dict(record_ms=199),dict(record_ms=30001),dict(release_gap_ms=-1),
                       dict(setup_ms=30001),dict(setup_ms=True),dict(extra=0)):
            bands=[dict(cfg["bands"][0],**change)]+cfg["bands"][1:]
            self.assertRaises(ValueError,g.manifest,dict(cfg,bands=bands))
        for rows in ([],cfg["bands"][:-1],[g.band(21,30,201)]*89):
            self.assertRaises(ValueError,g.manifest,dict(cfg,bands=rows))
        self.assertRaises(ValueError,g.manifest,dict(cfg,roots=[21,22,23,108]))

    def test_caps(self):
        cfg=g.guide("88x12")
        for k,v in (("rate",44100.),("rate",96000),("bits",32),("channels",3),
                    ("batch",1057),("roots",list(range(1,90))),("roots",[21,21]),
                    ("strikes",list(range(1,14))),("strikes",[80,40]),("strikes",[0]),
                    ("high",128),("low",0),("capture_authorized",True)):
            self.assertRaises(ValueError,g.manifest,dict(cfg,**{k:v}))
        for raw in (b'{"a":1,"a":2}',b' '*16385,b'[]]'):
            self.assertRaises(ValueError,g.parse,raw)


class Journal(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.chdir(self.enterContext(tempfile.TemporaryDirectory())))
        self.cfg=g.guide("88x12")
        self.initial=g.session("init",config=self.cfg)

    def step(self,action,report):
        return g.session(action,report["revision"],report["token"])

    def test_interrupted_and_just_failed(self):
        a=self.step("start",self.initial)
        b=g.session("resume",a["revision"])
        self.assertEqual(b["current"]["reason"],"interrupted")
        self.assertEqual(g.session("resume",b["revision"]),b)
        self.assertRaises(ValueError,g.session,"resume",a["revision"])
        c=self.step("retry",b)
        self.assertRaises(ValueError,g.session,"start",c["revision"],a["token"])
        failed=self.step("fail",self.step("start",c))
        retried=self.step("retry",failed)
        self.assertEqual(retried["current"]["attempt"],3)
        done=self.step("mock-pass",self.step("start",retried))
        self.assertEqual(done,g.session("status"))
        self.assertEqual(done["remaining"],1055)
        self.assertEqual(done["started_attempt_budget_ms"],78000)
        self.assertEqual(done["slot"]["id"],"n021-v025")
        self.assertFalse(done["audio_validated"] or done["export_authorized"])
        self.assertRaises(ValueError,self.step,"mock-pass",retried)

    def test_exhaustion(self):
        state=self.initial
        for i in range(3):
            if i: state=self.step("retry",state)
            state=self.step("cancel",state)
        self.assertTrue(state["retry_exhausted"])
        self.assertRaises(ValueError,self.step,"retry",state)
        self.assertRaises(ValueError,self.step,"start",state)

    def test_distinct_session_and_config(self):
        for profile in ("88x6","88x12"):
            with contextlib.chdir(self.enterContext(tempfile.TemporaryDirectory())):
                state=g.session("init",config=g.guide(profile))
                self.assertNotEqual(state["session_id"],self.initial["session_id"])
                self.assertRaises(ValueError,g.session,"start",state["revision"],self.initial["token"])
                self.assertRaises(ValueError,self.step,"start",self.initial)

    def test_gap_and_corruption(self):
        a=self.step("start",self.initial)
        b=self.step("fail",a)
        self.step("retry",b)
        f=Path(g.name(2))
        old=f.read_bytes()
        f.unlink()
        self.assertRaises(ValueError,self.step,"mock-pass",a)
        self.assertFalse(f.exists())
        f.write_bytes(old.replace(b'fail',b'mock-pass'))
        f.chmod(0o400)
        self.assertRaises(ValueError,g.session,"status")

    def test_changed_terminal_event(self):
        self.step("fail",self.step("start",self.initial))
        path=Path(g.name(2))
        raw=path.read_bytes().replace(b'fail',b'mock-pass')
        path.unlink()
        path.write_bytes(raw)
        path.chmod(0o400)
        self.assertRaises(ValueError,g.session,"status")

    def test_full_replay(self):
        # Build a long synthetic journal in linear time, then replay it from disk.
        p=g.Progress(g.manifest(self.cfg),Path(g.name(0)).read_bytes())
        for i in range(1,2113):
            f=Path(g.name(i))
            f.write_bytes(p.event("start" if i%2 else "mock-pass",p.token()))
            f.chmod(0o400)
        state=g.session("status")
        self.assertEqual(state,p.report())
        self.assertEqual(state["mock_passed"],1056)
        self.assertEqual(state["one_pass_remaining_ms"],0)
        self.assertEqual(state["started_attempt_budget_ms"],15648000)
        self.assertFalse(state["audio_validated"])

    def test_permissions_and_symlink(self):
        f=Path(g.name(0))
        f.chmod(0o600)
        self.assertRaises(ValueError,g.session,"status")
        f.chmod(0o400)
        alias=Path(g.name(1))
        alias.symlink_to(f)
        self.assertRaises(ValueError,g.session,"status")
        alias.unlink()
        cfg=json.loads(f.read_bytes())
        cfg["config"]["bits"]=16
        f.unlink()
        f.write_bytes(g.canonical(cfg))
        f.chmod(0o400)
        self.assertRaises(ValueError,g.session,"status")

    def test_atomic_failure(self):
        with patch.object(os,"link",side_effect=OSError):
            self.assertRaises(OSError,self.step,"start",self.initial)
        self.assertEqual(self.initial,g.session("status"))
        self.assertRaises(ValueError,g.session,"init",config=self.cfg)

    def test_cli(self):
        with contextlib.chdir(self.enterContext(tempfile.TemporaryDirectory())):
            def run(*args,raw=b"",code=0):
                p=subprocess.run([sys.executable,"-B",g.__file__,*args],input=raw,
                                 capture_output=True,timeout=5)
                self.assertEqual(p.returncode,code,p.stderr)
                return None if code else json.loads(p.stdout)
            cfg=run("profile","88x6")
            manifest=run("plan",raw=g.canonical(cfg))
            self.assertEqual(manifest["summary"]["count"],528)
            single=dict(low=60,high=60,roots=[60],strikes=[80],rate=44100,channels=1,
                        bits=16,ms=2000,batch=1,count=None)
            adapted=run("adapt",raw=g.canonical(single))
            first=run("init",raw=g.canonical(adapted))
            a=run("start",first["revision"],first["token"])
            run("start",first["revision"],first["token"],code=2)
            done=run("mock-pass",a["revision"],a["token"])
            self.assertEqual(done["remaining"],0)
            self.assertIsNone(done["token"])
            self.assertEqual(done,run("status"))
            run("start",done["revision"],"x",code=2)
