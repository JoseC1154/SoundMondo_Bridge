# FILE: synth_intelligence/test_semantic_plan.py
"""Synthetic requests and optional pinned local read-only evidence."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from . import semantic_plan as cq


def request(**changes):
    obj = dict(schema="tone-request/1", model="MONTAGE M", engine="FM-X", part=7,
               brief="warm electric piano", attack="softer", release="longer",
               modulation="vibrato", effects=["reverb", "chorus"], controller="wheel_vibrato")
    return json.dumps(dict(obj, **changes)).encode()


class Semantics(unittest.TestCase):
    def test_dimensions(self):
        for engine in cq.ENGINES:
            for tone in ("bright", "warm"):
                for control in ("wheel_vibrato", "super_knob_brightness", "unchanged"):
                    p = cq.plan(request(engine=engine, controller=control, brief=tone+" pad"))
                    self.assertEqual(p["intent"]["brief"], tone+" pad")
                    self.assertEqual(p["status"], "proposed")
                    self.assertIsNone(p["observations"])
                    self.assertFalse(any(p[k] for k in ("write_authorized", "sync_authorized",
                        "export_authorized", "effect_types_verified", "routing_verified")))
                    self.assertEqual(len(p["steps"]), 6 + (control != "unchanged"))
                    self.assertIn("variation_type", p["parameters"])
                    self.assertEqual(p["parameters"]["reverb_send"]["scope"], "part")
                    self.assertEqual(p["parameters"]["reverb_return"]["scope"], "common")
                    self.assertEqual("super_knob" in p["parameters"], control == "super_knob_brightness")
                    if engine == "AN-X" and control == "wheel_vibrato":
                        self.assertNotIn("pitch_lfo_speed", p["steps"][-1]["parameters"])
                    self.assertTrue(all(not v["editable"] for v in p["parameters"].values()))

    def test_listening_scope(self):
        checks = cq.plan(request())["ep_listening_checks"]
        self.assertEqual(len(checks), 3)
        self.assertIn("tine", checks[0])
        self.assertEqual(cq.plan(request(brief="warm bass"))["ep_listening_checks"], [])
        self.assertNotEqual(checks, cq.plan(request(attack="sharper"))["ep_listening_checks"])

    def test_snapshot(self):
        first = cq.plan(request())
        first["steps"][0]["parameters"].append("arbitrary")
        self.assertNotIn("arbitrary", cq.plan(request())["parameters"])

    def test_numeric_domains(self):
        for engine in cq.ENGINES:
            for key, row in cq.vocabulary(engine).items():
                bounds = row["display_range"]
                if bounds is None:
                    with self.assertRaises(ValueError):
                        cq.validate_value(engine, key, 0)
                    continue
                lo, hi = bounds
                for x in (lo, hi):
                    cq.validate_value(engine, key, x)
                for x in (lo-1, hi+1, True, 1.0, "1", None):
                    with self.assertRaises(ValueError):
                        cq.validate_value(engine, key, x)

    def test_cross_engine(self):
        for engine, key in [("AWM2", "operator_level"), ("FM-X", "element_attack"),
                            ("AN-X", "algorithm"), ("FM-X", "chorus_send"),
                            ("FM-X", "algorithm"), ("AN-X", "part_route_destination")]:
            with self.assertRaises(ValueError):
                cq.validate_value(engine, key, 0)
        self.assertEqual(cq.vocabulary("FM-X")["operator_level"]["address_pattern"], "3p 02 0o 30")
        self.assertEqual(cq.vocabulary("AWM2")["element_cutoff"]["scope"], "element")
        self.assertEqual(cq.vocabulary("AN-X")["filter_cutoff"]["scope"], "filter")

    def test_invalid(self):
        for change in (dict(model="MODX"), dict(engine="Drum"), dict(part=True), dict(part=17),
                       dict(part=0), dict(controller="ribbon"), dict(modulation="unchanged"),
                       dict(attack=0), dict(release="forever"), dict(effects=["delay"]),
                       dict(effects=["chorus"]*2), dict(effects="hall"), dict(effects=[{}]),
                       dict(brief="warm piano with delay"), dict(brief="bright warm piano"),
                       dict(brief="soft pad"), dict(authorized=True), dict(address="30020630")):
            with self.assertRaises(ValueError):
                cq.plan(request(**change))
        for raw in (request()[:-1]+b',"part":7}', request()+b' '*1024, b'[]', b'\xff'):
            with self.assertRaises(ValueError):
                cq.plan(raw)

    def test_capture_boundary(self):
        for data, pin in [(b"bad", None), (None, cq.DONOR), (b"bad", cq.DONOR),
                          (b"bad", cq.sha256(b"bad").hexdigest())]:
            with self.assertRaises(ValueError):
                cq.plan(request(), capture=data, pin=pin)
        with patch.object(cq, "DONOR", cq.sha256(b"bad").hexdigest()):
            with self.assertRaises(ValueError):
                cq.plan(request(), capture=b"bad", pin=cq.DONOR)

    @unittest.skipUnless(os.getenv("SMBRIDGE_INSPECT_FIXTURE"), "Optional private player edit")
    def test_local(self):
        path = Path(os.environ["SMBRIDGE_INSPECT_FIXTURE"])
        data = path.read_bytes()
        pin = next(k for k, v in cq.REVISIONS.items() if v == "player-edit")
        result = cq.plan(request(), capture=data, pin=pin)
        self.assertEqual(result["observations"]["reverb_send"], 14)
        self.assertEqual(result["observations"]["variation_send"], 33)
        screen = result["observations"]["controller_screen"]
        self.assertEqual(len(screen["warnings"]), 2)
        self.assertTrue(screen["review_required"])
        self.assertEqual(screen["ribbon_cutoff"]["status"], "unverified")
        self.assertEqual(screen["knob1_volume"]["signed_depth"], -64)
        self.assertIsNone(cq.plan(request(part=1), capture=data, pin=pin)["observations"]["controller_screen"])
        self.assertNotIn(pin, json.dumps(result))
        for engine in ("AN-X", "AWM2"):
            with self.assertRaises(ValueError):
                cq.plan(request(engine=engine), capture=data, pin=pin)
        self.assertEqual(path.read_bytes(), data)

    def test_cli(self):
        for raw, code in [(request(), 0), (request(engine="Unknown"), 1)]:
            p = subprocess.run([sys.executable, "-B", "-m", cq.__name__], input=raw,
                               capture_output=True, timeout=10)
            self.assertEqual(p.returncode, code, p.stderr)
            self.assertEqual(json.loads(p.stdout)["status"], "rejected" if code else "proposed")
