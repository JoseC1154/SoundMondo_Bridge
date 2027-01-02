# FILE: test_designer_lab.py
"""Exercise the local Designer against the independent offline experiments."""
import os
import unittest

from experiments.sample_kitchen import mapping, proof, resources
from experiments.expression_designer import pressure
from experiments.pressure_response import diagnostic
import test_reference_web as ref


@unittest.skipUnless(os.environ.get("CHROMIUM_PATH"), "Requires Chromium")
class Lab(unittest.TestCase):
    setUpClass = classmethod(ref.Reference.setUpClass.__func__)
    tearDownClass = classmethod(ref.Reference.tearDownClass.__func__)

    def setUp(self):
        p = self.browser.new_page()
        self.addCleanup(p.close)
        self.p = p
        self.errors = []
        p.on("pageerror", lambda e: self.errors.append(str(e)))
        p.set_default_timeout(5000)
        p.add_init_script("""window.calls=0;
        Object.defineProperty(navigator,'requestMIDIAccess',{value:()=>{calls++;throw Error()}})""")

        def guard(r):
            if r.request.method == 'GET' and r.request.url.startswith(self.base + '/'):
                r.continue_()
            else:
                self.errors.append(r.request.url)
                r.abort()
        p.route('**/*', guard)
        p.goto(self.base)
        p.click('.nav-btn[data-view=designer]')
        p.wait_for_selector('#lab')
        p.on('request', lambda r: self.errors.append(r.url))

    def tearDown(self):
        self.assertEqual(self.p.evaluate('calls'), 0)
        self.assertEqual(self.errors, [])

    def test_map(self):
        p = self.p
        p.get_by_role('button', name='Sample Kitchen', exact=True).click()
        self.assertEqual(p.locator('#lab-grid button').count(), 9)
        for r in mapping.plan(proof.manifest(True))['slots']:
            lo, hi = r['notes']
            a, b = r['velocities']
            desc = f"Root {r['root']} · strike {r['velocity']} • notes {lo}–{hi} · velocity {a}–{b}"
            p.get_by_role('button', name=desc, exact=True).click()
            self.assertEqual(p.inner_text('#lab-cell'), desc)
            self.assertEqual(p.inner_text('#lab-keys .lit'), str(r['root']))
            self.assertEqual(p.locator('#lab-grid [aria-pressed=true]').count(), 1)
        for name in ['one','nine','15x3','30x6','88x12']:
            stats = resources.estimate(resources.template(name))
            p.select_option('#lab-size', str(stats['samples']))
            cost = p.inner_text('#lab-cost')
            self.assertIn(f"{stats['requirements']['pcm_bytes']:,} bytes", cost)
            self.assertIn(f"{stats['requirements']['session_ms']/1000:g} s", cost)
        data = proof.inspect(proof.signal())
        self.assertEqual(data['wav_sha256'], proof.PIN)
        for key in ['pitch_hz','peak_dbfs','held_dbfs']:
            self.assertIn(str(data[key]), p.inner_text('#lab-proof').replace('−','-'))

    def test_routes(self):
        p = self.p
        p.get_by_role('button', name='Expression Designer', exact=True).click()
        for engine in pressure.ENGINES:
            p.select_option('#lab-engine',engine)
            for source, table in pressure.SOURCES.items():
                p.select_option('#lab-source',source)
                for title in p.locator('#lab-target option').all_text_contents():
                    p.select_option('#lab-target',title)
                    entry = (pressure.PART | pressure.ENGINES[engine])[title.lower().replace(' ','_').removeprefix('part_')]
                    number = entry[2 if table=='key_specific' else 0]
                    for slot in ['1','2','3','4']:
                        p.select_option('#lab-slot',slot)
                        result = p.inner_text('#lab-result')
                        if number is None:
                            self.assertIn('Unavailable',result)
                        else:
                            self.assertIn(f'destination {number} ',result)
                            conflict = table=='ordinary' and slot=='1'
                            self.assertIn('Blocked by conflict' if conflict else 'Blocked by incomplete',result)
        passes = diagnostic.diagnose(*(diagnostic.fixture('rising', i) for i in (0,1)))['passes']
        self.assertEqual(p.locator('#lab-trace span').all_text_contents(), ['0','+1','+2','+3','+4','0'])
        for take in passes:
            stages = take['stages']
            self.assertIn(' → '.join(str(s['pressure']) for s in stages),p.inner_text('#lab-response'))
            for s, db in zip(stages,[0,1,2,3,4,0]):
                self.assertAlmostEqual(s['rms_dbfs']-stages[0]['rms_dbfs'],db,places=2)

    def test_measured_example(self):
        p = self.p
        button = p.get_by_role('button', name='Expression Designer', exact=True)
        button.focus()
        button.press('Enter')
        p.select_option('#lab-target', 'Element level')
        p.select_option('#lab-source', 'external_poly')
        p.select_option('#gesture-depth', 'strong')
        self.assertIn('destination 2 ', p.inner_text('#lab-result'))
        preview = p.inner_text('#gesture-preview')
        self.assertIn('No assignment or response verified', preview)
        card = p.locator('#pressure-example')
        for width in (1280, 320):
            p.set_viewport_size(dict(width=width, height=800))
            summary = card.locator('summary')
            summary.focus()
            summary.press('Space')
            self.assertTrue(card.locator('details').evaluate('e=>e.open'))
            text = card.inner_text()
            for fact in ('ESP 3.0.1', 'CS80 Sine', 'level 80', 'Uni', '+20', '32, 64, 96 and 127',
                         '+1.8814', '+3.7629', '+5.2680', '+6.7732', 'baseline',
                         '+6.7719', '+6.7731', 'less than 0.003', '9.375 ms', '95 and 126',
                         'M6 and external controllers remain untested'):
                self.assertIn(fact, text)
            self.assertTrue(card.evaluate('e=>e.scrollWidth<=e.clientWidth+1'))
            summary.press('Enter')
            self.assertFalse(card.locator('details').evaluate('e=>e.open'))
        self.assertEqual(p.inner_text('#gesture-preview'), preview)
        p.select_option('#lab-target', 'Part volume')
        self.assertIn('Unavailable', p.inner_text('#lab-result'))
        for engine in ('FM-X', 'AN-X'):
            p.select_option('#lab-engine', engine)
            self.assertIn('Blocked', p.inner_text('#lab-result'))
            self.assertNotIn('ESP', p.inner_text('#lab-result'))
            self.assertIn('one AWM2 example', card.inner_text())

    def test_unknown(self):
        for name in ['size','engine','source','slot','target']:
            self.p.eval_on_selector('#lab-'+name, """s=>{s.add(new Option('bad','<img onerror=alert()>'));
                s.selectedIndex=s.length-1;s.dispatchEvent(new Event('change'))}""")
            self.assertIn('Choose a listed',self.p.text_content('#lab-cost' if name=='size' else '#lab-result'))
            self.p.eval_on_selector('#lab-'+name,"s=>{s.selectedIndex=0;s.dispatchEvent(new Event('change'))}")

    def test_mobile_and_keyboard(self):
        p = self.p
        for width in (360,768,1280):
            p.set_viewport_size(dict(width=width,height=800))
            for name in ['map','route']:
                button = p.locator('[aria-controls=lab-'+name+']')
                button.focus()
                button.press('Enter')
                self.assertTrue(p.is_visible('#lab-'+name))
                self.assertEqual(button.get_attribute('aria-expanded'),'true')
                self.assertTrue(p.eval_on_selector('#lab', 'e=>e.scrollWidth<=e.clientWidth+1 && e.getBoundingClientRect().right<=innerWidth'))
        p.keyboard.press('Space')
        self.assertFalse(p.is_visible('#lab-route'))
        self.assertEqual(p.locator('.nav-btn').count(),6)
