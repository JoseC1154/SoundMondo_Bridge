# FILE: experiments/sample_kitchen/local_map.py
"""Terminal-only portable map pilot. Never accepts a browser execution ticket."""
import argparse
import hashlib
import json
import shutil
import os
from pathlib import Path
import platform
import re
import secrets
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

from . import conversion_plan as plan, diagnostic_worker as fw, moss
from .moss import canonical, read, require, sha
from .named_loop import LABELS

APPROVAL = "I PERMIT ALL NINE AND THIS LOCAL RUNTIME ONCE "


def runtime(home):
    pkg = home / "pkg"
    cli = pkg / "opt/convertwithmoss/bin/ConvertWithMoss"
    moss.trusted(cli)
    require(sha(read(cli, 32*moss.MIB)) == fw.LAUNCHER and
            fw.runtime_pin(pkg) == fw.RUNTIME, "Unverified runtime")
    return pkg


def source(home, digest):
    path = home / "SK_Nine.zip"
    st = path.lstat()
    require(st.st_uid == os.getuid() and stat.S_ISREG(st.st_mode)
            and stat.S_IMODE(st.st_mode) == 0o400, "Need private read-only ZIP")
    raw = read(path, 24*moss.MIB)
    require(sha(raw) == digest, "Archive changed")
    return raw


def run(pkg, src, dst, args, name):
    """Fixed Linux sandbox. Refuse rather than fall back to unsandboxed execution."""
    dst.mkdir()
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session",
           "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "lib",
           "--symlink", "usr/lib64", "lib64", "--symlink", "usr/bin", "bin",
           "--ro-bind", "/etc", "/etc", "--dev", "/dev", "--proc", "/proc",
           "--tmpfs", "/tmp", "--ro-bind", pkg/"opt", "/opt",
           "--ro-bind", src, "/input", "--bind", dst, "/output", "--chdir", "/tmp",
           "--clearenv", "--setenv", "HOME", "/tmp",
           "--setenv", "JAVA_TOOL_OPTIONS", "-Duser.home=/tmp",
           "/opt/convertwithmoss/bin/ConvertWithMoss", *args, "/input", "/output"]
    log = dst.parent / "log"
    with log.open("xb") as stream:
        with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=stream,
                              stderr=subprocess.STDOUT, env={"PATH": "/usr/bin:/bin"},
                              preexec_fn=moss.limits, umask=0o077) as proc:
            try:
                require(proc.wait(timeout=60) == 0, "Sandbox or converter failed")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
    lines = read(log, 65536).rstrip().splitlines()
    require([x for x in lines if x.startswith(b"ConvertWithMoss")] ==
            [b"ConvertWithMoss 22.2.0"] and lines[-1] == b"Finished.")
    if args[-1] == "-pYsfcSourceType=1":
        require([x for x in lines if x.startswith(b"Analyzing Performance:")] ==
                [b"Analyzing Performance: " + name.encode()] and
                not any(b"does not contain performances" in x for x in lines))


def comparison_digest(data, name, zones, channels):
    moss.library(data, zones, channels)
    # Compare the entire output, ignoring only six evidenced label positions.
    # Never rewrite a library or replace strings inside PCM.
    h = hashlib.sha256()
    pos = 0
    require(int.from_bytes(data[108:112], "big") == (7815 if channels == 1 else 8391))
    for offset in LABELS:
        require(data[offset:offset+7] == name.encode(), "Unexpected internal name")
        h.update(memoryview(data)[pos:offset])
        h.update(moss.NAME.encode())
        pos = offset+7
    h.update(memoryview(data)[pos:])
    return h.hexdigest()


def _convert(home, folder, raw, channels, label, check):
    require(re.fullmatch(r"S[0-9A-F]{6}", label), "Invalid local label")
    files, zones = moss.validate(raw, channels)

    def invoke(inputs, args, name, inspect):
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            src, dst = Path(tmp)/"in", Path(tmp)/"out"
            src.mkdir()
            for key, data in inputs.items():
                fw.create(src/key, data)
            require(shutil.disk_usage(folder).free >= 192*moss.MIB, "Insufficient scratch space")
            pkg = runtime(home)
            check()
            run(pkg, src, dst, args, name)
            check()
            require(stat.S_ISDIR(dst.lstat().st_mode) and
                    moss.contents(src, len(inputs)) == set(inputs) and
                    all(read(src/key, len(data)) == data for key, data in inputs.items()))
            return inspect(dst)

    def forward(name):
        inputs = files.copy()
        inputs[name+".sfz"] = inputs.pop(moss.NAME+".sfz")
        args = tuple(name if arg == moss.NAME else arg for arg in moss.FORWARD)

        def extract(dst):
            require(moss.contents(dst, 1) == {name+".X7L"})
            return read(dst/(name+".X7L"), 32*moss.MIB)
        return invoke(inputs, args, name, extract)

    baseline = comparison_digest(forward(moss.NAME), moss.NAME, zones, channels)
    for _, _, known_zip, known_output in fw.PROFILES.values():
        if sha(raw) == known_zip:
            require(baseline == known_output, "Diagnostic reference differs")
    data = forward(label)
    require(comparison_digest(data, label, zones, channels) == baseline,
            "Unexpected differences beyond names")
    hashes = {}
    for mode, kind in enumerate(("waveform", "performance")):
        def inspect(dst):
            moss._reverse_named(dst, zones, mode, channels, label)
            return sha(read(dst/(label+".sfz"), 16384))
        hashes[kind] = invoke({"Unrelated.X7L": data},
                              ("-s", "ysfc", "-d", "sfz", f"-pYsfcSourceType={mode}"),
                              label, inspect)
    return data, baseline, hashes


