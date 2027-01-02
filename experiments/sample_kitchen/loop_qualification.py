# FILE: experiments/sample_kitchen/loop_qualification.py
"""Fixed synthetic Linux experiment. Observe lossy modes, retain only the clean continuous probe."""
import argparse
import os
from pathlib import Path
import platform
import signal
import struct
import subprocess
import sys
import tempfile

import numpy as np

from . import diagnostic_worker as fw, loop_advisory as gh, map_qualification as maps, moss
from .moss import require, read, sha
from .test_loop_advisory import tone, wave

START, STOP, FRAMES = 14400, 44121, 88200
CENTER = (60, 55, 66, 61, 100)
CASES = ("continuous", "sustain", "region_release", "global_release", "no_loop")
PIN = "751012c380f9ce1a8078c6a1780207f26efc8796e5e38fbd385c0edf331fd421"
CONTROL = "32e4fb74cee58993ec5929926de5c84ab5d190ab333354071402088aaed60bd4"
GLOBAL = "ade33de725d3c2406677f00d6bb86e5089c4d013e60364d606346e51425878e7"
ARTIFACT = "GN_Continuous_751012C3.X7L"


def opcodes(mode, start, stop, frames):
    require(mode in ("loop_sustain", "loop_continuous") and
            all(type(n) is int for n in (start, stop, frames)) and
            0 <= start < stop-1 and stop < frames <= 44100*15, "interior loop required")
    return f"loop_mode={mode} loop_start={start} loop_end={stop-1}"


