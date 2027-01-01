# FILE: experiments/sample_kitchen/test_moss.py
"""Synthetic stub tests and optional genuine Linux launcher checks."""
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

from . import moss as m


def pack(items):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in items:
            entry = zipfile.ZipInfo(name)
            entry.create_system = 0
            z.writestr(entry, data)
            entry.external_attr = 0
    return out.getvalue()


def fixture(channels=1):
    rows, lines, files = [], [], {}
    for v, lo, hi in reversed(m.STRIKES):
        for root, a, b in m.ROOTS:
            name = f"SK{root}v{v}.wav"
            note = io.BytesIO()
            with m.wave.open(note, "wb") as w:
                w.setparams((channels, 2, 44100, 0, "NONE", ""))
                w.writeframes((bytes([root, v]) + (bytes([v, root+1]) if channels == 2 else b"")) * 128)
            files[name] = note.getvalue()
            rows.append(dict(root=root, velocity=v, notes=[a,b], velocities=[lo,hi],
                             name=name, sha256=m.sha(files[name]), bytes=len(files[name]),
                             encoding="PCM16", rate=44100, channels=channels, frames=128,
                             pitch_hint_hz=round(440*2**((root-69)/12), 2),
                             rights="user-declared", source="whole-selected-wav",
                             processing_history=None))
            lines.append((root, v, f"<region> sample={name} pitch_keycenter={root} "
                          f"lokey={a} hikey={b} lovel={lo} hivel={hi}\n"))
    body = dict(schema="sk-session-map/1", abstract_only=True, library_files=[], slots=rows)
    files["SK_Nine.sfz"] = "".join(line for _, _, line in sorted(lines)).encode()
    files["SK_Nine.json"] = m.canonical(dict(body, metadata_sha256=m.sha(m.canonical(body))))
    return files


FAKE = r"""#!/usr/bin/python3
from pathlib import Path
import sys, struct, time
action = 'normal'
src, out = map(Path,sys.argv[-2:])
print('ConvertWithMoss 22.2.0' if action!='old' else 'ConvertWithMoss 22.1.0')
if action=='fail': sys.exit(7)
if action=='stall': time.sleep(10)
if action=='spam': print('X'*70000)
if action=='extra': (out/'extra').touch()
if action=='missing': print('Finished.');sys.exit()
if action=='link': (out/'SK_Nine.X7L').symlink_to(src/'SK_Nine.sfz');print('Finished.');sys.exit()
if action=='race': (out.parent.parent/'new.X7L').write_bytes(b'winner')
if sys.argv[2]=='sfz':
    assert sys.argv[1:-2]==['-s','sfz','-d','ysfc','-t','preset','-l','SK_Nine','-pYsfcOutputFormatPreset=X7L','-pYsfcCreateOnlyWaveforms=0']
    data=bytearray(192)
    data[:21]=b'YAMAHA-YSFC'+bytes(5)+b'4.0.5'
    data[35]=128
    blocks=[]
    for line in (src/'SK_Nine.sfz').read_text().splitlines():
        pcm=(src/line.split()[1][7:]).read_bytes()[44:]
        if len(pcm)==512:
            pairs=list(struct.iter_unpack('<hh',pcm))
            blocks.extend(struct.pack('<128h',*side) for side in zip(*pairs))
        else: blocks.append(pcm)
    if action=='swap': blocks[:2]=blocks[1::-1]
    if action=='duplicate': blocks[3]=blocks[0]
    if action=='drop': blocks.pop()
    if action=='append': blocks.append(blocks[0])
    samples=struct.pack('>I',len(blocks))+b''.join(struct.pack('>I',len(b))+b for b in blocks)
    if action=='pcm': samples=samples[:-1]+b'!'
    for i,tag in enumerate(b'EPFM EWFM EWIM DPFM DWFM DWIM EARP DARP ESOM ESPG DSOM DSPG ECRV DCRV ELST DLST'.split()):
        struct.pack_into('>4sI',data,64+8*i,tag,len(data))
        payload=samples if i==5 else b'x'
        data+=struct.pack('>4sII4sI',tag,12+len(payload),1,b'Entr' if i<3 else b'Data',len(payload))+payload if i<6 else struct.pack('>4sII',tag,4,0)
    (out/'SK_Nine.X7L').write_bytes(data)
else:
    if sys.argv[-3].endswith('1') and action!='fallback': print('Analyzing Performance: SK_Nine')
    orig=src.parent/'input'
    text=HEADERS[int(sys.argv[-3][-1])]
    (out/'SK_Nine Samples').mkdir()
    if not orig.exists(): assert not list(src.parent.rglob("*.wav"))
    def sample(name):
        if orig.exists(): return (orig/name).read_bytes()
        return STEREO_FIXTURE[name]
    for i,line in enumerate(sample('SK_Nine.sfz').decode().splitlines()):
        _,srcname,center,left,right,low,high=line.split()
        root=int(center.split('=')[1])
        suffix=['',' 2',' 3'][i%3]
        name=f'SK_Nine_{root}_C{root//12-2}{suffix}.wav'
        data=sample(srcname[7:])
        if len(data)==556:
            raw=data[44:]
            if action=='flip' and i==8: raw=raw[:-1]+b'!'
            if action=='invert': raw=b''.join(struct.pack('<hh',r,l) for l,r in struct.iter_unpack('<hh',raw))
            data=b'RIFF'+struct.pack('<I',len(raw)+52)+b'WAVEfmt '+struct.pack('<I',20)+data[20:36]+bytes(4)+data[36:44]+raw+b'LIST\x04\0\0\0INFO'
            if action=='trail': data+=b'!'
        (out/'SK_Nine Samples'/name).write_bytes(data if action!='reverse' else b'bad')
        velocity=' '.join(x for x in [low,high] if x not in ['lovel=1','hivel=127'])
        if i: text+='\n'
        text+=f'<region>\nsample=SK_Nine Samples/{name}\n{center}\n{left} {right}\n{velocity}\noffset=0 end=128\n'
    if action=='stale' and sys.argv[-3].endswith('1'):
        text=HEADERS[0]+text[len(HEADERS[1]):]
    if action=='channel': text=text.replace('<global>', '<global>\nlochan=2 hichan=2')
    if action=='map': text=text.replace('lokey=48','lokey=49')
    (out/'SK_Nine.sfz').write_text(text)
print('Finished.')
"""


