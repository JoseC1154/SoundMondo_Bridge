# FILE: experiments/expression_audit/test_conflicts.py
import json
import unittest
from copy import deepcopy

from experiments.expression_designer import pressure
from experiments.native_part.test_readbacks import dump, rows
from legacy_m6_envelope import VERSION, VERSION_120, awm2_schema
from .conflicts import audit, inventory, SCHEMA, LIMIT


def sample(name=b"Example", occupied=True, mixed=False):
    if mixed:
        blocks = rows(True)
        for i in range(8, 18):
            for zone in range(5):
                blocks[bytes([32, zone, i, 0])] = blocks[bytes([32, zone, 0, 0])]
        blocks = {k: blocks[k] for k in [k for k in blocks if k[0] < 32] +
                  sorted(k for k in blocks if k[0] >= 32)}
    else:
        blocks = {a: bytearray(size) for a, size in awm2_schema(1)}
        blocks[VERSION] = VERSION_120
    for top in ([6, 16, 17] if mixed else [6, 16]):
        blocks[bytes([top, 0, 0, 0])] = name.ljust(20)
        blocks[bytes([top, 0, 2, 0])][9 if top == 6 else 19] = 64
    if occupied:
        blocks[bytes.fromhex("06051f00")][1] = 1
        blocks[bytes.fromhex("10050000")][1] = 1
    return dump(blocks)


CAT = dict(source="m6_channel", table="ordinary", slot=1, target="volume", id=55)
PAT = dict(source="external_poly", table="key_specific", slot=1, target="element_level", id=2)
SK = dict(source="super_knob", table="ordinary", slot=2, target="element_cutoff", id=85,
          common_slot=32, common_knob=8, part_knob=1)


def proposal(snapshot, *routes, part=1):
    inv = inventory(snapshot, part)
    keep = dict(targets=[], part_slots=[], common_slots=[], key_slots=[], part_knobs=[], common_knobs=[])
    intent = dict(sha256=inv["sha256"], engine=inv["engine"], part=part,
                  routes=list(routes), preserve=keep)
    return dict(schema=SCHEMA, inventory=inv, intent=intent)


def encode(req):
    return json.dumps(req).encode()


class ConflictTests(unittest.TestCase):
    def setUp(self):
        self.raw = sample()

    def test_real_inspector(self):
        req = proposal(self.raw, CAT, PAT, SK)
        before = deepcopy(req)
        out = audit(self.raw, encode(req))
        self.assertEqual(req, before)
        self.assertEqual(out["inventory"]["common_enabled"], [32])
        self.assertEqual(out["inventory"]["part_enabled"], [1])
        self.assertEqual(out["status"], "blocked_conflict")
        self.assertEqual([(x["field"], x["value"]) for x in out["conflicts"]],
                         [("part_slots", 1), ("common_slots", 32)])
        self.assertEqual(out["proposed"], [CAT, PAT, SK])
        self.assertEqual(self.raw, sample())

    def test_no_vacancy_inference(self):
        for raw in (self.raw, sample(occupied=False)):
            out = audit(raw, encode(proposal(raw, PAT)))
            self.assertEqual(out["status"], "blocked_incomplete")
            self.assertTrue(out["unknown"])
            self.assertFalse(out["conflicts"])
            self.assertEqual(out["response"], "untested")
            self.assertFalse(any(out[k] for k in out if k.endswith("_authorized")))

    def test_preservation(self):
        req = proposal(self.raw, SK, PAT)
        keep = req["intent"]["preserve"]
        keep.update(targets=["element_cutoff"], part_slots=[2], common_slots=[32],
                    key_slots=[1], part_knobs=[1], common_knobs=[8])
        out = audit(self.raw, encode(req))
        self.assertEqual(out["preserve"], keep)
        self.assertEqual({x["field"] for x in out["conflicts"]}, set(keep))
        self.assertEqual(out["conflicts"][0]["reasons"], ["inspector_enabled", "declared_preserve"])

    def test_stale(self):
        req = proposal(self.raw, CAT)
        for other in (sample(b"Other"), sample(occupied=False), self.raw[:-1]):
            with self.assertRaises(ValueError):
                audit(other, encode(req))
        for area, changes in [("inventory", dict(part_enabled=[True], common_enabled=[],
                                               part=1.0, verified=True)),
                              ("intent", dict(sha256="0"*64, engine="FM-X", part=2,
                                              pressure_tested=True))]:
            for k, v in changes.items():
                bad = deepcopy(req)
                bad[area][k] = v
                with self.assertRaises(ValueError):
                    audit(self.raw, encode(bad))
        del req["inventory"]["part_enabled"]
        with self.assertRaises(ValueError):
            audit(self.raw, encode(req))

    def test_mixed(self):
        raw = sample(mixed=True)
        route = dict(PAT, target="operator_output", id=26)
        sk = dict(SK, target="feedback", id=104)
        req = proposal(raw, route, sk, part=2)
        self.assertEqual(audit(raw, encode(req))["inventory"]["engine"], "FM-X")
        with self.assertRaises(ValueError):
            audit(raw, encode(proposal(raw, route, sk, part=1)))

    def test_unsupported(self):
        for route in (dict(PAT, id=60), dict(PAT, source="velocity"), dict(PAT, slot=5),
                      dict(PAT, source="m6_poly"), dict(PAT, table="ordinary"),
                      dict(SK, table="key_specific"), dict(SK, id=9), dict(SK, common_slot=33),
                      dict(SK, slot=True), dict(SK, part_knob=0), dict(SK, target="oscillator_output"),
                      dict(SK, common_knob=9), dict(CAT, command="Store")):
            with self.assertRaises(ValueError):
                audit(self.raw, encode(proposal(self.raw, route)))
        for target, code in (("volume", 55), ("variation_send", 51), ("reverb_send", 50)):
            with self.assertRaises(ValueError):
                audit(self.raw, encode(proposal(self.raw, dict(PAT, target=target, id=code))))

    def test_conflicting_intents(self):
        for routes in ((PAT, PAT), (SK, dict(PAT, target="element_cutoff", id=9)),
                       (SK, dict(CAT, slot=2)), (SK, dict(SK, slot=3, target="volume", id=55))):
            with self.assertRaises(ValueError):
                audit(self.raw, encode(proposal(self.raw, *routes)))

    def test_input(self):
        req = proposal(self.raw, PAT)
        raw = encode(req)
        for bad in (b"null", b"["*3000, b"\xff", b'{"intent":{},'+raw[1:], raw+b" "*LIMIT):
            with self.assertRaises(ValueError):
                audit(self.raw, bad)
        for value in ([True], [1, 1], [5], None):
            req["intent"]["preserve"]["key_slots"] = value
            with self.assertRaises(ValueError):
                audit(self.raw, encode(req))

    def test_history_is_separate(self):
        history = pressure.matrix()["history"]
        self.assertEqual(history["source"], "Dusk Glass EP")
        self.assertFalse(history["pressure_evidence"])
        self.assertNotIn("history", audit(self.raw, encode(proposal(self.raw, SK))))
