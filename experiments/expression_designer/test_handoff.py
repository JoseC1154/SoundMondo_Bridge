# FILE: experiments/expression_designer/test_handoff.py
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from hashlib import sha256

from experiments.expression_audit.test_conflicts import sample
from . import handoff as h


def choice(source="m6_channel", target="volume", slot=1):
    return dict(source=source, target=target, slot=slot, override=None,
                suggestion=dict(direction="increase", depth="subtle", curve="late"))


class Handoff(unittest.TestCase):
    def setUp(self):
        self.args = (sample(), "stage-1", 1)
        self.req = h.start(*self.args)
        self.req["routes"] = [choice(), choice("external_poly", "element_level")]

    def pack(self):
        return h.report(*self.args, h.encode(self.req))

    def rows(self):
        return json.loads(self.pack())["body"]["review"]

    def test_scope(self):
        a, b = self.rows()
        self.assertEqual((a["id"], a["mode"], a["occupancy"], a["status"]),
                         (55, "CAT", "enabled", "blocked_conflict"))
        self.assertEqual((b["id"], b["mode"], b["occupancy"], b["status"]),
                         (2, "PAT", "unknown", "blocked_incomplete"))
        self.assertEqual(a["conflicts"][0]["reasons"], ["inspector_enabled"])
        self.assertEqual(self.pack(), self.pack())

    def test_manual(self):
        before = self.pack()
        self.req["routes"][0]["override"] = dict(direction="decrease", depth="strong", curve="early")
        self.assertEqual(self.rows()[0]["effective"]["direction"], "decrease")
        self.assertEqual(self.rows()[0]["status"], "blocked_conflict")
        self.assertIn("manual", h.review(*self.args, h.encode(self.req), self.pack()))
        self.assertRaises(ValueError, h.review, *self.args, h.encode(self.req), before)

    def test_unsupported(self):
        for target in h.dx.PART:
            self.req["routes"] = [choice("external_poly", target)]
            self.req["preserve"]["key_slots"] = [1]
            r = self.rows()[0]
            self.assertEqual((r["id"], r["status"]), (None, "unavailable"))
            self.assertTrue(r["conflicts"])
            for bad in [None, {}, dict(self.req["preserve"], key_slots=[True]),
                        dict(self.req["preserve"], targets=["volume"]*2)]:
                with self.assertRaises(ValueError):
                    h.report(*self.args,h.encode(dict(self.req,preserve=bad)))

    def test_fm(self):
        self.args = (sample(mixed=True), "studio", 2)
        self.req = h.start(*self.args)
        self.req["routes"] = [choice("external_channel", "operator_output"),
                              choice("external_poly", "filter_cutoff")]
        self.assertEqual([r["id"] for r in self.rows()], [106,17])
        self.req["routes"][0]["target"] = "element_level"
        self.assertRaises(ValueError,self.pack)

    def test_stale(self):
        raw = h.encode(self.req)
        for args in [(sample(b"Changed"), "stage-1", 1), (sample(), "stage-2", 1),
                     (sample(), "stage-1", 2), (sample()[:-1], "stage-1", 1)]:
            self.assertRaises(ValueError,h.report,*args,raw)
        for key, value in dict(part=True,part_enabled=[],engine="AN-X",common_enabled=[]).items():
            req = deepcopy(self.req)
            req["inventory"][key] = value
            self.assertRaises(ValueError,h.report,*self.args,h.encode(req))

    def test_duplicates(self):
        for other in [choice(),choice(target="element_pan"),choice(slot=2),
                      choice("external_poly","volume")]:
            self.req["routes"] = [choice(),other]
            self.assertRaises(ValueError,self.pack)

    def test_invalid(self):
        for patch in [dict(source="velocity"),dict(source="m6_poly"),dict(id=55),
                      dict(table="ordinary"),dict(slot=True),dict(slot=5),dict(slot=0),
                      dict(override={}),dict(target=[]),dict(suggestion=None),
                      dict(override=dict(direction="increase",depth=99,curve="late"))]:
            self.req["routes"] = [dict(choice(), **patch)]
            self.assertRaises(ValueError,self.pack)

    def test_authority(self):
        for key,value in dict(receipt="device",hardware=True,assignment_proven=True,
                              gain_authorized=True,midi_authorized=True,response="passed").items():
            self.assertRaises(ValueError,h.report,*self.args,h.encode(dict(self.req,**{key:value})))
            obj = json.loads(self.pack())
            obj["body"][key] = value
            obj["sha256"] = sha256(h.encode(obj["body"])).hexdigest()
            self.assertRaises(ValueError,h.review,*self.args,h.encode(self.req),h.encode(obj))

    def test_bounds(self):
        for raw in [b'{',b'[]',b'{"a":1,"a":2}',b' '*8193,b'\xff']:
            self.assertRaises(ValueError,h.report,*self.args,raw)
        self.assertRaises(ValueError,h.start,sample(),"../x",1)
        self.assertRaises(ValueError,h.review,*self.args,h.encode(self.req),b'x'*32769)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            snap, packet = Path(d)/"snapshot", Path(d)/"review"
            snap.write_bytes(self.args[0])
            def run(mode, *extra):
                return subprocess.run([sys.executable,"-B","-m",h.__name__,mode,str(snap),
                                       "stage-1","1",*extra], input=h.encode(self.req),
                                      capture_output=True,timeout=10)
            self.assertEqual(json.loads(run("start").stdout),h.start(*self.args))
            packet.write_bytes(run("pack").stdout)
            result = run("review","--packet",str(packet))
            self.assertEqual(result.returncode,0)
            self.assertIn(b"blocked conflict",result.stdout)
            self.assertIn(b"PAT",result.stdout)
            self.req["preserve"]["key_slots"] = [1]
            self.assertEqual(run("review","--packet",str(packet)).returncode,2)
            self.assertEqual(self.rows()[1]["status"],"blocked_conflict")
            self.assertEqual(snap.read_bytes(),self.args[0])
