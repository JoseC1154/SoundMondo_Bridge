# FILE: experiments/role_blend/test_blend.py
"""Synthetic MODX parameter fixtures. No sounds or library assets."""
import json
import os
import unittest
from unittest.mock import patch

from synth_intelligence.test_soft_attack import fixture
from test_legacy_awm2_compatibility import _assemble
from . import blend


def rows(second=False):
    data = fixture()
    def row(addr):
        return data[bytes.fromhex(addr)]
    part = row("310000")
    part[:5] = b"Bravo" if second else b"Alpha"
    part[34:38] = bytes((64,64,78 if second else 87,64))
    part[44] = 127
    part[45] = 64
    part[54] = 1
    row("315000")[1] = 127
    common = row("304000")
    common[:5] = b"TestB" if second else b"TestA"
    common[31:44] = bytes([64])*13
    common[44:46] = bytes((0,120))
    common[91:93] = bytes((1,0))
    row("304500")[:] = bytes([64,20,10,0,64,24,10,0,64,24,10,0,64,24,10,0,64,35,10,0,0])
    row("304700")[7:11] = bytes([1,0,1,0])
    row("304800")[2:] = bytes([64])*4
    for lane in range(4):
        row("304900")[16*lane+8:16*lane+10] = bytes([1,127])
    row("304a00")[8:10] = bytes([1,127])
    audio = row("304e00")
    audio[2],audio[5],audio[8],audio[22] = 64,1,64,125
    audio[12:22] = bytes([0,64,64,10,0,0,64,64,10,64])
    row("304f00")[2],row("304f00")[22] = 64,125
    for addr in ("304200","304300","304400","304600","312000","313000"):
        row(addr)[67] = 127
    row("304100")[:2] = b"\x01\x30"
    row("304600")[:2] = b"\x08\x20"
    for addr, values in (("304100",{2:1,3:1,4:1,5:42,11:1,13:1,14:3,15:60}),
                         ("304600",{1:1,2:82,5:16,6:82,8:1,10:82,11:1,12:16,13:1,14:1,15:1,16:1})):
        for i,v in values.items():
            row(addr)[2*i+2] = v
    arp = row("316000")
    arp[11],arp[12],arp[16],arp[30],arp[31] = 1,127,1,64,64
    arp[36:68] = bytes([1,0])*16
    for i in range(8):
        el = data[bytes((65,16*i,0))]
        el[3:5] = bytes(divmod(2092 if second else 2117,128))
        el[5:8] = bytes((1,1,0))
        el[13:17] = bytes((0,127,1,127))
        el[37],el[73] = 10,64
        el[59:63] = bytes((12,24,48,72))
        data[bytes((66,16*i,0))][36:40] = bytes((12,24,48,72))
    return data


def layers(count):
    data = rows()
    footer = data.pop(bytes.fromhex("0f2500"))
    for p in range(1, count):
        for (top,index,end), row in rows(True).items():
            if 49 <= top <= 56 or top in (65,66):
                data[bytes((top,index+p,end))] = bytearray(row)
    data[bytes.fromhex("0f2500")] = footer
    return data


def request(source):
    return dict(schema="role-blend/2", authorized_playable_sha256=blend._hash(source),
                current_sha256=blend._hash(source),
                groups=[dict(role="lead-keys", parts=[1], reduce=0),
                        dict(role="support-pad", parts=[2], reduce=8)])


def run(source, intent, current=None):
    return blend.plan(source, intent, current=current, forge_path=os.getenv("PAIR_FORGE_HTML"),
                      chromium=os.getenv("CHROMIUM_PATH"))


