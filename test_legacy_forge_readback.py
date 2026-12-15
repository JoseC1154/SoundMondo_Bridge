# SoundMondo Bridge | Forge DPFM diagnostic tests | source signature: smbridge-forge-readback-tests-v1
import unittest

from legacy_forge_readback import _controller, _from_element, _oscillator, element_candidates


class ForgeReadbackTest(unittest.TestCase):
    def fixture(self):
        b = bytearray(6701 + 5765 + 2503)
        b[:4] = bytes.fromhex("00000015")
        b[6695] = 1
        b[12466:12469] = bytes.fromhex("00002b")
        return b

    def test_preserves_disabled_elements_and_generates_only_four_families(self):
        b = self.fixture()
        b[12469] = 1
        packets = element_candidates(bytes(b))
        self.assertEqual(len(packets), 32)
        self.assertEqual({k[1] for k in packets}, {0, 2, 3, 4})
        self.assertEqual(packets[bytes.fromhex("20000000")][12], 1)
        self.assertEqual(packets[bytes.fromhex("20000100")][12], 0)
        self.assertTrue(all(sum(p[7:-1]) % 128 == 0 for p in packets.values()))

    def test_filter_words_encode_yamaha_u14(self):
        e = bytearray(309)
        e[203:205] = bytes((255, 3))
        e[307:309] = bytes((13, 2))
        row = _from_element(e, 4)
        self.assertEqual(row[2:4], bytes((7, 127)))
        self.assertEqual(row[-2:], bytes((4, 13)))

    def test_reject_invalid_switch_or_field_width(self):
        e = bytearray(309)
        e[6] = 2
        with self.assertRaisesRegex(ValueError, "switch"):
            _from_element(e, 0)
        e[92] = 1
        with self.assertRaisesRegex(ValueError, "width"):
            _from_element(e, 2)

    def test_protocol_and_bounds_reject(self):
        b = self.fixture()
        with self.assertRaisesRegex(ValueError, "length"):
            element_candidates(b[:-1])
        b[6700] = 2
        with self.assertRaisesRegex(ValueError, "AWM2"):
            element_candidates(b)

    def test_oscillator_group_and_unsigned_14_bit_wave(self):
        element = bytearray(309)
        element[51:53] = (257).to_bytes(2, "little")
        element[53], element[55] = 1, 8
        element[73], element[75], element[85] = 1, 127, 11
        wire = _oscillator(element)
        self.assertEqual(len(wire), 40)
        self.assertEqual(wire[:8], bytes((0, 0, 0, 7, 2, 1, 0, 1)))
        self.assertEqual(wire[-2:], bytes((0, 11)))
        element[47] = 1
        with self.assertRaisesRegex(ValueError, "non-preset"):
            _oscillator(element)

    def test_controller_stride_and_centered_depth(self):
        part = bytearray(5765)
        start = 1519 + 31 * 22 + 1
        part[start] = 1
        part[start + 4:start + 6] = (340).to_bytes(2, "little")
        part[start + 16:start + 18] = (128).to_bytes(2, "little")
        wire = _controller(part, 31)
        self.assertEqual(len(wire), 18)
        self.assertEqual(wire[:2], bytes((0, 1)))
        self.assertEqual(wire[4:6], bytes((2, 84)))
        self.assertEqual(wire[-2:], bytes((1, 0)))
        self.assertEqual(_controller(part, 30), bytes(18))
