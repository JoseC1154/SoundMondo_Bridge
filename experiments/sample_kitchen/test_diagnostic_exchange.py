# FILE: experiments/sample_kitchen/test_diagnostic_exchange.py
"""Request handling only. No converter or operator needed."""
import io
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import patch

from . import diagnostic_exchange as ex, diagnostic_worker as worker, moss, conversion_plan as plan


class Requests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder)
        self.clock = self.enterContext(patch.object(ex.time, "time_ns", return_value=10**15))
        self.doc = dict(schema="sk-diagnostic-request/1", id="24b9a1cf-4927-4b71-bc45-ba73691b4a44",
                        profile="mono", capability=plan.CAPABILITY, worker=worker.LOCAL,
                        archive_sha256=moss.FC, destination=plan.POLICY, output="SK_Nine.X7L",
                        expected_sha256=moss.REFERENCE, issued_ms=10**9, expires_ms=10**9+600000,
                        execution_authorized=False)
        self.name = self.doc["id"]+".json"
        self.path = self.root/self.name
        self.path.write_bytes(moss.canonical(self.doc))

    def inspect(self):
        return ex.inspect_request(self.root, self.name)

    def test_clock_edges(self):
        for delta in (-1, 0, 599999, 600000):
            self.clock.return_value = (10**9+delta)*10**6
            if 0 <= delta < 600000:
                self.assertEqual(self.inspect()[0], self.doc)
            else:
                with self.assertRaises(ValueError):
                    self.inspect()

    def test_exact(self):
        for key, value in (("worker", plan.PROFILES[1]), ("capability", plan.STEREO),
                           ("profile", "stereo"), ("archive_sha256", moss.STEREO_ARCHIVE),
                           ("execution_authorized", True), ("execution_authorized", 0),
                           ("destination", ".."), ("output", "../output.X7L"),
                           ("extra", True), ("id", "x"), ("expires_ms", 10**12),
                           ("issued_ms", True), ("expected_sha256", "0"*64)):
            self.path.write_bytes(moss.canonical({**self.doc, key:value}))
            with self.assertRaises(ValueError):
                self.inspect()
        for bad in (b"x"*4097, b"[]", b"\xff", b'{"id":1,'+moss.canonical(self.doc)[1:]):
            self.path.write_bytes(bad)
            with self.assertRaises(ValueError):
                self.inspect()

    def test_paths(self):
        for name in ("../"+self.name, str(self.path), "request.json", self.name+"\n"):
            with self.assertRaises(ValueError):
                ex.inspect_request(self.root, name)
        self.path.chmod(0o666)
        with self.assertRaises(ValueError):
            self.inspect()
        moved = self.path.rename(self.root/"other")
        moved.chmod(0o600)
        self.path.symlink_to(moved)
        with self.assertRaises(ValueError):
            self.inspect()

    def test_denial_and_replay(self):
        with patch.object(worker, "Diagnostic") as factory, patch("builtins.print"):
            job = factory.return_value
            job.binding, job.document = "1"*64, b"{}"
            with self.assertRaises(ValueError):
                ex.exchange(self.root, self.name, io.BytesIO(b"APPROVE "+b"1"*64+b"\n"))
            with self.assertRaises(FileExistsError):
                ex.exchange(self.root, self.name, io.BytesIO())
            job.execute.assert_not_called()
            factory.assert_called_once()

    def test_change_while_prompted(self):
        for case in ("expired", "changed"):
            with self.subTest(case=case), patch.object(worker, "Diagnostic") as factory, patch("builtins.print"):
                self.clock.return_value = 10**15
                job = factory.return_value
                job.binding, job.document = "a"*64, b"{}"
                doc = {**self.doc, "id":str(uuid.uuid4())}
                path = self.root/(doc["id"]+".json")
                path.write_bytes(moss.canonical(doc))
                challenge = moss.sha(moss.canonical(dict(scope="sk-local-approval/1",
                    request_sha256=moss.sha(path.read_bytes()), worker_review_sha256=job.binding)))

                def reply(limit):
                    if case == "expired":
                        self.clock.return_value += 600000*10**6
                    else:
                        path.write_bytes(b"{}")
                    return f"APPROVE {challenge}\n".encode()

                stream = io.BytesIO()
                stream.readline = reply
                with self.assertRaises(ValueError):
                    ex.exchange(self.root, path.name, stream)
                job.execute.assert_not_called()
