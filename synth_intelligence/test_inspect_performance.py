# FILE: synth_intelligence/test_inspect_performance.py
"""Synthetic decoded blocks and optional real, read-only CLI coverage."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from legacy_m6_envelope import VERSION, VERSION_120, awm2_schema
from . import inspect_performance as inspector


class InspectionTests(unittest.TestCase):
    def setUp(self):
        self.blocks = {addr: bytes(size) for addr, size in awm2_schema(1)}
        self.blocks[VERSION] = VERSION_120
        self.blocks[bytes.fromhex("06000000")] = b"Example".ljust(20, b" ")
        self.blocks[bytes.fromhex("10000000")] = b"Layer".ljust(20, b"\0")
        self.set_field("06000200", 9, 64)
        self.set_field("10000200", 19, 64)

    def set_field(self, address, offset, value):
        key = bytes.fromhex(address)
        row = self.blocks[key]
        self.blocks[key] = row[:offset] + bytes([value]) + row[offset + 1:]

    def decode(self):
        with patch.object(inspector, "parse_dump", return_value=self.blocks):
            return inspector.inspect_capture(bytes(17522))

    def test_stored_values_are_dynamic(self):
        self.assertEqual(self.decode()["parts"][0]["volume"], 0)
        for addr, offset, value in [("06000200", 7, 99), ("10000200", 17, 83),
                                    ("10000200", 19, 33), ("10000200", 21, 17),
                                    ("10000100", 2, 1), ("10000100", 3, 1),
                                    ("10051f00", 1, 1)]:
            self.set_field(addr, offset, value)
        report = self.decode()
        self.assertFalse(report["sync_authorized"])
        self.assertEqual(report["common"]["volume"], 99)
        self.assertEqual(report["parts"], [dict(part=1, name="Layer", volume=83,
                         keyboard_control=True, mute=True, engine_family="AWM2",
                         pan_raw=33, reverb_send=17, variation_send=0, dry_level=0,
                         enabled_controller_rows=[32])])

    def test_invalid_values(self):
        for addr, offset, value in [("10000100", 2, 2), ("10000100", 3, 3),
                                    ("10000200", 16, 1), ("10000200", 19, 0),
                                    ("06050000", 1, 2), ("10050000", 0, 1),
                                    ("06000000", 0, 10), ("10000000", 1, 0),
                                    ("00007f00", 1, 3)]:
            with self.subTest(addr=addr, offset=offset), patch.dict(self.blocks):
                self.set_field(addr, offset, value)
                with self.assertRaises(ValueError):
                    self.decode()

    def test_order_missing_mixed_and_resized_blocks(self):
        key = bytes.fromhex("20000000")
        with patch.dict(self.blocks):
            self.blocks[key] = self.blocks.pop(key)
            with self.assertRaises(ValueError):
                self.decode()
        self.blocks[key] += b"\0"
        with self.assertRaises(ValueError):
            self.decode()
        del self.blocks[key]
        with self.assertRaises(ValueError):
            self.decode()
        self.blocks[bytes.fromhex("30000000")] = bytes(82)
        with self.assertRaises(ValueError):
            self.decode()

    def test_reject_malformed_before_reporting(self):
        for data in [b"", bytearray(17522), bytes(17522), bytes(82026), b"bad"]:
            with self.assertRaises(ValueError):
                inspector.inspect_capture(data)

    @unittest.skipUnless(os.getenv("SMBRIDGE_INSPECT_FIXTURE"), "Optional private player edit")
    def test_private_entry_point(self):
        path = Path(os.environ["SMBRIDGE_INSPECT_FIXTURE"]).resolve()
        raw = path.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa")
        proc = subprocess.run([sys.executable, "-B", "-m", inspector.__name__, path],
                              capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, b"")
        self.assertNotIn(bytes(path), proc.stdout)
        self.assertEqual(raw, path.read_bytes())
        result = json.loads(proc.stdout)
        self.assertEqual(result["common"]["volume"], 127)
        parts = result["parts"]
        self.assertEqual(len(parts), 8)
        self.assertTrue(parts[4]["keyboard_control"] and parts[4]["mute"])
        self.assertFalse(parts[7]["keyboard_control"])
        self.assertEqual([parts[6][k] for k in ("engine_family", "volume", "reverb_send",
                                               "variation_send", "enabled_controller_rows")],
                         ["FM-X", 78, 14, 33, [1, 2, 3, 4, 5, 6]])
        with self.assertRaises(ValueError):
            inspector.inspect_capture(raw[:-2] + bytes([raw[-2] ^ 1, raw[-1]]))
