# FILE: experiments/hybrid_builder/test_plan.py
import json
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

from . import plan


def example():
    return plan.brief(plan.EXAMPLES["worship"])


class Hybrid(unittest.TestCase):
    def test_brief(self):
        r = plan.review(example())
        self.assertEqual([p["slot"] for p in r["parts"]], [1, 2, 3, 4, 8])
        self.assertEqual(r["original_pcm_bytes_scenario"], 7938000)
        self.assertIsNone(r["device_memory_bytes"])
        self.assertEqual(len(r["overlapping_slots"]), 6)
        self.assertEqual([g["demand"] for g in r["voices"]["montage_m_3_00"].values()],
                         [44, 11, 11, 11])
        self.assertEqual(r["voices"]["esp_3_0_1"]["awm2"]["demand"], 55)
        native = (Path(__file__).resolve().parents[2] / "designer_native.js").read_text()
        self.assertIn("const target='" + r["parts"][1]["reference_sha256"] + "'", native)
        self.assertTrue(all(not p["source_verified"] for p in r["parts"]))

    def test_no_authority(self):
        req = plan.brief(plan.EXAMPLES["ambient"])
        before = plan.review(req)
        for p in req["parts"]:
            p["permission_for"] = p["source"]
        r = plan.review(req)
        self.assertNotEqual(before["plan_sha256"], r["plan_sha256"])
        self.assertFalse(any(v for k, v in r.items() if k.endswith("_authorized") or k == "playable"))
        self.assertTrue(any("Library" in w for w in r["warnings"]))
        req["parts"][0]["source"] = "library strings"
        with self.assertRaises(ValueError):
            plan.review(req)

    def test_switches_and_limits(self):
        req = plan.brief("Layer grand piano on soft strikes with my sample on firm strikes")
        req["sounding"] = dict(held=1, sustained=0, releasing=0)
        a, b = req["parts"]
        a["cost"], b["cost"] = 80, 64
        for axis in ("velocities", "notes"):
            a[axis], b[axis] = [21, 79], [80, 108]
            r = plan.review(req)
            self.assertFalse(r["overlapping_slots"])
            self.assertEqual(r["voices"]["esp_3_0_1"]["awm2"]["demand"], 80)
            b[axis][0] = 79
            r = plan.review(req)
            self.assertEqual(r["overlapping_slots"], [[1, 2]])
            self.assertTrue(r["voices"]["esp_3_0_1"]["awm2"]["exceeded"])
            self.assertFalse(any(g["exceeded"] for g in r["voices"]["montage_m_3_00"].values()))

    def test_crossing_zones(self):
        req = plan.brief("Layer grand piano with soft strings with fm keys")
        a, b, c = req["parts"]
        a.update(notes=[0, 60], velocities=[100, 127])
        b.update(notes=[60, 127], velocities=[1, 100])
        c.update(notes=[61, 127], velocities=[101, 127])
        r = plan.review(req)
        self.assertEqual(r["overlapping_slots"], [[1, 2]])
        self.assertEqual(r["voices"]["montage_m_3_00"]["preset_awm2"]["demand"], 66)

    def test_tail_pressure(self):
        req = example()
        for n in (7, 8):
            req["sounding"]["releasing"] = n
            for g in plan.review(req)["voices"].values():
                self.assertEqual(g["an_x"]["exceeded"], n == 8)

    def test_expression(self):
        req = example()
        for source, target, status in [
                ("m6_poly", "element_level", "unavailable"),
                ("external_poly", "volume", "unavailable"),
                ("external_poly", "element_level", "documented_only"),
                ("m6_channel", "volume", "documented_only")]:
            req["parts"][0]["pressure"] = dict(source=source, target=target)
            e = plan.review(req)["parts"][0]["expression"]
            self.assertEqual(e["status"], status)
            if status == "documented_only":
                self.assertEqual(e["assignment"], "unverified")
                self.assertEqual(e["page"], 207 if source == "external_poly" else 199)

    def test_reject(self):
        for change in [
            dict(slot=True), dict(slot=2), dict(name="Air Pad"), dict(name="<script>"),
            dict(notes=[-1, 1]), dict(velocities=[0, 70]), dict(notes=[62, 61]),
            dict(velocities=[1, 128]), dict(cost=0), dict(cost=1.5), dict(source="unknown"),
            dict(permission_for=True), dict(wave_id=1), dict(playable=True),
            dict(pressure=dict(source="m6_channel", target="feedback")),
            dict(pressure=dict(source="unknown", target="element_level"))]:
            req = example()
            req["parts"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                plan.review(req)
        for change in [dict(muted=False), dict(slot=7), dict(keyboard_control=True), dict(pressure={})]:
            req = example()
            req["parts"][-1].update(change)
            with self.assertRaises(ValueError):
                plan.review(req)
        req = example()
        req["parts"][2]["notes"] = [0, 127]
        with self.assertRaises(ValueError):
            plan.review(req)

    def test_bounds(self):
        for text in ("Layer air pad", "Layer grand piano with air pad without reverb",
                     "Layer bass with air pad", "Layer fm keys with mute", "x"*257):
            with self.assertRaises(ValueError):
                plan.brief(text)
        for raw in (b'{"schema":1,"schema":2}', b'[]', b'{'*17000, bytes([255])):
            with self.assertRaises(ValueError):
                plan.parse(raw)

    def test_cli(self):
        cmd = [sys.executable, "-B", "-m", "experiments.hybrid_builder.plan"]
        for key in plan.EXAMPLES:
            raw = subprocess.check_output(cmd + ["example", key])
            self.assertEqual(raw, subprocess.check_output(cmd + ["brief", plan.EXAMPLES[key]]))
            self.assertEqual(json.loads(subprocess.check_output(cmd + ["review"], input=raw)),
                             plan.parse(raw))
            html = subprocess.check_output(cmd + ["preview"], input=raw).decode()
            tags = []
            parser = HTMLParser()
            parser.handle_starttag = lambda tag, attrs: tags.append(tag)
            parser.feed(html)
            self.assertFalse(set(tags) & {"script", "link", "form", "audio", "iframe", "img"})
            self.assertIn("default-src 'none'", html)
            self.assertIn("Plan only", html)
            self.assertIn(plan.parse(raw)["plan_sha256"], html)
