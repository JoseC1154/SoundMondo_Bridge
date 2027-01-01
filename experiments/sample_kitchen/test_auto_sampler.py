# FILE: experiments/sample_kitchen/test_auto_sampler.py
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import auto_sampler as a, proof


def token(raw, index=0):
    return json.loads(raw)["takes"][index]["token"]


def act(raw, action, index=0):
    return a.step(action, raw, token(raw, index))


class AutoSampler(unittest.TestCase):
    def setUp(self):
        self.config = a.defaults()
        self.raw = a.step("init", proof.canonical(self.config))

    def test_default(self):
        self.assertEqual(a.step("status", self.raw), self.raw)
        state = json.loads(self.raw)
        self.assertEqual(len(set(t["id"] for t in state["takes"])), 9)
        s = state["summary"]
        self.assertEqual(s["keys"], [[48,48,54], [60,55,66], [72,67,72]])
        self.assertEqual(s["velocities"], [[40,1,60], [80,61,100], [120,101,127]])
        self.assertEqual((s["pcm_bytes"], s["session_ms"]), (1587600, 22500))
        self.assertEqual(len(s["unknown_budgets"]), 5)

    def test_nondefault(self):
        self.config.update(notes=[21,49,99], velocities=[1,50,127],
                           bits=24, rate=48000, channels=2)
        self.config["timing_ms"]["hold"] = 29100
        s = a.plan(self.config)
        self.assertEqual(s["frames_each"], 1440000)
        self.assertEqual(s["worst_plain_wav_bytes"], 27*8640044)
        self.assertEqual(s["worst_session_ms"], 27*30500)
        self.assertRaises(ValueError, a.step, "start",
                          a.step("init", proof.canonical(self.config)), token(self.raw))
        self.config["timing_ms"]["post"] += 1
        self.assertRaises(ValueError, a.plan, self.config)

    def test_round_up_and_pad(self):
        self.config["bits"] = 24
        self.config["timing_ms"]["release"] += 1
        s = a.plan(self.config)
        self.assertEqual(s["frames_each"], 88245)
        self.assertEqual(s["plain_wav_bytes"], 9*(88245*3+45))

    def test_bad_config(self):
        for k,v in [("notes",[21,21,60]), ("notes",[20,1,59]), ("notes",[0,1,2]),
                    ("velocities",[1,2,128]), ("velocities",[True,2,3]), ("bits",32),
                    ("rate",45000), ("channels",3), ("notes",[60]), ("rate",48000.0),
                    ("extra",True), ("timing_ms",{})]:
            with self.subTest(k=k,v=v):
                self.assertRaises(ValueError, a.plan, {**self.config,k:v})
        for k,v in [("release",-1), ("hold",199), ("pre",False), ("post",60001)]:
            self.assertRaises(ValueError, a.plan,
                              {**self.config,"timing_ms":{**self.config["timing_ms"],k:v}})

    def test_interrupt_and_retry(self):
        raw = act(self.raw,"start")
        self.assertRaises(ValueError, act, raw,"start",1)
        failed = a.step("resume",raw)
        self.assertEqual(a.step("resume",failed), failed)
        self.assertEqual(json.loads(failed)["takes"][0]["reason"], "interrupted")
        self.assertRaises(ValueError, act, failed,"start")
        restarted = act(act(failed,"retry"),"start")
        self.assertRaises(ValueError, a.step,"mock-pass",restarted,token(raw))
        self.assertRaises(ValueError, act, act(restarted,"mock-pass"),"retry")

    def test_exhaustion(self):
        raw = self.raw
        for i in range(9):
            for action in ("start","fail","retry","start","cancel","retry","start","fail"):
                raw = act(raw,action,i)
            self.assertRaises(ValueError, act, raw,"retry",i)
        self.assertEqual(len(json.loads(raw)["events"]),72)
        self.assertEqual(a.step("resume",raw),raw)

    def test_mock_only(self):
        raw = self.raw
        for i in range(9):
            raw = act(act(raw,"start",i),"mock-pass",i)
        state = json.loads(raw)
        for take in state["takes"]:
            self.assertEqual(take["status"],"validated")
            self.assertEqual(take["evidence"],{"kind":"mock-only"})
        for key in ("capture_authorized","audio_validated","export_authorized","normalization"):
            self.assertIs(state[key],False)

    def test_fixture_only(self):
        self.assertRaises(ValueError,act,act(self.raw,"start"),"fixture")
        raw = act(self.raw,"start",4)
        with patch.object(proof,"signal",return_value=b""):
            self.assertRaises(ValueError,act,raw,"fixture",4)
        done = act(raw,"fixture",4)
        self.assertEqual(json.loads(done)["takes"][4]["evidence"]["wav_sha256"],proof.PIN)
        self.assertEqual(a.step("resume",done),done)

    def test_bad_history(self):
        for raw in (b'{"x":1,"x":2}', b'[]', b' '*32769, b'null', b'\xff'):
            self.assertRaises(ValueError,a.step,"resume",raw)
        for field, value in [("events",[["mock-pass",token(self.raw)]]),
                             ("events",[["cancel",token(self.raw)]]),
                             ("events",[[]]*73), ("audio_validated",True),
                             ("file","60.wav"), ("takes",[]), ("revision","")]:
            state = json.loads(self.raw)
            state[field] = value
            self.assertRaises(ValueError,a.step,"resume",proof.canonical(state))

    def test_cli_resume_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            def run(raw,*args,ok=True):
                result = subprocess.run([sys.executable,"-B",a.__file__,*args,"--save"],
                                        input=raw,cwd=d,capture_output=True,timeout=5)
                self.assertEqual(result.returncode,0 if ok else 2,result.stderr)
                if not ok:
                    self.assertFalse(result.stdout)
                return result.stdout
            p = Path(d)
            raw = run(b"","init")
            run(b"","init",ok=False)
            (p/"auto-01.json").symlink_to(p/"auto-00.json")
            run(raw,"start",token(raw),ok=False)
            (p/"auto-01.json").unlink()
            run(raw,"start",token(raw))
            run(raw,"cancel",token(raw),ok=False)
            failed = run((p/"auto-01.json").read_bytes(),"resume")
            retried = run(failed,"retry",token(failed))
            self.assertEqual((p/"auto-03.json").read_bytes(),retried)
            self.assertEqual((p/"auto-00.json").read_bytes(),self.raw)


