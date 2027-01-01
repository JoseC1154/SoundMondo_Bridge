# FILE: experiments/sample_kitchen/layout_session.py
"""Offline variable-layout rehearsal. No recording, device, audio or receipt input."""
import argparse
import fcntl
import json
import os
import secrets
import stat
import sys
import tempfile

if __package__:
    from . import auto_sampler as fh, capture_receipts, resources as r
else:
    import auto_sampler as fh
    import capture_receipts
    import resources as r

require, canonical, sha = fh.require, fh.proof.canonical, fh.proof.sha
SCHEMA = "sk-band-session/1"
LIMIT = 16384
MAX_EVENTS = 88*12*(3*fh.ATTEMPTS-1)
ACTIONS = ("start", "mock-pass", "fail", "cancel", "retry")
FIELDS = "low high roots strikes batch rate bits channels"
GUIDES = ("15x3", "30x6", "88x6", "88x12")


def band(low, high, ms, release_gap_ms=2000, setup_ms=0):
    return dict(low=low, high=high, record_ms=ms, release_gap_ms=release_gap_ms,
                setup_ms=setup_ms)


def guide(name):
    require(name in GUIDES, "unknown profile")
    p = r.template("88x12" if name == "88x6" else name)
    v = r.template("30x6") if name == "88x6" else p
    return dict(schema=SCHEMA, low=21, high=108, roots=[row[0] for row in p["keys"]],
                strikes=[row[0] for row in v["velocities"]], batch=90,
                rate=44100, bits=24, channels=2,
                bands=[band(21,44,24000), band(45,68,14000),
                       band(69,92,7000), band(93,108,3000)])


def adapt(layout):
    """Consume the input to sample_layout.plan, never its computed slots or progress."""
    r.fields(layout, FIELDS+" ms count")
    require(layout["count"] is None, "counts cannot initialize progress")
    config = dict(schema=SCHEMA, **{k:layout[k] for k in FIELDS.split()},
                  bands=[band(layout["low"], layout["high"], layout["ms"], 0, 500)])
    manifest(config)
    return config


def axis(values, lo, hi, cap):
    require(type(values) is list and 1 <= len(values) <= cap, "axis length")
    for value in values:
        r.integer(value, lo, hi)
    require(values == sorted(set(values)), "centers must increase")
    return r.bands(values, lo, hi)


