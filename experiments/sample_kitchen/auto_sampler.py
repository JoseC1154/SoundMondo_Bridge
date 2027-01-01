# FILE: experiments/sample_kitchen/auto_sampler.py
"""Offline 3x3 rehearsal. One JSON snapshot in, one new snapshot out."""
import argparse
import json
import os
import stat
import sys
import tempfile

if __package__:
    from . import proof, resources
else:
    import proof
    import resources

require = proof.require
LIMIT = 32768
ATTEMPTS = 3
ACTIONS = ("start", "fail", "cancel", "retry", "mock-pass", "fixture")
MAX_EVENTS = 9*(3*ATTEMPTS-1)
SCHEMA = "sk-auto-rehearsal/1"


def defaults():
    base = resources.template("nine")
    return dict(notes=[r[0] for r in base["keys"]],
                velocities=[v[0] for v in base["velocities"]],
                **{k: base[k] for k in ("timing_ms", "rate", "channels", "bits")})


def plan(config):
    resources.fields(config, " ".join(defaults()))
    p = resources.template("nine")
    for field in ("notes", "velocities"):
        values = config[field]
        require(type(values) is list and len(values) == 3, "expected three centers")
        for value in values:
            resources.integer(value, 1, 127)
        require(sorted(set(values)) == values, "centers must increase")
    notes = config["notes"]
    p["key_span"] = [notes[0], notes[-1]]
    p["keys"] = resources.bands(notes, *p["key_span"])
    p["velocities"] = resources.bands(config["velocities"], 1, 127)
    p.update({k: config[k] for k in ("timing_ms", "rate", "channels", "bits")})
    e = resources.estimate(p)
    require(p["bits"] in (16, 24) and 200 <= e["capture_ms_each"] <= 30000,
            "expected PCM16/24 and 200..30000 ms per take")
    require(p["timing_ms"]["hold"] >= 200, "hold at least 200 ms")
    pcm = e["original_pcm_bytes"] // 9
    wav = pcm + 44 + pcm % 2
    session = e["requirements"]["session_ms"]
    return dict(keys=p["keys"], velocities=p["velocities"], frames_each=e["frames_each"],
                capture_ms_each=e["capture_ms_each"], session_ms=session,
                pcm_bytes=pcm*9, plain_wav_bytes=wav*9, max_attempts_each=ATTEMPTS,
                worst_session_ms=session*ATTEMPTS, worst_plain_wav_bytes=wav*9*ATTEMPTS,
                unknown_budgets=e["budget_or_mapping_stops"])


def token(plan_id, take):
    return f"{plan_id}-{take['id']}-a{take['attempt']}"


def apply(state, action, attempt):
    takes = state["takes"]
    target = next((t for t in takes if token(state["plan_id"], t) == attempt), None)
    require(target is not None, "unknown plan, slot or stale attempt")
    status = target["status"]
    if action == "start":
        require(status == "pending" and not any(t["status"] == "recording" for t in takes),
                "need pending slot and idle session")
        target["status"] = "recording"
    elif action == "retry":
        require(status in ("failed", "cancelled") and target["attempt"] < ATTEMPTS,
                "retry requires failure or cancellation and remaining budget")
        target.update(status="pending", attempt=target["attempt"]+1, reason=None)
    elif action == "cancel":
        require(status in ("pending", "recording"), "cannot cancel closed attempt")
        target.update(status="cancelled", reason="operator")
    else:
        require(status == "recording", "no matching active attempt")
        if action in ("fail", "interrupted"):
            target.update(status="failed", reason=action)
        elif action == "mock-pass":
            target.update(status="validated", evidence={"kind": "mock-only"})
        elif action == "fixture":
            require(state["config"] == defaults() and target["id"] == "n060-v080",
                    "proof fixture requires default middle slot")
            wav = proof.signal()
            require(proof.sha(wav) == proof.PIN, "fixture digest mismatch")
            target.update(status="validated", evidence=dict(
                kind="regenerated-synthetic-only", **proof.inspect(wav)))
        else:
            raise ValueError("unknown action")
    state["events"].append([action, attempt])


def freeze(state):
    for take in state["takes"]:
        take["token"] = token(state["plan_id"], take)
    return dict(state, revision=proof.sha(proof.canonical(state)))