class SavedHistory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.zero = self.cli("init")
        self.one = self.cli("start", self.zero)

    def cli(self, op, raw=b"", index=0, ok=True, flag="--save"):
        args = [token(raw,index)] if op in a.ACTIONS else []
        result = subprocess.run([sys.executable, "-B", a.__file__, op, *args, flag],
                                input=raw, cwd=self.path, timeout=6, capture_output=True)
        self.assertEqual(result.returncode, 0 if ok else 2, result.stderr)
        if not ok:
            self.assertEqual(result.stdout, b"")
        return result.stdout

    def test_gap_then_conflicting_valid_history(self):
        two = self.cli("cancel", self.one, 1)
        three = self.cli("cancel", two, 2)
        missing = self.path / "auto-02.json"
        missing.unlink()
        self.cli("fail", self.one, ok=False)
        self.assertFalse(missing.exists())
        self.cli("mock-pass", three, ok=False)
        # Simulate a valid standalone 02 from the alternate branch.
        missing.write_bytes(act(self.one, "fail"))
        missing.chmod(0o400)
        self.cli("mock-pass", three, ok=False)
        self.cli("resume", three, ok=False)
        self.assertFalse((self.path / "auto-04.json").exists())
        self.assertEqual((self.path / "auto-03.json").read_bytes(), three)

    def test_idle_and_stale_resume(self):
        self.cli("resume", self.zero, ok=False)
        failed = self.cli("resume", self.one)
        self.assertEqual(self.cli("resume", failed), failed)
        self.cli("resume", self.one, ok=False)
        self.cli("retry", failed)
        self.cli("resume", failed, ok=False)

    def test_permissions_and_links(self):
        old = self.path / "auto-00.json"
        self.assertEqual(old.stat().st_mode & 0o7777, 0o400)
        for mode in (0o600, 0o444, 0o640):
            old.chmod(mode)
            self.cli("resume", self.one, ok=False)
        old.chmod(0o400)
        with tempfile.TemporaryDirectory() as d:
            external = Path(d) / "alias"
            external.hardlink_to(old)
            self.cli("resume", self.one, ok=False)
            old.unlink()
            old.symlink_to(external)
            self.cli("resume", self.one, ok=False)

    def test_abbreviation_and_unexpected_entry(self):
        self.cli("resume", self.one, ok=False, flag="--sa")
        self.assertFalse((self.path / "auto-02.json").exists())
        for name in ("auto-05.json", "auto-001.json", "other"):
            path = self.path / name
            path.touch()
            self.cli("resume", self.one, ok=False)
            path.unlink()
        self.path.chmod(0o755)
        self.cli("resume", self.one, ok=False)

    def test_competing_saves(self):
        from concurrent.futures import ThreadPoolExecutor

        def append(op):
            return subprocess.run([sys.executable, "-B", a.__file__, op, token(self.one),
                                   "--save"], cwd=self.path, input=self.one,
                                  capture_output=True, timeout=6)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(append, ("mock-pass", "fail")))
        self.assertEqual(sorted(r.returncode for r in results), [0, 2])
        saved = (self.path / "auto-02.json").read_bytes()
        self.assertEqual(sorted(r.stdout for r in results), [b"", saved])
        self.assertEqual(self.cli("resume", saved), saved)

    def test_busy_directory(self):
        import fcntl
        import os
        fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.cli("resume", self.one, ok=False)
        finally:
            os.close(fd)
        self.cli("resume", self.one)