def manifest(config):
    r.fields(config, FIELDS+" schema bands")
    require(config["schema"] == SCHEMA, "schema")
    low = r.integer(config["low"], 1, 127)
    high = r.integer(config["high"], low, 127)
    keys = axis(config["roots"], low, high, 88)
    velocities = axis(config["strikes"], 1, 127, 12)
    batch = r.integer(config["batch"], 1, 1056)
    bands = config["bands"]
    require(type(bands) is list and 1 <= len(bands) <= len(keys), "band count")
    require(config["bits"] in (16,24), "integer PCM16 or PCM24 required")
    fmt = {k:config[k] for k in ("rate","channels","bits")}
    takes, cursor, elapsed = [], low, 0
    for row in bands:
        r.fields(row, "low high record_ms release_gap_ms setup_ms")
        require(r.integer(row["low"], low, high) == cursor, "gap or overlap")
        end = r.integer(row["high"], cursor, high)
        roots = [k for k in keys if cursor <= k[0] <= end]
        require(roots, "each timing band needs a sampled root")
        duration = r.integer(row["record_ms"], 200, 30000)
        gap = r.integer(row["release_gap_ms"], 0, 30000)
        setup = r.integer(row["setup_ms"], 0, 30000)
        # Select timing by root. Preserve its full original key zone across band edges.
        p = r.template("one")
        p.update(**fmt, keys=roots, velocities=velocities, key_span=[roots[0][1],roots[-1][2]],
                 timing_ms=dict(pre=0, hold=duration, release=0, post=0, overhead=gap+setup))
        estimate = r.estimate(p)
        pcm = estimate["original_pcm_bytes"]//estimate["samples"]
        for root, left, right in roots:
            for strike, soft, loud in velocities:
                takes.append(dict(id=f"n{root:03}-v{strike:03}", root=root, velocity=strike,
                                  notes=[left,right], velocities=[soft,loud], group=len(takes)//batch+1,
                                  start_ms=elapsed, record_ms=duration, release_gap_ms=gap,
                                  setup_ms=setup, frames=estimate["frames_each"], pcm_bytes=pcm,
                                  wav_bytes=pcm+44+pcm%2))
                elapsed += duration+gap+setup
        cursor = end+1
    require(cursor == high+1, "incomplete timing coverage")
    total = lambda key: sum(t[key] for t in takes)
    wav = total("wav_bytes")
    return dict(schema=SCHEMA, plan_id=sha(canonical(config)), **fmt, takes=takes,
                summary=dict(count=len(takes), batches=takes[-1]["group"], frames=total("frames"),
                             raw_pcm_bytes=total("pcm_bytes"), plain_wav_bytes=wav,
                             record_ms=total("record_ms"), session_ms=elapsed,
                             release_gap_ms=total("release_gap_ms"), setup_ms=total("setup_ms"),
                             worst_wav_bytes=wav*fh.ATTEMPTS, worst_session_ms=elapsed*fh.ATTEMPTS,
                             attempts_each=fh.ATTEMPTS, hardware_memory_bytes=None,
                             separate_release_samples=False),
                rehearsal_only=True, capture_authorized=False, audio_validated=False,
                export_authorized=False, normalization=False)


def parse(raw):
    require(type(raw) is bytes and 0 < len(raw) <= LIMIT, "configuration up to 16 KiB")
    return json.loads(raw.decode("utf8"), object_pairs_hook=r.unique)


def name(index):
    return f"layout-{index:04}.json"


def append(directory, index, raw):
    require(len(raw) <= fh.LIMIT, "record too large")
    with tempfile.NamedTemporaryFile(dir=".") as tmp:
        tmp.write(raw)
        tmp.flush()
        os.fchmod(tmp.fileno(), 0o400)
        os.fsync(tmp.fileno())
        os.link(tmp.name, name(index))
    os.fsync(directory)
    require(capture_receipts.read(name(index)) == raw, "write verification failed")


class Progress:
    """Strict serial order allows rebuilding status with one active FH take."""
    def __init__(self, plan, initial):
        self.plan, self.index = plan, 0
        self.session = self.head = sha(initial)
        self.current = None
        self.spent_ms = 0
        self.advance()

    def advance(self):
        self.current = None
        if self.index < len(self.plan["takes"]):
            self.current = dict(id=self.plan["takes"][self.index]["id"], attempt=1,
                                status="pending", reason=None, evidence=None)

    def token(self):
        return fh.token(self.session, self.current) if self.current else None

    def event(self, action, token):
        require(self.current and action in (*ACTIONS, "interrupted")
                and token == self.token(), "invalid or stale attempt")
        state = dict(plan_id=self.session, takes=[self.current], events=[])
        fh.apply(state, action, token)
        if action == "start":
            take = self.plan["takes"][self.index]
            self.spent_ms += take["record_ms"]+take["release_gap_ms"]+take["setup_ms"]
        if action == "mock-pass":
            self.index += 1
            self.advance()
        event = dict(previous=self.head, action=action, token=token)
        self.head = sha(canonical(event))
        return canonical(dict(event, revision=self.head))

    def report(self):
        remaining = self.plan["takes"][self.index:]
        current = self.current
        exhausted = bool(current and current["attempt"] == fh.ATTEMPTS
                         and current["status"] in ("failed", "cancelled"))
        return dict(plan_id=self.plan["plan_id"], session_id=self.session, revision=self.head,
                    rehearsal_only=True, capture_authorized=False, audio_validated=False,
                    export_authorized=False, mock_passed=self.index, retry_exhausted=exhausted,
                    current=current, slot=remaining[0] if remaining else None,
                    token=self.token(), remaining=len(remaining),
                    one_pass_remaining_wav_bytes=sum(t["wav_bytes"] for t in remaining),
                    one_pass_remaining_ms=sum(t["record_ms"]+t["release_gap_ms"]+t["setup_ms"]
                                              for t in remaining),
                    started_attempt_budget_ms=self.spent_ms)