def snapshot(config, events, check_prefix=None):
    require(type(events) is list and len(events) <= MAX_EVENTS, "history bound")
    summary = plan(config)
    plan_id = proof.sha(proof.canonical([SCHEMA, config]))
    takes = [dict(id=f"n{n:03}-v{v:03}", attempt=1, status="pending", reason=None,
                  evidence=None) for n in config["notes"] for v in config["velocities"]]
    state = dict(schema=SCHEMA, config=config, plan_id=plan_id, summary=summary,
                 takes=takes, events=[], rehearsal_only=True, audio_validated=False,
                 capture_authorized=False, export_authorized=False, normalization=False)
    for event in events:
        if check_prefix:
            check_prefix(len(state["events"]), proof.canonical(freeze(state)))
        require(type(event) is list and len(event) == 2 and all(type(x) is str for x in event),
                "invalid event")
        apply(state, *event)
    return freeze(state)


def step(action, raw, attempt=None):
    require(type(raw) is bytes and len(raw) <= LIMIT, "maximum 32 KiB")
    require((action in ACTIONS and type(attempt) is str) or
            (action in ("init", "status", "resume") and attempt is None),
            "expected one attempt token for a take action only")
    data = json.loads(raw.decode("utf8"), object_pairs_hook=resources.unique)
    if action == "init":
        state = snapshot(data, [])
    else:
        require(type(data) is dict and "config" in data and "events" in data, "need checkpoint")
        state = snapshot(data["config"], data["events"])
        require(proof.canonical(state) == proof.canonical(data), "checkpoint inconsistent")
        if action == "resume":
            active = next((t for t in state["takes"] if t["status"] == "recording"), None)
            if active:
                action, attempt = "interrupted", active["token"]
        if attempt is not None:
            state = snapshot(state["config"], state["events"]+[[action, attempt]])
    out = proof.canonical(state)
    require(len(out) <= LIMIT, "checkpoint too large")
    return out


def filename(index):
    return f"auto-{index:02}.json"


def check_prefix(index, expected):
    name = filename(index)
    before = os.lstat(name)
    require(stat.S_ISREG(before.st_mode) and stat.S_IMODE(before.st_mode) == 0o400
            and before.st_uid == os.getuid() and before.st_nlink == 1
            and before.st_size == len(expected), "unsafe checkpoint")
    require(proof.read(name) == expected, "conflicting checkpoint")
    after = os.lstat(name)
    require(os.path.samestat(before, after) and before.st_ctime_ns == after.st_ctime_ns,
            "checkpoint changed")


def save(action, raw, attempt):
    # A directory lock serializes cooperating writers, including idle resumes.
    import fcntl
    directory = os.open(".", os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = os.fstat(directory)
        require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
                "use a private 0700 directory")
        out = step(action, raw, attempt)
        state = json.loads(out)
        index = len(state["events"])
        idle = action == "resume" and proof.canonical(json.loads(raw)) == out
        # No unrelated files, missing checkpoints or later revisions allowed.
        expected = {filename(i) for i in range(index + int(idle))}
        with os.scandir(".") as entries:
            for entry in entries:
                require(entry.name in expected, "unexpected checkpoint directory entry")
                expected.remove(entry.name)
        require(not expected, "incomplete checkpoint history")
        # Verify exact canonical bytes at each index in a single forward replay.
        snapshot(state["config"], state["events"], check_prefix)
        if not idle:
            with tempfile.NamedTemporaryFile(dir=".") as tmp:
                tmp.write(out)
                tmp.flush()
                os.fchmod(tmp.fileno(), 0o400)
                os.fsync(tmp.fileno())
                os.link(tmp.name, filename(index))
            os.fsync(directory)
        check_prefix(index, out)
        return out
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("init", "status", "resume", *ACTIONS))
    parser.add_argument("token", nargs="?")
    parser.add_argument("--save", action="store_true", help="append checkpoint in private cwd")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(LIMIT+1)
        if not raw and args.action == "init":
            raw = proof.canonical(defaults())
        if args.save:
            require(args.action != "status", "status is read only")
            out = save(args.action, raw, args.token)
        else:
            out = step(args.action, raw, args.token)
        sys.stdout.buffer.write(out)
    except (ValueError, RecursionError, OverflowError, OSError):
        parser.error("invalid configuration, checkpoint, token, transition or save destination")


if __name__ == "__main__":
    main()
