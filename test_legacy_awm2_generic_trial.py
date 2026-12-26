"""Independent generic AWM2 preflight, source mutation and HTTP regressions."""
from pathlib import Path
from hashlib import sha256
import json
import os
import unittest
from struct import pack
from legacy_awm2_generic_trial import candidate, guarded_candidate, preflight, SIZES
from legacy_sync_probe import parse_dump
from test_legacy_awm2_compatibility import _assemble
import test_bridge


class GenericShapeTests(unittest.TestCase):
    def test_bad_source_sizes(self):
        with self.assertRaisesRegex(ValueError,"contiguous Parts"):
            candidate(b"bad",b"bad")
    def test_unverified_baseline(self):
        with self.assertRaisesRegex(ValueError,"verified Init"):
            guarded_candidate(bytes(SIZES[0]),bytes(SIZES[1]),bytes(SIZES[2]))


@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"),"separate authorized fixture root missing")
class GenericFixtureTests(unittest.TestCase):
    def setUp(self):
        path=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])
        self.original=(path/"dec26-general/88583/original.syx").read_bytes()
        self.forge=(path/"dec26-general/88583/forge-dpfm.bin").read_bytes()
        self.clean=(path/"dec25-capture/second/MONTAGE-M-capture 12_24 2.syx").read_bytes()
    def changed(self,address,offset,value):
        rows=parse_dump(self.original,7)
        addr=bytes.fromhex(address);row=bytearray(rows[addr]);row[offset]=value;rows[addr]=bytes(row)
        return _assemble(rows)
    def test_independent_unpinned_performance(self):
        raw=guarded_candidate(self.original,self.forge,self.clean)
        p=preflight(self.original,self.forge)
        self.assertEqual(p["packets"],261)
        self.assertEqual(p["bytes"],17418)
        self.assertEqual(p["candidate_sha256"],sha256(raw).hexdigest())
        self.assertEqual(p["candidate_sha256"],"cd0d088dd36fa5833f22f6f48d1b375a02962f36096029a72233a8d81940bf34")
    def test_same_schema_different_title_no_pin(self):
        rows=parse_dump(self.original,7)
        key=bytes.fromhex("304000")
        title=b"Independent AWM2".ljust(20,b" ")
        rows[key]=title+rows[key][20:]
        f=bytearray(self.forge);f[4:24]=title
        raw=guarded_candidate(_assemble(rows),bytes(f),self.clean)
        self.assertTrue(parse_dump(raw,13)[bytes.fromhex("06000000")].startswith(b"Independent AWM2"))
    def test_unverified_source_mutations(self):
        for address,offset,value in [('410000',1,1),('380000',2,48),('304700',3,1),
                                      ('304c00',5,1),('410000',8,2),('304100',4,127)]:
            with self.subTest(address=address,offset=offset),self.assertRaises(ValueError):
                candidate(self.changed(address,offset,value),self.forge)
    def test_wrong_forge_record(self):
        f=bytearray(self.forge);f[4]^=1
        with self.assertRaises(ValueError):
            candidate(self.original,bytes(f))
    def test_forged_effect_rejected(self):
        f=bytearray(self.forge);f[376+4]^=1
        with self.assertRaisesRegex(ValueError,"effect"):
            candidate(self.original,bytes(f))


@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"),"separate authorized fixture root missing")
class GenericHTTPTests(unittest.TestCase):
    def test_real_endpoints(self):
        fixtures=GenericFixtureTests();fixtures.setUp()
        test=test_bridge.TrialEndpointTests();test.setUp()
        try:
            o,f,b=fixtures.original,fixtures.forge,fixtures.clean
            check="/api/experimental-awm2-check";send="/api/experimental-awm2-audition"
            pre=pack(">III",len(o),len(f),0)+o+f
            body=pack(">III",len(o),len(f),len(b))+o+f+b
            code,data=test.post(pre,path=check)
            self.assertEqual(code,200);p=json.loads(data)
            code,data=test.post(body,path=send)
            self.assertEqual(code,200);self.assertEqual(sha256(data).hexdigest(),p["candidate_sha256"])
            for payload,path in [(pre[:-1],check),(body[:-1],send),(body[:-len(b)]+bytes(len(b)),send)]:
                code,data=test.post(payload,path=path);self.assertEqual(code,400)
                self.assertIn("error",json.loads(data))
            self.assertEqual(test.post(pre,"https://untrusted.example",path=check)[0],403)
        finally:
            test.tearDown()


