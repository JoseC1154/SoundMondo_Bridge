import unittest
from legacy_cj_effect_audit import _compare_row


def fixture():
    # Synthetic Cross Delay row, including u14 delay values. Not performance data.
    values=[2500,3000,64,2,10,0,0,0,0,64,0,0,28,64,46,64]+[0]*8
    source=b'\x02\x00\x00'+bytes(b for v in values for b in divmod(v,128))+bytes(17)
    forge=b'\x00\x02\x00\x00'+b''.join(v.to_bytes(2,'little') for v in values)
    return source,forge


class CJEffectAuditTests(unittest.TestCase):
    def test_exact_effect_parameters(self):
        s,f=fixture()
        self.assertEqual(_compare_row(s,f,0,0x0200,68),24)

    def test_source_and_forge_mismatch(self):
        s,f=fixture()
        f=bytearray(f);f[4]^=1
        with self.assertRaisesRegex(ValueError,'differs'):
            _compare_row(s,f,0,0x0200,68)

    def test_unused_nonzero_rejected_even_if_forge_agrees(self):
        s,f=map(bytearray,fixture())
        s[14]=1;f[14]=1
        with self.assertRaisesRegex(ValueError,'outside'):
            _compare_row(s,f,0,0x0200,68)

    def test_unknown_type_or_preset(self):
        s,f=map(bytearray,fixture());s[2]=1
        with self.assertRaisesRegex(ValueError,'type or preset'):
            _compare_row(s,f,0,0x0200,68)
