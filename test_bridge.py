# SoundMondo Bridge | regression checks | source signature: smbridge-tests-v2
import unittest
from unittest.mock import patch
import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from struct import pack
from threading import Thread
import bridge

class BridgeTests(unittest.TestCase):
    def test_valid_yamaha_message(self):
        self.assertEqual(bridge.sysex([{"0":240,"1":67,"2":2,"3":247}]), b"\xf0\x43\x02\xf7")

    def test_reject_missing_or_invalid_bytes(self):
        for messages in [[{"0":240,"3":247}], [[240,67,200,247]], [[240,68,1,247]], []]:
            with self.subTest(messages=messages), self.assertRaises(ValueError):
                bridge.sysex(messages)

    def test_filter_public_sounds_and_flag_unsupported_models(self):
        rows=[dict(id=1,name="Pad",reface="MODX",user_id=7,private=False,trashed=False),
              dict(id=2,name="Other",reface="MODX",user_id=8,private=False,trashed=False),
              dict(id=3,name="Private",reface="MODX",user_id=7,private=True,trashed=False),
              dict(id=4,name="Different keyboard",reface="DX",user_id=7,private=False,trashed=False)]
        with patch("bridge.get",return_value=json.dumps(dict(results=rows,next=None)).encode()):
            result=bridge.list_sounds("7",1)
        self.assertEqual([(x["id"],x["supported"]) for x in result["sounds"]],[(1,True),(4,False)])

    def test_export_requires_owner_and_public_listing(self):
        with patch("bridge.list_sounds",return_value={"sounds":[]}):
            with self.assertRaises(ValueError):
                bridge.get_sound("7","1",1)
        with patch("bridge.list_sounds",return_value={"sounds":[{"id":1,"supported":True}]}):
            with patch("bridge.get",return_value=json.dumps({"id":1,"user":bridge.API+"users/8/","reface":"MODX"}).encode()):
                with self.assertRaises(ValueError):
                    bridge.get_sound("7","1",1)

    def test_lookup_follows_public_pagination(self):
        detail={"id":12,"user":bridge.API+"users/7/","reface":"MODX","data":{"sysex":[1]}}
        item={"id":12,"name":"Pad","model":"MODX","supported":True}
        with patch("bridge.get",return_value=json.dumps(detail).encode()), patch(
            "bridge.list_sounds",side_effect=[{"sounds":[],"more":True},{"sounds":[item],"more":False}]
        ) as listing:
            result=bridge.lookup_public_sound("12")
        self.assertEqual(result,{"sound":item,"user":"7","page":2})
        self.assertEqual(listing.call_count,2)

    def test_detail_by_itself_does_not_authorize_lookup(self):
        detail={"id":12,"user":bridge.API+"users/7/","reface":"MODX","data":{"sysex":[1]}}
        with patch("bridge.get",return_value=json.dumps(detail).encode()), patch(
            "bridge.list_sounds",return_value={"sounds":[],"more":False}
        ), self.assertRaises(ValueError):
            bridge.lookup_public_sound("12")

    def test_merger_requires_exact_signature(self):
        with patch("bridge.get",return_value=b"wrong version"), self.assertRaisesRegex(ValueError,"checksum"):
            bridge.prepare_merger()

class TrialEndpointTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler)
        self.worker = Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.body = pack(">III", 23055, 72880, 17522) + bytes(23055 + 72880 + 17522)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join()

    def post(self, body, origin=None, path="/api/experimental-ruben-audition"):
        conn = HTTPConnection("127.0.0.1", self.server.server_port)
        try:
            conn.request("POST", path, body=body, headers={"Origin": origin or self.origin,
                "Content-Type": "application/octet-stream"})
            res = conn.getresponse()
            return res.status, res.read()
        finally:
            conn.close()

    def test_untrusted_origin_never_calls_candidate(self):
        with patch("bridge.guarded_candidate") as guarded:
            self.assertEqual(self.post(self.body, "https://untrusted.example")[0], 403)
            guarded.assert_not_called()

    def test_incorrect_size_and_header_never_call_candidate(self):
        with patch("bridge.guarded_candidate") as guarded:
            self.assertEqual(self.post(self.body[:-1])[0], 400)
            self.assertEqual(self.post(bytes(len(self.body)))[0], 400)
            guarded.assert_not_called()

    def test_guarded_rejection_returns_no_packet_data(self):
        code, content = self.post(self.body)
        self.assertEqual(code, 400)
        self.assertIn("verified starting state", json.loads(content)["error"])

    def test_only_guarded_output_returned(self):
        with patch("bridge.guarded_candidate", return_value=b"diagnostic") as guarded:
            self.assertEqual(self.post(self.body), (200, b"diagnostic"))
            guarded.assert_called_once_with(bytes(23055), bytes(72880), bytes(17522))


class EditorEndpointTests(unittest.TestCase):
    setUp = TrialEndpointTests.setUp
    tearDown = TrialEndpointTests.tearDown

    def test_editor_guard_and_invalid_binary(self):
        for headers, expected in [({"Host": "invalid"}, 403), ({"Origin": "null"}, 403),
                                  ({"Content-Length": "82026"}, 400),
                                  ({"Content-Encoding": "gzip"}, 400),
                                  ({"Transfer-Encoding": "chunked"}, 400),
                                  ({"Content-Type": "text/plain"}, 415), ({}, 400)]:
            with self.subTest(headers=headers):
                conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
                try:
                    conn.request("POST", "/api/editor-inspect", b"" if headers else bytes(17522),
                                 {"Origin": self.origin, "Content-Length": "17522",
                                  "Content-Type": "application/octet-stream", **headers})
                    response = conn.getresponse()
                    self.assertEqual(response.status, expected)
                    if expected != 403:
                        self.assertEqual(response.getheader("Cache-Control"), "no-store")
                        self.assertEqual(set(json.loads(response.read())), {"error"})
                finally:
                    conn.close()


