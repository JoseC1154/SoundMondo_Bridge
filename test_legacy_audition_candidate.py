# SoundMondo Bridge | offline audition candidate checks | source signature: smbridge-audition-tests-v1
import unittest
from legacy_audition_candidate import (
    _boundary, validate_packets, audit_baseline, candidate, guarded_candidate, OMITTED, MIX, CONTROLS, ACTIVE
)
from legacy_m6_blocks import _bulk_packet
from legacy_m6_envelope import awm2_schema, HEADER, FOOTER, VERSION, VERSION_120
from legacy_sync_probe import parse_dump


def fixture():
    # Structure-only synthetic values, never a Performance for playback.
    payloads={a:bytes(size) for a,size in awm2_schema(8) if a not in OMITTED}
    payloads[VERSION]=VERSION_120
    payloads[bytes.fromhex("06000000")]=b"Ruben salsa".ljust(20,b"\0")
    for i in ACTIVE:
        a=bytes((16+i,0,1,0))
        payloads[a]=b"\1"+bytes(80)
    return {a:_boundary(a) if not b else _bulk_packet(a,b) for a,b in payloads.items()}


class CandidateChecks(unittest.TestCase):
    def test_envelope_and_allowlist(self):
        p=fixture()
        d=parse_dump(validate_packets(p),13)
        self.assertEqual(len(d),1218)
        self.assertFalse(set(d)&OMITTED)
        self.assertEqual(next(iter(d)),HEADER)
        self.assertEqual(next(reversed(d)),FOOTER)

    def test_reject_unrelated_or_omitted_block(self):
        for a in (CONTROLS,bytes.fromhex("00000000"),bytes.fromhex("03000000")):
            p=fixture()
            p[a]=_bulk_packet(a,b"\0")
            with self.assertRaisesRegex(ValueError,"audition address"):
                validate_packets(p)

    def test_reject_missing_wrong_length_or_bad_checksum(self):
        p=fixture()
        del p[MIX]
        with self.assertRaises(ValueError): validate_packets(p)
        p=fixture()
        p[MIX]=_bulk_packet(MIX,b"\0")
        with self.assertRaises(ValueError): validate_packets(p)
        p=fixture()
        p[MIX]=p[MIX][:-2]+bytes((p[MIX][-2]^1,0xf7))
        with self.assertRaises(ValueError): validate_packets(p)

    def test_guarded_candidate_rejects_unverified_starting_state(self):
        with self.assertRaisesRegex(ValueError, "verified starting state"):
            guarded_candidate(b"source", b"forge", b"incorrect baseline")

    def test_reject_unpinned_original_or_forge(self):
        with self.assertRaisesRegex(ValueError,"pinned"):
            candidate(b"original", b"forge")

    def test_reject_unexpected_active_part(self):
        p=fixture()
        a=bytes.fromhex("13000100")
        p[a]=_bulk_packet(a,b"\1"+bytes(80))
        with self.assertRaisesRegex(ValueError,"active"):
            validate_packets(p)

    def test_baseline_is_read_only_and_fails_closed(self):
        p={a:_boundary(a) if not n else _bulk_packet(a,bytes(n))
           for a,n in awm2_schema(1)}
        a=bytes.fromhex("10000100")
        p[a]=_bulk_packet(a,b"\1"+bytes(80))
        raw=b"".join(p.values())
        self.assertFalse(audit_baseline(raw,{0:b"\0\0"})["safe_to_send"])
        with self.assertRaisesRegex(ValueError,"controller"):
            audit_baseline(raw,{0:b"\0\1"})
        p[a]=_bulk_packet(a,b"\0"+bytes(80))
        with self.assertRaisesRegex(ValueError,"single internal"):
            audit_baseline(b"".join(p.values()),{})
