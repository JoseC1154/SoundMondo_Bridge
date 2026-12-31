# FILE: experiments/sample_kitchen/test_derivative.py
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from unittest.mock import patch

if __package__:
    from . import derivative as d
else:
    import derivative as d

p = d.p
PIN = '91a7af4a0681729fee7b28bae9c73cd79b0446f82cc77de07714f399750dbf9e'


class Derivative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = p.signal()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)
        p.ensure(p.SOURCE, self.source)
        p.ensure(p.PLAN, p.manifest())
        p.run('import', True)

    def replace(self, name, raw):
        Path(name).unlink(missing_ok=True)
        Path(name).write_bytes(raw)
        os.chmod(name, 0o400)

    def reject(self):
        with self.assertRaises((ValueError, OSError)):
            d.run(True)

    def test_cli_and_repeat(self):
        def cli(*args):
            return subprocess.run([sys.executable, '-B', d.__file__, *args],
                                  capture_output=True)
        for args in [(), ('--a',), ('--allow-fixture', '../bad')]:
            self.assertEqual(cli(*args).returncode, 2)
        self.assertFalse(Path(d.WAV).exists())
        before = os.stat(p.ORIGINAL)
        first = cli('--allow-fixture')
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, Path(d.RECORD).read_bytes())
        manifest = json.loads(first.stdout)
        self.assertEqual(manifest['source_sha256'], p.PIN)
        self.assertEqual(manifest['wav_sha256'], PIN)
        self.assertEqual(manifest['receipt_sha256'], p.sha(p.read(p.RECEIPT)))
        self.assertFalse(manifest['recipe']['normalization'])
        with wave.open(d.WAV, 'rb') as w:
            self.assertEqual(w.getparams()[:4], (1, 2, 44100, 81144))
            pcm = w.readframes(81144)
        self.assertEqual(bytes(7056)+pcm+bytes(7056), self.source[44:])
        self.assertEqual(manifest['pcm_sha256'], p.sha(pcm))
        self.assertEqual(p.sha(p.read(d.WAV)), PIN)
        for name in [d.WAV, d.RECORD]:
            self.assertEqual(os.stat(name).st_mode & 0o777, 0o400)
        inode = os.stat(d.WAV).st_ino
        self.assertEqual(cli('--allow-fixture').stdout, first.stdout)
        self.assertEqual(os.stat(d.WAV).st_ino, inode)
        for name in [d.WAV, d.RECORD]:
            os.unlink(name)
        self.assertEqual(cli('--allow-fixture').stdout, first.stdout)
        self.assertEqual(p.sha(p.read(d.WAV)), PIN)
        self.assertEqual(p.read(p.ORIGINAL), self.source)
        self.assertEqual(os.stat(p.ORIGINAL).st_ctime_ns, before.st_ctime_ns)

    def test_guard_shape(self):
        values = [1000]*220+[123]+[-1000]*220
        d.edge_guard(values)
        self.assertEqual(values[:220], sorted(values[:220]))
        self.assertEqual(values[:220], [-v for v in values[:-221:-1]])
        self.assertEqual(values[0], 0)
        self.assertEqual(values[219:222], [1000, 123, -1000])

    def test_invalid_audio(self):
        def change(offset, value):
            return self.source[:offset]+struct.pack('<h', value)+self.source[offset+2:]
        for raw in [b'bad', self.source[:-2], self.source+bytes(2), change(22, 2),
                    change(34, 24), change(44, 1), change(40000, -32768),
                    p.HEADER+bytes(2*p.N), change(80000, 42)]:
            self.replace(p.ORIGINAL, raw)
            self.replace(p.SOURCE, raw)
            self.reject()
            self.assertFalse(Path(d.WAV).exists())
            self.assertEqual(Path(p.ORIGINAL).read_bytes(), raw)

    def test_m1_bindings(self):
        for name in [p.PLAN, p.RECEIPT, p.SOURCE, p.ORIGINAL]:
            old = p.read(name)
            self.replace(name, b'{"source":"../outside"}')
            self.reject()
            os.unlink(name)
            self.reject()
            p.ensure(name, old)
        self.assertFalse(Path(d.WAV).exists())

    def test_private_job(self):
        with self.assertRaises(ValueError):
            d.run(1)
        os.chmod('.', 0o755)
        self.reject()
        self.assertFalse(Path(d.WAV).exists())

    def test_permissions_links(self):
        d.run(True)
        for name in [p.ORIGINAL, p.RECEIPT, d.WAV, d.RECORD]:
            os.chmod(name, 0o600)
            self.reject()
            os.chmod(name, 0o400)
            os.link(name, 'alias')
            self.reject()
            os.unlink('alias')
            os.rename(name, 'real')
            os.symlink('real', name)
            self.reject()
            os.unlink(name)
            os.rename('real', name)

    def test_resume_and_orphan(self):
        d.run(True)
        inode = os.stat(d.WAV).st_ino
        os.unlink(d.RECORD)
        d.run(True)
        self.assertEqual(os.stat(d.WAV).st_ino, inode)
        os.unlink(d.WAV)
        self.reject()
        self.assertFalse(Path(d.WAV).exists())

    def test_no_replace(self):
        wav, record = d.build()
        for name, raw in [(d.WAV, wav), (d.RECORD, record)]:
            wrong = raw[:-1]+b'X'
            self.replace(name, wrong)
            self.reject()
            self.assertEqual(p.read(name), wrong)
            os.unlink(name)
        self.assertFalse(Path(d.WAV).exists())

    def test_source_changes_before_commit(self):
        def interrupted(name, raw):
            original(name, raw)
            if name == d.WAV:
                os.chmod(p.ORIGINAL, 0o600)
        original = p.ensure
        with patch.object(p, 'ensure', interrupted):
            self.reject()
        self.assertFalse(Path(d.RECORD).exists())
        self.assertEqual(Path(p.ORIGINAL).read_bytes(), self.source)


if __name__ == '__main__':
    unittest.main()
