# FILE: experiments/test_vst_structure.py
"""Generated patterns only. No plugin payloads or captured state."""
import json
from struct import pack
import unittest
from unittest.mock import patch

from . import ax_op1 as ax, vst_structure as v

MARK = bytes(range(32, 96))


def opaque(payload):
    return b"P"*72 + pack("<4sI", b"DPFM", len(payload)) + payload + b"UIDT" + b"T"*76


def fixture(payload):
    comp = opaque(payload)
    info = 48 + len(comp)
    header = pack("<4sI32sQ", b"VST3", 1, b"A"*32, info+152)
    index = pack("<4sI4sQQ4sQQ4sQQ", b"List", 3, b"Comp", 48, len(comp),
                 b"Cont", info, 0, b"Info", info, 152)
    return header + comp + b"I"*152 + index


def edit(data, offset, replacement):
    return data[:offset] + replacement + data[offset+len(replacement):]


class Structure(unittest.TestCase):
    def setUp(self):
        self.a = fixture(b"a"*4000 + MARK + b"z"*32)
        self.b = fixture(b"b"*870 + MARK + b"z"*34)

    def test_relocation(self):
        for left, right, sign in ((self.a, self.b, -1), (self.b, self.a, 1)):
            r = v.compare(left, right, anchor=MARK)
            for key in ("component_delta", "payload_delta", "file_delta"):
                self.assertEqual(r[key], sign*3128)
            self.assertEqual(r["anchor"]["delta"], sign*3130)
            self.assertEqual(r["anchor"]["trailing_size_delta"], -sign*2)
            self.assertTrue(r["uidt_region_equal"] and r["info_equal"] and r["prefix_equal"])
            self.assertFalse(r["payload_equal"])
            self.assertNotIn(MARK.decode(), json.dumps(r))

    def test_component_only(self):
        a, b = opaque(MARK+b"x"*20), opaque(b"x"*20+MARK)
        report = v.compare_components(a, b, anchor=MARK)
        self.assertEqual(report["component_delta"], 0)
        self.assertEqual(report["anchor"]["after_payload_offset"], 20)
        self.assertEqual(v.component(a)["payload_offset"], 80)
        self.assertEqual(v.inspect(fixture(MARK))["payload_offset"], 128)

    def test_boundaries(self):
        for bad in (None, bytearray(self.a), memoryview(self.b), b"", self.a+b"x",
                    self.a+self.b, b"x"*(v.LIMIT+1)):
            with self.assertRaises(ValueError):
                v.inspect(bad)
        for i in range(len(self.b)):
            with self.assertRaises(ValueError):
                v.inspect(self.b[:i])
        maximum = fixture(b"x"*(v.LIMIT-len(fixture(b""))))
        self.assertEqual(v.inspect(maximum)["file_size"], v.LIMIT)
        with self.assertRaises(ValueError):
            v.inspect(fixture(b"x"*(v.LIMIT-len(fixture(b""))+1)))

    def test_directory(self):
        data = self.a
        index = len(data)-68
        info = index-152
        for pos, replacement in (
                (0, b"VST2"), (4, pack("<I", 2)), (8, b"Z"), (39, b"\0"),
                (40, pack("<Q", index-1)), (40, b"\xff"*8), (index, b"list"),
                (index+4, pack("<I", 4)), (index+8, b"Cont"), (index+28, b"Comp"),
                (index+48, b"junk"), (index+12, pack("<Q", 47)), (index+20, b"\xff"*8),
                (index+32, pack("<Q", info+1)), (index+40, pack("<Q", 1)),
                (index+52, pack("<Q", info-1)), (index+60, pack("<Q", 151)),
                (index+60, pack("<Q", 153))):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                v.inspect(edit(data, pos, replacement))
        swapped = data[:index+8]+data[index+28:index+48]+data[index+8:index+28]+data[index+48:]
        with self.assertRaises(ValueError):
            v.inspect(swapped)
        with self.assertRaises(ValueError):
            v.compare(data, edit(data, 8, b"B"))

    def test_nested(self):
        for bad in (opaque(b""), opaque(MARK)[:-1], opaque(MARK)+b"x", opaque(MARK)[1:],
                    b"X"*v.LIMIT, edit(opaque(MARK), 72, b"XXXX"),
                    edit(opaque(MARK), 144, b"XXXX")):
            with self.assertRaises(ValueError):
                v.component(bad)
        for n in (0, 63, 65, 2**32-1):
            with self.assertRaises(ValueError):
                v.inspect(edit(fixture(MARK), 124, pack("<I", n)))
        # Embedded marker-like bytes are opaque, never delimiters.
        self.assertEqual(v.inspect(fixture(b"UIDTDPFMList"))["payload_size"], 12)

    def test_ambiguous_or_missing(self):
        for a, b, needle in ((MARK, MARK, MARK[:15]), (MARK, MARK, b"Q"*16),
                             (MARK*2, MARK, MARK), (MARK, MARK*2, MARK),
                             (b"x"*17, b"x"*16, b"x"*16), (MARK, MARK, bytearray(MARK)),
                             (MARK, MARK, b"T"*16)):
            with self.assertRaises(ValueError):
                v.compare(fixture(a), fixture(b), anchor=needle)

    def test_opaque_changes(self):
        for pos, key in ((48, "prefix_equal"), (128, "payload_equal"),
                         (len(self.a)-221, "uidt_region_equal"), (len(self.a)-69, "info_equal")):
            self.assertFalse(v.compare(self.a, edit(self.a, pos, b"!"))[key])

    def test_fixed_lock(self):
        data = edit(fixture(b"x"*25020), 24251, bytes([70]))
        self.assertEqual(v.inspect(data)["file_size"], 25448)
        for value in (data, self.b):
            for recipe in (b"W", b"B", b"R"):
                with self.assertRaises(ValueError):
                    ax.candidate(value, recipe)
        with patch.object(ax, "BASE", ax.digest(data)), patch.object(ax, "validate", wraps=ax.validate) as check:
            v.inspect(data)
            check.assert_called_once_with(data, ax.digest(data))

    def test_no_io(self):
        with patch("builtins.open", side_effect=AssertionError), patch("os.open", side_effect=AssertionError), \
             patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            self.assertTrue(v.compare(self.a, self.a)["payload_equal"])
