import unittest
from legacy_common_control_audit import (
    SCHEMA,MAPPED,CC_MAP,KNOB_MAP,decode_native_row,verify_source_fields,
)


def fixture():
    core=bytearray(94)
    forge=bytearray(200)
    for dst,src in CC_MAP.items():
        core[src]=SCHEMA[dst][2]
        forge[152+dst:154+dst]=core[src].to_bytes(2,"little")
    for dst,src in KNOB_MAP.items():
        core[src]=64
        forge[152+dst:154+dst]=(512).to_bytes(2,"little")
    return core,forge


class CommonControllerAuditTests(unittest.TestCase):
    def test_complete_coverage(self):
        self.assertEqual(set(SCHEMA),set(range(0,86,2)))
        self.assertEqual(len(MAPPED),24)
        self.assertEqual(len(SCHEMA.keys()-MAPPED),19)

    def test_source_independent_mapping(self):
        core,forge=fixture()
        values=verify_source_fields(core,forge)
        self.assertEqual(set(values),MAPPED)
        self.assertEqual(values[0x06],96)
        self.assertEqual(values[0x20],512)
        # A non-default source knob must use Forge quantization, not Init.
        core[0x53]=127
        forge[184:186]=(1023).to_bytes(2,"little")
        self.assertEqual(verify_source_fields(core,forge)[0x20],1023)

    def test_forge_mismatch(self):
        core,forge=fixture()
        forge[152]^=1
        with self.assertRaisesRegex(ValueError,"differs"):
            verify_source_fields(core,forge)

    def test_source_outside_range(self):
        core,forge=fixture()
        core[0x43]=96
        forge[152]=96
        with self.assertRaisesRegex(ValueError,"exceeds"):
            verify_source_fields(core,forge)

    def test_observed_reserved_nonzero_not_a_default(self):
        row=bytearray(86)
        row[0x0d]=6
        row[0x45]=1
        self.assertEqual(decode_native_row(row)[0x0c],6)
        self.assertEqual(decode_native_row(row)[0x44],1)
        self.assertEqual(SCHEMA[0x0c][2],0)
        self.assertEqual(SCHEMA[0x44][2],0)
        row[0x0d]=8
        with self.assertRaisesRegex(ValueError,"exceeds"):
            decode_native_row(row)