def review(home, profile, digest, stdin):
    require(sys.platform == "linux" and platform.machine() == "x86_64" and
            os.getuid() != 0 and threading.active_count() == 1)
    root = fw.private(home)
    capability, channels, _, _ = fw.PROFILES[profile]
    runtime(home)
    raw = source(home, digest)
    preview = plan.Preview()
    job = preview.prepare(raw, fw.LOCAL, capability=capability)
    boot = time.clock_gettime_ns(time.CLOCK_BOOTTIME) + plan.TTL_NS
    label = "S" + secrets.token_hex(3).upper()
    folder = home / label
    folder.mkdir(mode=0o700)
    identity = fw.private(folder)
    target = folder / (label+".X7L")
    doc = canonical(dict(schema="sk-local-map/1", archive_sha256=digest,
                         plan_binding=job.binding, capability=capability,
                         launcher=fw.LAUNCHER, runtime=fw.RUNTIME, name=label,
                         destination=str(target), home_id=root, directory_id=identity,
                         expires_ns=job.expires_ns, boot_deadline_ns=boot,
                         policy=plan.POLICY, approval=APPROVAL.strip(),
                         roots=moss.ROOTS, strikes=moss.STRIKES,
                         slots=json.loads(moss.archive(raw)["SK_Nine.json"])["slots"]))
    ticket = sha(doc)
    fw.create(folder/"review.json", doc)
    fw.sync(home)
    print(doc.decode(), "Verify ZIP, rights, converter permission and unused name. Type exactly:",
          APPROVAL + ticket, sep="\n", flush=True)
    line = stdin.readline(len(APPROVAL)+66)

    def deadline():
        require(time.monotonic_ns() < job.expires_ns and
                time.clock_gettime_ns(time.CLOCK_BOOTTIME) < boot, "Expired")

    def directory():
        require(fw.private(home) == root and fw.private(folder) == identity)

    def check():
        directory()
        require(read(folder/"review.json", 16384) == doc and
                read(folder/"spent", 64) == ticket.encode() and
                not os.path.lexists(target) and not os.path.lexists(folder/"receipt.json"))
        require(source(home, digest) == raw)
        deadline()

    directory()
    fw.create(folder/"spent", ticket.encode())
    preview.approve(job.binding, consent=line == (APPROVAL+ticket+"\n").encode())
    check()
    preview.consume(job.binding, raw, fw.LOCAL, capability=capability)
    data, baseline, reverse = _convert(home, folder, raw, channels, label, check)
    runtime(home)
    receipt = dict(schema="sk-local-map-byte-check/1", ticket=ticket, archive_sha256=digest,
                   name=label, channels=channels, regions=9, blocks=9*channels,
                   bytes=len(data), sha256=sha(data), canonical_library_sha256=baseline,
                   reverse_sfz_sha256=reverse, playback_verified=False, install_authorized=False)
    with tempfile.NamedTemporaryFile(dir=folder) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fchmod(tmp.fileno(), 0o400)
        os.fsync(tmp.fileno())
        check()
        os.link(tmp.name, target)
    fw.sync(folder)
    require(read(target, 32*moss.MIB) == data and source(home, digest) == raw)
    deadline()
    fw.create(folder/"receipt.json", canonical(receipt))
    deadline()
    return receipt


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("home", type=Path)
    parser.add_argument("profile", choices=tuple(fw.PROFILES))
    parser.add_argument("--archive-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, moss.interrupt)
    try:
        require(sys.stdin.isatty(), "Interactive review required")
        receipt = review(args.home, args.profile, args.archive_sha256, sys.stdin.buffer)
        print(canonical(receipt).decode())
        return 0
    except KeyboardInterrupt:
        return 130
    except FileNotFoundError:
        print("Missing private kit, source, sandbox or conversion output. Discard this attempt.",
              file=sys.stderr)
        return 1
    except (ValueError, OSError, subprocess.SubprocessError, moss.struct.error,
            moss.wave.Error, EOFError, RecursionError, OverflowError):
        print("Stopped. Check private folder. Never use interrupted results. Start a new review.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
