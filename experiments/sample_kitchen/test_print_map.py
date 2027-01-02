# FILE: experiments/sample_kitchen/test_print_map.py
"""Original GC synthetic prints. The optional CLI checks require the exact GC libraries."""
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np

from experiments.zone_evidence import test_print19 as mono, test_audition as stereo
from . import print_map as m

R = m.RATE


def encode(samples,bits):
    if bits == 16:
        data = np.rint(samples*32768).astype("<i2").tobytes()
    else:
        data = np.rint(samples*8388608).astype("<i4").view("u1").reshape(-1,4)[:,:3].tobytes()
    return struct.pack("<4sI8sI16s4sI",b"RIFF",36+len(data),b"WAVEfmt ",16,m.fmt(bits),b"data",len(data))+data


def quiet_strikes():
    x = mono.fixture()
    for j in range(0,9,3):
        x[8*j*R:8*(j+1)*R] *= .10
    return x


def competing(attack=True, terminal=True):
    x = mono.fixture()
    for enabled,start,seconds,amp in [(attack,34,.120,.019),(terminal,43,.009,.28)]:
        if enabled:
            t = np.arange(round(seconds*R))/R
            x[start*R:start*R+len(t)] += np.sin(2*np.pi*392*t)[:,None]*amp*[.12,.10]
    return x


def competing_attack():
    return competing(True,False)


def competing_terminal():
    return competing(False,True)


def steady():
    # Separate artificial control using harmonic tags without envelope tags.
    # Never process an imported take to evade the browser gate.
    x = np.zeros((m.gv.FRAMES,2),"<f4")
    for i,(n,v) in enumerate(m.gv.PROBES[:17]):
        zone = m.gv.gc.zone(n,v)
        a,b = m.gv.tags.PAIRS[m.gv.PROBES.index(zone)]
        length = round(R*2**((zone[0]-n)/12))
        t = np.arange(length)
        p = 2*np.pi*m.gv.gc.frequency(n)*t/R
        y = (np.sin(p+.6)+.12*np.sin(a*p)+.09*np.sin(b*p))
        y *= np.minimum(1,t/60)*np.minimum(1,(length-t)/240)
        first = (8*i+2)*R
        x[first:first+length] = y[:,None]*[.12,.10]*zone[1]/120
    return x


# Use only the existing simulated DOM harness definitions from trusted repo code.
REOPEN = """
const fs=require('node:fs');
const src=fs.readFileSync('test_conversion_plan.cjs','utf8');
const harness=src.slice(0,src.indexOf('for(const [bits,ch,rate,fit]'));
eval(harness+`
(async()=>{
 const {el,downloads}=lab(), event={isTrusted:true};
 const read=n=>new File([fs.readFileSync(n)],require('node:path').basename(n));
 el('json').files=[read(process.argv[1])];
 el('wavs').files=process.argv.slice(2).reverse().map(read);
 el('consent').checked=true;el('consent').onchange();
 await el('resume').onclick(event);
 assert.ok(el('progress').textContent.startsWith('Reopened '+el('wavs').files.length+' '),el('progress').textContent);
 assert.equal(el('zip').disabled,el('wavs').files.length!==9);
 assert.equal(downloads.length,0);
 await el('export').onclick(event);
 assert.deepEqual(Buffer.from(await downloads.pop().arrayBuffer()),fs.readFileSync(process.argv[1]));
 if(!el('zip').disabled){
   await el('zip').onclick(event);
   process.stdout.write(hash(Buffer.from(await downloads.pop().arrayBuffer())));
 }
})().catch(e=>{console.error(e);process.exitCode=1;})
`);
"""


