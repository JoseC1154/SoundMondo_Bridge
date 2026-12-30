# FILE: experiments/sound_match/velvet_preflight.py
# SoundMondo Bridge | source signature: smbridge-cm-preflight-v1
"""Check a Designer download or remeasure a supervised job. Never start a host."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import struct

from . import audition as kit, daw_handoff as af, web_audition
from .gain import require, unique

PAIR = ("734b1c69295a5426253b004b317e5ba06ba30f6c0dd978d6c37a98c4edf44480",
        "74d972d0edad6570c4837b7a7cfe75e8384aea07d97e012fabe047e334f49d4e")
GUIDE = "bca43332a37f6c132fe45c74aaa528f400f6b7a4305a99e228aa5bf2d8611b3c"
MIDI = "ad86f2fcd134df90bc572a642f0ee8911f787758341b61a949f5e15df8af8980"


def inspect(directory, job, token=None, short=False):
    require(re.fullmatch("[0-9a-f]{32}", job) and (token is not None or not short), "job")
    plan = af.hashed_plan(job, *PAIR, kit.EVIDENCE)
    digest = af.digest(af.canonical(plan))
    require(token is None or token == digest, "changed plan")
    names = [p["file"] for p in plan["prints"]]
    with kit._job(directory) as (fd, check):
        initial = kit._identity(os.fstat(fd))
        seen = {}

        def read(name, limit):
            info = kit._entry(fd, name)
            require(info and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                    and info.st_uid == os.geteuid() and not info.st_mode & 0o022
                    and 0 < info.st_size <= limit, "unsafe input")
            seen[name] = kit._identity(info)
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as stream:
                require(kit._identity(os.fstat(stream.fileno())) == seen[name], "changed input")
                data = stream.read(limit + 1)
                require(len(data) == info.st_size, "short input")
                return data

        for role, pin in zip(("A", "B"), PAIR):
            data = read(role+".vstpreset", 14048)
            require(len(data) == 14048 and af.digest(data) == pin, "wrong preset")
        note = read(kit.NOTE, 256)
        require(note == kit.sequence() and af.digest(note) == MIDI, "wrong note")
        raw = read(job+"-plan.json", 8192)
        doc = json.loads(raw.decode(), object_pairs_hook=unique)
        require(type(doc) is dict and af.digest(af.canonical(doc.get("instructions"))) == GUIDE,
                "wrong instructions")
        expected = dict(plan=json.loads(af.canonical(plan)), plan_sha256=digest, instructions=doc["instructions"])
        require(raw == json.dumps(expected, indent=2).encode(), "changed Designer download")
        result = dict(status="files_only", plan_sha256=digest, midi_sha256=MIDI,
                      prints=plan["prints"])
        if token is not None:
            receipt = read(job+"-receipt.json", 65536)
            waves = [read(name, af.LIMIT) for name in names]
            header = bytes.fromhex("".join(PAIR)+job+digest)
            body = header + bytes([int(short), 2]) + struct.pack(">III", *map(len, waves))
            reply = json.loads(web_audition.process(body+b"".join(waves)))
            require(reply["receipt"].encode() == receipt, "receipt mismatch")
            result.update(status="measurement_reproduced", receipt_sha256=af.digest(receipt),
                          repeat_check=json.loads(receipt)["comparison"]["verdict"],
                          scope="operator-attested plan and repeat checks only")
        check()
        with os.scandir(fd) as entries:
            for entry in entries:
                require(entry.name in seen, "unexpected file")
        require(initial == kit._identity(os.fstat(fd)) and
                all(kit._identity(os.stat(n, dir_fd=fd, follow_symlinks=False)) == identity
                    for n, identity in seen.items()), "job changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("preflight", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("job")
    parser.add_argument("--plan-sha256")
    parser.add_argument("--studio-one-383998", action="store_true")
    args = parser.parse_args()
    status = dict(automatic_render_allowed=False, host_capability="unverified",
                  authenticated=False, playback_verified=False, restoration_verified=False,
                  gain_authorized=False)
    try:
        require((args.action == "verify") == (args.plan_sha256 is not None), "token")
        status.update(inspect(args.directory, args.job, args.plan_sha256, args.studio_one_383998))
    except (ValueError, OSError, OverflowError, RecursionError):
        print(json.dumps(dict(status, status="rejected")))
        return 1
    print(json.dumps(status, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