def session(action, revision=None, token=None, config=None):
    """Operate only in a dedicated, trusted, private current directory."""
    require(action in ("init","status","resume",*ACTIONS), "unknown action")
    require((config is not None) == (action == "init") and
            (token is not None) == (action in ACTIONS) and
            (revision is None) == (action in ("init","status")), "wrong arguments")
    directory = os.open(".", os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        info = os.fstat(directory)
        require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o700,
                "use a dedicated 0700 directory")
        names = set()
        with os.scandir(".") as entries:
            for entry in entries:
                require(len(names) <= MAX_EVENTS, "too many records")
                names.add(entry.name)
        require(names == {name(i) for i in range(len(names))}, "unexpected files or gap")
        if action == "init":
            require(not names, "session already exists")
            plan = manifest(config)
            initial = dict(config=config, plan_id=plan["plan_id"], nonce=secrets.token_hex(16))
            raw = canonical(dict(initial, checksum=sha(canonical(initial))))
            require(len(raw) <= LIMIT, "configuration too large")
            append(directory, 0, raw)
            return Progress(plan, raw).report()
        require(names, "missing session")
        raw = capture_receipts.read(name(0))
        first = parse(raw)
        r.fields(first, "config plan_id nonce checksum")
        initial = {k:v for k,v in first.items() if k != "checksum"}
        require(first["checksum"] == sha(canonical(initial)), "initial checksum")
        nonce = first["nonce"]
        plan = manifest(first["config"])
        require(type(nonce) is str and len(nonce)==32 and all(c in "0123456789abcdef" for c in nonce)
                and first["plan_id"] == plan["plan_id"] and canonical(first) == raw, "bad initial record")
        progress = Progress(plan, raw)
        limit = len(plan["takes"])*(3*fh.ATTEMPTS-1)
        require(len(names) <= limit+1, "too many events")
        for index in range(1, len(names)):
            data = capture_receipts.read(name(index))
            require(len(data) <= 512, "event too large")
            event = parse(data)
            r.fields(event, "action previous token revision")
            require(progress.event(event["action"], event["token"]) == data, "broken history")
        if action != "status":
            require(revision == progress.head, "stale revision")
            if action == "resume":
                if not progress.current or progress.current["status"] != "recording":
                    return progress.report()
                action, token = "interrupted", progress.token()
            append(directory, len(names), progress.event(action, token))
        return progress.report()
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    subs = parser.add_subparsers(required=True, dest="action")
    subs.add_parser("profile").add_argument("guide", choices=GUIDES)
    for action in ("adapt","plan","init","status","resume",*ACTIONS):
        p = subs.add_parser(action, allow_abbrev=False)
        if action in ("resume",*ACTIONS):
            p.add_argument("revision")
        if action in ACTIONS:
            p.add_argument("token")
    args = parser.parse_args()
    try:
        if args.action == "profile":
            result = guide(args.guide)
        elif args.action in ("plan","adapt","init"):
            config = parse(sys.stdin.buffer.read(LIMIT+1))
            if args.action == "plan":
                result = manifest(config)
            elif args.action == "adapt":
                result = adapt(config)
            else:
                result = session("init", config=config)
        else:
            result = session(args.action, getattr(args,"revision",None), getattr(args,"token",None))
        sys.stdout.buffer.write(canonical(result))
    except (ValueError, RecursionError, OverflowError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
