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
        with self.assertRaisesRegex(ValueError,"single-Part"):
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
