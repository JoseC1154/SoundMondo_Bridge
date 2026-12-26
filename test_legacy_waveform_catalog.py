"""Catalog and independent source/Forge wave checks."""
from pathlib import Path
import os
import unittest
from hashlib import sha256
from audit_waveform_catalog import audit, match_catalogs, read_catalog, ranges
from legacy_waveform_catalog import DOCUMENTED_INSTRUMENT_WAVEFORMS as W, RANGES
from legacy_awm2_compatibility import _VERIFIED_WAVEFORMS
from legacy_awm2_third_audit import DOCUMENTED_WAVEFORMS
from legacy_awm2_generic_trial import candidate
from legacy_sync_probe import parse_dump
from test_legacy_awm2_compatibility import _assemble


class WaveCatalogTests(unittest.TestCase):
    def test_map_count_unique_and_known(self):
        self.assertEqual(len(W), 1825)
        self.assertEqual(len(set(W.values())), len(W))
        self.assertEqual(sum(stop-start+1 for start,stop,_ in RANGES), len(W))
        self.assertEqual(ranges(W), list(RANGES))
        for key,value in (_VERIFIED_WAVEFORMS | DOCUMENTED_WAVEFORMS).items():
            self.assertEqual(W.get(key,value), value)
        self.assertEqual([W[i] for i in (166, 1046, 2108)], [281, 1119, 2191])

    def test_ambiguity_category_and_forge_mismatch_excluded(self):
        good=("EP", "Keys", "Rd")
        duplicated=("Strings", "Strng", "Ensem")
        bad=("Loop", "M.EFX", "EFX")
        wrong=("Bass", "Bass", "SynBs")
        other=("Organ", "Organ", "Tone")
        s={1:good,2:duplicated,3:bad,4:wrong,5:other,6:other}
        t={11:good,12:duplicated,13:bad,14:wrong,15:other,16:duplicated}
        f={"1":11,"2":12,"3":13,"4":13,"5":15,"6":15}
        self.assertEqual(match_catalogs(s,t,f,{k:"EXACT_NAME" for k in f}), {1:11})
        self.assertEqual(match_catalogs(s,t,f,{k:"FUZZY" for k in f}), {})

    def test_catalog_parser_fail_closed(self):
        valid="\fWaveform List\n1    EP    Keys    Rd"
        self.assertEqual(read_catalog(valid,1),{1:("EP","Keys","Rd")})
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            read_catalog(valid,2)
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            read_catalog(valid+valid,1)
        with self.assertRaisesRegex(ValueError,"Unparsed"):
            read_catalog(valid+"\n2    Missing",2)


@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"), "separate fixture root required")
class WaveCatalogFixtureTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])
        self.demo=self.root/"dec26-wavecatalog/designed3"

    def test_full_document_audit_reproducible(self):
        docs=self.root/"dec25-docs"
        if not all((docs/f).exists() for f in ("modx.txt","m6.txt")):
            self.skipTest("local data lists required")
        self.assertEqual(audit((docs/"modx.txt").read_text(),(docs/"m6.txt").read_text(),
                               (self.root/"dec26-multi/designed2/forge.html").read_text()), W)

    def test_original_three_layer_demo(self):
        if not self.demo.exists(): self.skipTest("separate demo fixture required")
        o,f=((self.demo/n).read_bytes() for n in ("original.syx","forge-dpfm.bin"))
        raw=candidate(o,f)
        r=parse_dump(raw,13)
        self.assertEqual(sha256(raw).hexdigest(),"f0418d00a7260099b5c84a4c6419b4ade10afcf975a3648e3cfee255bd712ddf")
        self.assertEqual(len(r),537)
        self.assertEqual(r[bytes.fromhex("06000000")].rstrip(b"\0"),b"Warm EP Str Pad")
        for p,(wave,vol) in enumerate(((281,74),(1119,40),(2191,45))):
            self.assertEqual(r[bytes((0x20+p,1,0,0))][4:6],bytes(divmod(wave,128)))
            self.assertEqual(r[bytes((0x10+p,0,2,0))][16:18],bytes((0,vol)))
        for source_wave in (167, 16383):
            modified=parse_dump(o,7)
            a=bytes.fromhex("410000");v=bytearray(modified[a])
            v[3:5]=bytes(divmod(source_wave,128));modified[a]=bytes(v)
            with self.assertRaisesRegex(ValueError,"waveform"):
                candidate(_assemble(modified),f)
