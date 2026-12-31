# FILE: experiments/expression_designer/test_pressure.py
import json
import subprocess
import sys
import unittest

from . import pressure as p


def key(**changes):
    return dict(dict(source="external_poly", table="key_specific", slot=1,
                     target="element_level", id=2), **changes)


def ordinary(**changes):
    return key(**(dict(source="m6_channel", table="ordinary", target="volume", id=55) | changes))


def request(*routes, engine="AWM2", **extra):
    return json.dumps(dict(schema="dx-pressure/1", engine=engine, routes=routes, **extra)).encode()


class Pressure(unittest.TestCase):
    def reject(self, *routes, **kwargs):
        with self.assertRaises(ValueError):
            p.check(request(*routes, **kwargs))

    def test_engines(self):
        for engine, name, cat, pat in [
            ("AWM2", "element_level", 60, 2), ("AWM2", "element_cutoff", 85, 9),
            ("FM-X", "operator_output", 106, 26), ("AN-X", "oscillator_output", 136, 39)
        ]:
            for build, good, bad in [(key, pat, cat), (ordinary, cat, pat)]:
                result = p.check(request(build(target=name, id=good), engine=engine))
                self.assertEqual(result["pressure_playback"], "untested")
                self.assertFalse(result["write_authorized"] or result["gain_authorized"])
                self.assertIn("voice use", result["warning"])
                self.reject(build(target=name, id=bad), engine=engine)

    def test_four_sets(self):
        routes = [key(slot=i, target=name, id=n) for i, (name, n) in enumerate([
            ("element_level", 2), ("element_pan", 3), ("element_cutoff", 9),
            ("element_resonance", 10)], 1)]
        p.check(request(*routes, ordinary()))
        self.reject(*routes, key(slot=5))
        self.reject(key(slot=5))
        self.reject(key(), key(target="element_pan", id=3))
        self.reject(key(), ordinary(target="element_level", id=60))

    def test_unavailable(self):
        for name, number in [("volume", 55), ("reverb_send", 50), ("variation_send", 51)]:
            p.check(request(ordinary(target=name, id=number)))
            for value in (number, 2, None):
                self.reject(key(target=name, id=value))
        for source in ("m6_poly", "velocity", "esp", "external_channel", [], None):
            self.reject(key(source=source))
        self.reject(key(), engine="FM-X")
        self.reject(key(), engine="unknown")
        self.reject(key(target="unknown"))

    def test_evidence(self):
        m = p.matrix()
        self.assertFalse(m["history"]["pressure_evidence"])
        self.assertEqual(m["esp_forwarding"], "unknown")
        for field in ("verified", "address", "write_authorized", "evidence", "playback"):
            self.reject(key(**{field: True}))
            self.reject(key(), **{field: True})

    def test_malformed(self):
        self.reject()
        for value in (True, 2.0, "2", 0, -1, 999, [], {}, None):
            self.reject(key(id=value))
            self.reject(key(slot=value))
        for raw in (b'{"engine":"FM-X",'+request(key())[1:], b"["*2000, b"\xff",
                    request(key())+b" "*4096, request(key()).replace(b"/1", b"/2")):
            with self.assertRaises(ValueError):
                p.check(raw)

    def test_cli(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", p.__file__, "check"],
                                  input=raw, capture_output=True, timeout=5)
        self.assertEqual(json.loads(run(request(key())).stdout)["status"], "documented_intent_only")
        bad = run(request(key(source="velocity")))
        self.assertEqual(bad.returncode, 2)
        self.assertFalse(bad.stdout)
