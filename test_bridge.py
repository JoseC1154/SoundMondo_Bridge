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

if __name__ == "__main__":
    unittest.main()
