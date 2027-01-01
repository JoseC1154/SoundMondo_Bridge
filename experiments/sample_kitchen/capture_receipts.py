# FILE: experiments/sample_kitchen/capture_receipts.py
"""Offline diagnostic imports. Dedicated private FH session directory only."""
import argparse
import fcntl
import json
import os
import re
import stat
import sys
import tempfile

if __package__:
    from . import auto_sampler as fh, capture_validation as pcm, proof
else:
    import auto_sampler as fh
    import capture_validation as pcm
    import proof

require = proof.require
canonical = proof.canonical
SCHEMA = "sk-import/1"


def filename(number):
    return f"import-{number:02}.json"


def read(name):
    info = os.lstat(name)
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o400 and info.st_nlink == 1
            and 0 < info.st_size <= fh.LIMIT, "unsafe record")
    data = proof.read(name)
    after = os.lstat(name)
    require(os.path.samestat(info, after) and info.st_ctime_ns == after.st_ctime_ns,
            "changed record")
    return data


def inventory():
    allowed = {fh.filename(i) for i in range(fh.MAX_EVENTS+1)}
    allowed.update(filename(i) for i in range(1, fh.MAX_EVENTS+1))
    files = set()
    with os.scandir(".") as entries:
        for entry in entries:
            require(entry.name in allowed, "unexpected file")
            files.add(entry.name)
    n = sum(s.startswith("auto-") for s in files)
    m = len(files)-n
    require(n and files == ({fh.filename(i) for i in range(n)} |
                            {filename(i+1) for i in range(m)}), "gap")
    return n, m


