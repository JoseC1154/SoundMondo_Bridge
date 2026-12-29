# FILE: experiments/esp_balance/test_study.py
"""Synthetic parameter inputs only."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from . import study as s, cli


class PrivateTests(unittest.TestCase):
    def test_private(self):
        with tempfile.TemporaryDirectory() as d:
            parent = Path(d).resolve()
            target = parent/"copy.Y2L"
            link = parent/"link"
            link.symlink_to(parent)
            for path in (link/target.name,Path("copy.Y2L"),parent/".."/target.name):
                with self.assertRaises((ValueError,OSError)):
                    cli.save(path,b"x")
            parent.chmod(0o755)
            with self.assertRaises(ValueError):
                cli.save(target,b"x")
            parent.chmod(0o700)
            target.symlink_to(parent/"victim")
            with self.assertRaises(OSError):
                cli.save(target,b"x")
            self.assertFalse((parent/"victim").exists())

    def test_race(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d).resolve()/"copy.Y2L"
            with ThreadPoolExecutor(2) as pool:
                jobs = [pool.submit(cli.save,target,data) for data in (b"a",b"b")]
            self.assertEqual(sum(j.exception() is None for j in jobs),1)
            self.assertEqual(target.stat().st_mode & 0o777,0o600)

    def test_parent_swap(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d).resolve()
            folder = base/"safe"
            folder.mkdir(mode=0o700)
            def swap(fd):
                folder.rename(base/"moved")
                folder.mkdir(mode=0o700)
            with patch.object(os,"fsync",swap),self.assertRaises(ValueError):
                cli.save(folder/"copy.Y2L",b"x")
            self.assertFalse((folder/"copy.Y2L").exists())


@unittest.skipUnless(os.getenv("PAIR_FORGE_HTML"),"Requires local pinned Forge and Playwright")
class Libraries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import bridge
        from playwright.sync_api import sync_playwright
        from experiments.role_blend.test_blend import layers,_assemble
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page=browser.new_page(offline=True)
            page.route("**/*",lambda r:r.abort())
            page.set_content(bridge.prepare_forge(Path(os.environ["PAIR_FORGE_HTML"])).decode())
            cls.libs={}
            for n in range(2,9):
                rows=layers(n)
                # Distinct Reverb and Variation anchors around the selector.
                rows[bytes.fromhex("304100")][68:70]=bytes((21,34))
                rows[bytes.fromhex("304200")][68:71]=bytes((55,66,77))
                rows[bytes.fromhex("380100")][:9]=bytes((1,0,59,0,1,2,3,0,75))
                cls.libs[n]=bytes(page.evaluate("""data=>{
                  const raw=new Uint8Array(data),analysis=parseSoundmondo(raw);
                  return Array.from(buildY2LForItem({name:'Study',raw,analysis,size:raw.length},exportAssessment({raw,analysis,size:raw.length})))
                }""",list(_assemble(rows))))
            browser.close()

    def intent(self,data):
        return dict(schema="role-blend/2",authorized_playable_sha256=s.digest(data),
                    current_sha256=s.digest(data),groups=[dict(role="lead-keys",parts=[1],reduce=0),
                    dict(role="support-pad",parts=list(range(2,data[s._index(data)[1]+6695]+1)),reduce=4)])

    def test_counts(self):
        for n,data in self.libs.items():
            report,draft=s.review(data,self.intent(data))
            self.assertEqual(len(report["edits"]),n-1)
            self.assertEqual(report["routes"][0]["destination"],"Element Level")
            self.assertEqual([i for i,(a,b) in enumerate(zip(data,draft)) if a!=b],
                             [s._index(data)[1]+6701+p*5765+130 for p in range(1,n)])

    def test_corrupt(self):
        data=self.libs[2]
        offset=s._index(data)[1]
        for i in (92,391,offset+6700,offset+6701+29,offset+6701+30,offset+6701+131,
                  offset+6701+5763,offset+6701+2*5765+2,offset+6701+2*5765+2503):
            bad=bytearray(data)
            bad[i]^=1
            with self.subTest(i=i), self.assertRaises(ValueError):
                s.inspect(bytes(bad))

    def test_routes(self):
        data=self.libs[2]
        for i,value in ((1524,55),(1524,112),(1522,6),(1526,1),(32,1),(518,1),(600,1),(270,0),(63,0)):
            bad=bytearray(data)
            bad[s._index(data)[1]+6701+5765+i]=value
            bad=bytes(bad)
            self.assertTrue(s.inspect(bad)["blockers"])
            with self.assertRaises(ValueError):
                s.review(bad,self.intent(bad))

    def test_policy(self):
        data=self.libs[2]
        for value in (-1,True,0,17,1.5):
            intent=self.intent(data)
            intent["groups"][1]["reduce"]=value
            with self.assertRaises(ValueError):
                s.review(data,intent)
        for offset in (38,39,216,1708):
            changed=bytearray(data)
            changed[s._index(data)[1]+offset]=1
            self.assertTrue(s.inspect(bytes(changed))["blockers"])
        _,draft=s.review(data,self.intent(data))
        with self.assertRaises(ValueError):
            s.review(draft,self.intent(data))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            a,b,c=[Path(d).resolve()/name for name in ("original.Y2L","intent.json","new.Y2L")]
            data=self.libs[3]
            a.write_bytes(data)
            intent=self.intent(data)
            b.write_text(json.dumps(intent))
            cmd=[sys.executable,"-B","-m","experiments.esp_balance.cli",a]
            self.assertEqual(json.loads(subprocess.check_output(cmd))["original"],s.digest(data))
            quick = json.loads(subprocess.check_output(cmd+["--auditioned-layers",
                "lead-keys:0","support-pad:4","support-pad:4"]))
            cmd+=["--intent",b]
            report=json.loads(subprocess.check_output(cmd))
            self.assertEqual(quick["review_sha256"],report["review_sha256"])
            self.assertFalse(c.exists())
            cmd+=["--experimental-esp-copy",c,"--acknowledge-reviewed-risks",report["review_sha256"]]
            intent["groups"][1]["role"]="accent"
            b.write_text(json.dumps(intent))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertFalse(c.exists())
            b.write_text(json.dumps(self.intent(data)))
            self.assertTrue(json.loads(subprocess.check_output(cmd))["written"])
            self.assertEqual(s.digest(c.read_bytes()),report["draft"])
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),data)

    # Dummy target fields in synthetic pinned-Forge packages.
    reference_rows = ((8,34,1,192),(9,51,1,192),(6,86,1,144),(6,60,1,112),(17,78,0,118))

    def package(self, rows=(), arp=0, slot=1, changes=()):
        raw = bytearray(self.libs[4])
        offset = s._index(bytes(raw))[1]
        start = offset + 6701 + (slot-1)*5765
        for i,(source,dest,pol,depth) in enumerate(rows):
            struct.pack_into("<9H",raw,start+1520+i*22,1,source,dest,0,1,5,0,pol,depth)
        struct.pack_into("<H",raw,start+476,arp)
        for pos,value in changes:
            raw[start+pos] = value
        return bytes(raw)

    def test_reference_only(self):
        for route in self.reference_rows:
            for slot in (1,2):
                with self.subTest(route=route,slot=slot):
                    raw = self.package([route],slot=slot)
                    report = s.inspect(raw)
                    self.assertEqual(report["reference_only_parts"],[slot])
                    self.assertFalse(report["blockers"])
                    if slot==1:
                        s.review(raw,self.intent(raw))
                    else:
                        with self.assertRaisesRegex(ValueError,"unchanged reference"):
                            s.review(raw,self.intent(raw))

    def test_conditional_arps(self):
        for number in (1,721,10239):
            raw = self.package(arp=number)
            report,_ = s.review(raw,self.intent(raw))
            self.assertEqual(report["parts"][0]["arp_slots"],[0]*7+[number])
            self.assertIn("dormant"," ".join(report["warnings"]))
            raw = self.package(arp=number,slot=2)
            with self.assertRaisesRegex(ValueError,"unchanged reference"):
                s.review(raw,self.intent(raw))
        for number in (10240,10922,12032,12288,65535):
            with self.assertRaises(ValueError):
                s.inspect(self.package(arp=number))

    def test_reference_blockers(self):
        for pos,value in ((270,0),(272,17),(270,18),(272,128),(100,0),(101,1),
                          (462,2),(478,1),(1526,1),(1528,18),(1530,128),(518,1),(600,1)):
            raw = self.package(self.reference_rows,42,changes=[(pos,value)])
            with self.subTest(pos=pos,value=value), self.assertRaises(ValueError):
                s.review(raw,self.intent(raw))
        for route in self.reference_rows:
            for field in (2,3):
                altered = list(route)
                altered[field] ^= 1
                with self.assertRaises(ValueError):
                    raw = self.package([altered])
                    s.review(raw,self.intent(raw))
        for rows in (self.reference_rows*2,[(6,55,1,112)],[(8,35,1,192)]):
            raw = self.package(rows)
            with self.assertRaises(ValueError):
                s.review(raw,self.intent(raw))

    def test_reference_common(self):
        raw = self.package(self.reference_rows,42)
        offset = s._index(raw)[1]
        for pos in (38,39,1708,216):
            changed = bytearray(raw)
            changed[offset+pos] ^= 1
            with self.assertRaises(ValueError):
                s.review(bytes(changed),self.intent(bytes(changed)))
        changed = bytearray(raw)
        struct.pack_into("<9H",changed,offset+2452,1,9,226,0,0,5,0,1,192)
        self.assertIn("Unresolved Common link to Part 1",s.inspect(bytes(changed))["blockers"])

    def test_two_references(self):
        raw = bytearray(self.package(self.reference_rows,314))
        offset = s._index(bytes(raw))[1]+6701
        other = self.package(self.reference_rows,271,slot=3)
        raw[offset+2*5765:offset+3*5765] = other[offset+2*5765:offset+3*5765]
        raw = bytes(raw)
        intent = cli.roles(raw,["lead:0","texture:3"]*2)
        report,draft = s.review(raw,intent)
        self.assertEqual(report["reference_only_parts"],[1,3])
        warnings = " ".join(report["warnings"])
        for text in ("Ribbon","Variation","release","Insert B","amplitude","master","zero reduction"):
            self.assertIn(text,warnings)
        changes = [i for i,(a,b) in enumerate(zip(raw,draft,strict=True)) if a!=b]
        self.assertEqual(changes,[offset+5765*i+130 for i in (1,3)])
        undo = bytearray(draft)
        for edit in report["edits"]:
            undo[edit["offset"]] = edit["old"]
        self.assertEqual(bytes(undo),raw)

    def test_manual_digest(self):
        with tempfile.TemporaryDirectory() as d:
            a,b = [Path(d).resolve()/name for name in ("synthetic.Y2L","trial.Y2L")]
            raw = self.package(self.reference_rows,321)
            a.write_bytes(raw)
            cmd = [sys.executable,"-B","-m","experiments.esp_balance.cli",a,
                   "--auditioned-layers","lead:0","texture:2","texture:2","texture:2"]
            report = json.loads(subprocess.check_output(cmd))
            cmd += ["--experimental-esp-copy",b]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            cmd += ["--acknowledge-reviewed-risks",report["review_sha256"]]
            a.write_bytes(self.package(self.reference_rows,322))
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            self.assertFalse(b.exists())
            a.write_bytes(raw)
            self.assertTrue(json.loads(subprocess.check_output(cmd))["written"])
            self.assertEqual(s.digest(b.read_bytes()),report["draft"])
            self.assertEqual(a.read_bytes(),raw)

    def test_common_mix_alignment(self):
        for n,data in self.libs.items():
            record = s._index(data)[0]
            with self.subTest(parts=n):
                self.assertEqual(struct.unpack_from("<18H",record,112),
                                 (21,34,127,55,66,77,127,127,127,64,16,7,0,0,60,72,84,64))
                report,draft = s.review(data,self.intent(data))
                self.assertEqual(report["common_sidechains"],
                                 dict(variation=127,insertion_a=127,insertion_b=127,master=127))
                self.assertEqual(s.inspect(draft)["common_sidechains"],report["common_sidechains"])

    def test_common_sidechain_gate(self):
        for data in (self.libs[4],self.package(self.reference_rows,42)):
            start = s._index(data)[1]
            for name,pos in (("variation",116),("insertion_a",124),("insertion_b",126),("master",128)):
                for value in (*range(18),18,126,127,128,383,65535):
                    with self.subTest(name=name,value=value,reference=data!=self.libs[4]):
                        raw = bytearray(data)
                        struct.pack_into("<H",raw,start+pos,value)
                        raw = bytes(raw)
                        report = s.inspect(raw)
                        self.assertEqual(report["common_sidechains"][name],value)
                        self.assertIn(f"{name}={value}"," ".join(report["warnings"]))
                        if value==127:
                            self.assertFalse(report["blockers"])
                            s.review(raw,self.intent(raw))
                        else:
                            self.assertIn(f"Common {name} sidechain word {value} must be off (127)",
                                          report["blockers"])
                            with self.assertRaisesRegex(ValueError,"Blocked"):
                                s.review(raw,self.intent(raw))
