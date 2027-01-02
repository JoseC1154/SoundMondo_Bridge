# FILE: experiments/sample_kitchen/retry_map.py
"""Offline GC retry review. No acquisition, playback, device or SFZ output."""
import argparse
import io
from itertools import islice
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import numpy as np

from . import loop_advisory as audio, print_map as hg, resources
from .moss import MIB, ROOTS, STRIKES, canonical, read, require, sha

gv = hg.gv
R = gv.RATE
CELLS = {(r,v): dict(root=r, velocity=v, notes=[lo,hi], velocities=[a,b],
                     name=f"SK{r}v{v}.wav")
         for v,a,b in reversed(STRIKES) for r,lo,hi in ROOTS}
LIMIT = 44+8*R*6


def crop(raw, cell, bits, stereo):
    x, rate, depth, _ = audio.decode(raw)
    require((rate,depth,x.shape)==(R,bits,(8*R,2)), "need same format and eight seconds")
    refs,samples = gv.gc.bank(gv.tags.archive(2)) if stereo else gv.references()
    sides = [gv.channel(y,cell[0],cell,refs,samples,side=i if stereo else None)
             for i,y in enumerate(x.T)]
    require(all(not c["issues"] and c["strict_tag_agreement"] for c in sides)
            and abs(sides[0]["onset_frame"]-sides[1]["onset_frame"]) <= R*.001,
            "timing, pitch, level or ordered marker mismatch")
    # Test the complete diagnostic including onset and tail. The projection
    # estimates scale only for rejection. Never apply it to either recording.
    for i,c in enumerate(sides):
        ref = samples[cell][:,i if stereo else 0]
        y = x[:,i]
        start = c["onset_frame"]
        for j in range(start-44,start+1):
            body = y[j:j+R]
            gain = (body@ref)/(ref@ref)
            if (gain>0 and np.max(abs(body-gain*ref)) <= .008*gain*np.max(abs(ref))
                    and max(abs(y[:j]).max(),abs(y[j+R:]).max()) <= .0001):
                break
        else:
            raise ValueError("unexplained attack, body or tail")
    return hg.segment(memoryview(raw)[44:],bits,x,dict(slot=1,channels=sides))


def start(fixture, library, source, returned, original, receipt, archive, session, *, authorized):
    require(authorized is True and re.fullmatch("[a-f0-9]{64}",session), "need session settings digest and consent")
    raw,r = hg.recover(fixture,library,source,returned,original,authorized=True)
    require(r["withheld"] and r["strict_tag_slots"]==17 and raw==archive, "need exact partial and strict GC tags")
    expected = dict(r,file=f"HG-partial_review-{sha(raw)}.zip")
    saved = json.loads(receipt.decode(),object_pairs_hook=resources.unique)
    require(canonical(saved)==canonical(expected), "changed original receipt")
    # Only open bytes freshly produced by HG. Do not parse an imported ZIP.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = {}
        for row in CELLS.values():
            n = row["name"]
            files[n] = z.read(n if n in z.namelist() else "WITHHELD-"+n)
    binding = dict(schema="sk-retry/1",fixture=fixture,bits=r["bits"],rate=R,channels=2,
                   session_settings_sha256=session,source=sha(source),returned=sha(returned),
                   library=sha(library),print_sha256=sha(original),receipt=sha(receipt),
                   archive=sha(raw),map_id=sha(canonical(list(CELLS.values()))))
    head = sha(canonical(binding))
    return dict(binding=binding,head=head,files=files,history=[],missing=r["withheld"])


