import unittest
from unittest.mock import patch
import json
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

if __name__ == "__main__":
    unittest.main()
