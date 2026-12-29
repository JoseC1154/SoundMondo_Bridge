# FILE: test_dusk_glass.py
"""Synthetic default suite. Private fixtures are supplied explicitly in memory."""
from hashlib import sha256
import struct
import unittest
from unittest.mock import patch

from experiments import dusk_glass as dg


def digest(data):
    return sha256(data).hexdigest()


def flip(data, i):
    return data[:i] + bytes([data[i] ^ 1]) + data[i+1:]


def fixture(n, marker):
    data = bytearray([marker]) * n
    struct.pack_into("<4sI32sQ", data, 0, b"VST3", 1, bytes(32), n - 68)
    for i, length in ((48, n - 332), (80, n - 384), (124, n - 428)):
        struct.pack_into("<I", data, i, length)
    data[120:124] = b"DPFM"
    data[-300:-68] = b"UIDT" + bytes(228)
    data[-68:] = dg._index(n)
    return data


class Structure(unittest.TestCase):
    def setUp(self):
        h, p = fixture(25448, 9), fixture(15408, 7)
        h[132:153] = b"CFX + FM EP".ljust(20) + bytes(1)
        h[2429:2446] = b"Assigned".ljust(16) + bytes(1)
        h[24251] = 64
        h[25140:25142] = bytes(2)
        for i in (312, 802, 12764):
            struct.pack_into("<H", h, i, 1023)
        p[6833:6846] = b"Dark Atmo Pad"
        p[6959], p[6963], p[6965] = 71, 54, 33
        struct.pack_into("<H", p, 6999, 512)
        p[8375], p[8385], p[8387], p[8393] = 34, 1, 192, 1
        for i in range(8):
            j = 7503 + i * 84
            p[j], p[j+4], p[j+6], p[j+44] = 100, 12, 0, 0
        self.host, self.pad = bytes(h), bytes(p)
        self.swap = dg._swap(self.host, self.pad)

    def test_geometry(self):
        x = self.swap
        dg._layout(x, 22320)
        self.assertEqual(x[12592:18357], self.host[12592:18357])
        self.assertEqual(x[18357:20863], self.pad[12592:15098])
        self.assertEqual(x[20863:22018], self.host[23993:25148])
        self.assertEqual(x[22018:22020], bytes(2))
        changed = {i for i in range(6833, 12592) if x[i] != self.pad[i]}
        self.assertEqual(changed, {7049} | {
            i + 84*k for k in range(8) for i in (7503, 7507, 7509, 7547)})
        for k in range(8):
            self.assertEqual([x[i + 84*k] for i in (7503, 7507, 7509, 7547)],
                             [71, 54, 33, 1])

    def test_bounds(self):
        for i in (0, 4, 40, 48, 80, 120, 124, 22020, 22252, 22256, 22272, 22284, 22319):
            with self.subTest(i=i), self.assertRaises(ValueError):
                dg._layout(flip(self.swap, i), 22320)

    def test_edit_guards(self):
        for i in (132, 152, 312, 802, 2429, 6959, 6965, 6999, 8375, 8385,
                  8387, 8393, 12764, 21121, 22010):
            with self.subTest(i=i), self.assertRaises(ValueError):
                dg._finish(flip(self.swap, i))
        with self.assertRaises(ValueError):
            dg._swap(self.host, flip(self.pad, 8135))

    def test_canonical_text_and_scope(self):
        x = dg._finish(self.swap)
        self.assertEqual(x[132:153], b"Dusk Glass EP" + bytes(8))
        self.assertEqual(x[2429:2446], b"Assigned" + bytes(9))
        changed = {i for i in range(len(x)) if x[i] != self.swap[i]}
        self.assertEqual(changed, set(range(132, 152)) | set(range(2437, 2445)) |
                         {312, 313, 802, 803, 6959, 6965, 7000, 8375, 8385,
                          8387, 8393, 12764, 12765})

    def test_no_unverified_sources(self):
        for h, p in ((self.host, self.pad), (self.pad, self.host), (None, None),
                     (self.host, bytearray(self.pad)), (self.host, self.pad + b"x")):
            with self.assertRaises(ValueError):
                dg.assemble(h, p)

    def test_injected_corruption(self):
        final = dg._finish(self.swap)
        with patch.multiple(dg, WARM=digest(self.host), PAD=digest(self.pad),
                            SWAP=digest(self.swap), CANONICAL=digest(final)):
            self.assertEqual(dg.assemble(self.host, self.pad), final)
            for func, data, pos in (("_swap", self.swap, 21000), ("_finish", final, 148),
                                    ("_finish", final, 2445), ("_finish", final, 22010)):
                with patch.object(dg, func, return_value=flip(data, pos)), self.assertRaises(ValueError):
                    dg.assemble(self.host, self.pad)


class Private(unittest.TestCase):
    fixtures = None

    def test_local_recall(self):
        if self.fixtures is None:
            self.skipTest("Supply authorized original, warm, donor, swap and recall bytes")
        original, warm, donor, swap, recall = self.fixtures
        before = list(map(digest, self.fixtures))
        self.assertEqual(before, [dg.ax_op1.BASE, dg.WARM, dg.PAD, dg.SWAP, dg.CANONICAL])
        self.assertEqual(dg._swap(warm, donor), swap)
        for host in (original, warm):
            self.assertEqual(dg.assemble(host, donor), recall)
        self.assertEqual(list(map(digest, self.fixtures)), before)

    def test_local_rejections(self):
        if self.fixtures is None:
            self.skipTest("Private inputs absent")
        original, warm, donor, _, recall = self.fixtures
        for host in (donor, recall, warm[:-1], warm + b"x",
                     dg.ax_op1.candidate(original), dg.ax_op1.candidate(original, b"B")):
            with self.assertRaises(ValueError):
                dg.assemble(host, donor)
        for i in (0, 40, 124, 148, 2445, 6959, 8135, 8393, 12600, 15097, 15407):
            with self.assertRaises(ValueError):
                dg.assemble(warm, flip(donor, i))
        for i in (0, 40, 124, 148, 2445, 6959, 12764, 24251, 25447):
            with self.assertRaises(ValueError):
                dg.assemble(flip(warm, i), donor)
        for bad in (donor[:-1], donor + b"x", bytearray(donor)):
            with self.assertRaises(ValueError):
                dg.assemble(warm, bad)
