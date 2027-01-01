# FILE: test_editor_snapshot.py
"""Synthetic frames only. Exact identity stand-ins are confined to tests."""
import base64
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess
from threading import Thread
import unittest
from unittest.mock import patch

import bridge
from experiments.native_part.test_readbacks import dump, rows
from legacy_m6_envelope import VERSION
from synth_intelligence import editor_snapshot as editor
from synth_intelligence.inspect_performance import inspect_capture
from test_home_snapshot import snapshot


def fixture(profile):
    dusk = profile == 'dusk'
    data = rows(dusk=dusk, edited=profile != 'factory')
    title = b'Dusk Glass EP' if dusk else b"Classic 80's DX7 EP"
    for top, name in [(6, title), (16, b'<img>'), (17, b'Keys')]:
        if top == 17 and not dusk:
            continue
        data[bytes([top,0,0,0])][:] = name.ljust(20)
        data[bytes([top,0,2,0])][9 if top == 6 else 19] = 64
        if top != 6:
            data[bytes([top,0,1,0])][2] = 1
    return data


def stand_in(raw, profile):
    return patch.dict(editor.PINS, {sha256(raw).hexdigest(): profile})


class Snapshot(unittest.TestCase):
    def test_existing_path_unchanged(self):
        raw = snapshot()
        self.assertEqual(editor.inspect_editor(raw), inspect_capture(raw))
        for profile in editor.PINS.values():
            with self.assertRaises(ValueError):
                inspect_capture(dump(fixture(profile)))

    def test_exact_identity(self):
        for pin, profile in editor.PINS.items():
            for file in ['builder.js', 'designer_native.js' if profile != 'dusk' else 'midi_preview.js']:
                self.assertIn(pin, Path(file).read_text())
            raw = dump(fixture(profile))
            with self.assertRaises(ValueError):
                editor.inspect_editor(raw)
            with stand_in(raw, profile):
                report = editor.inspect_editor(raw)
                self.assertFalse(report['sync_authorized'])
                self.assertEqual(report['evidence']['source_sha256'], sha256(raw).hexdigest())
                self.assertEqual(report['evidence']['packets'], 379 if profile == 'dusk' else 241)
                self.assertEqual([p['engine_family'] for p in report['parts']],
                                 ['AWM2','FM-X'] if profile == 'dusk' else ['FM-X'])
                data = fixture(profile)
                data[bytes.fromhex('10000200')][25] = 70
                with self.assertRaises(ValueError):
                    editor.inspect_editor(dump(data))  # valid checksum, same name, different source

    def reject_even_if_pinned(self, raw, profile='dusk'):
        with stand_in(raw, profile), self.assertRaises(ValueError):
            editor.inspect_editor(raw)

    def test_framing(self):
        raw = dump(fixture('dusk'))
        for index in (0, 2, 5, 7, 13, -2, -1):
            self.reject_even_if_pinned(raw[:index] + bytes([raw[index] ^ 1]) + raw[index+1:])
        self.reject_even_if_pinned(raw[:-14])
        self.reject_even_if_pinned(raw + b'\0')

    def test_orphan_duplicate_sparse_and_wrong_sizes(self):
        for old, new in [('11000000','12000000'), ('31000000','21000000'),
                         ('31020600','31020700'), ('20000000','40000000')]:
            data = fixture('dusk')
            raw = dump(data)
            # Replace a complete frame with a new, correctly checksummed frame.
            from experiments.native_part.test_readbacks import packet
            frame = packet(bytes.fromhex(old), data[bytes.fromhex(old)])
            self.assertIn(frame, raw)
            self.reject_even_if_pinned(raw.replace(frame, packet(bytes.fromhex(new), data[bytes.fromhex(old)])))
        data = fixture('dusk')
        data[bytes.fromhex('31020600')].pop()
        data[bytes.fromhex('31020700')].append(0)
        self.reject_even_if_pinned(dump(data))

    def test_contradictions(self):
        for address, offset in [('06000000', 0), ('31000000',61), ('31020000',49),
                                ('10000200',17), ('10000200',21), ('10000200',23),
                                ('11000100',2), ('10000100',3), ('11000200',16),
                                ('11050000',0), (VERSION.hex(),1)]:
            data = fixture('dusk')
            data[bytes.fromhex(address)][offset] ^= 1
            with self.subTest(address=address,offset=offset):
                self.reject_even_if_pinned(dump(data))
        self.reject_even_if_pinned(dump(fixture('relay')), 'factory')
        self.reject_even_if_pinned(dump(fixture('factory')), 'relay')

    def test_loopback_and_cards(self):
        trials = []
        with bridge.ThreadingHTTPServer(('127.0.0.1',0), bridge.Handler) as server:
            Thread(target=server.serve_forever,daemon=True).start()
            origin = 'http://127.0.0.1:' + str(server.server_port)

            def post(raw):
                conn = HTTPConnection(*server.server_address, timeout=4)
                try:
                    conn.request('POST','/api/editor-inspect',raw,
                                 {'Origin':origin,'Content-Type':'application/octet-stream'})
                    response = conn.getresponse()
                    self.assertEqual(response.getheader('Cache-Control'), 'no-store')
                    return response.status, json.loads(response.read())
                finally:
                    conn.close()
            try:
                for pin, profile in list(editor.PINS.items()):
                    raw = dump(fixture(profile))
                    self.assertEqual(post(raw)[0], 400)
                    with stand_in(raw,profile):
                        status, result = post(raw)
                        self.assertEqual(status,200)
                        trials.append(dict(original=pin, response=result,
                                           data=base64.b64encode(raw).decode()))
            finally:
                server.shutdown()
        subprocess.run(['node','test_editor_snapshot.cjs','--synthetic'], input=json.dumps(trials).encode(),
                       check=True, timeout=10)
