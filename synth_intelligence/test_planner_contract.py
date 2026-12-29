# FILE: synth_intelligence/test_planner_contract.py
"""Synthetic offline boundary tests."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

import bridge
from . import validate
from . import planner_contract as c


def ask(scope="part", text="Warm piano", model="MONTAGE M", **kw):
    return c.prepare(scope=scope, text=text, model=model, authorized=True, **kw)


def reply(raw, intent):
    return json.dumps(dict(schema="planner-response/1", request_sha256=sha256(raw).hexdigest(),
                           intent=intent)).encode()


PART = dict(schema="designer-request/1", scope="part", model="MONTAGE M", brief="warm piano")


class Contract(unittest.TestCase):
    def test_opt_in(self):
        for flag in (False, None, 1, "yes", []):
            with self.assertRaises(ValueError):
                c.prepare(scope="part", model="MODX", text="warm piano", authorized=flag)
        self.assertEqual(json.loads(ask()), dict(schema="planner-request/1", scope="part",
                                                model="MONTAGE M", text="Warm piano"))

    def test_performances(self):
        for model in ("MODX", "MONTAGE M"):
            for tone in ("bright", "warm"):
                for pad in ("soft", "slow"):
                    text = f"{tone} keys with {pad} pad"
                    raw = ask("performance", text, model)
                    response = reply(raw, dict(schema="performance/1", model=model, brief=text))
                    plan = c.accept(raw, response)
                    validate(plan)
                    self.assertEqual(plan, bridge.plan_performance(text, model))

    def test_part(self):
        for model in ("MODX", "MONTAGE M"):
            raw = ask(model=model)
            self.assertEqual(c.accept(raw, reply(raw, dict(PART, model=model))),
                             bridge.part_request(dict(scope="part", model=model, brief="warm piano")))

    def test_roles(self):
        raw = ask("balance", c.PADS, roles=["lead-keys", "support-pad", "strings", "support-pad"])
        groups = [dict(role="lead-keys", parts=[1], reduce=0),
                  dict(role="support-pad", parts=[2, 4], reduce=4),
                  dict(role="strings", parts=[3], reduce=0)]
        plan = dict(schema="role-proposal/1", model="MONTAGE M", groups=groups)
        self.assertEqual(c.accept(raw, reply(raw, plan)), plan)
        for change in (dict(parts=[2]), dict(parts=[2, 2]), dict(reduce=5),
                       dict(role="lead"), dict(reduce=4.0), dict(parts=[True, 4])):
            bad = dict(plan, groups=[groups[0], dict(groups[1], **change), groups[2]])
            with self.assertRaises(ValueError):
                c.accept(raw, reply(raw, bad))
        groups[0]["parts"] = [True]
        with self.assertRaises(ValueError):
            c.accept(raw, reply(raw, plan))

    def test_roles_invalid(self):
        for roles in (None, [], ["lead-keys"], ["support-pad"]*2, ["lead-keys", "support-pad"]*5,
                      ["lead-keys", "support-pad", "name.syx"], ["lead-keys", {}]):
            with self.assertRaises(ValueError):
                ask("balance", c.PADS, roles=roles)
        for args in (("balance", c.PADS, "MODX"), ("balance", c.PADS+" except part 2"), ()):
            with self.assertRaises(ValueError):
                ask(*args, roles=["lead-keys", "support-pad"])

    def test_unsupported(self):
        for args in (("modify",), ("part", "warm piano", "MODX M"), ("performance", "warm piano"),
                     ("part", "x"*97), ("part", None), ("part", "warm piano", [])):
            with self.assertRaises(ValueError):
                ask(*args)
        for text in ("MIDI", "F0 43 F7", "SysEx", "Store", "warm piano\n", "warm piano then sync",
                     "/tmp/a.syx", "C:\\preset", "a.vstpreset", "ticket", "approve", "https://example.org",
                     "<script>", "import os", "exec(1)", "warm pіano", "warm piano\x00"):
            with self.assertRaises(ValueError):
                ask(text=text)
            with self.assertRaises(ValueError):
                c.accept(ask(), reply(ask(), dict(PART, brief=text)))

    def test_stale_and_extra(self):
        raw = ask()
        for other in (ask(model="MODX"), ask(text="warm piano"), ask(text="soft pad")):
            with self.assertRaises(ValueError):
                c.accept(other, reply(raw, PART))
        for extra in (dict(target=1), dict(scope="modify"), dict(ticket="abc"), dict(approval=True),
                      dict(schema="role-blend/2"), dict(status="verified"), dict(model="MODX")):
            with self.assertRaises(ValueError):
                c.accept(raw, reply(raw, dict(PART, **extra)))
        with self.assertRaises(ValueError):
            c.accept(raw, reply(raw, PART)[:-1]+b',"extra":0}')

    def test_wire(self):
        raw = ask()
        valid = reply(raw, PART)
        for bad in (b"", None, b"\xff", b"[]", b"null", b"NaN", b"Infinity", b"1e500",
                    b" "*1025+valid, valid+b"{}", b"["*500+b"]"*500,
                    valid.replace(b'"part"', b'"part","scope":"part"'),
                    valid[:-1]+b',"schema":"planner-response/1"}'):
            with self.assertRaises(ValueError):
                c.accept(raw, bad)
        for bad in (raw+b" ", b" "*513+raw, raw[:-1]+b',"scope":"part"}',
                    raw[:-1]+b',"file":"x"}', b"{}", b"null", b"\xf0\xf7"):
            with self.assertRaises(ValueError):
                c.accept(bad, reply(bad, PART))

    def test_no_io(self):
        with patch("builtins.open", side_effect=AssertionError), patch("os.open", side_effect=AssertionError), \
             patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            raw = ask()
            self.assertEqual(c.accept(raw, reply(raw, PART))["status"], "requested")
            self.test_performances()
            self.test_roles()
