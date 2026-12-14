# SoundMondo Bridge | offline M6 encoding tests | source signature: smbridge-legacy-m6-blocks-tests-v1
import unittest

from legacy_m6_blocks import _bulk_packet, _effect_block, _oscillator, compare_generated
from test_legacy_sync_probe import dump, packet


def fixture(changed_name=False, suppress_effect=False):
    # Synthetic source/target pair; neither file is an actual Performance.
    master = b"Practice".ljust(20)
    part = bytearray(b"Part 8".ljust(20) + bytes(64))
    part[22] = 1
    reverb = bytes.fromhex("01 02 05 00 07")
    variation = bytes.fromhex("03 10 00")
    master_fx = bytes.fromhex("08 20 00")
    part_fx = bytes.fromhex("0d 30 01")
    legacy = [
        (bytes.fromhex("304000"), master + bytes(74)),
        (bytes.fromhex("304100"), reverb.ljust(71, b"\0")),
        (bytes.fromhex("304200"), variation.ljust(72, b"\0")),
        (bytes.fromhex("304300"), bytes(68)),
        (bytes.fromhex("304400"), bytes(68)),
        (bytes.fromhex("304600"), master_fx.ljust(72, b"\0")),
        (bytes.fromhex("304700"), bytes(3) + b"\1" + bytes(9)),
        (bytes.fromhex("304c00"), bytes(128)),
        (bytes.fromhex("310700"), part),
        (bytes.fromhex("312700"), part_fx.ljust(68, b"\0")),
        (bytes.fromhex("313700"), part_fx.ljust(68, b"\0")),
    ]
    native = [
        (bytes.fromhex("06000000"), (b"Changed" if changed_name else b"Practice").ljust(20, b"\0")),
        (bytes.fromhex("06000400"), bytes(52)),
        (bytes.fromhex("06000500"), bytes(52)),
        (bytes.fromhex("06000700"), bytes.fromhex("01 02 00 05 00 07").ljust(52, b"\0")),
        (bytes.fromhex("06000800"), bytes.fromhex("03 10").ljust(52, b"\0")),
        (bytes.fromhex("06000b00"), bytes.fromhex("08 20").ljust(52, b"\0")),
        (bytes.fromhex("06000100"), bytes(29)),
        (bytes.fromhex("17000000"), b"Part 8".ljust(20, b"\0")),
        (bytes.fromhex("17000400"), bytes.fromhex("0d 30 00 01").ljust(52, b"\0")),
        (bytes.fromhex("17000500"), bytes.fromhex("0d 30 00 01").ljust(52, b"\0")),
    ]
    if suppress_effect:
        native = [(address, data) for address, data in native if address.hex() != "06000700"]
    for n in range(8):
        native += [(bytes((6, 2, n, 0)), bytes(19)), (bytes((6, 3, n, 0)), bytes(44))]
    return dump(7, legacy), dump(13, native)


class EncoderTests(unittest.TestCase):
    def test_bulk_framing_with_multibyte_count(self):
        address = bytes.fromhex("17000400")
        sample = bytes(range(124))
        candidate = _bulk_packet(address, sample)
        self.assertEqual(candidate, packet(13, address, sample))
        self.assertEqual(candidate[5:7], bytes((1, 1)))

    def test_invalid_wire_data(self):
        for address, data in [(b"abc", b"x"), (b"abcd", b""), (b"abcd", b"\x80")]:
            with self.subTest(address=address, data=data), self.assertRaises(ValueError):
                _bulk_packet(address, data)

    def test_exact_synthetic_reference_still_offline(self):
        result = compare_generated(*fixture())
        self.assertEqual((result["generated_packets"], result["exact_wire_matches"]), (9, 9))
        self.assertEqual((result["matched_scene_fields"], result["scene_fields_checked"]), (80, 80))
        self.assertFalse(result["arpeggio_master_match"])
        self.assertFalse(result["ready_for_midi"])

    def test_reference_change_or_omission_does_not_change_output(self):
        result = compare_generated(*fixture(changed_name=True, suppress_effect=True))
        self.assertEqual(set(result["mismatched_packets"]), {"06000000", "06000700"})
        self.assertEqual(result["generated_packets"], 9)

    def test_effect_type_and_size_fail_closed(self):
        for data in (bytes(67), bytes.fromhex("33 33").ljust(68, b"\0")):
            with self.subTest(data=data[:2]), self.assertRaises(ValueError):
                _effect_block(data, 68, {0x0410})

    def test_oscillator_maps_but_refuses_missing_or_external_wave(self):
        data = bytearray(103)
        data[0], data[4], data[8], data[15], data[16], data[37] = 1, 6, 64, 1, 127, 11
        block = _oscillator(data, {6: 300})
        self.assertEqual(len(block), 40)
        self.assertEqual(block[:12], bytes((0, 0, 0, 0, 2, 44, 0, 1, 0, 1, 0, 0)))
        with self.assertRaisesRegex(ValueError, "mapping"):
            _oscillator(data, {})
        data[1] = 1
        with self.assertRaisesRegex(ValueError, "preset"):
            _oscillator(data, {6: 300})

    def test_corrupt_reference_rejected(self):
        source, target = fixture()
        invalid = bytearray(target)
        invalid[-2] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            compare_generated(source, bytes(invalid))
