# FILE: experiments/sample_kitchen/test_named_loop.py
"""Synthetic test fixture only. No conversion or playback in unit tests."""
import contextlib
import io
import os
from pathlib import Path
import struct
import unittest

from . import named_loop as q


class NamedLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.zones, _ = q.gn.fixture()

    def test_opt_in(self):
        arg = "--synthetic-mode"
        self.assertEqual(q.options([arg,"loop_continuous"]).synthetic_mode,"loop_continuous")
        with contextlib.redirect_stderr(io.StringIO()):
            for args in ([],["--synth","loop_continuous"],[arg,"loop_sustain"],[arg,"no_loop"],
                         [arg,"loop_continuous","--release","0.35"],[arg,"auto"]):
                self.assertRaises(SystemExit,q.options,args)
        for invalid in (None,"sustain","region_release","global_release","no_loop"):
            self.assertRaises(ValueError,q.qualify,None,mode=invalid)
        for invalid in ("sustain","region_release","global_release"):
            self.assertRaises(ValueError,q.probe,None,self.files,self.zones,invalid)

    def test_control_and_original_map(self):
        source = self.files["SK_Nine.sfz"]
        self.assertNotIn(b"loop_",source)
        self.assertIn("SK_Nine",q.moss.FORWARD)
        self.assertNotIn("SK_Nine",q.FORWARD)
        self.assertEqual(q.FORWARD[q.FORWARD.index("-l")+1],"SK_GQL1")
        loop = q.gn.source(source,"continuous")
        self.assertEqual(loop.count(b"loop_mode"),1)
        self.assertEqual(loop.replace(b" loop_mode=loop_continuous loop_start=14400 loop_end=44120",b""),source)
        self.assertEqual(q.gn.source(source,"no_loop").replace(b" loop_mode=no_loop",b""),source)
        self.assertEqual(q.sha(self.zones[q.gn.CENTER][4*44121:]),
                         "3d74814398b298322970ea754fc1e500ed8241ff8d15a6b8506012250d5870e3")

    @unittest.skipUnless(os.getenv("SK_NAMED_LOOP"),"optional GQ artifact")
    def test_actual_and_mutations(self):
        data = q.read(Path(os.environ["SK_NAMED_LOOP"]),2*q.moss.MIB)
        self.assertEqual(q.sha(data),"a67710cef32eb78c939e4a3e13afcbfbe9f8d9075b245cfa0ffa95a49c1442f2")
        q.verify(data,self.zones,"continuous")
        self.assertRaises(ValueError,q.verify,data,self.zones,"no_loop")
        dwfm = struct.unpack_from(">I",data,100)[0]+24
        dwim = struct.unpack_from(">I",data,108)[0]+24
        for pos in (*q.LABELS, 800, dwfm+8*64+48, dwfm+9*64+44, dwim+5, len(data)-121):
            bad = bytearray(data)
            bad[pos] ^= 1
            self.assertRaises(ValueError,q.verify,bad,self.zones,"continuous")

    @unittest.skipUnless(os.getenv("SK_LOOP_PROBE") and os.getenv("SK_NAMED_LOOP"),"optional GN + GQ")
    def test_only_six_labels_changed(self):
        gn, gq = (q.read(Path(os.environ[k]),2*q.moss.MIB) for k in ("SK_LOOP_PROBE","SK_NAMED_LOOP"))
        self.assertEqual(q.sha(gn),q.gn.PIN)
        self.assertEqual(len(gn),len(gq))
        pos = 0
        for off in q.LABELS:
            self.assertEqual(gn[pos:off],gq[pos:off])
            self.assertEqual(gn[off:off+7],b"SK_Nine")
            self.assertEqual(gq[off:off+7],b"SK_GQL1")
            pos = off+7
        self.assertEqual(gn[pos:],gq[pos:])
