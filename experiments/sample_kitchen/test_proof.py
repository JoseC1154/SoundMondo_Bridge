# FILE: experiments/sample_kitchen/test_proof.py
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import struct
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import proof as p
else:
    import proof as p


class Proof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wav = p.signal()

    def setUp(self):
        old = os.getcwd()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        os.chdir(temp.name)
        self.addCleanup(os.chdir, old)

    def seed(self):
        p.ensure(p.SOURCE, self.wav)
        p.ensure(p.PLAN, p.manifest())

    def test_repeat(self):
        self.assertEqual(p.run('generate', True), p.PIN)
        receipt = p.run('import', True)
        info = Path(p.ORIGINAL).stat()
        self.assertEqual(info.st_mode & 0o777, 0o400)
        self.assertEqual(receipt, p.run('import', True))
        self.assertEqual(info.st_ino, Path(p.ORIGINAL).stat().st_ino)
        self.assertEqual(p.read(p.ORIGINAL), self.wav)

    def test_interrupt(self):
        self.seed()
        ensure = p.ensure
        def stop(name, data):
            if name == p.RECEIPT:
                raise InterruptedError
            ensure(name, data)
        with patch.object(p, 'ensure', stop), self.assertRaises(InterruptedError):
            p.run('import', True)
        self.assertFalse(Path(p.RECEIPT).exists())
        old = Path(p.ORIGINAL).stat().st_ino
        p.run('import', True)
        self.assertEqual(Path(p.ORIGINAL).stat().st_ino, old)

    def test_stale(self):
        self.seed()
        p.run('import', True)
        for name in (p.ORIGINAL, p.RECEIPT, p.SOURCE):
            path = Path(name)
            data = path.read_bytes()
            path.unlink()
            path.write_bytes(data[:-1]+bytes([data[-1]^1]))
            path.chmod(0o400)
            with self.assertRaises(ValueError):
                p.run('import', True)
            self.assertNotEqual(data, path.read_bytes())
            path.unlink()
            path.write_bytes(data)
            path.chmod(0o400)

    def test_existing_writable_original(self):
        self.seed()
        path = Path(p.ORIGINAL)
        path.write_bytes(self.wav)
        path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'read-only'):
            p.run('import', True)
        self.assertFalse(Path(p.RECEIPT).exists())
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)
        self.assertEqual(path.read_bytes(), self.wav)

    def test_reuse_permissions(self):
        self.seed()
        p.run('import', True)
        for name in (p.ORIGINAL, p.RECEIPT):
            path = Path(name)
            before = path.read_bytes(), path.stat().st_ino
            for mode in (0o644, 0o666, 0o600, 0o444, 0o500):
                with self.subTest(name=name, mode=mode):
                    path.chmod(mode)
                    with self.assertRaisesRegex(ValueError, 'read-only'):
                        p.run('import', True)
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)
                    self.assertEqual(before, (path.read_bytes(), path.stat().st_ino))
            path.chmod(0o400)
            os.link(path, 'alias')
            with self.assertRaisesRegex(ValueError, 'unsafe entry'):
                p.run('import', True)
            Path('alias').unlink()
        p.run('import', True)

    def test_foreign_descriptor(self):
        self.seed()
        p.run('import', True)
        real = os.fstat
        for name in (p.ORIGINAL, p.RECEIPT):
            target = Path(name).stat().st_ino
            def foreign(fd):
                info = real(fd)
                if info.st_ino != target:
                    return info
                fields = list(info)
                fields[stat.ST_UID] += 1
                return os.stat_result(fields)
            with patch.object(os, 'fstat', foreign), self.assertRaisesRegex(ValueError, 'read-only'):
                p.run('import', True)

    def test_path_swap_while_open(self):
        self.seed()
        p.run('import', True)
        real = os.fstat
        for name in (p.ORIGINAL, p.RECEIPT):
            path = Path(name)
            original = path.stat()
            replacement = Path('replacement')
            replacement.write_bytes(path.read_bytes())
            replacement.chmod(0o400)
            def swap(fd):
                info = real(fd)
                if info.st_ino == original.st_ino and replacement.exists():
                    replacement.replace(path)
                return info
            with patch.object(os, 'fstat', swap), self.assertRaisesRegex(ValueError, 'changed'):
                p.run('import', True)

    def test_cli_exact_consent(self):
        self.seed()
        for command in ('generate', 'import'):
            for flag in ('--a', '--allow', '--allow-fixtur'):
                result = subprocess.run([sys.executable, '-B', p.__file__, command, flag],
                                        capture_output=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn(b'unrecognized arguments', result.stderr)
        self.assertFalse(Path(p.ORIGINAL).exists())
        self.assertFalse(Path(p.RECEIPT).exists())

    def test_authority(self):
        for cmd in ('import','generate'):
            with self.assertRaises(ValueError):
                p.run(cmd)
        self.seed()
        # Still passes audio checks. Source pin must independently reject.
        x = bytearray(self.wav)
        x[20000] ^= 1
        p.inspect(x)
        Path(p.SOURCE).unlink()
        Path(p.SOURCE).write_bytes(x)
        with self.assertRaisesRegex(ValueError, 'unapproved'):
            p.run('import', True)
        self.assertFalse(Path(p.ORIGINAL).exists())

    def test_manifest(self):
        p.ensure(p.SOURCE, self.wav)
        m = json.loads(p.manifest())
        cell = m['cells'][0]
        bad = [b'{', b'{"rate":0,'+p.manifest()[1:], p.manifest(True)]
        for change in [dict(rate=48000), dict(channels=2), dict(source='../file'),
                       dict(source='/file'), dict(cells=[cell,cell]), dict(normalization=True),
                       dict(cells=[dict(cell,note=61)]), dict(extra=True), dict(sha256='0'*64)]:
            bad.append(p.canonical(dict(m, **change)))
        for data in bad:
            Path(p.PLAN).write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'manifest'):
                p.run('import', True)
        self.assertFalse(Path(p.ORIGINAL).exists())

    def test_audio(self):
        for offset, value in [(24,struct.pack('<I',48000)), (22,b'\x02'),
                              (44,b'\x01'), (50000,b'\xff\x7f'),
                              (50000,bytes(5000)), (44,bytes(p.N*2))]:
            data = bytearray(self.wav)
            data[offset:offset+len(value)] = value
            with self.assertRaises(ValueError):
                p.inspect(data)
        with self.assertRaises(ValueError):
            p.inspect(self.wav[:-1])
        with patch.object(p, 'HZ', 277.18):
            wrong = p.signal()
        with self.assertRaisesRegex(ValueError, 'pitch'):
            p.inspect(wrong)

    def test_links(self):
        self.seed()
        for name in (p.ORIGINAL,p.RECEIPT):
            Path(name).symlink_to(p.SOURCE)
            with self.assertRaises(OSError):
                p.run('import', True)
            Path(name).unlink()
        os.link(p.SOURCE,p.ORIGINAL)
        with self.assertRaises(ValueError):
            p.run('import', True)

    def test_grid(self):
        grid = json.loads(p.run('grid'))
        self.assertEqual(grid['mode'], 'dry-run')
        self.assertEqual([(c['note'],c['velocity']) for c in grid['cells']],
                         [(n,v) for n in (48,60,72) for v in (40,80,120)])
        self.assertEqual(os.listdir(), [])
