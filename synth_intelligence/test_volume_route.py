# FILE: synth_intelligence/test_volume_route.py
"""Synthetic route values from the two reviewed Velvet Grand settings."""
import unittest

from .volume_route import needs_review


class VolumeRouteTests(unittest.TestCase):
    def test_part_seven_original_vs_jose_edit(self):
        self.assertTrue(needs_review(1023, -64))
        self.assertFalse(needs_review(512, -64))

    def test_flag_depends_on_start_and_depth_sign(self):
        self.assertTrue(needs_review(1023, -1))
        self.assertFalse(needs_review(1023, 0))
        self.assertFalse(needs_review(1023, 1))
        self.assertFalse(needs_review(1022, -64))

    def test_signed_ratio_boundaries(self):
        self.assertTrue(needs_review(1023, -128))
        self.assertFalse(needs_review(1023, 127))
        for depth in (-129, 128):
            with self.subTest(depth=depth), self.assertRaises(ValueError):
                needs_review(512, depth)

    def test_missing_or_invalid_inputs_do_not_clear_review(self):
        for route in [(None, -64), (False, -64), (1024, -64), (-1, -64),
                      (1023, None), (1023, True), (1023, "-64")]:
            with self.subTest(route=route), self.assertRaises(ValueError):
                needs_review(*route)
