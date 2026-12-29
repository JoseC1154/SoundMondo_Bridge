# FILE: experiments/sound_match/daw_handoff.py
# SoundMondo Bridge | manual print handoff | source signature: smbridge-daw-v1
"""Local A/A2/B instructions and reproducible measurements. No host or MIDI."""
import argparse
from hashlib import sha256
import io
from itertools import combinations
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys

import numpy as np

if __package__:
    from .compare import LIMIT, compare, compare_studio_one, decode, decode_studio_one
    from .gain import require, unique
    from .render_verify import canonical, protocol_snapshot
else:
    from compare import LIMIT, compare, compare_studio_one, decode, decode_studio_one
    from gain import require, unique
    from render_verify import canonical, protocol_snapshot

ORDER = ("A", "A2", "B")
SOURCE_LIMIT = 8_000_000


def digest(data):
    return sha256(data).hexdigest()


def snapshot(path, limit):
    """Read one bounded regular file once. Work only in trusted private directories."""
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit, "invalid file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(os.path.samestat(before, info) and info.st_nlink == 1, "unexpected link")
        data = stream.read(limit + 1)
        after = os.fstat(fd)
    require(len(data) == before.st_size == after.st_size and
            before.st_ctime_ns == after.st_ctime_ns, "file changed")
    return data, info


class Print:
    """Path interface for compare() over the same bytes used for the receipt."""
    def __init__(self, path):
        self.raw, self.info = snapshot(path, LIMIT)

    def lstat(self):
        return self.info

    def open(self, mode):
        require(mode == "rb", "read only")
        return io.BytesIO(self.raw)


def plan(job, baseline, candidate, evidence):
    require(type(job) is str and re.fullmatch("[0-9a-f]{32}", job), "invalid job")
    require(evidence in ("synthetic-test", "operator-attested"), "invalid evidence")
    a, b = (digest(snapshot(path, SOURCE_LIMIT)[0]) for path in (baseline, candidate))
    return hashed_plan(job, a, b, evidence)


def hashed_plan(job, a, b, evidence):
    require(a != b, "identical source bytes")
    return dict(schema="daw-plan/1", job=job, required_evidence=evidence,
                protocol=protocol_snapshot(), channel=1, bpm=120, meter="4/4",
                normalization=False, dither=False, offline=True,
                prints=[dict(role=role, file=f"{job}-{role}.wav",
                             source_sha256=b if role == "B" else a) for role in ORDER])


def measure(directory, baseline, candidate, token, evidence, *, studio=False):
    require(stat.S_ISDIR(directory.lstat().st_mode), "invalid directory")
    raw, _ = snapshot(directory / "plan.json", 4096)
    require(digest(raw) == token, "wrong plan digest")
    obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
    require(type(obj) is dict, "invalid plan")
    expected = plan(obj.get("job"), baseline, candidate, evidence)
    require(raw == canonical(expected), "plan, declaration or sources changed")
    prints = {row["role"]: Print(directory / row["file"]) for row in expected["prints"]}
    return analyze_prints(expected, prints, token, evidence, studio)


def analyze_prints(expected, prints, token, evidence, studio):
    analyze = compare_studio_one if studio else compare
    decoder = decode_studio_one if studio else decode
    result = analyze([prints[k] for k in ("A", "B", "A2")], evidence)
    require(result["status"] == "comparable", "audio rejected")
    require(canonical(result["assumed_protocol"]) == canonical(expected["protocol"]),
            "protocol mismatch")
    result["assumed_protocol"] = protocol_snapshot()
    passes = result["passes"]
    require(len({row["pcm_sha256"] for row in passes.values()}) == 3,
            "identical PCM, independence unresolved")
    # Numeric equality treats +0 and -0 alike without changing either byte digest.
    samples = [decoder(prints[role].raw)[0] for role in ORDER]
    require(not any(np.array_equal(x, y) for x, y in combinations(samples, 2)),
            "identical decoded samples, independence unresolved")
    for row in expected["prints"]:
        role = row["role"]
        wav_hash = digest(prints[role].raw)
        require(all(wav_hash != p["source_sha256"] for p in expected["prints"]),
                "source reused as audio")
        passes[role].update(wav_sha256=wav_hash, source_sha256=row["source_sha256"])
    schema = "daw-studio-one-receipt/1" if studio else "daw-receipt/1"
    return dict(schema=schema, status="measured_only", plan=expected,
                plan_sha256=token, analysis=result, authenticated=False,
                source_loaded_verified=False, event_timing_verified=False,
                fresh_capture_verified=False, gain_authorized=False)


def exclusive(path, data):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
        f.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("prepare", "measure", "verify"))
    for name in ("directory", "baseline", "candidate"):
        parser.add_argument(name, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--synthetic", action="store_true")
    group.add_argument("--attest-manual-prints", action="store_true")
    group.add_argument("--operator-plan", action="store_true")
    parser.add_argument("--plan-sha256")
    parser.add_argument("--studio-one-383998", action="store_true", dest="studio",
                        help="qualify three operator-attested 383998-frame float32 exports")
    args = parser.parse_args()
    directory = args.directory
    step = "plan or inputs"
    try:
        evidence = "synthetic-test" if args.synthetic else "operator-attested"
        require(not args.studio or (args.attest_manual_prints and args.action != "prepare"),
                "Studio One qualification requires attested measurement or verification")
        if args.action == "prepare":
            require(args.plan_sha256 is None and not args.attest_manual_prints, "invalid options")
            obj = plan(secrets.token_hex(16), args.baseline, args.candidate, evidence)
            raw = canonical(obj)
            step = "new private directory required"
            directory.mkdir(mode=0o700)
            exclusive(directory / "plan.json", raw)
            output = dict(status="planned", plan=obj, plan_sha256=digest(raw))
        else:
            require(not args.operator_plan and args.plan_sha256, "missing digest or declaration")
            step = "check plan digest, sources, declaration and three independent WAVs"
            output = measure(directory, args.baseline, args.candidate, args.plan_sha256, evidence,
                             studio=args.studio)
            raw = canonical(output)
            path = directory / ("receipt-studio-one-383998.json" if args.studio else "receipt.json")
            if args.action == "measure":
                step = "cannot create a new receipt"
                exclusive(path, raw)
            else:
                step = "receipt missing or does not match remeasurement"
                require(snapshot(path, 65536)[0] == raw, "receipt mismatch")
                output = dict(status="remeasured_match", authenticated=False,
                              gain_authorized=False, receipt_sha256=digest(raw))
    except (ValueError, OSError, RecursionError, OverflowError):
        print(json.dumps(dict(status="rejected", reason=step, gain_authorized=False)))
        return 1
    print(json.dumps(output, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
