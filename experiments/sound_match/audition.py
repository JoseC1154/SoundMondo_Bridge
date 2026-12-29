# FILE: experiments/sound_match/audition.py
# SoundMondo Bridge | Studio One operator kit | source signature: smbridge-audition-v1
"""Prepare a private single-note AF job or check three operator exports."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import stat
import struct

if __package__:
    from . import daw_handoff as af
    from .gain import require
    from .repeat_precision import advise
else:
    import daw_handoff as af
    from gain import require
    from repeat_precision import advise

NOTE = "test-note.mid"
STANDARD = "receipt.json"
STUDIO = "receipt-studio-one-383998.json"
EVIDENCE = "operator-attested"


def sequence():
    # Format 0, 480 ticks/quarter. 120 bpm, 4/4. Only channel 1 note 60.
    track = bytes.fromhex(
        "00 ff 51 03 07 a1 20 "
        "00 ff 58 04 04 02 18 08 "
        "8f 00 90 3c 50 "  # +1920 ticks
        "87 40 80 3c 00 "  # +960
        "a5 40 ff 2f 00"   # +4800
    )
    return struct.pack(">4sIHHH4sI", b"MThd", 6, 0, 1, 480, b"MTrk", len(track)) + track


_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@contextmanager
def _parent(path):
    require(path.anchor == "/" and path.name and ".." not in path.parts,
            "absolute paths without traversal required")
    fd = os.open("/", _DIR)
    try:
        for component in path.parent.parts[1:]:
            child = os.open(component, _DIR, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            require(info.st_uid in (0, os.geteuid()) and
                    (not info.st_mode & 0o022 or info.st_mode & stat.S_ISVTX),
                    "untrusted ancestor")
        yield fd
    finally:
        os.close(fd)


def _private(info, mode):
    require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == mode,
            "private owner and mode required")


def _entry(fd, name):
    try:
        return os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None


def _identity(info):
    return info.st_dev, info.st_ino, info.st_ctime_ns


def _file(fd, name):
    info = _entry(fd, name)
    require(info and stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe file")
    _private(info, 0o600)
    return _identity(info)


def _write(fd, name, data):
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(name, flags, 0o600, dir_fd=fd), "w+b") as stream:
        require(stream.write(data) == len(data), "short write")
        stream.flush()
        os.fsync(stream.fileno())
        stream.seek(0)
        state = _identity(os.fstat(stream.fileno()))
        require(stream.read(len(data)+1) == data and _file(fd, name) == state,
                "output changed")
        return state


def _sources(a, b):
    states = []
    for path in (a, b):
        with _parent(path) as parent:
            info = _entry(parent, path.name)
            require(info and stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe source")
            states.append(_identity(info))
    return states


@contextmanager
def _job(directory, create=False):
    with _parent(directory) as parent:
        _private(os.fstat(parent), 0o700)
        if create:
            os.mkdir(directory.name, mode=0o700, dir_fd=parent)
        expected = _entry(parent, directory.name)
        require(expected and stat.S_ISDIR(expected.st_mode), "missing job")
        fd = os.open(directory.name, _DIR, dir_fd=parent)
        try:
            def check():
                with _parent(directory) as current:
                    _private(os.fstat(current), 0o700)
                    _private(os.fstat(fd), 0o700)
                    named = _entry(current, directory.name)
                    require(os.path.samestat(os.fstat(current), os.fstat(parent)) and named
                            and os.path.samestat(named, os.fstat(fd))
                            and os.path.samestat(expected, named), "job moved")

            check()
            if create:
                with os.scandir(fd) as items:
                    require(next(items, None) is None, "unexpected job contents")
            yield fd, check
            check()
        finally:
            os.close(fd)


def prepare(directory, a, b):
    sources = _sources(a, b)
    plan = af.plan(secrets.token_hex(16), a, b, EVIDENCE)
    raw = af.canonical(plan)
    with _job(directory, create=True) as (fd, check):
        note = _write(fd, NOTE, sequence())
        check()
        manifest = _write(fd, "plan.json", raw)
        require(_file(fd, NOTE) == note and _file(fd, "plan.json") == manifest
                and not _entry(fd, STANDARD) and not _entry(fd, STUDIO)
                and sources == _sources(a, b), "job changed during preparation")
    return dict(status="operator_render_required", plan_sha256=af.digest(raw),
                midi_sha256=af.digest(sequence()), prints=plan["prints"],
                instructions="Import test-note.mid at bar 1. Confirm 120 BPM, 4/4, note 60 "
                "velocity 80 at 2–3 s. Export bars 1 to 5 offline, 48 kHz stereo float32, "
                "no normalization, dither or extra tail. Print A twice independently, then B.",
                gain_authorized=False)


def finish(directory, a, b, token, studio):
    sources = _sources(a, b)
    name, other = (STUDIO, STANDARD) if studio else (STANDARD, STUDIO)
    with _job(directory) as (fd, check):
        plan = _file(fd, "plan.json")
        note = _file(fd, NOTE)
        require(af.snapshot(directory / NOTE, 256)[0] == sequence(), "sequence changed")
        existing = _file(fd, name) if _entry(fd, name) else None
        require(not _entry(fd, other), "conflicting receipt")
        initial = _identity(os.fstat(fd))
        report = af.measure(directory, a, b, token, EVIDENCE, studio=studio)
        require(report["analysis"]["bits"] == 32, "float32 prints required")
        encoded = af.canonical(report)
        check()
        require(initial == _identity(os.fstat(fd)) and sources == _sources(a, b),
                "job changed during measurement")
        receipt = existing or _write(fd, name, encoded)
        check()
        saved = _identity(os.fstat(fd))
        require(af.snapshot(directory / name, 65536)[0] == encoded, "receipt mismatch")
        if studio:
            precision = advise(directory, a, b, token)
            require(precision["receipt_sha256"] == af.digest(encoded), "receipt changed")
        else:
            require(af.canonical(af.measure(directory, a, b, token, EVIDENCE)) == encoded,
                    "remeasurement mismatch")
            precision = None
        require(saved == _identity(os.fstat(fd)) and not _entry(fd, other)
                and _file(fd, name) == receipt and _file(fd, NOTE) == note
                and _file(fd, "plan.json") == plan and sources == _sources(a, b),
                "job changed during verification")
    analysis = report["analysis"]
    return dict(status="remeasured_match", receipt=name, receipt_sha256=af.digest(encoded),
                plan_sha256=token, midi_sha256=af.digest(sequence()), evidence=EVIDENCE,
                repeat_quality=analysis["repeat_quality"], warnings=analysis["warnings"],
                B_minus_A=analysis["B_minus_A"], A2_minus_A=analysis["A2_minus_A"],
                precision=precision, authenticated=False, engine_verified=False,
                source_loaded_verified=False, fresh_capture_verified=False,
                event_timing_verified=False, audible_pass_verified=False, gain_authorized=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("prepare", "finish"))
    for name in ("directory", "baseline", "candidate"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--attest-manual-prints", action="store_true")
    parser.add_argument("--studio-one-383998", action="store_true")
    args = parser.parse_args()
    inputs = args.directory, args.baseline, args.candidate
    try:
        if args.action == "prepare":
            require(args.plan_sha256 is None and not args.attest_manual_prints
                    and not args.studio_one_383998, "invalid prepare flags")
            result = prepare(*inputs)
        else:
            require(args.attest_manual_prints and args.plan_sha256, "missing attestation or token")
            result = finish(*inputs, args.plan_sha256, args.studio_one_383998)
    except (ValueError, OSError, OverflowError, RecursionError):
        reason = ("Check absolute paths, distinct sources and a new job under a private 0700 parent." if args.action == "prepare"
                  else "Check private paths, attestation, plan digest, sources, MIDI file, three float32 WAVs, "
                       "frame mode and receipt. Do not use an unverified receipt.")
        print(json.dumps(dict(status="rejected", reason=reason, gain_authorized=False)))
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
