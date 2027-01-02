# FILE: experiments/sample_kitchen/named_loop.py
"""Explicit synthetic continuous-loop qualification only. Requires isolated Linux kit."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile

from . import diagnostic_worker as fw, loop_qualification as gn, moss
from .moss import require, read, sha

NAME = "SK_GQL1"
OUTPUT = NAME + ".X7L"
RENAMED = "Unrelated.X7L"
LABELS = (319, 327, 385, 440, 473, 1214)
FORWARD = tuple(NAME if arg == moss.NAME else arg for arg in moss.FORWARD)


def verify(data, zones, case):
    require(case in ("continuous", "no_loop"))
    gn.banks(data, zones, case == "continuous")
    # Stream a comparison digest with GN's six old labels at known positions.
    # Never patch converter output or search/replace strings in sample data.
    h = hashlib.sha256()
    pos = 0
    for off in LABELS:
        require(data[off:off+7] == NAME.encode(), "internal name mismatch")
        h.update(memoryview(data)[pos:off])
        h.update(b"SK_Nine")
        pos = off+7
    h.update(memoryview(data)[pos:])
    require(h.hexdigest() == (gn.PIN if case == "continuous" else gn.CONTROL),
            "unexpected difference from reviewed GN fixture")


def run(pkg, src, dst, args):
    # GC's fixed bubblewrap layout. No user paths inside the namespace.
    dst.mkdir()
    cmd = ["/usr/bin/timeout", "-k", "2", "60", "/usr/bin/bwrap",
           "--die-with-parent", "--ro-bind", "/usr", "/usr",
           "--symlink", "usr/lib", "lib", "--symlink", "usr/lib64", "lib64",
           "--symlink", "usr/bin", "bin", "--ro-bind", "/etc", "/etc",
           "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
           "--ro-bind", pkg/"opt", "/opt", "--ro-bind", src, "/input",
           "--bind", dst, "/output", "--chdir", "/tmp", "--clearenv",
           "--setenv", "HOME", "/tmp", "--setenv", "JAVA_TOOL_OPTIONS", "-Duser.home=/tmp",
           "/opt/convertwithmoss/bin/ConvertWithMoss", *args, "/input", "/output"]
    path = dst.with_suffix(".log")
    with path.open("xb") as log:
        subprocess.run(cmd, check=True, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       env={"PATH":"/usr/bin:/bin"}, preexec_fn=moss.limits, umask=0o077)
    log = read(path, 65536)
    require(log.splitlines().count(b"ConvertWithMoss 22.2.0") == 1 and log.rstrip().endswith(b"Finished."))
    if args[-1] == "-pYsfcSourceType=1":
        require([line for line in log.splitlines() if line.startswith(b"Analyzing Performance:")]
                == [b"Analyzing Performance: SK_GQL1"] and b"does not contain performances" not in log,
                "wrong Performance or fallback")


def reverse(folder, zones, mode, case):
    require(mode in (0,1) and case in ("continuous","no_loop"))
    samples = folder/(NAME+" Samples")
    require(moss.contents(folder,2) == {samples.name, NAME+".sfz"})
    names = moss.contents(samples,9)
    header = moss.HEADERS[mode].replace("SK_Nine",NAME)
    if case == "continuous":
        header = header.replace("loop_mode=no_loop \n","")
    lines = []
    for i, (key, pcm) in enumerate(sorted(zones.items())):
        root, lo, hi, soft, loud = key
        suffix = (""," 2"," 3")[i%3]
        name = f"{NAME}_{root}_C{root//12-2}{suffix}.wav"
        require(name in names)
        names.remove(name)
        n = len(pcm)
        expected = struct.pack("<4sI8sIHHIIHHI4sI", b"RIFF", n+52, b"WAVEfmt ", 20, 1, 2,
                               44100, 176400, 4, 16, 0, b"data", n)
        require(read(samples/name,n+60) == expected+pcm+b"LIST\x04\0\0\0INFO",
                "reverse PCM or format mismatch")
        vel = " ".join(s for s in (f"lovel={soft}" if soft>1 else "",
                                   f"hivel={loud}" if loud<127 else "") if s)
        loop = ""
        if case == "continuous":
            loop = ("loop_mode=loop_continuous loop_start=14400 loop_end=44120\n"
                    if key == gn.CENTER else "loop_mode=no_loop \n")
        lines.append(f"<region>\nsample={samples.name}/{name}\npitch_keycenter={root}\n"
                     f"lokey={lo} hikey={hi}\n{vel}\noffset=0 end={n//4}\n{loop}")
    sfz = read(folder/(NAME+".sfz"),16384)
    require(not names and sfz == (header+"\n".join(lines)).encode(), "reverse map mismatch")
    return sha(sfz)


def probe(home, files, zones, case):
    require(case in ("continuous","no_loop"))
    inputs = dict(files)
    sfz = gn.source(inputs.pop("SK_Nine.sfz"),case)
    inputs[NAME+".sfz"] = sfz
    pkg = home/"pkg"
    with tempfile.TemporaryDirectory(dir=home) as t:
        src, dst = Path(t)/"in", Path(t)/"out"
        src.mkdir()
        for name, value in inputs.items():
            fw.create(src/name,value)
        run(pkg,src,dst,FORWARD)
        require(moss.contents(src,10)==set(inputs) and all(read(src/k,len(v))==v for k,v in inputs.items()))
        require(moss.contents(dst,1)=={OUTPUT})
        data = read(dst/OUTPUT,2*moss.MIB)
    verify(data,zones,case)
    hashes = {}
    for mode, kind in enumerate(("waveform","performance")):
        with tempfile.TemporaryDirectory(dir=home) as t:
            src, dst = Path(t)/"in", Path(t)/"out"
            src.mkdir()
            fw.create(src/RENAMED,data)
            run(pkg,src,dst,("-s","ysfc","-d","sfz",f"-pYsfcSourceType={mode}"))
            require(read(src/RENAMED,len(data))==data)
            hashes[kind] = reverse(dst,zones,mode,case)
    return data, dict(bytes=len(data),sha256=sha(data),sfz=sha(sfz),reverse_sfz=hashes)


def qualify(home, *, mode):
    require(mode=="loop_continuous", "only explicit continuous diagnostic supported")
    require(sys.platform=="linux" and platform.machine()=="x86_64")
    identity = fw.private(home)
    pkg = home/"pkg"
    moss.trusted(pkg/"opt/convertwithmoss/bin/ConvertWithMoss")
    require(fw.runtime_pin(pkg)==fw.RUNTIME)
    target = home/OUTPUT
    require(not os.path.lexists(target), "use a fresh kit")
    files,zones,original = gn.fixture()
    data, result = probe(home,files,zones,"continuous")
    control, other = probe(home,files,zones,"no_loop")
    require(len(data)==len(control) and sum(a!=b for a,b in zip(data,control))==12)
    require(fw.runtime_pin(pkg)==fw.RUNTIME)
    with tempfile.NamedTemporaryFile(dir=home) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fchmod(tmp.fileno(),0o400)
        os.fsync(tmp.fileno())
        require(fw.private(home)==identity)
        os.link(tmp.name,target)
    fw.sync(home)
    require(read(target,len(data))==data)
    return dict(schema="named-loop/1",artifact=OUTPUT,performance=NAME,waveform=NAME,
                read_as=RENAMED,continuous=result,unlooped_control=other,
                center_interval=[14400,44121],sfz_inclusive_end=44120,
                source_wav=original,derived_center=sha(files["SK60v80.wav"]),
                post_loop_pcm=sha(zones[gn.CENTER][4*gn.STOP:]),
                verified_audio=False,installation_verified=False,release_envelope_verified=False)


def options(argv):
    parser = argparse.ArgumentParser(allow_abbrev=False,description=__doc__)
    parser.add_argument("--synthetic-mode",choices=["loop_continuous"],required=True)
    return parser.parse_args(argv)


if __name__ == "__main__":
    opt = options(sys.argv[1:])
    try:
        print(moss.canonical(qualify(Path(os.environ.get("SK_DIAGNOSTIC_HOME","")),
                                     mode=opt.synthetic_mode)).decode(),end="")
    except (ValueError,OSError,struct.error,subprocess.SubprocessError) as error:
        sys.exit(str(error))