def fixture():
    files, zones = moss.validate(maps.synthetic(2, 7), 2)
    strikes = {low: strike for strike, low, _ in moss.STRIKES}
    for key, pcm in zones.items():
        if key != CENTER:
            wav = files[f"SK{key[0]}v{strikes[key[3]]}.wav"]
            require(gh.analyze(wav, 0, len(pcm)//4, authorized=True)["status"] == "withheld")
    # Reuse GH's isolated harmonic probe at the supported rate. Slight detuning
    # places an offered candidate at the exact example frame numbers.
    hz = 44100*176/29721.35
    original = wave(np.column_stack([tone(44100,hz), .67*tone(44100,hz,.52)]),16,44100)
    digest = sha(original)
    derived, _ = gh.render(original, 9990, 57928, authorized=True, source_sha256=digest,
                           a=START, b=STOP, crossfade_ms=20)
    require(sha(original) == digest and original[44+4*STOP:] != bytes(4*(FRAMES-STOP))
            and original[44+4*57928:] == derived[44+4*57928:])
    files["SK60v80.wav"] = derived
    zones[CENTER] = moss.pcm(derived, 2)
    require(len(zones[CENTER]) == 4*FRAMES and len(set(moss.blocks(zones, 2))) == 18)
    return files, zones, digest


def source(sfz, case):
    require(case in CASES and sfz.count(b"SK60v80.wav") == 1)
    text = "loop_mode=no_loop" if case == "no_loop" else opcodes(
        "loop_sustain" if case == "sustain" else "loop_continuous", START, STOP, FRAMES)
    if case == "region_release":
        text = "ampeg_release=0.35 "+text
    if case == "global_release":
        sfz = b"<global> ampeg_release=0.35\n"+sfz
    return sfz.replace(b"SK60v80.wav", b"SK60v80.wav "+text.encode("ascii"))


def banks(data, zones, looped):
    # Read-only, only for 22.2.0's observed 4.0.5 DWFM layout.
    moss.library(data, zones, 2)
    tag, off = struct.unpack_from(">4sI", data, 64+4*8)
    require(tag == b"DWFM" and struct.unpack_from(">I", data, off+16)[0] == 4+18*64
            and struct.unpack_from("<I", data, off+20)[0] == 18)
    for i, (key, pcm) in enumerate(sorted(zones.items())):
        root, lo, hi, soft, loud = key
        frames = len(pcm)//4
        enabled = looped and key == CENTER
        for side in (0, 1):
            p = off+24+(2*i+side)*64
            rate, play, quotient, end, _, number, length = struct.unpack_from("<7I", data, p+36)
            rest = data[p+18]
            require(data[p:p+4] == bytes([lo,hi,soft,loud]) and data[p+8] == root
                    and data[p+11] == 2 and data[p+14] == 5 and rate == 44100
                    and play == 0 and number == i+1 and length == frames and rest < 16)
            # Independent expectations, not a second endpoint conversion.
            require((data[p+15], quotient*16+rest, end) ==
                    ((0,14400,44120) if enabled else (1,0,frames)), "unexpected loop metadata")


def reverse(folder, zones, mode, case):
    require(case in CASES and mode in (0,1))
    if case == "no_loop":
        moss.reverse(folder, zones, mode, 2)
        return
    samples = folder/"SK_Nine Samples"
    require(moss.contents(folder, 2) == {samples.name,"SK_Nine.sfz"} and samples.is_dir())
    names = moss.contents(samples,9)
    header = moss.HEADERS[mode].replace("loop_mode=no_loop \n","")
    if mode == 1 and case == "global_release":
        header = header.replace("ampeg_release=0.7","ampeg_release=0.349")
    lines = []
    for i,(key,pcm) in enumerate(sorted(zones.items())):
        root, low, high, soft, loud = key
        suffix = (""," 2"," 3")[i%3]
        name = f"SK_Nine_{root}_C{root//12-2}{suffix}.wav"
        require(name in names)
        names.remove(name)
        n = len(pcm)
        expected = struct.pack("<4sI8sIHHIIHHI4sI", b"RIFF", n+52, b"WAVEfmt ", 20, 1, 2,
                               44100, 176400, 4, 16, 0, b"data", n)
        require(read(samples/name, n+60) == expected+pcm+b"LIST\x04\0\0\0INFO",
                "reverse PCM, frame count, format or channel order changed")
        velocity = ("hivel=60","lovel=61 hivel=100","lovel=101")[i%3]
        loop = ("loop_mode=loop_continuous loop_start=14400 loop_end=44120"
                if key == CENTER else "loop_mode=no_loop ")
        lines.append(f"<region>\nsample=SK_Nine Samples/{name}\npitch_keycenter={root}\n"
                     f"lokey={low} hikey={high}\n{velocity}\noffset=0 end={n//4}\n{loop}\n")
    require(not names and read(folder/"SK_Nine.sfz",16384) ==
            (header+"\n".join(lines)).encode("ascii"), "reverse SFZ changed")


def convert(home, cli, files, zones, case):
    sfz = source(files["SK_Nine.sfz"],case)
    inputs = dict(files, **{"SK_Nine.sfz":sfz})
    with tempfile.TemporaryDirectory(dir=home) as t:
        work = Path(t)
        src, dest = work/"src", work/"out"
        src.mkdir()
        for name, value in inputs.items():
            fw.create(src/name, value)
        moss.run(cli, fw.LAUNCHER, moss.FORWARD, src, dest, work)
        require(moss.contents(src,10) == set(inputs) and all(
            read(src/k,len(v)) == v for k,v in inputs.items()), "source changed")
        require(not dest.is_symlink() and moss.contents(dest,1) == {"SK_Nine.X7L"})
        data = read(dest/"SK_Nine.X7L", 2*moss.MIB)
    banks(data, zones, case != "no_loop")
    require(sha(data) == {"global_release":GLOBAL,"no_loop":CONTROL}.get(case,PIN),
            "unexpected legacy output")
    for mode in (0,1):
        with tempfile.TemporaryDirectory(dir=home) as t:
            work = Path(t)
            src, dest = work/"only", work/"out"
            src.mkdir()
            fw.create(src/"SK_Nine.X7L",data)
            moss.run(cli, fw.LAUNCHER, ("-s","ysfc","-d","sfz",f"-pYsfcSourceType={mode}"),
                     src, dest, work)
            require(not dest.is_symlink() and read(src/"SK_Nine.X7L",len(data)) == data)
            reverse(dest, zones, mode, case)
    return data, dict(input_sfz_sha256=sha(sfz), x7l_sha256=sha(data),
                      returned_mode="no_loop" if case=="no_loop" else "loop_continuous",
                      waveform_release_s=.7, performance_release_s=.349 if case=="global_release" else .7)


def qualify(home):
    require(sys.platform == "linux" and platform.machine() == "x86_64")
    identity = fw.private(home)
    cli = home/"pkg/opt/convertwithmoss/bin/ConvertWithMoss"
    moss.trusted(cli)
    require(fw.runtime_pin(home/"pkg") == fw.RUNTIME, "unverified runtime")
    target = home/ARTIFACT
    require(not os.path.lexists(target), "use a fresh private lab directory")
    files,zones,original = fixture()
    results = {}
    for case in CASES:
        data, results[case] = convert(home,cli,files,zones,case)
        if case == "continuous":
            clean = data
        if case in ("sustain","region_release"):
            require(data == clean, "loss observation changed")
    with tempfile.NamedTemporaryFile(dir=home) as tmp:
        tmp.write(clean)
        tmp.flush()
        os.fchmod(tmp.fileno(),0o400)
        os.fsync(tmp.fileno())
        require(fw.private(home) == identity)
        os.link(tmp.name,target)
    fw.sync(home)
    require(read(target,len(clean)) == clean)
    return dict(schema="sk-loop-probe/1", cases=results, original_sha256=original,
                sources={k:sha(v) for k,v in files.items() if k.endswith(".wav")},
                pcm_sha256=sha(zones[CENTER]), bytes=len(clean), artifact=ARTIFACT,
                playback_verified=False, sustain_supported=False, release_exact=False,
                scope="fixed continuous metadata and PCM only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("--run-synthetic", action="store_true", required=True)
    parser.parse_args()
    signal.signal(signal.SIGTERM,moss.interrupt)
    try:
        print(moss.canonical(qualify(Path(os.environ.get("SK_DIAGNOSTIC_HOME","")))).decode(),end="")
    except (ValueError,OSError,struct.error,subprocess.SubprocessError) as error:
        parser.error(str(error))
