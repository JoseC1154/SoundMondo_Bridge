# SoundMondo Bridge | Forge DPFM diagnostic tests | source signature: smbridge-forge-readback-tests-v1
import unittest

from legacy_forge_readback import (
    _controller, _extended_state_candidates, _from_element, _oscillator, arpeggio_policy,
    original_arp_fields, _source_arp_candidates, _source_arp_report,
    _source_common_motion_candidates, _source_common_motion_report,
    _source_common_core_candidates, _source_common_core_report,
    common_part_fields, element_candidates, part_candidates, state_candidates,
)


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


    def test_common_part_and_scene_fields_come_from_forge(self):
        b = self.fixture()
        b[68:70] = (104).to_bytes(2, "little")
        b[1735:1737] = (777).to_bytes(2, "little")
        b[6701 + 31] = 1
        fields = {(addr.hex(), dst): value for _, addr, dst, value in common_part_fields(b)}
        self.assertEqual(fields["06000200", 6], bytes((0, 104)))
        self.assertEqual(fields["06030000", 4], bytes(divmod(777, 128)))
        self.assertEqual(fields["10000100", 2], bytes((1,)))
        b[6701 + 31] = 2
        with self.assertRaisesRegex(ValueError, "switch"):
            common_part_fields(b)

    def test_matching_effective_arp_is_not_matching_switch_state(self):
        b = self.fixture()
        b[38] = b[6701 + 100] = 1
        part = bytearray(0x17)
        part[0x16] = 1
        native_part = bytearray(0x48)
        native_part[0x47] = 1
        original = {bytes.fromhex("304700"): bytes((0, 0, 0, 1)),
                    bytes.fromhex("304c00"): bytes(129),
                    bytes.fromhex("310000"): part,
                    bytes.fromhex("316000"): bytes(1)}
        target = {bytes.fromhex("06000100"): bytes(10), bytes.fromhex("10000100"): native_part}
        evidence = arpeggio_policy(original, b, target)
        self.assertEqual(evidence["effectively_enabled"], {"source": [], "forge": [1], "readback": []})
        self.assertEqual(evidence["status"], "unresolved_do_not_send")


    def test_motion_packet_address_and_source_stride(self):
        b = self.fixture()
        part = 6701
        lane = part + 2228 + 3 * 884
        seq = lane + 36 + 7 * 106
        b[part + 1348 + 7 * 21:part + 1348 + 7 * 21 + 4] = b"Cut!"
        b[lane:lane + 4] = bytes((1, 0, 1, 0))
        b[lane + 8:lane + 10] = bytes((3, 0))
        b[seq:seq + 2] = bytes((103, 0))
        packets = part_candidates(b)
        self.assertEqual(len(packets), 80)
        self.assertEqual(packets[bytes.fromhex("10040700")][12:16], b"Cut!")
        self.assertEqual(packets[bytes.fromhex("10063000")][12:16], bytes((1, 0, 1, 0)))
        self.assertEqual(packets[bytes.fromhex("10073000")][12:14], bytes((0, 3)))
        self.assertEqual(packets[bytes.fromhex("10083700")][12:14], bytes((0, 103)))
        self.assertEqual(len(packets[bytes.fromhex("10083700")]), 116)
        self.assertTrue(all(sum(packet[7:-1]) % 128 == 0 for packet in packets.values()))
        b[seq + 0x4E] = 1
        with self.assertRaisesRegex(ValueError, "non-preset"):
            part_candidates(b)

    def state_fixture(self):
        b = self.fixture()
        b[4:8] = b"Test"
        b[6705:6711] = b"Part 1"
        for scene in range(8):
            base = 6701 + 672 + scene * 84
            for i, value in enumerate((1023, 10, 104, 1023, 0, 256, 0, 160, 511, 160)):
                start = base + 0x1A + 2 * i
                b[start:start+2] = value.to_bytes(2, "little")
        return b

    def test_state_rows_use_model_offsets_and_no_scene_trailer(self):
        b = self.state_fixture()
        b[6701 + 114 + 0x38:6701 + 114 + 0x3A] = (1000).to_bytes(2, "little")
        b[6701 + 212 + 0x3A] = 16
        b[6701 + 672 + 7 * 84 + 6] = 79
        b[2452 + 31 * 22 + 16:2452 + 31 * 22 + 18] = (210).to_bytes(2, "little")
        packets = state_candidates(b)
        self.assertEqual(len(packets), 52)
        def payload(key):
            return packets[bytes.fromhex(key)][12:-2]
        self.assertEqual(payload("06000000"), b"Test".ljust(20, b"\0"))
        self.assertEqual(payload("10000000"), b"Part 1".ljust(20, b"\0"))
        self.assertEqual(len(payload("10000200")), 94)
        self.assertEqual(payload("10000200")[0x38:0x3A], bytes(divmod(1000, 128)))
        self.assertEqual(len(payload("10000300")), 62)
        self.assertEqual(payload("10000300")[0x3A:0x3C], bytes((0, 16)))
        self.assertEqual(len(payload("10030700")), 80)
        self.assertEqual(payload("10030700")[6:8], bytes((0, 79)))
        self.assertEqual(payload("10030600")[6:8], bytes(2))
        self.assertEqual(payload("06051f00")[-2:], bytes(divmod(210, 128)))
        self.assertTrue(all(sum(p[7:-1]) % 128 == 0 for p in packets.values()))

    def test_fail_closed_on_non_awm2_scene_and_external_dependencies(self):
        b = self.state_fixture()
        bad = b.copy()
        bad[6701 + 672 + 0x1C] = 42
        with self.assertRaisesRegex(ValueError, "Scene state"):
            state_candidates(bad)
        bad = b.copy()
        bad[6701 + 212 + 0x0E] = 13
        with self.assertRaisesRegex(ValueError, "width"):
            state_candidates(bad)
        bad = b.copy()
        bad[2452 + 6] = 1
        with self.assertRaisesRegex(ValueError, "width"):
            state_candidates(bad)

    def test_extended_state_addresses_and_arp_dependency_guard(self):
        b = self.fixture()
        b[1708 + 71 * 7 + 2] = 1
        b[6701 + 462:6701 + 464] = (10239).to_bytes(2, "little")
        packets = _extended_state_candidates(b)
        self.assertEqual(len(packets), 22)
        def payload(hex_address):
            return packets[bytes.fromhex(hex_address)][12:-2]
        self.assertEqual(payload("06020700")[2], 1)
        self.assertEqual(len(payload("06030700")), 44)
        self.assertEqual(len(payload("10000100")), 81)
        self.assertEqual(payload("10000600")[0x44:0x46], bytes(divmod(10239, 128)))
        self.assertEqual(len(payload("10000700")), 68)
        self.assertEqual(len(payload("10000800")), 26)
        self.assertEqual(len(payload("10000900")), 64)
        b[6701 + 462:6701 + 464] = (10240).to_bytes(2, "little")
        with self.assertRaisesRegex(ValueError, "width"):
            _extended_state_candidates(b)

    def test_reports_arp_playback_divergence_even_with_unchanged_preset_number(self):
        b = self.fixture()
        source = bytearray(92)
        state = bytearray(0x17)
        state[0x16] = 1
        source[0x0D] = 1
        source[0x21] = 1
        legacy = {bytes.fromhex("310000"): state, bytes.fromhex("316000"): source}
        self.assertEqual(original_arp_fields(legacy, b), [
            {"part": 1, "different_fields": ["key_mode", "random_sfx"]}])
        source[0x45:0x47] = bytes(divmod(10240, 128))
        with self.assertRaisesRegex(ValueError, "non-preset Arp dependency"):
            original_arp_fields(legacy, b)

    def source_arp_fixture(self):
        forge = self.fixture()
        forge[6701 + 100] = 1
        forge[6705:6709] = b"Part"
        forge[6701 + 31] = 1
        part = bytearray(23)
        part[:4] = b"Part"
        part[0x16] = 1
        arp = bytearray(92)
        arp[7:18] = bytes((2, 3, 0, 127, 1, 127, 1, 1, 0, 3, 100))
        arp[0x12:0x16] = bytes((0, 100, 1, 12))
        arp[0x1E:0x20] = bytes((64, 64))
        arp[0x21] = 1
        arp[0x23] = 64
        arp[0x24:0x44] = bytes((1, 0)) * 16
        arp[0x45:0x47] = bytes(divmod(10239, 128))
        return forge, {bytes.fromhex(k): v for k, v in (
            ("304700", bytes((0, 0, 0, 1))), ("304c00", bytearray(128)),
            ("310000", part), ("316000", arp))}

    def test_source_arp_candidate_preserves_switches_and_words(self):
        forge, source = self.source_arp_fixture()
        packets, active = _source_arp_candidates(source, forge)
        self.assertEqual(active, [1])
        self.assertEqual(len(packets), 3)
        def payload(addr):
            return packets[bytes.fromhex(addr)][12:-2]
        self.assertEqual(payload("06000100")[9], 1)
        part = payload("10000100")
        self.assertEqual((part[2], part[0x47], part[0x4c]), (1, 0, 1))
        arp = payload("10000600")
        self.assertEqual(arp[:2], bytes((0, 2)))
        self.assertEqual(arp[0x18:0x1a], bytes((1, 12)))
        self.assertEqual(arp[0x44:0x46], bytes(divmod(10239, 128)))
        self.assertEqual(arp[0x54:], bytes(16))
        self.assertTrue(all(sum(p[7:-1]) % 128 == 0 for p in packets.values()))
        self.assertEqual(_source_arp_report(source, forge, {}, {})["exact_library_readback"], 0)
        self.assertEqual(_source_arp_report(source, forge, {}, packets)["exact_library_readback"], 3)
        self.assertEqual(_source_arp_candidates(source, forge)[0], packets)

    def test_source_arp_candidate_fails_closed(self):
        for address, start, payload, message in (
            ("316000", 0x45, bytes(divmod(10240, 128)), "non-preset"),
            ("316000", 0x07, b"\x03", "range"),
            ("316000", 0x24, b"\x00\x1b", "range"),
            ("316000", 0x04, b"\x01", "drum"),
            ("304c00", 5 + 7 * 16, b"\x01", "scene recall"),
            ("310000", 0, b"X", "Part layout"),
        ):
            with self.subTest(message=message):
                forge, source = self.source_arp_fixture()
                source[bytes.fromhex(address)][start:start+len(payload)] = payload
                with self.assertRaisesRegex(ValueError, message):
                    _source_arp_candidates(source, forge)

    def source_motion_fixture(self):
        lane = bytearray((0, 1, 0, 0, 63, 3, 0, 1, 1, 127, 0, 0, 0, 0, 0, 0))
        seq = bytearray((64, 0, 15, 0, *([64] * 16), *([0] * 16),
                         0, 0, 5, 0, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0))
        src = {b"\x30\x48\x00": bytearray(6), b"\x30\x4a\x00": lane[:15],
               b"\x30\x49\x00": lane * 4}
        for i in range(8):
            src[bytes((48, 96 + i, 0))] = seq.copy()
            for j in range(4):
                src[bytes((48, j * 16 + i, 0))] = seq.copy()
        return src

    def test_source_common_motion_preserves_values_and_native_addresses(self):
        src = self.source_motion_fixture()
        src[bytes.fromhex("304800")][0] = 1
        src[bytes.fromhex("304900")][19] = 4  # legacy Lane 1 sync
        src[bytes.fromhex("304a00")][4] = 71
        seq = src[bytes.fromhex("306000")]
        seq[0], seq[20], seq[42], seq[49] = 73, 1, 1, 0
        packets, switch_fields = _source_common_motion_candidates(src)
        self.assertEqual(len(packets), 49)
        self.assertEqual(switch_fields, {10: 1, 22: 0, 23: 1, 24: 0, 25: 1})
        payload = lambda address: packets[bytes.fromhex(address)][12:-2]
        self.assertEqual(payload("06001200")[:4], bytes((0, 0, 0, 71)))
        self.assertEqual(payload("06071000")[:2], bytes((0, 3)))
        values = payload("06010000")
        self.assertEqual(len(values), 102)
        self.assertEqual(values[:2], bytes((0, 73)))
        self.assertEqual(values[8:14], bytes((0, 3, 0, 0, 0, 0)))
        self.assertEqual(values[46:50], bytes((0, 1, 0, 2)))
        self.assertEqual(values[86:88], bytes(2))  # preserve source shape switch
        self.assertIn(bytes.fromhex("06083700"), packets)
        self.assertNotIn(bytes.fromhex("06083800"), packets)
        for packet in packets.values():
            self.assertEqual(sum(packet[7:-1]) % 128, 0)

    def test_source_common_motion_fails_closed(self):
        for address, offset, value in (("304a00", 3, 3), ("304900", 3, 4),
                                        ("304900", 15, 1), ("300000", 36, 1),
                                        ("306000", 20, 2), ("303700", 49, 2)):
            with self.subTest(address=address, offset=offset):
                src = self.source_motion_fixture()
                src[bytes.fromhex(address)][offset] = value
                with self.assertRaises(ValueError):
                    _source_common_motion_candidates(src)
                report = _source_common_motion_report(src, {}, {}, {})
                self.assertEqual(report["status"], "not_covered")
        src = self.source_motion_fixture()
        del src[bytes.fromhex("306700")]
        with self.assertRaisesRegex(ValueError, "Missing or malformed"):
            _source_common_motion_candidates(src)

    def source_common_core_fixture(self):
        # Synthetic documented fields; neither hardware capture nor dump.
        rows = {
            0x40: bytearray(94),
            0x45: bytearray((64, 12, 7, 0, 64, 20, 7, 0, 64, 28, 7, 0,
                            64, 44, 7, 0, 64, 52, 7, 1, 0)),
            0x47: bytearray((2, 0, 0, 1, 3, 0, 0, 1, 15, 0, 100, 0, 0)),
            0x48: bytearray((0, 1, 64, 65, 64, 64)),
            0x4b: bytearray((77, *([10, 120] * 8), 0, 0, *([0] * 9))),
            0x4e: bytearray((3, 100, 64, 1, 2, 1, 3, 127, 64, 16, 7, 0,
                            1, 20, 64, 1, 0, 0, 48, 64, 1, 64, 0, 1, 0, 0, 0, 0)),
            0x4f: bytearray((3, 100, 64, 0, 0, 0, 0, 127, *([0] * 15))),
        }
        rows[0x40][0x5b:0x5e] = bytes((1, 0, 3))
        return {bytes((48, k, 0)): v for k, v in rows.items()}, bytes(self.fixture())

    def test_source_common_core_rows_have_documented_values_and_lengths(self):
        source, forge = self.source_common_core_fixture()
        packets, fields = _source_common_core_candidates(source, forge)
        self.assertEqual({a[2]: len(p)-14 for a,p in packets.items()},
                         {6:14, 10:34, 12:12, 13:90, 14:42, 15:14})
        payload = lambda i: packets[bytes((6, 0, i, 0))][12:-2]
        self.assertEqual(payload(6), bytes((0,2,0,3,1,0,1,15,0,100,0,64,0,64)))
        self.assertEqual(payload(10)[-2:], bytes((0,1)))
        self.assertEqual(payload(12), bytes((0,1,1,0,0,65,1,0,1,0,0,0)))
        self.assertEqual(payload(13)[:10], bytes((4,105,0,0,0,80,4,0,7,71)))
        self.assertEqual(payload(13)[0x34:0x36], bytes((0,1)))
        self.assertEqual(payload(14)[24:26], bytes((1,20)))
        self.assertEqual(payload(15)[-4:], bytes((0,127,0,0)))
        self.assertTrue(all(sum(p[7:-1]) % 128 == 0 for p in packets.values()))
        self.assertEqual(set(fields), {bytes.fromhex("06000200"), bytes.fromhex("06000300")})
        self.assertEqual(_source_common_core_report(source, forge, packets, {})["encoded_rows"], 6)

    def test_source_common_core_rejects_unsupported_and_malformed(self):
        for address, offset, value in ((0x47, 1, 1), (0x47, 4, 8), (0x45, 19, 2),
                                        (0x48, 2, 63), (0x4b, 18, 2), (0x4b, 17, 18),
                                        (0x4e, 22, 9), (0x4f, 22, 66), (0x40, 0x5d, 10)):
            with self.subTest(address=address, offset=offset):
                source, forge = self.source_common_core_fixture()
                source[bytes((48,address,0))][offset] = value
                with self.assertRaises(ValueError):
                    _source_common_core_candidates(source, forge)
                self.assertEqual(_source_common_core_report(source, forge, {}, {})["status"], "not_covered")
        source, forge = self.source_common_core_fixture()
        del source[bytes.fromhex("304500")]
        with self.assertRaises(ValueError):
            _source_common_core_candidates(source, forge)