class PrintMap(unittest.TestCase):
    def test_refusals(self):
        for consent,library in [(False,b""),(1,b""),(True,b"bad")]:
            self.assertRaises(ValueError,m.recover,"SK_GCM1",library,b"",b"",b"",authorized=consent)
        self.assertRaises(ValueError,m.payload,b"RIFF")
        self.assertRaises(ValueError,m.payload,mono.header()+bytes(m.gv.FRAMES*8))
        self.assertRaises(ValueError,m.payload,encode(np.zeros((R,2)),16))
        self.assertRaises(ValueError,m.gv.midi,mono.smf(True),mono.smf(True))
        self.assertRaises(ValueError,m.gv.midi,mono.smf(True),mono.smf().replace(b"\x90\x30\x28",b"\x90\x30\x29"))

    @unittest.skipUnless(os.getenv("HG_LIBRARIES"),"requires GC mono pin")
    def test_refused_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            src,exp,wav = [root/n for n in ("src.mid","return.mid","print.wav")]
            src.write_bytes(mono.smf(True))
            exp.write_bytes(mono.smf())
            x = mono.fixture()
            # Missing center, clipped center, duplicated strike, out-of-time note,
            # a wrong join and activity in an excluded slot.
            x[2*R:3*R] = 0
            x[10*R,1] = -1
            x[18*R:19*R] = x[10*R:11*R]
            x[18*R,1] = 0
            x[26*R:28*R] = np.roll(x[26*R:28*R], R//2, axis=0)
            x[74*R:76*R] = 0
            x[146*R,0] = .1
            wav.write_bytes(encode(x,16))
            lib = Path(os.environ["HG_LIBRARIES"])/"SK_GCM1.X7L"
            cmd = [sys.executable,"-B","-m",m.__name__,"SK_GCM1",lib,src,exp,wav,root]
            for args in ([],["--authorized"],["--authorized-original-diagnostic"]):
                cp = subprocess.run(cmd+args,capture_output=True,timeout=90)
                self.assertEqual(cp.returncode,2,cp.stderr)
                if args==["--authorized-original-diagnostic"]:
                    self.assertIn("[1, 2, 3, 4, 10, 19]",json.loads(cp.stderr)["reason"])
            self.assertEqual(set(root.iterdir()),{src,exp,wav})

    def test_cut(self):
        x = np.zeros((8*R,2),"<f4")
        slot = dict(slot=1,channels=[dict(onset_frame=2*R),dict(onset_frame=2*R+10)])
        data = memoryview(bytes(len(x)*4))
        for offset in (0,2*R-88,2*R+m.TAKE-90,6*R):
            x[offset,1] = .0002
            self.assertRaises(ValueError,m.segment,data,16,x,slot)
            x[offset,1] = 0

    def test_save(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            name = m.save(root,b"test","partial_review")
            self.assertEqual((root/name).stat().st_mode&0o777,0o600)
            self.assertRaises(FileExistsError,m.save,root,b"test","partial_review")
            self.assertEqual(list(root.iterdir()),[root/name])
            self.assertEqual((root/name).read_bytes(),b"test")
            (root/"alias").symlink_to(root)
            self.assertRaises(ValueError,m.save,root/"alias",b"test","partial_review")

    def test_bits(self):
        for bits in (16,24):
            x = np.zeros((m.gv.FRAMES,2),"<f4")
            x[:2] = [[-1,1-2**(1-bits)],[2**(1-bits),-2**(1-bits)]]
            data,actual = m.payload(encode(x,bits))
            self.assertEqual(bits,actual)
            self.assertTrue(np.array_equal(m.decode(data,bits),x))

    @unittest.skipUnless(os.getenv("HG_LIBRARIES"),"requires both GC pins")
    def test_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            src,exp,wav = [root/n for n in ("src.mid","return.mid","print.wav")]
            src.write_bytes(mono.smf(True))
            exp.write_bytes(mono.smf())
            for label,fixture,bits,expected in [
                    ("SK_GCM1",steady,24,9),("SK_GCM1",mono.fixture,16,9),
                    ("SK_GCS1",stereo.stereo,16,9),("SK_GCM1",quiet_strikes,24,6),
                    ("SK_GCM1",mono.fixture,24,9),
                    ("SK_GCM1",competing_attack,24,8),
                    ("SK_GCM1",competing_terminal,24,8),
                    ("SK_GCM1",competing,24,7)]:
                lib = Path(os.environ["HG_LIBRARIES"])/(label+".X7L")
                cmd = [sys.executable,"-B","-m",m.__name__,"--authorized-original-diagnostic",
                       label,lib,src,exp,wav,root]
                raw = encode(fixture(),bits)
                wav.write_bytes(raw)
                cp = subprocess.run(cmd,capture_output=True,timeout=90)
                self.assertEqual(cp.returncode,int(expected!=9),cp.stderr)
                r = json.loads(cp.stdout)
                self.assertEqual(r["assigned"],expected,r)
                self.assertFalse(r["source_authenticated"] or r["velocity_verified"])
                if expected in (7,8):
                    targets = [80,120] if expected==7 else [80 if fixture is competing_attack else 120]
                    self.assertCountEqual(r["withheld"],[f"WITHHELD-SK60v{v}.wav" for v in targets])
                if fixture is quiet_strikes:
                    self.assertEqual(len(r["withheld"]),3)
                    for name in r["withheld"]:
                        self.assertIn("v40",name)
                        self.assertGreaterEqual(r["cuts"][name]["quiet_marker_review_only"]["contrastDb"],42)
                self.assertEqual(wav.read_bytes(),raw)
                zipdata = (root/r["file"]).read_bytes()
                self.assertEqual(m.sha(zipdata),r["archive_sha256"])
                print(label,bits,expected,r["withheld"],m.sha(zipdata))
                with zipfile.ZipFile(io.BytesIO(zipdata)) as z:
                    self.assertEqual(len(r["cuts"]),9)
                    self.assertEqual("SK_Nine.sfz" in z.namelist(),expected==9)
                    for n,cut in r["cuts"].items():
                        lo,hi = cut["start_frame"],cut["stop_exclusive"]
                        self.assertEqual(hi-lo,m.TAKE)
                        self.assertEqual(z.read(n)[44:],raw[44+lo*(bits//4):44+hi*(bits//4)])
                    doc = "SK_Nine.json" if expected==9 else "Partial.json"
                    names = [doc]+[s["name"] for s in json.loads(z.read(doc))["slots"]]
                    with tempfile.TemporaryDirectory() as check:
                        paths = [Path(check)/n for n in names]
                        for p in paths:
                            p.write_bytes(z.read(p.name))
                        result = subprocess.run(["node","-e",REOPEN,*paths],capture_output=True,timeout=60)
                        self.assertEqual(result.returncode,0,result.stderr)
                        self.assertEqual(result.stdout.decode(),m.sha(zipdata) if expected==9 else "")
