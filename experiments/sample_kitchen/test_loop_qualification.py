# FILE: experiments/sample_kitchen/test_loop_qualification.py
"""Offline synthetic checks. Optional read-only checks on the generated probe."""
import os
from pathlib import Path
import struct
import unittest

from . import loop_qualification as q


class Probe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.zones, cls.original = q.fixture()

    def test_inclusive_once(self):
        text = q.opcodes("loop_continuous",14400,44121,88200)
        self.assertEqual(text,"loop_mode=loop_continuous loop_start=14400 loop_end=44120")
        self.assertEqual(q.opcodes("loop_sustain",13,19,20),
                         "loop_mode=loop_sustain loop_start=13 loop_end=18")
        for args in [(0,10,10),(-1,10,20),(0,11,10),(True,5,20),(1,2,10),(3,2,10),
                     (0,3.0,10),(0,5,661501)]:
            self.assertRaises(ValueError,q.opcodes,"loop_continuous",*args)
        self.assertRaises(ValueError,q.opcodes,"no_loop",13,19,20)

    def test_gh_and_tails(self):
        self.assertEqual(self.original,"cf9b3d25674b572686a2c319d76c9b5d18f226c077384bcd562bb32dc2a8ff99")
        pcm=self.zones[q.CENTER]
        self.assertEqual(q.sha(pcm),"404b48340815cd974048ca6a8bb5f59770093509bf42abdefd61cdc8b108db2b")
        self.assertEqual(len(pcm),4*88200)
        self.assertTrue(any(pcm[4*57928:]))
        self.assertEqual(pcm[4*14398:4*14403],pcm[4*44119:4*44124])
        self.assertEqual(len(set(q.moss.blocks(self.zones,2))),18)
        self.assertIn("decay_or_unsteady",q.gh.analyze(self.files["SK60v40.wav"],0,
                      len(self.zones[60,55,66,1,60])//4,authorized=True)["reasons"])

    def test_isolated_modes(self):
        original=self.files["SK_Nine.sfz"]
        cases={c:q.source(original,c) for c in q.CASES}
        self.assertEqual(len(set(cases.values())),5)
        self.assertEqual(cases["sustain"].replace(b"loop_sustain",b"loop_continuous"),
                         cases["continuous"])
        self.assertEqual(cases["region_release"].replace(b"ampeg_release=0.35 ",b""),
                         cases["continuous"])
        self.assertEqual(cases["global_release"].split(b"\n",1)[1],cases["continuous"])
        self.assertNotIn(b"loop_start",cases["no_loop"])
        for text in cases.values():
            self.assertEqual(text.count(b"<region>"),9)
            self.assertEqual(text.count(b"loop_mode="),1)
            self.assertIn(b"SK60v80.wav ",text)
        self.assertRaises(ValueError,q.source,original,"other")
        self.assertRaises(ValueError,q.source,original*2,"continuous")

    @unittest.skipUnless(os.getenv("SK_LOOP_PROBE"),"optional genuine X7L fixture")
    def test_actual_and_rejected_corruption(self):
        data=q.read(Path(os.environ["SK_LOOP_PROBE"]),2*q.moss.MIB)
        self.assertEqual(q.sha(data),q.PIN)
        q.banks(data,self.zones,True)
        self.assertRaises(ValueError,q.banks,data,self.zones,False)
        ptr=struct.unpack_from(">I",data,100)[0]+24
        for side in (8,9):
            for offset in (0,2,8,11,14,15,18,36,40,44,48,56,60):
                bad=bytearray(data)
                bad[ptr+side*64+offset]^=1
                self.assertRaises(ValueError,q.banks,bytes(bad),self.zones,True)
        # Keep the artifact read-only. Compare against wrong expected channel
        # order and one altered frame deep in the post-sustain release.
        pcm=self.zones[q.CENTER]
        swapped=q.np.frombuffer(pcm,"<i2").reshape(-1,2)[:,::-1].tobytes()
        for other in (swapped,pcm[:260000]+bytes([pcm[260000]^1])+pcm[260001:]):
            self.assertRaises(ValueError,q.banks,data,{**self.zones,q.CENTER:other},True)
