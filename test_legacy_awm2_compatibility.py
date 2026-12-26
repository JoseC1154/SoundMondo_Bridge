"""Unit checks plus opt-in regressions on separately supplied test fixtures."""
from pathlib import Path
from hashlib import sha256
import os
import unittest

from legacy_awm2_compatibility import classify, _build, _effect, source_schema
from legacy_sync_probe import parse_dump
import legacy_audition_candidate as ruben
import legacy_cj_trial as cj


def _packet(address, payload):
    body=b"\x07"+address+payload
    return b"\xf0\x43\0\x7f\x1c"+bytes(divmod(len(body),128))+body+bytes((-sum(body)%128,0xf7))


def _assemble(rows):
    return b"".join(_packet(a,v) for a,v in rows.items())


class ClassifierTests(unittest.TestCase):
    def test_malformed_and_wrong_model_fail_closed(self):
        for raw in (b"",b"not sysex",b"\xf0\xf7"):
            r=classify(raw,b"")
            self.assertEqual(r["status"],"unsupported")
            self.assertFalse(r["ready_for_midi"])

    def test_unknown_effect_and_unknown_parameter_rejected(self):
        with self.assertRaisesRegex(ValueError,"Unverified effect"):
            _effect(bytes(71),71,{0x0100})
        with self.assertRaisesRegex(ValueError,"parameter combination"):
            _effect(b"\x01\0"+bytes(69),71,{0x0100})

    def test_incomplete_or_unexpected_source_inventory(self):
        with self.assertRaisesRegex(ValueError,"inventory"):
            source_schema({bytes.fromhex("0e2500"):b""},(0,))

    def test_effect_meter_only_normalized_and_forge_mismatch_blocks(self):
        from legacy_awm2_third_audit import audit_effect
        values=[66,97,2,101,96,1,0,0,0,0,79]+[0]*13
        raw=b"\x08\0\0"+b"".join(bytes(divmod(v,128)) for v in values)+bytes(17)
        forge=b"\0\x08\0\0"+b"".join(v.to_bytes(2,"little") for v in values)
        result=audit_effect(raw,forge,0)
        self.assertEqual(result[14:16],b"\0\0")
        self.assertEqual(result[:14]+result[16:],(raw[:2]+b"\0"+raw[2:51])[:14]+(raw[:2]+b"\0"+raw[2:51])[16:])
        with self.assertRaisesRegex(ValueError,"Source/Forge"):
            audit_effect(raw,forge[:-1]+b"\x01",0)

    def test_nonzero_optional_state_not_ignored(self):
        with self.assertRaisesRegex(ValueError,"optional state"):
            source_schema({bytes.fromhex("307000"):b"\0\0\0\1"},(0,))


@unittest.skipUnless(os.getenv("SMBRIDGE_FIXTURE_ROOT"),"separate authorized fixture root not configured")
class SuppliedFixtureTests(unittest.TestCase):
    def load(self,name):
        d=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])/name
        return (d/"original.syx").read_bytes(),(d/"forge-dpfm.bin").read_bytes()

    def test_ruben_rebuild_exact_bytes(self):
        original,forge=self.load("dec25-input")
        raw,parts,proven=_build(original,forge)
        self.assertTrue(proven)
        self.assertEqual(raw,ruben.candidate(original,forge)[0])
        self.assertEqual(parts,(0,1,2,7))

    def test_cj_rebuild_exact_bytes(self):
        original,forge=self.load("dec25-cj-pad")
        raw,parts,proven=_build(original,forge)
        self.assertTrue(proven)
        self.assertEqual(raw,cj.candidate(original,forge))
        self.assertEqual(parts,(0,1,2,3))

    def test_new_title_without_pins_remains_offline(self):
        original,forge=self.load("dec25-input")
        rows=parse_dump(original,7)
        key=bytes.fromhex("304000")
        title=b"Compatibility Test".ljust(20,b" ")
        rows[key]=title+rows[key][20:]
        modified=bytearray(forge)
        modified[4:24]=title
        r=classify(_assemble(rows),bytes(modified))
        self.assertEqual(r["status"],"offline_candidate",r)
        self.assertFalse(r["ready_for_midi"])
        self.assertEqual(r["packets"],1219)

    def test_new_source_cannot_reuse_cj_special_super_knob_policy(self):
        original,forge=self.load("dec25-cj-pad")
        rows=parse_dump(original,7)
        key=bytes.fromhex("304000")
        title=b"Compatibility Test".ljust(20,b" ")
        rows[key]=title+rows[key][20:]
        f=bytearray(forge);f[4:24]=title
        r=classify(_assemble(rows),bytes(f))
        self.assertEqual(r["status"],"unsupported")
        self.assertIn("Super Knob",r["reason"])

    def test_unverified_waveform_and_effect_parameter(self):
        original,forge=self.load("dec25-input")
        rows=parse_dump(original,7)
        key=next(k for k,v in rows.items() if k[0]==0x41 and v[0])
        row=bytearray(rows[key]);row[3:5]=b"\x7f\x7f";rows[key]=bytes(row)
        r=classify(_assemble(rows),forge)
        self.assertEqual(r["status"],"unsupported")
        self.assertIn("waveform",r["reason"])
        rows=parse_dump(original,7)
        key=bytes.fromhex("304100")
        row=bytearray(rows[key]);row[4]^=1;rows[key]=bytes(row)
        r=classify(_assemble(rows),forge)
        self.assertEqual(r["status"],"unsupported")
        self.assertIn("effect",r["reason"].lower())

    def test_third_tutorial_candidate(self):
        from legacy_awm2_tutorial_trial import guarded_candidate,CANDIDATE_SHA
        if not (Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])/"dec26-third/93680/original.syx").exists():
            self.skipTest("separate tutorial fixture missing")
        original,forge=self.load("dec26-third/93680")
        base=Path(os.environ["SMBRIDGE_FIXTURE_ROOT"])/"dec25-capture/second/MONTAGE-M-capture 12_24 2.syx"
        if not base.exists():self.skipTest("separate baseline missing")
        r=classify(original,forge)
        self.assertEqual(r["status"],"offline_candidate")
        self.assertEqual(r["candidate_sha256"],CANDIDATE_SHA)
        self.assertEqual(len(guarded_candidate(original,forge,base.read_bytes())),17418)
        with self.assertRaisesRegex(ValueError,"verified Init"):
            guarded_candidate(original,forge,b"bad baseline")
        with self.assertRaisesRegex(ValueError,"independently audited"):
            guarded_candidate(original+b"bad",forge,base.read_bytes())

    def test_existing_mixed_engine_examples_blocked(self):
        for name in ("131048","131050","131051","75241"):
            with self.subTest(name=name):
                r=classify(*self.load("dec25-other/"+name))
                self.assertEqual(r["status"],"unsupported",r)
                self.assertFalse(r["ready_for_midi"])
