# SoundMondo Bridge | offline probe tests | source signature: smbridge-legacy-probe-tests-v1
import unittest

from legacy_sync_probe import PROFILES, compare, parse_dump


def packet(model, address, payload=b""):
    count = 1 + len(address) + len(payload)
    checksum = -sum(bytes((model,)) + address + payload) % 128
    return bytes((240, 67, 0, 127, 28, count // 128, count % 128, model)) + address + payload + bytes((checksum, 247))


def dump(model, blocks):
    _, header, footer = PROFILES[model]
    return b"".join(packet(model, address, data) for address, data in [(header, b""), *blocks, (footer, b"")])


def example(volume=81):
    master = bytearray(60)
    master[:20] = b"Probe Title".ljust(20)
    master[31], master[56] = 64, 93
    part = bytearray(39)
    part[:20] = b"Probe Part".ljust(20)
    part[22], part[23], part[36], part[37] = 1, 1, volume, 57
    source = dump(7, [(b"\x30\x40\x00", master), (b"\x31\x07\x00", part)])
    target = dump(13, [
        (bytes.fromhex("06 00 00 00"), b"Probe Title".ljust(20, b"\0")),
        (bytes.fromhex("06 00 02 00"), bytes([0]*6 + [0,93,0,64])),
        (bytes.fromhex("17 00 00 00"), b"Probe Part".ljust(20, b"\0")),
        (bytes.fromhex("17 00 01 00"), bytes((1,0,1))),
        (bytes.fromhex("17 00 02 00"), bytes([0]*16 + [0,81,0,57])),
    ])
    return source, target


class LegacySyncProbeTests(unittest.TestCase):
    def test_known_fields_and_sparse_part_index(self):
        r = compare(*example())
        self.assertEqual((r["title"], r["source_active_parts"]), ("Probe Title", [8]))
        self.assertEqual((r["matched_fields"], r["field_count"]), (8, 8))
        self.assertFalse(r["full_conversion_verified"])

    def test_changed_source_finds_exact_field_mismatch(self):
        r = compare(*example(volume=82))
        self.assertEqual([f["field"] for f in r["fields"] if not f["match"]], ["Part 8 volume"])

    def test_awm2_preset_waveform_and_element_fields(self):
        source, target = example()
        original = bytearray(80)
        original[0], original[3], original[4] = 1, 1, 2
        original[40], original[73], original[74] = 97, 52, 64
        source = source[:-13] + packet(7, bytes.fromhex("41 07 00"), original) + source[-13:]
        target = target[:-14] + b"".join([
            packet(13, bytes.fromhex("27 01 00 00"), bytes((0,0,0,0,2,6))),
            packet(13, bytes.fromhex("27 02 00 00"), bytes((0,97))),
            packet(13, bytes.fromhex("27 03 00 00"), bytes((0,52,0,64))),
        ]) + target[-14:]
        r = compare(source, target, {130:262})
        self.assertEqual((r["matched_fields"],r["field_count"]), (13,13))
        self.assertEqual(r["unresolved_waveforms"], [])
        r = compare(source, target, {})
        self.assertEqual(r["unresolved_waveforms"], [{"part": 8, "element": 1}])

    def test_insertion_effect_fields_and_parameter_order(self):
        source, target = example()
        fx = bytearray(68)
        fx[:5] = bytes((4,16,3,0,21))
        fx[67] = 127
        part = bytearray(60)
        part[:20] = b"Probe Part".ljust(20)
        part[22], part[23], part[36], part[37], part[59] = 1, 1, 81, 57, 2
        legacy = parse_dump(source, 7)
        source = dump(7,[(b"\x30\x40\x00",legacy[b"\x30\x40\x00"]),
                         (b"\x31\x07\x00",part),(b"\x31\x27\x00",fx)])
        controls = bytearray(62)
        controls[21], controls[59] = 2, 127
        native_fx = bytes((4,16,0,3,0,21)) + bytes(46)
        target = target[:-14] + packet(13,bytes.fromhex("17 00 03 00"),controls) + packet(
            13,bytes.fromhex("17 00 04 00"),native_fx) + target[-14:]
        r = compare(source, target)
        self.assertEqual((r["matched_fields"],r["field_count"]),(36,36))

    def test_reject_invalid_checksum(self):
        data, _ = example()
        altered = bytearray(data)
        altered[-2] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            parse_dump(bytes(altered), 7)

    def test_reject_wrong_model_or_missing_end(self):
        _, target = example()
        for model, attempt in [(7,target), (13,target[:-14])]:
            with self.subTest(model=model), self.assertRaises(ValueError):
                parse_dump(attempt,model)

    def test_reject_repeated_address(self):
        address = bytes.fromhex("06 00 00 00")
        with self.assertRaisesRegex(ValueError,"Repeated"):
            parse_dump(dump(13,[(address,b"A"),(address,b"B")]),13)


if __name__ == "__main__":
    unittest.main()
