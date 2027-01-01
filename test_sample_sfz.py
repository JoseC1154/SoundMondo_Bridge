# FILE: test_sample_sfz.py
"""Check a real browser ZIP with an independent reader and synthetic notes."""
import hashlib
import io
import json
import os
import unittest
import zipfile

import test_sample_project as project


@unittest.skipUnless(os.environ.get('CHROMIUM_PATH'), 'Requires local Chromium')
class Portable(unittest.TestCase):
    setUpClass = classmethod(project.Project.setUpClass.__func__)
    tearDownClass = classmethod(project.Project.tearDownClass.__func__)
    setUp, tearDown = project.Project.setUp, project.Project.tearDown
    choose, analyze = project.Project.choose, project.Project.analyze
    tile, assign = project.Project.tile, project.Project.assign
    select, restore = project.Project.select, project.Project.restore
    add, export = project.Project.add, project.Project.export

    def package(self):
        self.p.once('dialog', lambda d: d.accept())
        with self.p.expect_download() as event:
            self.p.click('#lab-zip')
        self.assertRegex(event.value.suggested_filename, r'^SK_Nine-[a-f0-9-]+\.zip$')
        return event.value.path().read_bytes()

    def test_package(self):
        p = self.p
        originals = {}
        for r in (72, 60, 48):
            for v in (120, 80, 40):
                self.assertTrue(p.is_disabled('#lab-zip'))
                data = project.wav(root=r, bits=24, level=v/240, stereo=False, frames=44101)
                p.select_option('#lab-root', str(r))
                self.analyze(data, 'private [name] <region>.wav')
                self.assign(r, v)
                originals[f'SK{r}v{v}.wav'] = data
        p.set_viewport_size(dict(width=320, height=850))
        self.assertTrue(p.eval_on_selector('#lab','e=>e.scrollWidth<=e.clientWidth+1'))
        p.eval_on_selector('#lab-zip','b=>b.click()')
        p.once('dialog', lambda d: d.dismiss())
        p.click('#lab-zip')
        self.assertFalse(self.downloads)
        raw = self.package()
        self.assertNotIn(b'private',raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertIsNone(z.testzip())
            self.assertCountEqual(z.namelist(), [*originals,'SK_Nine.sfz','SK_Nine.json'])
            for name, data in originals.items():
                self.assertEqual(z.read(name), data)
            document = z.read('SK_Nine.json')
            for row in json.loads(document)['slots']:
                self.assertEqual(row['sha256'], hashlib.sha256(originals[row['name']]).hexdigest())
            hits = {}
            for line in z.read('SK_Nine.sfz').decode('ascii').splitlines():
                token, *fields = line.split()
                self.assertEqual(token,'<region>')
                region = dict(pair.split('=') for pair in fields)
                self.assertEqual(len(fields),6)
                for n in range(int(region['lokey']),int(region['hikey'])+1):
                    for v in range(int(region['lovel']),int(region['hivel'])+1):
                        self.assertNotIn((n,v),hits)
                        hits[n,v] = (int(region['pitch_keycenter']), region['sample'])
            expected = {}
            for n in range(48,73):
                r = 48 if n<=54 else 60 if n<=66 else 72
                for v in range(1,128):
                    strike = 40 if v<=60 else 80 if v<=100 else 120
                    expected[n,v] = (r,f'SK{r}v{strike}.wav')
            self.assertEqual(hits,expected)
        p.once('dialog', lambda d:d.accept())
        p.click('#lab-empty')
        self.assertTrue(p.is_disabled('#lab-zip'))
        self.restore(document,[dict(name=k,mimeType='audio/wav',buffer=v)
                               for k,v in originals.items()],'Reopened 9')
        self.assertEqual(self.export(), document)
        self.assertEqual(self.package(),raw)

    def test_cancel(self):
        p = self.p
        for r in (48,60,72):
            for v in (40,80,120):
                self.add(r,v,16)
        p.evaluate("""()=>{const d=crypto.subtle.digest.bind(crypto.subtle);
            crypto.subtle.digest=(...args)=>new Promise(resolve=>window.finish=()=>resolve(d(...args)));}""")
        p.once('dialog',lambda d:d.accept())
        p.click('#lab-zip')
        p.click('#lab-remove')
        p.evaluate('()=>window.finish()')
        p.wait_for_selector('#lab-export:enabled')
        self.assertTrue(p.is_disabled('#lab-zip'))
        self.assertFalse(self.downloads)
        self.assertIn('8/9',p.inner_text('#lab-total'))