class Tests(unittest.TestCase):
    def test_intent(self):
        source = _assemble(layers(2))
        for key,value in (("parts",[1]),("parts",[True]),("parts",[2,2]),("parts",[3]),("parts",[]),
                          ("reduce",True),("reduce",2.0),("reduce",-1),("reduce",17),("reduce",0),
                          ("role","lead-keys"),("role","piano?"),("extra",1)):
            intent = request(source)
            intent["groups"][1][key] = value
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                run(source,intent)
        intent = request(source)
        intent["groups"][0]["reduce"] = 1
        with self.assertRaises(ValueError):
            run(source,intent)
        with self.assertRaises(ValueError):
            json.loads('{"role":"lead","role":"bass"}',object_pairs_hook=blend._unique)

    def test_source_binding_and_framing(self):
        source = _assemble(layers(2))
        for raw in (source[:-1], _assemble(layers(1)), _assemble(layers(9)), bytes(len(source))):
            with self.assertRaises(ValueError):
                run(raw,request(raw))
        with self.assertRaises(ValueError):
            run(_assemble(layers(3)), request(source))

    def test_unselected_conflicts_and_silence(self):
        for addr,i,value in (("310200",24,1),("310200",23,0),("310200",36,0),("310100",36,8),
                             ("310200",34,63),("310200",28,2),("310200",63,1),("310200",44,0),
                             ("314200",12,1),("316200",3,1),("315200",0,1),("312200",67,0),
                             ("304200",67,0),("360200",0,1),("305100",2,124),("381200",2,59),
                             ("380100",2,59),("412200",13,1),("412200",16,126),("412200",51,0),
                             ("412200",17,1),("412200",40,0),("412200",12,1)):
            data = layers(3)
            data[bytes.fromhex(addr)][i] = value
            raw = _assemble(data)
            with self.subTest(addr=addr,i=i), patch.object(blend,"pinned",side_effect=AssertionError), self.assertRaises(ValueError):
                run(raw,request(raw))

    @unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"), "Requires pinned Forge and Chromium")
    def test_real_forge(self):
        for n in (2,8):
            raw = _assemble(layers(n))
            intent = request(raw)
            group = intent["groups"][1]
            if n == 8:
                group.update(parts=[2,8], reduce=16)
            with self.subTest(count=n), patch.object(blend.mixer,"edit",wraps=blend.mixer.edit) as edit:
                result = run(raw,intent)
                self.assertEqual(result["receipt"]["packets"],261+138*(n-1))
                self.assertEqual([c["part"] for c in result["receipt"]["changes"]],group["parts"])
                self.assertEqual(result["balance"][1]["proposed"],78-group["reduce"])
                restored = bytearray(edit._mock_wraps(*edit.call_args.args))
                for item in result["legacy_delta"]:
                    self.assertEqual(restored[item["offset"]],item["new"])
                    restored[item["offset"]] = item["old"]
                self.assertEqual(restored,raw)
                self.assertFalse(result["export_enabled"] or result["midi_authorized"])
                for row in result["balance"]:
                    if row["part"] not in group["parts"]:
                        self.assertEqual(row["original"],row["proposed"])

    def test_undo_rejects_wrong_locations_even_with_same_count(self):
        source = _assemble(layers(2))
        wrong = bytearray(source)
        wrong[13] ^= 1
        wrong[14] ^= 1
        with self.assertRaisesRegex(ValueError, "Unexpected legacy"):
            blend._undo(source,wrong,[{"part":2,"from":78,"to":70}])

    @unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"), "Requires pinned Forge and Chromium")
    def test_stale_second_conversion(self):
        from contextlib import contextmanager

        raw = _assemble(layers(2))
        @contextmanager
        def stale(path,chromium):
            from .forge import pinned
            with pinned(path,chromium) as convert:
                first = convert(raw)
                yield lambda _: first

        with patch.object(blend,"pinned",stale), self.assertRaises(ValueError):
            run(raw,request(raw))

    def test_cumulative_guards(self):
        original = _assemble(layers(3))
        for slot,level,reason in ((2,62,"cumulative reduction 24"), (2,69,"cumulative reduction 17"),
                                  (1,70,"cumulative reduction 17"), (3,61,"cumulative reduction 17"),
                                  (2,79,"exceeds its declared original")):
            rows = layers(3)
            rows[bytes((49,slot-1,0))][36] = level
            current = _assemble(rows)
            intent = request(original)
            intent["current_sha256"] = blend._hash(current)
            with self.subTest(slot=slot,level=level), self.assertRaisesRegex(ValueError,reason):
                run(original,intent,current)
        with self.assertRaisesRegex(ValueError,"current revision"):
            run(original,intent)
        with self.assertRaisesRegex(ValueError,"authorized"):
            run(current,intent,current)
        with self.assertRaisesRegex(ValueError,"current revision"):
            run(original,request(original),current)

    def test_lfo_depth_blocks(self):
        for dest in (11,14,17):
            data = layers(2)
            data[bytes.fromhex("314100")][dest:dest+2] = bytes((1,1))
            raw = _assemble(data)
            with self.assertRaisesRegex(ValueError,"nonzero LFO depth"):
                run(raw,request(raw))

    @unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"), "Requires pinned Forge and Chromium")
    def test_low_warning_and_zero_depth_destinations(self):
        data = layers(2)
        data[bytes.fromhex("310100")][36] = 17
        data[bytes.fromhex("314100")][11:19:3] = bytes((1,2,3))
        raw = _assemble(data)
        intent = request(raw)
        intent["groups"][1]["reduce"] = 16
        report = run(raw,intent)
        self.assertTrue(report["listening_required"])
        self.assertIn("Part 2 (support-pad) 17 → 1",report["warnings"][1])
        self.assertEqual(report["balance"][1]["proposed"],1)

    @unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"), "Requires pinned Forge and Chromium")
    def test_prior_revision_verified_and_reversible(self):
        original = _assemble(layers(2))
        data = layers(2)
        data[bytes.fromhex("310100")][36] = 70
        current = _assemble(data)
        intent = request(original)
        intent["current_sha256"] = blend._hash(current)
        report = run(original,intent,current)
        item = report["balance"][1]
        self.assertEqual([item[k] for k in ("original","current","proposed","prior_reduction","cumulative_reduction")],
                         [78,70,62,8,16])
        data[bytes.fromhex("310100")][36] = 62
        restored = bytearray(_assemble(data))
        for edits in (report["legacy_delta"],report["lineage"]["prior_legacy_delta"]):
            for edit in edits:
                self.assertEqual(restored[edit["offset"]],edit["new"])
                restored[edit["offset"]] = edit["old"]
        self.assertEqual(restored,original)
        data[bytes.fromhex("310100")][36:38] = bytes((70,65))
        unrelated = _assemble(data)
        intent["current_sha256"] = blend._hash(unrelated)
        with self.assertRaisesRegex(ValueError,"Unrelated revision edits"):
            run(original,intent,unrelated)