@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"),"separate authorized fixture root missing")
class MultiFixtureTests(unittest.TestCase):
    def setUp(self):
        self.path=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])/"dec26-multi"
        if not (self.path/"designed2/original.syx").exists():
            self.skipTest("separate multi-Part source fixtures missing")
    def load(self,name):
        p=self.path/name
        return (p/"original.syx").read_bytes(),(p/"forge-dpfm.bin").read_bytes()
    def test_two_three_four_part_shapes_and_mix(self):
        from legacy_awm2_generic_trial import target_size,target_count
        for count in (2,3,4):
            with self.subTest(count=count):
                o,f=self.load(f"synthetic{count}");r=preflight(o,f)
                self.assertEqual(r["parts"],count)
                self.assertEqual(r["bytes"],target_size(count))
                self.assertEqual(r["packets"],target_count(count))
                d=parse_dump(candidate(o,f),13)
                for p in range(1,count):
                    self.assertEqual(d[bytes((16+p,0,2,0))][16:18],bytes((0,60+5*p)))
    def test_designed_two_part_sound(self):
        o,f=self.load("designed2")
        raw=candidate(o,f); d=parse_dump(raw,13)
        self.assertEqual(sha256(raw).hexdigest(),"748c4684efe3b80b27a5d9a36106666636458730de8346caf36ced85572b8051")
        self.assertEqual(len(d),399)
        self.assertEqual(d[bytes.fromhex("10000200")][16:18],bytes((0,75)))
        self.assertEqual(d[bytes.fromhex("11000200")][16:18],bytes((0,54)))
        self.assertEqual(d[bytes.fromhex("21010000")][4:6],bytes(divmod(2191,128)))
    def test_unverified_secondary_part_rejected(self):
        o,f=self.load("designed2")
        for addr,offset,value in [("410100",31,1),("381100",2,48),
                                  ("411100",1,1),("316100",0,1),("315100",0,1),
                                  ("311100",0,1),("314100",21,4)]:
            with self.subTest(addr=addr,offset=offset):
                r=parse_dump(o,7);a=bytes.fromhex(addr);v=bytearray(r[a]);v[offset]=value;r[a]=bytes(v)
                with self.assertRaises(ValueError):
                    candidate(_assemble(r),f)
    def test_unknown_reserved_actual_public_source_rejected(self):
        o,f=self.load("73693")
        with self.assertRaisesRegex(ValueError,"reserved field"):
            candidate(o,f)
    def test_mixed_sizes_rejected(self):
        o,_=self.load("synthetic2");_,f=self.load("synthetic3")
        with self.assertRaises(ValueError):
            candidate(o,f)
    def test_real_multi_http(self):
        from legacy_awm2_generic_trial import target_count
        tester=test_bridge.TrialEndpointTests();tester.setUp()
        try:
            baseline=(self.path.parent/"dec25-capture/second/MONTAGE-M-capture 12_24 2.syx").read_bytes()
            for count in (2,3,4):
                o,f=self.load(f"synthetic{count}")
                pre=pack(">III",len(o),len(f),0)+o+f
                code,body=tester.post(pre,path="/api/experimental-awm2-check")
                self.assertEqual(code,200);r=json.loads(body)
                self.assertEqual(r["packets"],target_count(count))
                data=pack(">III",len(o),len(f),len(baseline))+o+f+baseline
                code,raw=tester.post(data,path="/api/experimental-awm2-audition")
                self.assertEqual(code,200);self.assertEqual(sha256(raw).hexdigest(),r["candidate_sha256"])
        finally:
            tester.tearDown()