class Pilot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.files = fixture()
        self.raw = pack(self.files.items())
        self.src = self.dir / "input ; name.zip"
        self.src.write_bytes(self.raw)
        self.cli = self.dir / "ConvertWithMoss"
        self.out = self.dir / "new.X7L"

    def command(self, action="normal"):
        script = FAKE.replace("HEADERS[", repr(m.HEADERS)+"[").replace("'normal'", repr(action))
        self.cli.write_text(script.replace("STEREO_FIXTURE", repr(fixture(2))))
        self.cli.chmod(0o700)
        return [sys.executable, "-I", str(Path(m.__file__).resolve()), str(self.src),
                str(self.out), "--archive-sha256", m.sha(self.raw), "--launcher",
                str(self.cli), "--launcher-sha256", m.sha(self.cli.read_bytes())]

    def test_reverse_profiles(self):
        # Independent archived header hashes, adapting only the preset name.
        self.assertEqual([m.sha(h.encode()) for h in m.HEADERS], [
            "e0fae35868ef4d05e67382f333cdc0debad12608b9226debc69c42a665da040a",
            "1b8c332a207c5ea1527ded2284d459828bfe145aa099a1a932b7e9b300265e1c"])
        _, zones = m.validate(self.raw)
        cmd = self.command()
        inputs = self.dir / "input"
        inputs.mkdir()
        for name, data in self.files.items():
            (inputs / name).write_bytes(data)
        for mode in (0, 1):
            folder = self.dir / str(mode)
            m.run(self.cli, cmd[-1], ("-s","ysfc","-d","sfz",f"-pYsfcSourceType={mode}"),
                  inputs, folder, self.dir)
            path = folder / "SK_Nine.sfz"
            original = path.read_text()
            m.reverse(folder, zones, mode)
            with self.assertRaises(ValueError):
                m.reverse(folder, zones, 1-mode)
            for opcode in ("lochan=2 hichan=2", "sw_last=60", "locc1=20", "seq_length=2",
                           "seq_position=1", "lorand=0.4", "trigger=release", "transpose=12",
                           "offset=1", "volume=-96", "unknown=1", "<group>", "<global>",
                           "<region>", "bend_up=200", "lokey=48", "#include evil"):
                for marker in ("<global>", "<group>", "<region>", "offset=0 end=128"):
                    with self.subTest(mode=mode, marker=marker, opcode=opcode):
                        path.write_text(original.replace(marker, marker+"\n"+opcode, 1))
                        with self.assertRaisesRegex(ValueError, "unexpected reverse SFZ"):
                            m.reverse(folder, zones, mode)
            for changed in (original+"volume=-96\n", original.replace("bend_up=200","bend_up=201"),
                            original.replace("SK_Nine","SK_wrong",1)):
                path.write_text(changed)
                with self.assertRaises(ValueError):
                    m.reverse(folder, zones, mode)

    def test_cli(self):
        cmd = self.command()
        first = subprocess.check_output(cmd)
        self.assertIn(m.sha(self.out.read_bytes()).encode(), first)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual(self.src.read_bytes(), self.raw)
        self.out.unlink()
        self.assertEqual(first, subprocess.check_output(cmd))

    def test_stereo_cli(self):
        self.raw = pack(fixture(2).items())
        self.src.write_bytes(self.raw)
        for flags in ([], ["--ster"], ["--stereo=1"]):
            self.assertNotEqual(subprocess.run(self.command()+flags, capture_output=True).returncode, 0)
            self.assertFalse(self.out.exists())
        for action in ("swap duplicate drop append pcm flip invert trail stale extra map "
                       "reverse channel fallback").split():
            with self.subTest(action=action):
                cmd = self.command(action)+["--stereo"]
                self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
                self.assertEqual(set(self.dir.iterdir()), {self.cli, self.src})
        cmd = self.command()+["--stereo"]
        subprocess.check_output(cmd)
        original = self.out.read_bytes()
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
        self.assertEqual(self.out.read_bytes(), original)
        self.assertEqual(self.src.read_bytes(), self.raw)

    def test_stereo_source(self):
        files = fixture(2)
        _, zones = m.validate(pack(files.items()), 2)
        self.assertEqual(list(m.blocks(zones, 2))[:2],
                         [bytes([48, 40])*128, bytes([40, 49])*128])
        with self.assertRaises(ValueError):
            m.validate(self.raw, 2)
        name = "SK48v120.wav"
        for channels, width, rate, size in [(1,2,44100,128), (2,3,44100,128),
                                            (2,2,48000,128), (2,2,44100,661501),
                                            (2,2,44100,661500)]:
            buf = io.BytesIO()
            with m.wave.open(buf, "wb") as stream:
                stream.setparams((channels,width,rate,0,"NONE",""))
                stream.writeframes(bytes(size*channels*width))
            if size == 661500:
                self.assertEqual(len(m.pcm(buf.getvalue(), 2)), m.LIMIT)
                continue
            with self.assertRaisesRegex(ValueError, "PCM16"):
                m.pcm(buf.getvalue(), 2)
            with self.assertRaises(ValueError):
                m.validate(pack({**files, name:buf.getvalue()}.items()), 2)
        # Recompute all hashes after duplicating one channel across zones.
        files[name] = files[name][:44]+bytes([60,120,120,49])*128
        doc = json.loads(files["SK_Nine.json"])
        doc.pop("metadata_sha256")
        doc["slots"][0]["sha256"] = m.sha(files[name])
        files["SK_Nine.json"] = m.canonical(dict(doc, metadata_sha256=m.sha(m.canonical(doc))))
        with self.assertRaisesRegex(ValueError, "18 distinct"):
            m.validate(pack(files.items()), 2)

    def test_archive(self):
        items = list(self.files.items())
        for x in [items[:-1], items[::-1], [("../note.wav",b"bad")]+items[1:],
                  items+[("new",b"")]]:
            with self.assertRaises(ValueError):
                m.validate(pack(x))
        for data in [self.raw[:-1], self.raw+b"x", self.raw.replace(b"SK48v40",b"SK60v40"),
                     self.raw.replace(b"PK\x01\x02\x14\x00",b"PK\x01\x02\x14\x03"),
                     self.raw[:18]+b"\xff"*4+self.raw[22:]]:
            with self.assertRaises(ValueError):
                m.validate(data)

    def test_zip_attributes(self):
        for field, value in [(38, (0o120777 << 16).to_bytes(4, 'little')),
                             (10, b'\x08\x00'), (8, b'\x01\x00')]:
            raw = bytearray(self.raw)
            offset = raw.index(b"PK\x01\x02")+field
            raw[offset:offset+len(value)] = value
            with self.assertRaises(ValueError):
                m.validate(bytes(raw))

    def test_manifest(self):
        for field, value in [("root",50),("sha256","0"*64),("notes",[1,120]),
                             ("pitch_hint_hz",220),("pitch_hint_hz",True),("rate",48000),
                             ("name","../src.wav"),("rights","unknown"),("velocity",100),
                             ("extra",False),("channels",True)]:
            doc = json.loads(self.files["SK_Nine.json"])
            doc.pop("metadata_sha256")
            doc["slots"][0][field] = value
            doc["metadata_sha256"] = m.sha(m.canonical(doc))
            with self.assertRaises(ValueError):
                m.validate(pack({**self.files, "SK_Nine.json":m.canonical(doc)}.items()))

    def test_input(self):
        for name in self.files:
            with self.assertRaises(ValueError):
                m.validate(pack({**self.files,name:self.files[name][:-1]+bytes([self.files[name][-1]^1])}.items()))
        for index in (6, 10):
            cmd = self.command()
            cmd[index] = "0"*64
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertFalse(self.out.exists())

    def test_failures(self):
        for mode in "old fail spam missing extra link pcm map reverse fallback channel".split():
            with self.subTest(mode=mode):
                self.assertEqual(subprocess.run(self.command(mode),capture_output=True).returncode,1)
                self.assertEqual(set(self.dir.iterdir()),{self.cli,self.src})

    def test_race(self):
        self.assertEqual(subprocess.run(self.command("race"),capture_output=True).returncode,1)
        self.assertEqual(self.out.read_bytes(),b"winner")

    def test_paths(self):
        cmd = self.command()
        self.out.symlink_to(self.src)
        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
        self.out.unlink()
        self.cli.chmod(0o777)
        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,1)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.src.read_bytes(),self.raw)

    def test_timeout(self):
        cmd = self.command("stall")
        with self.assertRaisesRegex(ValueError,"timeout"):
            m.run(self.cli,cmd[-1],m.FORWARD,self.dir,self.dir/"out",self.dir,timeout=.1)

    def test_cancel(self):
        with subprocess.Popen(self.command("stall")) as proc:
            for _ in range(150):
                if list(self.dir.glob(".sk-*/library")):
                    break
                time.sleep(.02)
            proc.send_signal(signal.SIGTERM)
            self.assertEqual(proc.wait(timeout=3),130)
        self.assertEqual(set(self.dir.iterdir()),{self.cli,self.src})


