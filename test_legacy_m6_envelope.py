# SoundMondo Bridge | offline envelope audit tests | source signature: smbridge-legacy-envelope-tests-v1
import unittest
from legacy_m6_blocks import _bulk_packet
from legacy_m6_envelope import HEADER, FOOTER, VERSION, VERSION_120, awm2_schema, audit_awm2_envelope


class EnvelopeAuditTests(unittest.TestCase):
    def test_shape_counts_and_filler_are_explicit(self):
        schema = awm2_schema(8)
        self.assertEqual(len(schema), 1229)
        self.assertEqual(schema[:2], [(HEADER, 0), (VERSION, 6)])
        self.assertEqual(schema[-1], (FOOTER, 0))
        self.assertEqual(len(dict(schema)), len(schema))
        self.assertEqual(len(awm2_schema(1)), 263)
        with self.assertRaises(ValueError):
            awm2_schema(9)

    def test_reports_missing_incompatible_and_out_of_order(self):
        blocks = {addr: bytes(size) for addr, size in awm2_schema(1)}
        blocks[VERSION] = VERSION_120
        key = bytes.fromhex("06000000")
        wrong = bytes.fromhex("01000000")
        result = audit_awm2_envelope(blocks, 1, {key: _bulk_packet(key, b"x"), wrong: _bulk_packet(wrong, b"x")})
        self.assertTrue(result["readback_matches_order_and_sizes"])
        self.assertTrue(result["readback_version_is_1_2_0"])
        self.assertEqual(len(result["candidate_missing_addresses"]), 262)
        self.assertEqual(result["candidate_incompatible_addresses"], [key.hex(), wrong.hex()])
        self.assertFalse(result["safe_to_send"])
        blocks[key] = blocks.pop(key)
        self.assertFalse(audit_awm2_envelope(blocks, 1, {})["readback_matches_order_and_sizes"])
