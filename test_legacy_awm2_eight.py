from pathlib import Path
from hashlib import sha256
from struct import pack
import os
import unittest
from legacy_awm2_generic_trial import candidate, guarded_candidate, preflight, source_size, forge_size, target_size, target_count
from legacy_sync_probe import parse_dump
from legacy_awm2_third_audit import audit_assignments
from test_legacy_awm2_compatibility import _assemble
import test_bridge

@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"),"separate authorized fixture root required")
class EightPartTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])
        self.clean=(self.root/"dec25-capture/second/MONTAGE-M-capture 12_24 2.syx").read_bytes()

    def load(self, name):
        p=self.root/"dec26-eight"/name
        return ((p/n).read_bytes() for n in ("original.syx","forge-dpfm.bin"))

    def test_contiguous_five_through_eight(self):
        for count in range(5,9):
            with self.subTest(count=count):
                o,f=self.load(f"synthetic{count}")
                p=preflight(o,f);self.assertEqual(p["parts"],count)
                self.assertEqual(p["bytes"],target_size(count))
                self.assertEqual(p["packets"],target_count(count))
                self.assertEqual(sha256(guarded_candidate(o,f,self.clean)).hexdigest(),p["candidate_sha256"])

    def test_eight_layer_with_eighth_part_common_knob(self):
        o,f=self.load("designed8");raw=candidate(o,f);r=parse_dump(raw,13)
        self.assertEqual(sha256(raw).hexdigest(),"2b91c806dfa7812a7c3d8c8ced146ff35fd104f610b65faf4516ce6cc891cc49")
        self.assertEqual(audit_assignments(parse_dump(o,7),r,tuple(range(8))),{"part":32,"common":1})
        self.assertEqual(r[bytes.fromhex("06050000")][4:6],bytes(divmod(282,128)))
        self.assertEqual(len(r),1227)

    def test_late_part_mutation_and_nine_parts_rejected(self):
        o,f=self.load("designed8")
        for address,offset,value in (("410700",1,1),("410700",31,1),("316700",0,1),("315700",0,1),("314700",21,4)):
            with self.subTest(addr=address),self.assertRaises(ValueError):
                rows=parse_dump(o,7);k=bytes.fromhex(address);v=bytearray(rows[k]);v[offset]=value;rows[k]=bytes(v)
                candidate(_assemble(rows),f)
        with self.assertRaisesRegex(ValueError,"contiguous Parts"):
            candidate(bytes(source_size(9)),bytes(forge_size(9)))

    def test_five_part_actual_user_capture_still_blocked_by_arp(self):
        p=self.root/"dec26-user-149747"
        o,f=((p/n).read_bytes() for n in ("original.syx","forge-dpfm.bin"))
        with self.assertRaisesRegex(ValueError,"Arp scene recall"):
            candidate(o,f)

    def test_new_http_sizes(self):
        t=test_bridge.TrialEndpointTests();t.setUp()
        try:
            for count in range(5,9):
                o,f=self.load(f"synthetic{count}")
                raw=pack(">III",len(o),len(f),0)+o+f
                code,_=t.post(raw,path="/api/experimental-awm2-check");self.assertEqual(code,200)
                raw=pack(">III",len(o),len(f),len(self.clean))+o+f+self.clean
                code,body=t.post(raw,path="/api/experimental-awm2-audition");self.assertEqual(code,200);self.assertEqual(len(body),target_size(count))
        finally:t.tearDown()
