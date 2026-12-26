import unittest
from unittest.mock import patch
from struct import pack
from legacy_cj_trial import _common_controller,candidate,guarded_candidate
from legacy_cj_reference_audit import source_element_groups
from test_legacy_common_control_audit import fixture
import test_bridge

class CJTrialTests(unittest.TestCase):
    def test_documented_controller_defaults_and_legacy_values(self):
        core,forge=fixture()
        core[0x53]=127
        forge[184:186]=(1023).to_bytes(2,"little")
        row=_common_controller(core,forge)
        self.assertEqual(len(row),86)
        self.assertEqual(row[0x20:0x22],b"\x07\x7f")
        self.assertEqual(row[0x0c:0x0e],b"\0\0")
        self.assertEqual(row[0x40:0x42],b"\0\0")
        self.assertEqual(row[0x54:0x56],b"\0\0")

    def test_cj_pins_reject_unknown_data_before_any_candidate(self):
        with self.assertRaisesRegex(ValueError,"Only pinned"):
            candidate(b"not CJ",b"not Forge")
        with self.assertRaisesRegex(ValueError,"verified Init"):
            guarded_candidate(b"not CJ",b"not Forge",b"not init")

    def test_group_uses_legacy_source_and_rejects_out_of_range(self):
        from legacy_m6_blocks import _bulk_packet
        address=bytes.fromhex("20010000")
        rows={bytes((0x20,1,i,0)):_bulk_packet(bytes((0x20,1,i,0)),bytes(40))for i in range(8)}
        source={bytes((0x41,i<<4,0)):bytes(103) for i in range(8)}
        source[bytes.fromhex("410000")]=b"\1\0\x03"+bytes(100)
        forge=bytearray(6696);forge[6695]=1
        with patch("legacy_cj_reference_audit.element_candidates",return_value=rows.copy()):
            packets,count,changed=source_element_groups(source,forge)
            self.assertEqual((count,changed),(8,1))
            self.assertEqual(packets[address][15],3)
        source[bytes.fromhex("410000")]=b"\1\0\x08"+bytes(100)
        with patch("legacy_cj_reference_audit.element_candidates",return_value=rows.copy()):
            with self.assertRaisesRegex(ValueError,"Malformed source"):
                source_element_groups(source,forge)


class CJEndpointTests(test_bridge.TrialEndpointTests):
    def test_cj_route_uses_separate_pinned_guard(self):
        body=pack(">III",23021,39788,17522)+bytes(23021+39788+17522)
        with patch("bridge.guarded_cj_candidate",return_value=b"diagnostic") as cj,patch("bridge.guarded_candidate") as ruben:
            self.assertEqual(self.post(body,path="/api/experimental-cj-audition"),(200,b"diagnostic"))
            cj.assert_called_once_with(bytes(23021),bytes(39788),bytes(17522))
            ruben.assert_not_called()
            self.assertEqual(self.post(body[:-1],path="/api/experimental-cj-audition")[0],400)
            self.assertEqual(self.post(body,"https://example.org",path="/api/experimental-cj-audition")[0],403)
            self.assertEqual(cj.call_count,1)
