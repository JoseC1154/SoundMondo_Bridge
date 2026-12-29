# FILE: synth_intelligence/test_soft_attack.py
"""Structure-only synthetic inputs. No test data here represents a playable sound."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from legacy_m6_blocks import _bulk_packet
from legacy_sync_probe import parse_dump
from test_legacy_awm2_compatibility import _assemble
from . import soft_attack as recipe


def fixture():
    rows = {bytes.fromhex("0e2500"): b"", bytes.fromhex("007f00"): bytes([1, 0, 0, 0])}
    for i, size in enumerate((94,71,72,68,68,21,72,13,6,64,15,28,128,4,28,23,128,117,27)):
        rows[bytes((48, 64+i, 0))] = bytearray(size)
    for lane in (0, 16, 32, 48, 96):
        for i in range(8):
            rows[bytes((48, lane+i, 0))] = bytes(50)
    for i, size in enumerate((121,64,68,68,39,17,92)):
        rows[bytes((49, 16*i, 0))] = bytearray(size)
    for top, size in ((50,50),(51,50),(52,50),(53,50),(54,26),(65,103),(66,70)):
        for i in range(8):
            rows[bytes((top, 16*i, 0))] = bytearray(size)
    for addr, n in [("307000",4), ("307100",4), ("370000",128), ("380000",117), ("381000",27), ("0f2500",0)]:
        rows[bytes.fromhex(addr)] = bytearray(n)
    part = rows[bytes.fromhex("310000")]
    part[22:24] = bytes([1, 1])
    part[28:32] = bytes([1, 127, 0, 127])
    part[36] = 87
    rows[bytes.fromhex("304000")][56] = 102
    elem = rows[bytes.fromhex("412000")]
    elem[0], elem[40], elem[45], elem[51] = 1, 76, 7, 100
    elem[13:17] = bytes([0, 127, 1, 127])
    elem[59:63] = bytes([12, 24, 48, 72])
    return rows


def mock_conversion(source, forge):
    """Only stand in for the unavailable external conversion and full candidate gate."""
    rows = parse_dump(source, 7)
    native = {bytes.fromhex("06000100"): rows[bytes.fromhex("304000")][58:59] + bytes(28),
              bytes.fromhex("10000100"): bytes(81)}
    for i in range(8):
        elem = rows[bytes((65, 16*i, 0))]
        if elem[0]:
            native[bytes((32, 2, i, 0))] = recipe.amplitude(elem)
    for top, key in ((6, "305100"), (16, "380000")):
        for i in range(32):
            row = rows[bytes.fromhex(key)][9*i:9*i+9]
            data = bytes(18)
            if row and row[2]:
                dest = {59:60, 74:75, 77:78, 124:226}.get(row[2], 1)
                words = [1, row[0], dest, *row[3:8], row[8]*255//127]
                data = b"".join(bytes(divmod(n, 128)) for n in words)
            native[bytes((top, 5, i, 0))] = data
    if forge[0] == 2:
        row = bytearray(native[bytes.fromhex("20020100")])
        row[9] -= 1
        native[bytes.fromhex("20020100")] = bytes(row)
    elif forge[0] == 3:
        native[bytes.fromhex("06000100")] = bytes(29)
    elif forge[0]:
        native[bytes.fromhex("06000100")] = bytes(28) + b"\1"
    def boundary(n):
        body = bytes([13, n, 4, 0, 0])
        return bytes.fromhex("f043007f1c0005") + body + bytes([-sum(body)%128, 247])
    return boundary(4) + b"".join(_bulk_packet(a,v) for a,v in native.items()) + boundary(5)


class RecipeTests(unittest.TestCase):
    def setUp(self):
        self.raw = _assemble(fixture())
        self.forge = bytes(14969)
        self.args = self.raw, self.forge, recipe.digest(self.raw), recipe.BRIEF
        self.assertEqual(len(self.raw), 8682)

    def test_real_gate_rejects_synthetic_placeholder(self):
        with self.assertRaises(ValueError):
            recipe.design(*self.args)

    def test_reject_hash_brief_type_size_and_checksum(self):
        for i, value in [(0, bytearray(self.raw)), (0, self.raw[:-1]), (1, b"bad"),
                         (2, "other"), (3, recipe.BRIEF + " and boost gain")]:
            with self.assertRaises(ValueError):
                recipe.design(*self.args[:i], value, *self.args[i+1:])
        bad = self.raw[:-2] + bytes([self.raw[-2]^1, 247])
        with self.assertRaises(ValueError):
            recipe.design(bad, self.forge, recipe.digest(bad), recipe.BRIEF)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_reversible_exact_attack_diff_and_conversion(self):
        draft, report = recipe.design(*self.args)
        self.assertEqual(report["elements"][0]["element"], 3)
        self.assertFalse(report["sync_authorized"])
        self.assertEqual(report["draft_conversion"], "pending")
        self.assertEqual(len(report["byte_diff"]), 2)
        restored = bytearray(draft)
        for change in report["byte_diff"]:
            self.assertEqual(restored[change["offset"]], change["new"])
            restored[change["offset"]] = change["old"]
        self.assertEqual(bytes(restored), self.raw)
        expected = fixture()
        expected[bytes.fromhex("412000")][45] = 11
        self.assertEqual(draft, _assemble(expected))
        with self.assertRaisesRegex(ValueError, "fresh draft conversion"):
            recipe.verify(*self.args, draft, self.forge)
        checked = recipe.verify(*self.args, draft, self.forge[:-1] + b"\1")
        self.assertEqual(checked["changes"][0]["native_address"], "20020200")
        self.assertFalse(checked["sync_authorized"])
        with self.assertRaisesRegex(ValueError, "native conversion diff"):
            recipe.verify(*self.args, draft, b"\1" + self.forge[1:])
        with self.assertRaisesRegex(ValueError, "Wrong draft"):
            recipe.verify(*self.args, self.raw, self.forge)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_reject_unreviewed_context(self):
        for addr, offset, value in [("304000",58,1), ("310000",49,1), ("310000",23,0),
                                     ("310000",24,1), ("310000",28,2), ("310000",36,0),
                                     ("412000",0,0), ("411000",0,1), ("412000",45,25),
                                     ("412000",18,1), ("412000",50,110), ("310000",63,1), ("412000",15,0), ("412000",1,1), ("380000",2,54)]:
            rows = fixture()
            rows[bytes.fromhex(addr)][offset] = value
            raw = _assemble(rows)
            with self.subTest(addr=addr, offset=offset), self.assertRaises(ValueError):
                recipe.design(raw, self.forge, recipe.digest(raw), recipe.BRIEF)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_cli_separate_files_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, forge, out = root/"input.syx", root/"input.bin", root/"new"
            src.write_bytes(self.raw)
            forge.write_bytes(self.forge)
            argv = ["recipe", str(src), str(forge), "--authorized-sha256", recipe.digest(self.raw),
                    "--brief", recipe.BRIEF, "--new-directory", str(out)]
            with patch("sys.argv", argv), patch("builtins.print"):
                recipe.main()
                with patch("sys.stderr"), self.assertRaises(SystemExit):
                    recipe.main()
            self.assertEqual(src.read_bytes(), self.raw)
            manifest = json.loads((out/"manifest.json").read_text())
            self.assertEqual(recipe.digest((out/"soft-attack-draft.syx").read_bytes()), manifest["draft_sha256"])

    def inputs(self, rows):
        raw = _assemble(rows)
        return raw, self.forge, recipe.digest(raw), recipe.BRIEF

    @patch.object(recipe, "candidate", mock_conversion)
    def test_release_independent_of_rise(self):
        for release in (1, 100):
            for attack in (110, 10, 20):
                with self.subTest(release=release, initial=20, attack=attack):
                    rows = fixture()
                    key = bytes.fromhex("412000")
                    rows[key][49:52] = bytes([release, 20, attack])
                    if attack <= 20:
                        with self.assertRaisesRegex(ValueError, "rising"):
                            recipe.design(*self.inputs(rows))
                    else:
                        draft, _ = recipe.design(*self.inputs(rows))
                        self.assertEqual(parse_dump(draft, 7)[key][49:52], rows[key][49:52])

    def layered(self):
        rows = fixture()
        rows[bytes.fromhex("304000")][58] = 1
        quiet = rows[bytes.fromhex("411000")] = rows[bytes.fromhex("412000")].copy()
        quiet[40], quiet[45], quiet[29] = 0, 0, 3
        quiet[13:17] = bytes([30, 90, 15, 115])
        rows[bytes.fromhex("380000")][:18] = bytes([8,0,59,0,1,0,0,0,90, 1,0,77,0,1,0,0,1,52])
        rows[bytes.fromhex("305100")][:9] = bytes([9,0,124,0,1,0,0,0,97])
        return rows

    @patch.object(recipe, "candidate", mock_conversion)
    def test_layered_review_and_exact_conversion(self):
        rows = self.layered()
        args = self.inputs(rows)
        options = dict(reviewed_controls=True, common_portamento_off=True)
        for kwargs in (dict(reviewed_controls=True), dict(common_portamento_off=True),
                       dict(reviewed_controls=1, common_portamento_off=True)):
            with self.assertRaises(ValueError):
                recipe.design(*args, **kwargs)
        draft, report = recipe.design(*args, **options)
        rows[bytes.fromhex("304000")][58] = 0
        rows[bytes.fromhex("411000")][45] = 4
        rows[bytes.fromhex("412000")][45] = 11
        self.assertEqual(draft, _assemble(rows))
        self.assertEqual(len(report["byte_diff"]), 6)
        self.assertEqual(report["controllers"]["assignment_counts"], {"part":2, "common":1})
        self.assertEqual(report["elements"][0]["level_slots"], [1])
        self.assertFalse(report["controllers"]["direct_attack"])
        self.assertEqual(report["gain_changes"], [])
        checked = recipe.verify(*args, draft, self.forge[:-1]+bytes([1]), **options)
        self.assertEqual([c["native_offset"] for c in checked["changes"]], [0,9,9])
        for marker in (1, 2):
            with self.assertRaisesRegex(ValueError, "native conversion diff"):
                recipe.verify(*args, draft, bytes([marker])+self.forge[1:], **options)
        with self.assertRaisesRegex(ValueError, "glide mismatch"):
            recipe.design(args[0], bytes([3])+self.forge[1:], *args[2:], **options)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_layered_reject_unknown_or_uncontrolled(self):
        for addr, index, value in (("411000",29,2), ("380000",8,64), ("380000",11,94),
                                   ("305100",2,100), ("411000",50,101), ("411000",13,95),
                                   ("411000",15,120), ("412000",40,0), ("310000",49,1)):
            rows = self.layered()
            rows[bytes.fromhex(addr)][index] = value
            with self.subTest(addr=addr, index=index), self.assertRaises(ValueError):
                recipe.design(*self.inputs(rows), reviewed_controls=True, common_portamento_off=True)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_layered_cli_both_stages(self):
        raw, forge, digest, brief = self.inputs(self.layered())
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, original, fresh, out = root/"s", root/"f", root/"f2", root/"draft"
            src.write_bytes(raw)
            original.write_bytes(forge)
            fresh.write_bytes(forge[:-1]+bytes([1]))
            argv = ["recipe", str(src), str(original), "--authorized-sha256", digest,
                    "--brief", brief, "--reviewed-controls", "--common-portamento-off"]
            with patch("sys.argv", argv + ["--new-directory", str(out)]), patch("builtins.print"):
                recipe.main()
            draft = out/"soft-attack-draft.syx"
            with patch("sys.argv", argv + ["--verify", str(draft), str(fresh)]), patch("builtins.print") as log:
                recipe.main()
            report = json.loads(log.call_args.args[0])
            self.assertEqual(report["draft_conversion"], "ordered native payloads checked")
            self.assertEqual(len(report["warnings"]), 1)
            self.assertFalse(report["sync_authorized"])
            self.assertEqual(src.read_bytes(), raw)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_direct_attack_always_rejected(self):
        for mask in (1, 3):
            rows = self.layered()
            rows[bytes.fromhex("380000")][11] = 74
            rows[bytes.fromhex("411000")][29] = mask
            with self.subTest(mask=mask), self.assertRaisesRegex(ValueError, "Direct Element"):
                recipe.design(*self.inputs(rows), reviewed_controls=True, common_portamento_off=True)

    @patch.object(recipe, "candidate", mock_conversion)
    def test_eight_elements_no_routes(self):
        rows = fixture()
        rows[bytes.fromhex("304000")][58] = 1
        template = rows[bytes.fromhex("412000")]
        for i in range(8):
            key = bytes((65, 16*i, 0))
            rows[key] = template.copy()
            rows[key][45] = 3*i+3
        args = self.inputs(rows)
        draft, report = recipe.design(*args, common_portamento_off=True)
        self.assertEqual(len(report["byte_diff"]), 18)
        rows[bytes.fromhex("304000")][58] = 0
        for i in range(8):
            rows[bytes((65, 16*i, 0))][45] += 4
        self.assertEqual(draft, _assemble(rows))
        recipe.verify(*args, draft, self.forge[:-1]+bytes([1]), common_portamento_off=True)
