# FILE: test_designer_hybrid.py
"""Cross-check the browser subset against FN, DX and EB in the checkout."""
import json
import os
from pathlib import Path
import subprocess
from threading import Thread
from urllib.request import urlopen
import unittest

from experiments.hybrid_builder import plan
import test_reference_web as ref


def js(code, payload=None):
    return json.loads(subprocess.check_output(['node', '-e',
        "const h=require('./designer_hybrid.js'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));"
        + code], input=json.dumps(payload).encode()))


class Parity(unittest.TestCase):
    def test_examples(self):
        for k, line in plan.EXAMPLES.items():
            self.assertEqual(plan.brief(line), js("console.log(JSON.stringify(h.example(data)))", k.title()))

    def test_costs_and_matrix(self):
        requests = []
        for key in plan.EXAMPLES:
            for src, (_, _, _, target) in plan.SOURCES.items():
                if not target:
                    continue
                for origin in (*plan.dx.SOURCES, 'm6_poly'):
                    for destination in [target, 'volume']:
                        req = plan.brief(plan.EXAMPLES[key])
                        req['parts'][0] = plan.layer(1, src, [1, 79])
                        req['parts'][0].update(name="First", permission_for=src,
                            pressure=dict(source=origin, target=destination))
                        req['parts'][1]['notes'] = [60, 108]
                        requests.append(req)
        for v in [79, 80, 81]:
            req = plan.brief('Layer grand piano on soft strikes with my sample on firm strikes')
            req['parts'][0]['cost'] = 10
            req['parts'][1].update(cost=8, velocities=[v, 127], pressure=None)
            requests.append(req)
        for n in [16,17,128,129]:
            req = plan.brief(plan.EXAMPLES['worship'])
            req['sounding'].update(held=n, releasing=0, sustained=0)
            requests.append(req)
        reports = js("console.log(JSON.stringify(data.map(h.review)))", requests)
        self.assertEqual(len(reports), 119)
        for req, output in zip(requests, reports, strict=True):
            oracle = plan.review(req)
            for key in ('voices', 'overlapping_slots', 'original_pcm_bytes_scenario'):
                self.assertEqual(output[key], oracle[key])
            self.assertEqual(output['expressions'], [r['expression'] for r in oracle['parts']])
            self.assertEqual('Permission pending' in output['warnings'][0],
                             req['parts'][0]['permission_for'] is None)

    def test_served(self):
        with ref.ThreadingHTTPServer(('127.0.0.1', 0), ref.Handler) as server:
            server.forge = b'<html></html>'
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                base = 'http://127.0.0.1:' + str(server.server_port)
                with urlopen(base+'/', timeout=3) as page:
                    html = page.read().decode()
                self.assertIn('aria-controls="lab-hybrid"', html)
                self.assertLess(html.index('src="designer_lab.js"'),html.index('src="designer_hybrid.js"'))
                with urlopen(base+'/designer_hybrid.js', timeout=3) as script:
                    self.assertEqual(script.read(), Path('designer_hybrid.js').read_bytes())
            finally:
                server.shutdown()


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'requires local Chromium')
class Browser(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)

    def test_designer(self):
        p = self.browser.new_page()
        self.addCleanup(p.close)
        calls = []
        p.on('pageerror', lambda err: calls.append(str(err)))
        p.add_init_script("window.calls=0;Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{calls++;throw Error()}})")
        p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(self.base+'/') and r.request.method=='GET' else r.abort())
        p.goto(self.base)
        p.on('request',lambda r:calls.append(r.url))
        p.click('.nav-btn[data-view=designer]')
        p.click('#hybrid-open')
        root = p.locator('#lab-hybrid')
        self.assertIn('7,938,000',root.inner_text())
        root.get_by_text('Start Ambient').click()
        root.get_by_label('Low note').first.fill('0')
        self.assertEqual(root.locator('meter').count(),0)
        root.get_by_label('Low note').first.fill('21')
        self.assertEqual(root.locator('meter').count(),7)
        for width in (1280,390):
            p.set_viewport_size(dict(width=width,height=850))
            self.assertTrue(root.evaluate('el=>el.scrollWidth<=el.clientWidth+1'))
        for target in ('lab-map','lab-route','lab-hybrid'):
            p.click('[aria-controls="'+target+'"]')
            self.assertTrue(p.locator('#'+target).is_visible())
        self.assertEqual(p.evaluate('window.calls'),0)
        self.assertEqual(calls,[])
