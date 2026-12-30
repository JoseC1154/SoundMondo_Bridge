# FILE: experiments/df_host/verify.py
"""Build a private pair from the pinned header archive. No SDK build scripts."""
import array
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import wave

HERE = Path(__file__).resolve().parent
REV = "4f547e8e102b47de4a8b8aaf343c73b700786372"
SHA = "ee70777eebb8450fc04fae2a6dd452f723d12bfb8222af443b8c1f8a9259089a"
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sdk(archive, root):
    import io
    require(archive.stat().st_size < 4_000_000, "SDK size")
    raw = archive.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SHA, "SDK hash")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t:
        for item in t:
            if not item.isfile() or not item.name.endswith((".h", "/LICENSE.txt")):
                continue
            rel = Path(item.name).relative_to("vst3_pluginterfaces-" + REV)
            require(".." not in rel.parts, "SDK path")
            dst = root / "pluginterfaces" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(t.extractfile(item).read())


def build(root, mode):
    bundle = root / "DFSine.vst3/Contents/x86_64-linux"
    bundle.mkdir(parents=True)
    module = bundle / "DFSine.so"
    host = root / "host"
    flags = ["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-O2", "-I", root]

    if mode == ["--restricted"]:
        flags += ["-DDF_RESTRICTED"]
    if mode == ["--sanitize"]:
        # Cloud ptrace restrictions preclude LeakSanitizer's end-of-process scan.
        ENV["ASAN_OPTIONS"] = "detect_leaks=0"
        flags += ["-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                  "-fno-omit-frame-pointer", "-no-pie"]

    def compile_unit(src, args):
        subprocess.run([*flags, HERE / src, *args], cwd=root, env=ENV, check=True, timeout=60)

    compile_unit("instrument.cpp", ["-shared", "-fPIC", "-Wl,-z,defs", "-o", module])
    blob = module.read_bytes()
    (root / "pin.hpp").write_text(
        "constexpr char pinnedPath[]=" + json.dumps(str(module)) +
        ";\nconstexpr unsigned char pinnedBytes[]={" + ",".join(map(str, blob)) + "};\n")
    compile_unit("host.cpp", ["-ldl", "-o", host])
    return host, module


def verify_wave(root, label, pcm, expected):
    x = array.array("f", pcm)
    require(len(x) == 96000 and x[::2] == x[1::2], "channel mismatch")
    require(all(math.isfinite(v) and abs(v) < 1 for v in x), "bad sample")
    path = root / (label + ".wav")
    with wave.open(str(path), "wb") as w:
        w.setparams((2, 2, 48000, 0, "NONE", ""))
        w.writeframes(array.array("h", (round(32767*v) for v in x)).tobytes())
    with wave.open(str(path)) as w:
        require(w.getparams()[:4] == (2, 2, 48000, 48000), "WAV geometry")
        mono = array.array("h", w.readframes(48000))[::2]
    require(not any(mono[:12000]) and not any(mono[36000:]), "note boundaries")
    held = mono[12000:36000]
    crossings = [i for i in range(1,len(held)) if held[i-1] <= 0 < held[i]]
    hz = 48000*(len(crossings)-1)/(crossings[-1]-crossings[0])
    peak = max(map(abs, held))/32767
    rms = math.sqrt(sum(v*v for v in held)/len(held))/32767
    require(len(crossings) == 220 and abs(hz-440) < .03, "pitch")
    require(abs(peak-expected) < .00002 and abs(rms-expected/math.sqrt(2)) < .00002, "level")
    print(label, f"{hz:.4f} Hz peak={peak:.6f} RMS={rms:.6f} dBFS={20*math.log10(rms):.4f}",
          "wav", hashlib.sha256(path.read_bytes()).hexdigest())
    return rms


def exercise(root, host, module):
    job = "df-sine-v1"

    def invoke(*args, reject=False):
        result = subprocess.run([host, *args], env=ENV, cwd=root, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=5)
        if reject:
            require(result.returncode == 1 and not result.stdout and result.stderr == b"DF rejected\n",
                    "unexpected rejection behavior")
        else:
            require(result.returncode == 0 and len(result.stdout) == 3*384000 and not result.stderr,
                    "host lifecycle failed")
        return result.stdout

    for args in [(), (module,), (module, ""), (module, "df-sine-v2"), (module, job, "extra"),
                 (module, "440"), (module, job+"\n"), (root/"wrong.so", job)]:
        invoke(*args, reject=True)
    other = root / "copy.so"
    blob = module.read_bytes()
    other.write_bytes(blob)
    invoke(other, job, reject=True)
    module.unlink()
    module.symlink_to(other)
    invoke(module, job, reject=True)
    module.unlink()
    module.write_bytes(blob[:-1])
    invoke(module, job, reject=True)
    module.write_bytes(blob[:-1]+bytes([blob[-1]^1]))
    invoke(module, job, reject=True)
    module.write_bytes(blob)
    print("12 negative jobs rejected, zero PCM")
    data = invoke(module, job)
    require(data == invoke(module, job), "cross-process replay differs")
    a, b, restored = (data[i:i+384000] for i in range(0,len(data),384000))
    require(a == restored and a != b, "restore mismatch")
    require(all(y == x/2 for x,y in zip(array.array("f",a),array.array("f",b))), "parameter response")
    levels = [verify_wave(root,*args) for args in
              [("baseline",a,.5),("changed",b,.25),("restored",restored,.5)]]
    print(f"delta={20*math.log10(levels[1]/levels[0]):.4f} dB, exact float restore and process replay")


if __name__ == "__main__":
    mode = sys.argv[2:]
    require(len(sys.argv)>=2 and mode in ([], ["--sanitize"], ["--restricted"])
            and sys.platform=="linux" and os.uname().machine=="x86_64",
            "usage on Linux x86_64: python3 verify.py pinned.tar.gz")
    with tempfile.TemporaryDirectory(prefix="df-") as tmp:
        root = Path(tmp).resolve()
        sdk(Path(sys.argv[1]), root)
        exercise(root, *build(root, mode))