class PlanningEndpointTests(unittest.TestCase):
    setUp = TrialEndpointTests.setUp
    tearDown = TrialEndpointTests.tearDown

    def plan(self, body, **headers):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            defaults = {"Content-Type": "application/json", "Origin": self.origin}
            conn.request("POST", "/api/designer-plan", body, {**defaults, **headers})
            response = conn.getresponse()
            raw = response.read()
            if response.status == 403:
                return 403, None
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertEqual(response.getheader("Content-Type"), "application/json")
            return response.status, json.loads(raw)
        finally:
            conn.close()

    def test_plan_all_phrases_and_models(self):
        from synth_intelligence import validate
        with patch.object(bridge.Handler, "designer_request") as mixer, \
                patch("bridge.awm2_preflight") as conversion:
            for model in ("MODX", "MONTAGE M"):
                for tone in ("bright", "warm"):
                    for bed in ("slow", "soft"):
                        brief = f"{tone} keys with {bed} pad"
                        status, plan = self.plan(json.dumps(dict(brief=brief, model=model)))
                        self.assertEqual(status, 200)
                        validate(plan)
                        self.assertEqual(plan["model"], model)
                        self.assertEqual(plan["common"]["brief"], brief)
                        self.assertEqual(plan["controls"]["super_knob"]["status"], "proposed")
            mixer.assert_not_called()
            conversion.assert_not_called()

    def test_request_scopes(self):
        whole = dict(scope="performance", model="MONTAGE M", brief="warm keys with soft pad")
        self.assertEqual(self.plan(json.dumps(whole)), self.plan(json.dumps(
            dict(model=whole["model"], brief=whole["brief"]))))
        single = dict(whole, scope="part", brief="Gentle keys")
        change = dict(single, scope="modify", target=1, operation="add", reference="Stage v2")
        with patch("bridge.plan_performance") as planner, patch.object(bridge.Handler, "designer_request") as mixer:
            for req in [single] + [dict(change, operation=op, target=t)
                                   for op in ("add", "replace", "refine") for t in (1, 16)]:
                self.assertEqual(self.plan(json.dumps(req)), (200, dict(
                    schema="designer-request/1", status="requested", request=req)))
            planner.assert_not_called()
            mixer.assert_not_called()
        invalid = [dict(change, target=t) for t in (0, 17, True, 1.0, "1", None)]
        invalid.extend({k:v for k,v in change.items() if k != key} for key in change)
        for req in invalid + [dict(change, operation="send"), dict(change, reference=" "),
                              dict(change, reference=[]), dict(change, send=True),
                              dict(single, target=2), dict(whole, operation="add"),
                              dict(single, model="MMODXM"), dict(single, model="MODX M"), dict(single, scope="store"),
                              dict(single, brief="x"*97), dict(single, brief="")]:
            self.assertEqual(self.plan(json.dumps(req))[0], 400, req)

    def test_plan_rejects_invalid_inputs(self):
        good = dict(brief="warm keys with soft pad", model="MODX")
        for obj in [None, [], {}, {"model":"MODX"}, dict(good, send=True),
                    dict(good, model="MODX M"), dict(good, brief=good["brief"]+" plus bass"),
                    dict(good, brief=True), dict(good, model=3), dict(good, brief=[])]:
            with self.subTest(obj=obj):
                self.assertEqual(self.plan(json.dumps(obj))[0], 400)
        for raw in [b"{", b"\xff", b" " * 1025, b"",
                    b'{"model":"MODX","model":"MODX","brief":"warm keys with soft pad"}']:
            status, value = self.plan(raw)
            self.assertEqual(status, 400)
            self.assertTrue(value["error"])
        for mime in ("text/plain", "application/json; charset=utf-8", "application/octet-stream"):
            self.assertEqual(self.plan(json.dumps(good), **{"Content-Type":mime})[0], 415)

    def test_plan_body_deadline_and_recovery(self):
        from socket import SHUT_WR
        from select import select
        request = json.dumps(dict(brief="warm keys with soft pad", model="MODX"))
        for stalled in (False, True):
            conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
            try:
                conn.request("POST", "/api/designer-plan", b"{", {
                    "Content-Length": "50", "Content-Type": "application/json", "Origin": self.origin})
                if stalled:
                    # A concurrent valid request must finish before the stalled read expires.
                    self.assertEqual(self.plan(request)[0], 200)
                    self.assertFalse(select([conn.sock], [], [], 0)[0])
                else:
                    conn.sock.shutdown(SHUT_WR)
                response = conn.getresponse()
                self.assertEqual(response.status, 408 if stalled else 400)
                self.assertIn("error", json.loads(response.read()))
            finally:
                conn.close()
        self.assertEqual(self.plan(request)[0], 200)

    def test_plan_failure_is_generic(self):
        with patch("bridge.plan_performance", side_effect=RuntimeError("internal details")):
            request = json.dumps(dict(brief="warm keys with soft pad", model="MODX"))
            self.assertEqual(self.plan(request), (500, {"error":"Could not build a local plan."}))

    def test_plan_rejects_headers_before_body(self):
        # Advertise a body but send nothing. An attempted read would time out.
        with patch("bridge.plan_performance") as planner:
            for headers in [{"Origin":"null"}, {"Origin":"https://example.invalid"},
                            {"Host":"other.invalid", "Origin":"http://other.invalid"}]:
                self.assertEqual(self.plan(b"", **{"Content-Length":"50", **headers})[0], 403)
            for headers in [{"Content-Length":"1025"}, {"Content-Length":"-1"},
                            {"Transfer-Encoding":"chunked"}, {"Content-Encoding":"gzip"}]:
                self.assertEqual(self.plan(b"", **headers)[0], 400)
            planner.assert_not_called()

if __name__ == "__main__":
    unittest.main()