def propose(state, prior, root, velocity, attempt, wav):
    require(prior==state["head"], "stale project")
    cell = root,velocity
    require(type(root) is int and type(velocity) is int and cell in CELLS, "wrong cell")
    name = CELLS[cell]["name"]
    missing = state["missing"].copy()
    require("WITHHELD-"+name in missing,"only a missing cell can be retried")
    missing.remove("WITHHELD-"+name)
    require(type(attempt) is str and re.fullmatch("[0-9a-f]{32}",attempt) and
            all(t["attempt"]!=attempt for t in state["history"]), "invalid or reused attempt")
    binding = state["binding"]
    bits = binding["bits"]
    take,cut = crop(wav,cell,bits,binding["fixture"]=="SK_GCS1")
    require(take not in state["files"].values(), "duplicate crop")
    files = state["files"] | {name:take}
    require(list(files)==[row["name"] for row in CELLS.values()], "wrong map order")
    rows = [dict(row,sha256=sha(files[n]),bytes=len(files[n]),encoding=f"PCM{bits}",
                 rate=R,channels=2,frames=hg.TAKE)
            for n,row in zip(files,CELLS.values(),strict=True)]
    # Rerun the same whole-map worker on the exact crops, including the
    # remaining rejected originals. Never promote another slot as a side effect.
    hints = hg.hints(files)
    accepted = []
    for row,hz in zip(rows,hints,strict=True):
        if "WITHHELD-"+row["name"] in missing:
            require(hz is None or isinstance(hz,dict),"changed withheld decision")
            continue
        require(type(hz) in (int,float) and hz>0 and
                abs(1200*np.log2(hz/gv.gc.frequency(row["root"])))<=35,"worker withheld pitch or level")
        accepted.append(dict(row,pitch_hint_hz=hz,rights="user-declared",
                             source="whole-selected-wav",processing_history=None))
    body = dict(schema="sk-session-map/1",abstract_only=True,library_files=[],slots=accepted)
    doc = canonical(dict(body,metadata_sha256=sha(canonical(body))))
    entry = dict(prior=prior,attempt=attempt,root=root,velocity=velocity,input_sha256=sha(wav),
                 crop_sha256=sha(take),cut=cut,project_sha256=sha(doc))
    history = state["history"]+[entry]
    review = dict(binding=binding,history=history,missing=missing,assigned=len(accepted),
                  status="partial_review" if missing else "filled_review",
                  source_authenticated=False,velocity_verified=False,settings_verified=False,
                  capture_authorized=False,export_authorized=False,checkpoint_updated=False)
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for n,b in [("Review.json",canonical(review)),("Project.json",doc)]+[
                (r["name"],files[r["name"]]) for r in accepted]:
            z.writestr(zipfile.ZipInfo(n),b)
    data = out.getvalue()
    head = sha(canonical(dict(review=review,archive=sha(data))))
    report = canonical(dict(review,archive_sha256=sha(data),head=head))
    return dict(state,files=files,history=history,head=head,missing=missing),report,data


def save_version(folder,name,data):
    require(re.fullmatch(r"HM-[1-8]\.zip",name),"invalid version")
    identity = audio.private(folder)
    fd = os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        require(identity==(st.st_dev,st.st_ino))
        tmp = os.open(".",os.O_TMPFILE|os.O_RDWR,0o600,dir_fd=fd)
        with os.fdopen(tmp,"wb") as f:
            require(f.write(data)==len(data))
            f.flush()
            os.fchmod(tmp,0o400)
            os.fsync(tmp)
            require(identity==audio.private(folder))
            os.link(f"/proc/self/fd/{tmp}",name,dst_dir_fd=fd,follow_symlinks=True)
            os.fsync(fd)
    finally:
        os.close(fd)


def run(a):
    folder = a.folder
    audio.private(folder)
    require(len(a.previous)<=8 and a.authorized_original_diagnostic is True)
    state = start(a.fixture,read(a.library,2*MIB),read(a.source,65536),read(a.returned,65536),
                  read(a.original,gv.FRAMES*6+MIB),read(a.receipt,65536),read(a.archive,4*MIB),
                  a.settings,authorized=True)
    for index,(receipt,wav) in enumerate(a.previous):
        saved = read(receipt,16384)
        record = json.loads(saved.decode(),object_pairs_hook=resources.unique)["history"][-1]
        state,report,data = propose(state,record["prior"],record["root"],record["velocity"],
                                    record["attempt"],read(wav,LIMIT))
        require(saved==report and read(folder/f"HM-{index+1}.zip",4*MIB)==data,"prior review or project changed")
    index = len(a.previous)+1
    require(sorted(p.name for p in islice(folder.iterdir(),9))==[f"HM-{i}.zip" for i in range(1,index)],
            "stale history or unexpected files")
    if a.action=="status":
        require(not a.take and not a.approve and not a.head)
        return canonical(dict(head=state["head"],missing=state["missing"],binding=state["binding"]))
    require(a.take and a.head,"need current head and retry")
    root,velocity,attempt,path = a.take
    updated,report,data = propose(state,a.head,int(root),int(velocity),attempt,read(Path(path),LIMIT))
    if a.action=="review":
        require(not a.approve)
        return report
    require(a.approve==updated["head"],"review the exact attempt before saving")
    save_version(folder,f"HM-{index}.zip",data)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("action",choices=("status","review","save"))
    p.add_argument("--authorized-original-diagnostic",required=True,action="store_true")
    p.add_argument("fixture",choices=hg.LIBRARIES)
    for field in ("library","source","returned","original","receipt","archive","folder"):
        p.add_argument(field,type=Path)
    p.add_argument("--settings",required=True)
    p.add_argument("--previous",action="append",nargs=2,type=Path,default=[])
    p.add_argument("--head")
    p.add_argument("--take",nargs=4,metavar=("ROOT","STRIKE","ATTEMPT","WAV"))
    p.add_argument("--approve")
    for option in ("--settings","--head","--take","--approve"):
        if sum(arg.split("=")[0]==option for arg in sys.argv[1:])>1:
            p.error("repeated "+option)
    try:
        sys.stdout.buffer.write(run(p.parse_args()))
        return 0
    except (ValueError,KeyError,TypeError,IndexError,RecursionError,OSError,RuntimeError,subprocess.TimeoutExpired):
        print("Retry withheld. Check original evidence, directory, review chain and diagnostic WAV.",file=sys.stderr)
        return 2


if __name__=="__main__":
    sys.exit(main())
