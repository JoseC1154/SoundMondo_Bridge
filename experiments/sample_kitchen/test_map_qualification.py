# FILE: experiments/sample_kitchen/test_map_qualification.py
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from . import map_qualification as q
from .test_moss import pack


class Maps(unittest.TestCase):
    def test_signals(self):
        for n in (1, 2):
            seen = set()
            for variant in (4, 7):
                raw = q.synthetic(n, variant)
                _, zones = q.moss.validate(raw, n)
                self.assertEqual(len(zones), 9)
                self.assertEqual(len({len(x) for x in zones.values()}), 9)
                levels = {}
                for (root, _, _, low, _), data in zones.items():
                    self.assertNotIn(q.sha(data), seen)
                    seen.add(q.sha(data))
                    signal = [v[0] for v in struct.iter_unpack("<" + "h"*n, data)]
                    self.assertLess(max(map(abs, signal)), 32767)
                    levels[root, low] = math.sqrt(sum(v*v for v in signal)/len(signal))
                    edges = [i for i in range(1,len(signal)) if signal[i-1] <= 0 < signal[i]]
                    hz = 44100*(len(edges)-1)/(edges[-1]-edges[0])
                    self.assertLess(abs(1200*math.log2(hz/(440*2**((root-69)/12)))), 1)
                for r in (48,60,72):
                    self.assertLess(levels[r,1], levels[r,61])
                    self.assertLess(levels[r,61], levels[r,101])

    def test_recipe_limits(self):
        for n, v in ((True,1), (3,2), (1,False), (1,1000), (1,-1)):
            with self.assertRaises(ValueError):
                q.synthetic(n, v)


class Boundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = q.synthetic(1, 4)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.enterContext(patch.object(q.Qualification, "runtime"))
        self.convert = self.enterContext(patch.object(q.moss, "convert", side_effect=OSError))

    def issue(self):
        return q.Qualification(self.home, self.raw, "mono", synthetic_only=True)

    def test_invalid_map(self):
        files = q.moss.archive(self.raw)
        files["SK_Nine.sfz"] += b"<region> sample=other.wav"
        for data, profile, declared in ((pack(files.items()),"mono",True),
                                        (self.raw,"stereo",True), (self.raw,"mono",1),
                                        (self.raw,"remote",True)):
            with self.assertRaises(ValueError):
                q.Qualification(self.home, data, profile, synthetic_only=declared)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_denial_and_replay(self):
        for consent, bad in ((1,False), (False,False), (True,True)):
            job = self.issue()
            with self.assertRaises(ValueError):
                job.execute("x" if bad else job.binding, consent=consent)
            with self.assertRaises(FileExistsError):
                job.execute(job.binding, consent=True)
        self.convert.assert_not_called()

    def test_substitution(self):
        job = self.issue()
        job.source.unlink()
        job.source.write_bytes(q.synthetic(1, 7))
        with self.assertRaises(ValueError):
            job.execute(job.binding, consent=True)
        self.convert.assert_not_called()

    def test_collision(self):
        job = self.issue()
        job.target.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            job.execute(job.binding, consent=True)
        self.assertEqual(job.target.read_bytes(), b"keep")
        self.convert.assert_not_called()

    def test_failure_and_cleanup(self):
        job = self.issue()
        with self.assertRaises(OSError):
            job.execute(job.binding, consent=True)
        self.assertEqual({p.name for p in job.folder.iterdir()}, {"spent","review.json","SK_Nine.zip"})
        with self.assertRaises(FileExistsError):
            job.execute(job.binding, consent=True)

    def test_late_sync(self):
        job = self.issue()
        def write(source, digest, cli, pin, result, **kwargs):
            result.write_bytes(b"mock")
            return q.sha(b"mock")
        self.convert.side_effect = write
        sync = q.fw.sync
        def expire(folder):
            sync(folder)
            if job.target.exists():
                job.deadline = 0
        with patch.object(q, "audit"), patch.object(q.fw, "sync", side_effect=expire):
            with self.assertRaisesRegex(ValueError, "Expired"):
                job.execute(job.binding, consent=True)
        self.assertTrue((job.folder / "spent").exists())
        self.assertEqual(job.target.read_bytes(), b"mock")


@unittest.skipUnless(os.getenv("SK_RUN_MAPS") == "yes", "requires private Linux kit")
class Actual(unittest.TestCase):
    def test_variable_maps(self):
        home = Path(os.environ["SK_DIAGNOSTIC_HOME"])
        seen = set()
        for profile, n in (("mono",1), ("stereo",2)):
            for variant in (4,7):
                cmd = [sys.executable, "-B", "-m", q.__name__, profile, str(variant)]
                with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
                    doc = bytearray()
                    while True:
                        line = proc.stdout.readline()
                        self.assertTrue(line)
                        if line.startswith(b"Local synthetic"):
                            break
                        doc.extend(line)
                        self.assertLess(len(doc),8192)
                    review = json.loads(doc)
                    ticket = q.sha(doc)
                    target = Path(review["destination"])
                    self.assertEqual(target.parent.parent,home)
                    self.assertEqual(review["channels"],n)
                    raw = q.synthetic(n,variant)
                    self.assertEqual(review["plan"]["archive_sha256"],q.sha(raw))
                    receipt, _ = proc.communicate(f"APPROVE {ticket}\n".encode(), timeout=145)
                    self.assertEqual(proc.returncode,0)
                info = json.loads(receipt)
                self.assertEqual(info["ticket"],ticket)
                self.assertEqual(target.with_suffix(".zip").read_bytes(),raw)
                payload = target.read_bytes()
                self.assertEqual(info["x7l_sha256"],q.sha(payload))
                self.assertNotIn(q.sha(payload), seen)
                seen.add(q.sha(payload))
                self.assertEqual(info["reverse"], ["waveform","performance"])
                _, zones = q.moss.validate(raw,n)
                q.moss.library(payload,zones,n)
                blocks = [q.sha(b) for b in q.moss.blocks(zones,n)]
                self.assertEqual(info["pcm_sha256"],blocks)
                self.assertEqual(len(set(blocks)),9*n)
                print(profile,variant,target.parent.name,q.sha(raw),q.sha(payload),flush=True)
