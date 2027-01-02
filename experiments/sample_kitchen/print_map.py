# FILE: experiments/sample_kitchen/print_map.py
"""Recover the nine centers of one authorized GC diagnostic integer PCM print."""
import argparse
import io
import json
import math
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import secrets
import zipfile

import numpy as np

from . import moss
from .moss import canonical, require, sha
from experiments.zone_evidence import audition, print19 as gv

RATE = gv.RATE
TAKE = 5*RATE//4
LIBRARIES = {
    "SK_GCM1": "63bbaf8f709b7a673b6ca8b7f62efd0b914277eeb2c6355ae08fc6e97d83b2dd",
    "SK_GCS1": audition.PINS["stereo"],
}


def fmt(bits):
    stride = bits//4
    return struct.pack("<HHIIHH", 1, 2, RATE, RATE*stride, stride, bits)


def payload(raw):
    require(12 <= len(raw) <= gv.FRAMES*6+moss.MIB and
            raw[:12] == struct.pack("<4sI4s", b"RIFF", len(raw)-8, b"WAVE"), "invalid RIFF")
    pos, bits, data, fact = 12, None, None, False
    for _ in range(128):
        if pos == len(raw):
            break
        require(pos+8 <= len(raw), "partial chunk")
        tag, n = struct.unpack_from("<4sI", raw, pos)
        start = pos+8
        pos = start+n+(n&1)
        require(pos <= len(raw), "truncated chunk")
        if tag == b"fmt ":
            require(bits is None and n in (16,18), "unsupported format")
            bits = int.from_bytes(raw[start+14:start+16], "little")
            require(bits in (16,24) and raw[start:pos] == fmt(bits)+bytes(n-16),
                    "need 44.1 kHz stereo integer PCM16 or PCM24")
        elif tag == b"data":
            require(data is None and bits and n == gv.FRAMES*(bits//4), "expected one 152 s print")
            data = memoryview(raw)[start:pos]
        elif tag == b"fact":
            require(not fact and n == 4 and raw[start:pos] == struct.pack("<I",gv.FRAMES), "bad fact")
            fact = True
        else:
            require(tag in (b"LIST",b"JUNK",b"bext",b"iXML",b"PAD ") and
                    (tag != b"LIST" or n >= 4), "unsupported chunk")
    require(pos == len(raw) and data is not None and len(raw)-len(data) <= moss.MIB, "bad print")
    return data, bits


def decode(data, bits):
    # Decode for measurement only. Crops always use the source view directly.
    if bits == 16:
        return np.frombuffer(data, "<i2").reshape(-1,2).astype(np.float32)/32768.
    x = np.empty((gv.FRAMES,2),np.float32)
    for i, block in enumerate(np.split(x,19)):
        size = len(block)*6
        t = np.frombuffer(data[i*size:(i+1)*size], np.uint8).reshape(-1,2,3)
        block[:] = t[:,:,2].view(np.int8)
        block *= 256
        block += t[:,:,1]
        block *= 256
        block += t[:,:,0]
        block /= 8388608.
    return x


def segment(data, bits, x, slot):
    i = (slot["slot"]-1)*8*RATE
    start = min(c["onset_frame"] for c in slot["channels"])-88
    stop = start+TAKE
    require(0 < start < stop < 8*RATE, "invalid cut")
    window = x[i:i+8*RATE]
    require(max(abs(window[:start+44]).max(), abs(window[stop-441:]).max()) <= .0001,
            f"slot {slot['slot']} occupied edge or tail")
    stride = bits//4
    pcm = data[(i+start)*stride:(i+stop)*stride]
    header = struct.pack("<4sI8sI16s4sI", b"RIFF", 36+len(pcm), b"WAVEfmt ",16,
                         fmt(bits), b"data",len(pcm))
    return header+pcm, dict(start_frame=i+start,stop_exclusive=i+stop,pcm_sha256=sha(pcm))


def hints(files):
    proc = subprocess.run(["node", str(Path(__file__).resolve().with_suffix(".cjs"))],
                          input=b"".join(files.values()), capture_output=True, timeout=45, env={"PATH":os.environ["PATH"]})
    require(proc.returncode == 0, "Node 22+ map analyzer failed")
    return json.loads(proc.stdout)


def package(files, rows, cuts):
    accepted, withheld = [], []
    for row,hz in zip(rows,hints(files),strict=True):
        if isinstance(hz,dict):
            note = hz["quietMarker"]
            require(set(hz)=={"quietMarker"} and set(note)=={"hz","contrastDb"} and
                    80 <= note["hz"] <= 1400 and 42 <= note["contrastDb"] <= 150)
            cuts[row["name"]]["quiet_marker_review_only"] = note
            hz = None
        if hz is None:
            withheld.append(row["name"])
            continue
        require(type(hz) in (float,int) and hz > 0 and
                abs(1200*math.log2(hz/gv.gc.frequency(row["root"]))) <= 35,
                "conflicting pitch for "+row["name"])
        accepted.append(row)
        row.update(pitch_hint_hz=hz,rights="user-declared",source="whole-selected-wav",processing_history=None)
    require(accepted, "no reliable map hints")
    body = dict(schema="sk-session-map/1",abstract_only=True,library_files=[],slots=accepted)
    sfz = "".join(f"<region> sample={r['name']} pitch_keycenter={r['root']} "
                  f"lokey={r['notes'][0]} hikey={r['notes'][1]} "
                  f"lovel={r['velocities'][0]} hivel={r['velocities'][1]}\n"
                  for r in sorted(rows,key=lambda r:(r["root"],r["velocity"])))
    doc = canonical(dict(body,metadata_sha256=sha(canonical(body))))
    if withheld:
        for name in withheld:
            files["WITHHELD-"+name] = files.pop(name)
        files["Partial.json"] = doc
    else:
        files["SK_Nine.sfz"] = sfz.encode()
        files["SK_Nine.json"] = doc
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w") as archive:
        for name, content in files.items():
            entry = zipfile.ZipInfo(name)
            entry.create_system = 0
            archive.writestr(entry,content)
            entry.external_attr = 0
    result = out.getvalue()
    if withheld:
        with zipfile.ZipFile(io.BytesIO(result)) as z:
            require({n:z.read(n) for n in z.namelist()} == files, "partial archive mismatch")
    else:
        require(moss.archive(result) == files, "archive mismatch")
    return result, withheld


def recover(fixture, library, source, returned, raw, *, authorized):
    require(authorized is True and fixture in LIBRARIES and sha(library)==LIBRARIES[fixture],
            "permission or diagnostic library mismatch")
    events = gv.midi(source,returned)
    data,bits = payload(raw)
    x = decode(data,bits)
    stereo = fixture == "SK_GCS1"
    if stereo:
        archive = gv.tags.archive(2)
        require(sha(archive)==audition.ZIP, "reference drift")
        refs,samples = gv.gc.bank(archive)
    else:
        refs,samples = gv.references()
    report = gv.summarize(x,refs,samples,events,sha(raw),sha(returned),stereo)
    failed = [s["slot"] for s in report["slots"] if not s["consistent"]]
    require(not failed, f"check timing, levels, tails and harmonic tags in slots {failed}")
    files,rows,cuts = {},[],{}
    for v,lo,hi in reversed(moss.STRIKES):
        for root,left,right in moss.ROOTS:
            slot = report["slots"][gv.PROBES.index((root,v))]
            name = f"SK{root}v{v}.wav"
            wav,cut = segment(data,bits,x,slot)
            cut.update(root=root,velocity=v,slot=slot["slot"],wav_sha256=sha(wav),
                       pitch_hz=[c["pitch_hz"] for c in slot["channels"]],
                       strict_tags=all(c["strict_tag_agreement"] for c in slot["channels"]))
            files[name],cuts[name] = wav,cut
            rows.append(dict(root=root,velocity=v,notes=[left,right],velocities=[lo,hi],
                             name=name,sha256=sha(wav),bytes=len(wav),encoding=f"PCM{bits}",
                             rate=RATE,channels=2,frames=TAKE))
    require(len({c["pcm_sha256"] for c in cuts.values()})==9, "duplicate take")
    result, withheld = package(files,rows,cuts)
    for name in withheld:
        cuts["WITHHELD-"+name] = cuts.pop(name)
    receipt = dict(schema="sk-print-map/1",status="partial_review" if withheld else "complete_diagnostic",
                   assigned=9-len(withheld),withheld=["WITHHELD-"+n for n in withheld],fixture=fixture,
                   source_authenticated=False,delivery_verified=False,channels=2,bits=bits,rate=RATE,
                   library_sha256=sha(library),inputs=report["hashes"],midi=events,
                   archive_sha256=sha(result),cuts=cuts,strict_tag_slots=report["strict_tag_slots"],
                   consistent_centers=report["consistent_centers"],consistent_joins=report["consistent_joins"],
                   quiet_exclusions=report["quiet_exclusions"],sample_identity_verified=False,velocity_verified=False,routing_verified=False,
                   capture_authorized=False,normalization=False,checkpoint_updated=False)
    return result, receipt


def save(folder, result, status):
    require(status in ("partial_review","complete_diagnostic"), "invalid status")
    require(folder.is_absolute() and folder.resolve(strict=True)==folder, "use absolute real directory")
    fd = os.open(folder,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY)
    try:
        info = os.fstat(fd)
        require(info.st_uid==os.getuid() and stat.S_IMODE(info.st_mode)==0o700, "need private folder")
        name = f"HG-{status}-{sha(result)}.zip"
        src = ".partial-"+secrets.token_hex(16)
        out = os.open(src,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600,dir_fd=fd)
        try:
            with os.fdopen(out,"wb") as f:
                require(f.write(result)==len(result),"incomplete write")
                f.flush()
                os.fsync(f.fileno())
            require(os.path.samestat(info,folder.stat()),"directory changed")
            os.link(src,name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(src,dir_fd=fd)
        os.fsync(fd)
        return name
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--authorized-original-diagnostic",action="store_true",required=True)
    parser.add_argument("fixture",choices=LIBRARIES)
    for field in ("library","source","returned","wav","folder"):
        parser.add_argument(field,type=Path)
    args = parser.parse_args()
    try:
        result,receipt = recover(args.fixture,moss.read(args.library,2*moss.MIB),
            moss.read(args.source,65536),moss.read(args.returned,65536),
            moss.read(args.wav,gv.FRAMES*6+moss.MIB),authorized=args.authorized_original_diagnostic)
        receipt["file"] = save(args.folder,result,receipt["status"])
        print(json.dumps(receipt,allow_nan=False))
        return int(bool(receipt["withheld"]))
    except (ValueError,OSError,RuntimeError,subprocess.TimeoutExpired) as exc:
        print(json.dumps(dict(status="refused",reason=str(exc) if isinstance(exc,ValueError)
                              else "check files, collision, folder permissions or analyzer")),file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
