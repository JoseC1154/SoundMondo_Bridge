# SoundMondo Bridge | offline AWM2 tests | source signature: smbridge-legacy-m6-awm2-tests-v1
import unittest

from legacy_m6_awm2 import amplitude, filter_fields, forge_v174_breakpoint_comparison, forge_v174_filter_comparison, pitch
from legacy_m6_blocks import compare_generated
from test_legacy_m6_blocks import fixture


class AWM2Tests(unittest.TestCase):
    def test_translates_pitch_without_reserved_byte(self):
        source = bytearray(103)
        source[73:79] = bytes((53, 64, 81, 127, 8, 17))
        source[86:90] = bytes((1, 20, 0, 45))
        source[100:103] = bytes((3, 31, 61))
        actual = pitch(source)
        self.assertEqual(len(actual), 48)
        self.assertEqual(actual[:10], bytes((0, 53, 0, 64, 0, 81, 0, 8, 0, 17)))
        self.assertEqual(actual[24:28], bytes((1, 20, 0, 45)))
        self.assertEqual(actual[-6:], bytes((0, 3, 0, 31, 0, 61)))

    def test_amplitude_keep_source_breakpoints(self):
        source = bytearray(103)
        source[40], source[44] = 99, 126
        source[59:67] = bytes((51, 72, 79, 88, 1, 12, 0, 89))
        actual = amplitude(source)
        self.assertEqual(len(actual), 54)
        self.assertEqual(actual[:10], bytes((0, 99, 0, 0, 0, 0, 0, 0, 0, 0)))
        self.assertEqual(actual[0x22:0x2E], bytes((0, 51, 0, 72, 0, 79, 0, 88, 1, 12, 0, 89)))
        source[60] = source[59]
        with self.assertRaisesRegex(ValueError, "breakpoint"):
            amplitude(source)

    def test_forge_comparison_is_separate_and_leaves_input_unchanged(self):
        data = bytes(0x22) + bytes((0, 83, 0, 89, 0, 93, 0, 101)) + bytes(12)
        candidate = forge_v174_breakpoint_comparison(data, 0x22)
        self.assertEqual(candidate[0x23:0x2A:2], bytes((47, 59, 71, 101)))
        self.assertEqual(data[0x23:0x2A:2], bytes((83, 89, 93, 101)))

    def test_shared_filter_cutoff_rounding_no_extra_native_fields(self):
        source = bytearray(70)
        source[1:3] = bytes((1, 32))  # 160 maps to 642, not 640.
        source[7:9] = bytes((1, 127))
        source[36:40] = bytes((21, 49, 62, 81))
        actual = filter_fields(source)
        self.assertEqual(len(actual), 106)
        self.assertEqual(actual[2:4], bytes((5, 2)))
        self.assertEqual(actual[10:12], bytes((7, 127)))
        self.assertEqual(actual[0x32:0x3A], bytes((0, 21, 0, 49, 0, 62, 0, 81)))

    def test_pinned_forge_cutoff_thresholds_are_explicit(self):
        source=bytearray(70)
        source[36:40]=bytes((21,49,62,81))
        for v,expected in ((46,184),(47,189),(133,533),(134,538),(226,906),(227,911),(255,1023)):
            source[1:3]=bytes(divmod(v,128))
            source[7:9]=bytes(divmod(v,128))
            out=forge_v174_filter_comparison(source)
            self.assertEqual(out[2:4],bytes(divmod(expected,128)))
            self.assertEqual(out[10:12],bytes(divmod(expected,128)))

    def test_fail_closed_bounds(self):
        events = [(pitch, bytes(103)), (amplitude, bytes(102)), (filter_fields, bytes(69))]
        for encoder, payload in events:
            with self.subTest(encoder=encoder), self.assertRaises(ValueError):
                encoder(payload)

    def test_perfect_known_packets_not_enough_for_midi(self):
        report = compare_generated(*fixture())
        self.assertEqual(report["exact_wire_matches"], report["generated_packets"])
        self.assertGreater(report["reference_addresses_not_generated"], 0)
        self.assertIn("routing fields absent or different", report["readiness_blockers"])
        self.assertFalse(report["ready_for_midi"])
