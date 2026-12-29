# FILE: synth_intelligence/test_timbre_plan.py
import json
import unittest
from unittest.mock import patch

from .timbre_plan import plan, _GOALS


def features(**changes):
    return dict(dict(authorized=True, isolated=True, quiet=False, rails=0, rate=48000,
                     centroid=1530.5, rise=20, fade=350), **changes)


class Timbre(unittest.TestCase):
    def test_ballad(self):
        p = plan("A warm romantic ballad electric piano.")
        self.assertEqual(p["status"], "listening-plan")
        self.assertTrue(p["goals"]["tone"]["requested"])
        self.assertFalse(p["goals"]["release"]["requested"])
        self.assertIn("upper voice", p["goals"]["phrasing"]["listen_for"])
        self.assertFalse(p["sound_created"] or p["match_verified"])
        self.assertNotIn("alternative", p)
        self.assertIn("24251", p["audition_route"]["verified"])
        self.assertIn("OP2 stays at 90", p["audition_route"]["verified"])
        self.assertEqual(p["audition_route"]["trial_sha256"],
                         "2b4a727b94f783319088e5761cdc62cf78b37b5fca57cf062cfad3a300ed25f9")

    def test_all_descriptors(self):
        for key, options in _GOALS.items():
            for label in options:
                item = plan("EP with "+label)["goals"][key]
                self.assertEqual(item, dict(choice=label, requested=True, listen_for=options[label]))

    def test_layers(self):
        p = plan("bright FM-X EP, soft attack and long release with pad layer, subtle chorus, gentle vibrato")
        self.assertIn("AWM2", p["alternative"])
        self.assertIn("pad", p["blockers"][-1])
        self.assertIn("Wheel", p["goals"]["controllers"]["listen_for"])
        self.assertEqual(p["goals"]["release"]["choice"], "long release")

    def test_no_guess(self):
        for phrase in ("named recording", "electric piano like the recording", "EP without chorus",
                       "warm bright EP", "EP but never change attack", "EP solo and pad layer",
                       "EP and with bright", "EP store", "volume only", "electric piano with", "warm"):
            p = plan(phrase)
            self.assertEqual(p["status"], "clarify")
            self.assertNotIn("audition_route", p)

    def test_invalid(self):
        for text in (b"EP", "", "x"*161, "EP\n", "a.wav/path", "<script>", "EP 0xF0", None):
            with self.assertRaises(ValueError):
                plan(text)

    def test_reference(self):
        p = plan("EP", reference=features())
        self.assertIn("1530.5 Hz", str(p["comparison"]))
        self.assertIn("350 ms", str(p["comparison"]))
        self.assertEqual(p["audition_route"], plan("EP")["audition_route"])
        self.assertEqual(p["goals"], plan("EP")["goals"])
        p = plan("EP", reference=features(rise=0, fade=None))
        self.assertIn("one 10 ms block", str(p["comparison"]))
        self.assertIn("Missing tail", str(p["comparison"]))

    def test_inspector_margins(self):
        for rise, fade in ((None, None), (0, 0), (11960, None), (None, 11960),
                           (11930, 0), (0, 11930), (6000, 5930)):
            with self.subTest(rise=rise, fade=fade):
                ref = plan("EP", reference=features(rise=rise, fade=fade))["reference"]
                self.assertEqual((ref["rise_ms"], ref["fade_ms"]), (rise, fade))

    def test_impossible_edges(self):
        for rise, fade in ((11990, 0), (11940, 0), (0, 11940), (6000, 5940),
                           (11970, None), (None, 11970)):
            with self.subTest(rise=rise, fade=fade), self.assertRaisesRegex(ValueError, "margins"):
                plan("EP", reference=features(rise=rise, fade=fade))

    def test_bad_summary(self):
        for obj in (None, b"audio", {}, [], features(title="private"), features(authorized=1),
                    features(isolated=False), features(quiet=True), features(rails=False),
                    features(rails=1), features(rate=96000), features(centroid=True),
                    features(centroid=float("nan")), features(centroid=float("inf")),
                    features(rate=44100, centroid=23000), features(rise=-10), features(fade=True),
                    features(rise=11), features(fade=12000), features(rise=6000, fade=6000)):
            with self.assertRaises(ValueError):
                plan("EP", reference={"rise": None} if obj is None else obj)

    def test_in_memory(self):
        f = features()
        with patch("builtins.open", side_effect=AssertionError), patch("os.open", side_effect=AssertionError), \
             patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            p = plan("warm EP", reference=f)
            p["goals"].clear()
            p["reference"].clear()
            self.assertEqual(f, features())
            p = plan("warm EP", reference=f)
            self.assertTrue(p["goals"])
            self.assertEqual(json.loads(json.dumps(p, allow_nan=False)), p)
