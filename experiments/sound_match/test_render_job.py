# FILE: experiments/sound_match/test_render_job.py
# SoundMondo Bridge | synthetic job tests | source signature: smbridge-job-tests-v1
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import render_job as job


class RenderTests(unittest.TestCase):
    def cli(self, raw, code):
        p = subprocess.run([sys.executable, "-B", Path(job.__file__)], input=raw,
                           text=True, capture_output=True, timeout=15)
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertFalse(p.stderr)
        r = json.loads(p.stdout, parse_constant=self.fail)
        self.assertFalse(r["gain_authorized"] or r["engine_verified"] or r["authenticated"])
        return r

    def test_cli(self):
        r = self.cli(json.dumps(job.EXAMPLE), 0)
        self.assertEqual(r, job.run(job.EXAMPLE))
        self.assertEqual(r["transitions"], list(job.STAGES))
        self.assertEqual(r["restore"], "synthetic_match")
        self.assertAlmostEqual(r["changed_minus_baseline_db"], -6.0206, places=4)
        for c in r["captures"]:
            self.assertEqual(c["wav_sha256"], job.EXPECTED[c["stage"] == "changed"])
            self.assertEqual(c["wav_bytes"], 1536044)

    def test_rejected_jobs(self):
        for key, value in dict(job="../x", adapter="ESP", source_sha256="0"*64,
                               plan="arbitrary", command="unknown", timeout_ms=True).items():
            self.assertEqual(job.run(dict(job.EXAMPLE, **{key:value}))["transitions"], [])
        for raw in ('{"job":"fake",'+json.dumps(job.EXAMPLE)[1:], " "*2049, "{"):
            self.assertEqual(self.cli(raw, 1)["error"], "invalid_job")

    def fault(self, fn, stage="changed", **options):
        original = job.Synthetic.poll

        def intercept(adapter, request):
            c = original(adapter, request)
            return fn(c) if request.stage == stage else c

        with patch.object(job.Synthetic, "poll", intercept):
            r = job.run(job.EXAMPLE, **options)
        self.assertEqual(r["status"], "failed")
        self.assertFalse(r["captures"])
        self.assertNotIn("changed_minus_baseline_db", r)
        self.assertEqual(r["transitions"][-1], "restore")
        self.assertEqual(r["restore"], "failed" if stage == "restore" else "synthetic_match")
        return r["error"]

    def test_bad_audio(self):
        data = job.fixture(False)
        for raw in (b"", data[:-1], bytes(job.LIMIT+1), data[:44]+bytes(len(data)-44),
                    data[:44]+b"\xff\x7f"+data[46:], data):
            self.assertIn(self.fault(lambda c: replace(c, wav=raw)),
                          ("invalid_audio", "invalid_wav", "unexpected_audio"))

    def test_state_and_restore(self):
        for fn in (lambda c: object(), lambda c: replace(c, state_sha256=job.REVISION),
                   lambda c: replace(c, request=replace(c.request, job="stale")),
                   lambda c: replace(c, request=replace(c.request, stage="restore"))):
            self.assertEqual(self.fault(fn), "unexpected_capture")
        self.assertEqual(self.fault(lambda c: 1/0), "adapter_failure")
        self.assertEqual(self.fault(lambda c: replace(c, wav=job.fixture(True)), "restore"),
                         "restore_failed")

    def test_cancel(self):
        token = job.Event()

        def cancel(c):
            token.set()
            return c

        self.assertEqual(self.fault(cancel, cancel=token), "cancelled")
        self.assertEqual(job.run(job.EXAMPLE, token)["transitions"], [])

    def test_deadlines(self):
        for stage in ("changed", "restore"):
            now = [0]

            def late(c):
                now[0] += 6
                return None

            self.assertEqual(self.fault(late, stage, clock=lambda: now[0]),
                             "timeout" if stage == "changed" else "restore_failed")

    def test_pending_deadline(self):
        original = job.Synthetic.poll

        def pending(adapter, request):
            if request.stage == "baseline":
                return None
            return original(adapter, request)

        with patch.object(job.Synthetic, "poll", pending):
            r = job.run(dict(job.EXAMPLE, timeout_ms=100))
        self.assertEqual(r["error"], "timeout")
        self.assertEqual(r["transitions"], ["baseline", "restore"])
        self.assertEqual(r["restore"], "synthetic_match")
        self.assertFalse(r["captures"])

    def test_pending_cancel_late_capture_during_restore(self):
        token = job.Event()
        original = job.Synthetic.poll
        stale = []

        def delayed(adapter, request):
            if request.stage == "changed":
                stale.append(original(adapter, request))
                token.set()
                return None
            if request.stage == "restore":
                return stale[0]
            return original(adapter, request)

        with patch.object(job.Synthetic, "poll", delayed):
            r = job.run(job.EXAMPLE, token)
        self.assertEqual(r["error"], "restore_failed")
        self.assertEqual(r["restore"], "failed")
        self.assertFalse(r["captures"])
