# SoundMondo Bridge | offline plan checks | source signature: smbridge-intelligence-tests-v1
import json
import unittest
from copy import deepcopy

from . import validate
from .brief import draft


class Plans(unittest.TestCase):
    def setUp(self):
        self.plan = draft("Warm keys with slow pad")
        self.parts = self.plan["parts"]

    def test_translation(self):
        for model in ("MONTAGE M", "MODX"):
            for tone in ("Warm", "Bright"):
                for bed in ("slow", "soft"):
                    plan = draft(f"{tone} keys with {bed} pad", model)
                    self.assertIsNone(validate(json.loads(json.dumps(plan))))
                    keys, pad = plan["parts"]
                    self.assertLess(keys["envelope"]["attack_ms"], pad["envelope"]["attack_ms"])
                    self.assertFalse(plan["common"]["portamento"])
                    self.assertEqual(plan["controls"]["super_knob"]["status"], "proposed")
        with self.assertRaises(ValueError):
            draft("warm keys with slow pad plus bass")

    def test_closed_objects(self):
        for obj in (self.plan, self.plan["common"], self.parts[0]["calibration"],
                    self.parts[0], self.parts[0]["engine"],
                    self.parts[1]["envelope"], self.plan["controls"],
                    self.plan["controls"]["super_knob"], self.plan["scenes"][0],
                    self.plan["dependencies"][0]):
            obj["address"] = 1
            self.assertRaises(ValueError, validate, self.plan)
            del obj["address"]

    def test_slots(self):
        for model in ("MONTAGE M", "MODX"):
            plan = draft("bright keys with soft pad", model)
            for number in range(3, 17):
                plan["parts"].append(dict(deepcopy(plan["parts"][0]), id=number,
                                          keyboard=number <= 8))
            validate(plan)
            plan["parts"][8]["keyboard"] = True
            self.assertRaises(ValueError, validate, plan)
            plan["parts"][8].update(id=1, keyboard=False)
            self.assertRaises(ValueError, validate, plan)

    def test_engines(self):
        legacy = draft("warm keys with slow pad", "MODX")
        for settings in (dict(type="AWM2", elements=128, bank="preset"),
                         dict(type="AN-X", oscillators=3, noise=True)):
            self.parts[0]["engine"] = legacy["parts"][0]["engine"] = settings
            validate(self.plan)
            self.assertRaises(ValueError, validate, legacy)
        legacy["parts"][0]["engine"] = dict(type="FM-X", operators=8, algorithm=88)
        validate(legacy)
        legacy["parts"][0]["engine"]["algorithm"] = 89
        self.assertRaises(ValueError, validate, legacy)

    def test_invalid_inputs(self):
        for obj, key, value in (
            (self.plan, "schema", "performance/2"), (self.plan["common"], "headroom_db", 0),
            (self.parts[0]["calibration"], "velocities", [90, 80, 100]),
            (self.parts[0], "notes", [61, 100]),
            (self.parts[0], "notes", [100, 99]), (self.parts[0], "velocities", [0, 100]),
            (self.parts[0], "volume", True), (self.parts[0], "reference", "missing"),
            (self.parts[0]["engine"], "bank", "user"), (self.parts[1], "volume", 128),
            (self.plan["controls"]["super_knob"], "part", 3),
            (self.plan["controls"]["super_knob"], "destination", "raw"),
            (self.plan["controls"], "super_knob", None), (self.plan["scenes"][1], "id", 1)):
            with self.subTest(key=key):
                old = obj[key]
                obj[key] = value
                self.assertRaises(ValueError, validate, self.plan)
                obj[key] = old

    def test_glide(self):
        self.plan["common"]["portamento"] = True
        self.assertRaises(ValueError, validate, self.plan)
        self.parts[0]["glide_reason"] = "Intentional lead slide"
        validate(self.plan)

    def test_evidence_shape_only(self):
        for entry in (self.plan["controls"]["super_knob"], self.plan["scenes"][0]):
            entry["status"] = "programmed"
            self.assertRaises(ValueError, validate, self.plan)
            entry["evidence"] = dict(source="mock", version="mock", readback="mock", audition=None)
            validate(self.plan)
            entry["status"] = "verified"
            self.assertRaises(ValueError, validate, self.plan)
            entry["evidence"]["audition"] = "mock"
            validate(self.plan)