@unittest.skipUnless(os.getenv("SK_FC_ARCHIVE"), "optional FC converter installation")
class Installation(unittest.TestCase):
    def test_reference(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("first.X7L", "again.X7L"):
                output = Path(d) / name
                subprocess.run([sys.executable, "-I", m.__file__, os.environ["SK_FC_ARCHIVE"],
                                output, "--archive-sha256", m.FC, "--launcher",
                                os.environ["SK_MOSS"], "--launcher-sha256",
                                os.environ["SK_MOSS_SHA256"]], check=True, timeout=300)
                self.assertEqual(m.sha(output.read_bytes()), m.REFERENCE)


@unittest.skipUnless(os.getenv("SK_STEREO_ARCHIVE"), "optional stereo converter installation")
class StereoInstallation(unittest.TestCase):
    def test_stereo_reference(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("first.X7L", "again.X7L"):
                output = Path(d) / name
                subprocess.run([sys.executable, "-I", m.__file__, os.environ["SK_STEREO_ARCHIVE"],
                                output, "--stereo", "--archive-sha256", m.STEREO_ARCHIVE,
                                "--launcher", os.environ["SK_MOSS"], "--launcher-sha256",
                                os.environ["SK_MOSS_SHA256"]], check=True, timeout=300)
                self.assertEqual(m.sha(output.read_bytes()), m.STEREO_REFERENCE)