def slot(state, token):
    for i, take in enumerate(state["takes"]):
        if take["token"] == token:
            config = state["config"]
            return dict(take_id=take["id"], attempt=take["attempt"], token=token,
                        root=config["notes"][i//3], velocity=config["velocities"][i%3])
    raise ValueError("stale attempt")


def transition(state, head, action, token, report):
    binding = slot(state, token)
    if action == "submit":
        require(type(report) is dict and report.get("status") in
                ("pcm_pass", "rejected", "uncertain"), "missing result")
        config = state["config"]
        for k, v in dict(pcm.policy(), declared_root=binding["root"],
                         declared_velocity=binding["velocity"],
                         frames=state["summary"]["frames_each"],
                         **{k: config[k] for k in ("timing_ms", "rate", "bits", "channels")}).items():
            require(canonical(report.get(k)) == canonical(v), "inconsistent report")
        for k in ("wav_sha256", "pcm_sha256"):
            require(re.fullmatch("[0-9a-f]{64}", report[k]), "invalid digest")
        event = "mock-pass" if report["status"] == "pcm_pass" else "fail"
    else:
        require(action in ("start", "retry", "cancel") and report is None, "bad action")
        event = action
    after = json.loads(fh.step(event, canonical(state), token))
    record = dict(schema=SCHEMA, previous=head, action=action, binding=binding,
                  plan_id=state["plan_id"], profile=state["config"],
                  before=state["revision"], after=after["revision"], report=report,
                  imported_diagnostic_only=True, captured=False, export_ready=False)
    return after, record


def analyze(blob, state, binding, root, velocity, expected_sha256, authorized):
    require(authorized is True and type(blob) is bytes and len(blob) <= pcm.LIMIT
            and proof.sha(blob) == expected_sha256, "authorization or source mismatch")
    require(type(root) is int and type(velocity) is int and
            (root, velocity) == (binding["root"], binding["velocity"]), "wrong slot")
    c = state["config"]
    result = pcm.validate(blob, root=root, velocity=velocity, rate=c["rate"],
                          bits=c["bits"], channels=c["channels"], authorized=True)
    require(result.get("wav_sha256") == expected_sha256 and
            result.get("pcm_sha256") == proof.sha(blob[44:]), "incomplete analysis")
    return result


def publish(directory, name, raw):
    require(len(raw) <= fh.LIMIT, "oversize")
    with tempfile.NamedTemporaryFile(dir=".") as f:
        f.write(raw)
        f.flush()
        os.fchmod(f.fileno(), 0o400)
        os.fsync(f.fileno())
        os.link(f.name, name)
    os.fsync(directory)
    require(read(name) == raw, "receipt changed")


def process(action, *, head, token, blob=None, root=None, velocity=None,
            expected_sha256=None, authorized=False, recover=False):
    """Supply the last trusted head independently. Never discover it from imports."""
    require(action in ("submit", "verify", "start", "retry", "cancel"), "bad action")
    if action not in ("submit", "verify"):
        require(blob is root is velocity is expected_sha256 is None and authorized is False,
                "unexpected audio arguments")
    fd = os.open(".", os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = os.fstat(fd)
        require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
                "private directory required")
        n, m = inventory()
        require(type(recover) is bool and (not recover or (m > 0 and action != "verify")),
                "no final transition to recover")
        raw = read(fh.filename(n-1))
        state = json.loads(fh.step("status", raw))
        require(len(state["events"]) == n-1 and raw == canonical(state), "invalid head")
        fh.snapshot(state["config"], state["events"], fh.check_prefix)
        cfg = state["config"]
        for key in ("timing_ms", "notes", "velocities"):
            require(cfg[key] == fh.defaults()[key], "unsupported plan")
        # Do not mix earlier simulated completions with imported evidence.
        require(all(t["status"] != "validated" for t in state["takes"]), "mock history")
        current = state["revision"]
        seen = set()
        target = None
        for i in range(1, m+1-int(recover)):
            data = read(filename(i))
            saved = json.loads(data)
            require(type(saved) is dict and type(saved.get("binding")) is dict
                    and "token" in saved["binding"] and "action" in saved
                    and "report" in saved, "malformed receipt")
            report = saved["report"]
            state, rebuilt = transition(state, current, saved["action"],
                                        saved["binding"]["token"], report)
            require(data == canonical(rebuilt), "bad receipt chain")
            current = proof.sha(data)
            if report:
                require(report["pcm_sha256"] not in seen, "duplicate history")
                seen.add(report["pcm_sha256"])
                if rebuilt["binding"]["token"] == token:
                    target = rebuilt
        require(type(head) is str and head == current, "stale head")
        report = None
        if action in ("submit", "verify"):
            if action == "verify":
                require(target is not None, "no receipt")
                binding = target["binding"]
            else:
                binding = slot(state, token)
            report = analyze(blob, state, binding, root, velocity, expected_sha256, authorized)
            if action == "verify":
                require(canonical(report) == canonical(target["report"]), "changed evidence")
                return dict(head=current, verified_receipt=target, captured=False, export_ready=False)
            require(report["pcm_sha256"] not in seen, "duplicate PCM")
        after, record = transition(state, current, action, token, report)
        data = canonical(record)
        require(inventory() == (n, m), "directory changed")
        if recover:
            require(read(filename(m)) == data, "last transition differs")
        else:
            publish(fd, filename(m+1), data)
        return dict(head=proof.sha(data), record=record, rehearsal=after)
    finally:
        os.close(fd)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("action", choices=("start", "cancel", "retry", "submit", "verify"))
    p.add_argument("--head", required=True)
    p.add_argument("--token", required=True)
    p.add_argument("--recover", action="store_true")
    p.add_argument("--authorized", action="store_true")
    p.add_argument("--root", type=int)
    p.add_argument("--velocity", type=int)
    p.add_argument("--expected-sha256")
    args = p.parse_args()
    try:
        if args.action in ("submit", "verify"):
            require(args.authorized, "consent")
            args.blob = sys.stdin.buffer.read(pcm.LIMIT+1)
        result = process(**vars(args))
    except (ValueError, KeyError, TypeError, RecursionError, OSError, KeyboardInterrupt):
        p.error("invalid or stale input, read interrupted or save uncertain. Check history.")
    sys.stdout.buffer.write(canonical(result))
    record = result.get("record", result.get("verified_receipt"))
    return 1 if record["report"] and record["report"]["status"] != "pcm_pass" else 0


if __name__ == "__main__":
    sys.exit(main())
