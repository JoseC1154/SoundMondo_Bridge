# SoundMondo Bridge | native layout diagnostic tests | source signature: smbridge-legacy-m6-layout-tests-v1
import unittest

from legacy_m6_layout import candidate_fields, inspect_layout


class LayoutTest(unittest.TestCase):
    def fixture(self):
        s = {bytes.fromhex(key): bytearray(size) for key, size in
             (("304000", 94), ("304700", 13), ("304c00", 128),
              ("310700", 121), ("316700", 92))}
        s[bytes.fromhex("310700")][0x1C:0x20] = bytes((103, 46, 90, 25))
        s[bytes.fromhex("310700")][0x27:0x29] = bytes((11, 4))
        s[bytes.fromhex("310700")][0x36] = 1
        s[bytes.fromhex("304000")][0x2C:0x2E] = bytes((1, 37))
        s[bytes.fromhex("304700")][3] = 1
        return s

    def test_wrapped_limits_nibbles_tempo_and_switch(self):
        fields = {name: bytes(payload) for _, _, name, _, payload in
                  candidate_fields(self.fixture(), [7])}
        self.assertEqual(fields["detune"], b"\x01\x34")
        self.assertEqual(fields["tempo"], b"\x01\x25")
        self.assertEqual(fields["mono_poly"], b"\x01")
        self.assertEqual(fields["velocity_low"], b"\x00\x67")
        self.assertEqual(fields["velocity_high"], b"\x00\x2e")

    def test_bad_nibble_rejects(self):
        s = self.fixture()
        s[bytes.fromhex("310700")][0x27] = 16
        with self.assertRaisesRegex(ValueError, "detune"):
            candidate_fields(s, [7])

    def test_report_distinguishes_switch_discrepancy_and_effective_state(self):
        s = self.fixture()
        m = {address: bytearray(128) for _, address, _, _, _ in candidate_fields(s, [7])}
        for _, address, _, offset, value in candidate_fields(s, [7]):
            m[address][offset:offset + len(value)] = value
        m[bytes.fromhex("06000100")][9] = 0
        m[bytes.fromhex("17000100")][0x47] = 1
        m[bytes.fromhex("18000100")] = bytearray(1)
        m[bytes.fromhex("04040000")] = bytearray()
        report = inspect_layout(s, m, [7], set())
        self.assertEqual({v["field"] for v in report["field_differences"]},
                         {"global_switch", "part_switch"})
        self.assertEqual(report["source_active_parts_with_arp_enabled"], 0)
        self.assertEqual(report["reference_corresponding_parts_with_arp_enabled"], 0)
        self.assertEqual(report["reference_coverage"]["other_part_unresolved_not_safe_to_omit"], 1)
        self.assertFalse(report["safe_to_send"])

    def test_missing_readback_field_rejects(self):
        with self.assertRaises(ValueError):
            inspect_layout(self.fixture(), {}, [7], set())
