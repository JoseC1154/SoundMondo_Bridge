from hashlib import sha256
from pathlib import Path
from struct import pack
import os
import unittest
from sound_designer import inspect, edit, verify
from legacy_awm2_generic_trial import candidate
from legacy_sync_probe import parse_dump
import test_bridge


@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"),"separate authorized fixture root required")
class SoundDesignerTests(unittest.TestCase):
    def setUp(self):
        root=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])
        self.o,self.f=((root/"dec26-wavecatalog/designed3"/n).read_bytes() for n in ("original.syx","forge-dpfm.bin"))
        self.df=(root/"dec26-designer/pad15/forge-dpfm.bin").read_bytes()
        self.levels=bytes((74,40,15))

    def test_original_named_layers(self):
        info=inspect(self.o,self.f)
        self.assertEqual(info["title"],"Warm EP Str Pad")
        self.assertEqual(info["parts"],[
            {"part":1,"name":"Warm EP","volume":74},
            {"part":2,"name":"Soft Strings","volume":40},
            {"part":3,"name":"Soft Pad","volume":45},
        ])

    def test_pad_only_exact_source_and_native_diff(self):
        raw=edit(self.o,self.f,self.levels)
        a,b=parse_dump(self.o,7),parse_dump(raw,7)
        diff=[(key,i,x,y) for key,v in a.items() for i,(x,y) in enumerate(zip(v,b[key])) if x!=y]
        self.assertEqual(diff,[(bytes.fromhex("310200"),36,45,15)])
        report=verify(self.o,self.f,self.df,self.levels)
        self.assertEqual(report["changes"],[{"part":3,"from":45,"to":15}])
        self.assertEqual(report["draft_sha256"],sha256(raw).hexdigest())
        self.assertEqual(report["candidate_sha256"],"217896963830c401774653f394617eddb280cda278fa4a393ea7fb91ccbda73a")
        a,b=parse_dump(candidate(self.o,self.f),13),parse_dump(candidate(raw,self.df),13)
        diff=[(key,i,x,y) for key,v in a.items() for i,(x,y) in enumerate(zip(v,b[key])) if x!=y]
        self.assertEqual(diff,[(bytes.fromhex("12000200"),17,45,15)])
        self.assertEqual(edit(self.o,self.f,bytes((74,40,45))),self.o)
        self.assertEqual(sha256(self.o).hexdigest(),"bf7303610e76bff52c75e4b6a670dfdc5921f133567fd3fa232e5ebf2a31f7c9")

    def test_no_id_pin_for_other_contiguous_awm2_layouts(self):
        root=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])
        for folder,count in (("dec26-general/88583",1),("dec26-multi/designed2",2),("dec26-multi/synthetic4",4)):
            p=root/folder
            o,f=((p/n).read_bytes() for n in ("original.syx","forge-dpfm.bin"))
            info=inspect(o,f)
            self.assertEqual(len(info["parts"]),count)
            levels=bytes([p["volume"] for p in info["parts"][:-1]]+[0])
            a,b=parse_dump(o,7),parse_dump(edit(o,f,levels),7)
            self.assertEqual(list(a),list(b))
            self.assertEqual([k for k in a if a[k]!=b[k]],[bytes((0x31,count-1,0))])
            self.assertEqual(b[bytes((0x31,count-1,0))][36],0)

    def test_malformed_and_stale_drafts_rejected(self):
        for levels in (b"",bytes((74,40,128)),bytes((74,40,15,10))):
            with self.assertRaises(ValueError):edit(self.o,self.f,levels)
        corrupted=bytearray(self.o);corrupted[20]^=1
        with self.assertRaises(ValueError):edit(bytes(corrupted),self.f,self.levels)
        with self.assertRaises(ValueError):verify(self.o,self.f,self.f,self.levels)
        with self.assertRaises(ValueError):verify(self.o,self.f,self.df,bytes((74,40,16)))

    def test_server_endpoints(self):
        t=test_bridge.TrialEndpointTests();t.setUp()
        def post(mode,records,origin=None):
            body=pack(">IIII",*(len(x) for x in records))+b"".join(records)
            return t.post(body,path="/api/designer-"+mode,**({"origin":origin} if origin else {}))
        try:
            code,data=post("inspect",(self.o,self.f,b"",b""));self.assertEqual(code,200)
            code,data=post("draft",(self.o,self.f,b"",self.levels));self.assertEqual(code,200)
            self.assertEqual(data,edit(self.o,self.f,self.levels))
            code,data=post("verify",(self.o,self.f,self.df,self.levels));self.assertEqual(code,200)
            code,data=post("verify",(self.o,self.f,self.f,self.levels));self.assertEqual(code,400)
            code,data=post("draft",(self.o,self.f,b"",b"\0"));self.assertEqual(code,400)
            self.assertEqual(post("inspect",(self.o,self.f,b"",b""),"https://untrusted.example")[0],403)
        finally:t.tearDown()
