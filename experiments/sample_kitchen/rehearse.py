# FILE: experiments/sample_kitchen/rehearse.py
"""Linux synthetic rehearsal only. Run as a single-threaded offline CLI."""
import argparse
import contextlib
import fcntl
import os
import secrets
import stat
import sys
import tempfile

import numpy as np

from . import layout_receipt as go, layout_session as layout

canonical, require, sha = layout.canonical, layout.require, layout.sha
SCHEMA = "sk-simulation/1"
PROFILES = ("nine", "pair")
SIGNALS = ("decay", "wrong-note", "silence", "reversed")
MAX_RECORDS = 1 + 2*9*layout.fh.ATTEMPTS
MAX_BYTES = go.audio.LIMIT + 16384


def configuration(profile):
    require(profile in PROFILES, "unknown exercise")
    config = layout.guide("88x12")
    if profile == "nine":
        config.update(roots=[48, 60, 72], strikes=[40, 80, 120], bits=16,
                      bands=[layout.band(21, 108, 1200)])
    else:
        config.update(roots=[24, 96], strikes=[80],
                      bands=[layout.band(21, 44, 24000), layout.band(45, 108, 3000)])
    return config


def generate(plan, slot, token, signal):
    """One separate original mathematical probe per attempt."""
    require(signal in SIGNALS, "unknown synthetic signal")
    rate, bits, frames = plan["rate"], plan["bits"], slot["frames"]
    sound = np.zeros((frames, 2))
    body = sound[rate//10:-rate//10]
    if signal != "silence":
        # Tiny deterministic attempt variation, not evidence of freshness.
        amplitude = slot["velocity"]/400 + int(sha(token.encode())[:6], 16)/2**32
        note = slot["root"] + (1 if signal == "wrong-note" else 0)
        i = np.arange(len(body))
        env = amplitude*np.exp(-3*i/len(body))
        env[:rate//50] *= np.arange(rate//50)/(rate//50)
        env[-rate//10:] *= np.arange(rate//10, 0, -1)/(rate//10)
        phase = 2*np.pi*440*2**((note-69)/12)*i/rate
        body[:, 0] = env*np.sin(phase)
        body[:, 1] = .70*env*np.sin(phase+.35)
    pcm = go.audio.encode(sound[:, ::-1] if signal == "reversed" else sound, bits)
    stride = bits//4
    return go.audio.HEADER.pack(b"RIFF", 36+len(pcm), b"WAVEfmt ", 16, 1, 2,
                                rate, rate*stride, stride, bits, b"data", len(pcm))+pcm


def filename(index):
    return f"sim-{index:03}.record"


def read(directory, index):
    fd = os.open(filename(index), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as stream:
        st = os.fstat(fd)
        require(stat.S_ISREG(st.st_mode) and st.st_uid == os.getuid() and st.st_nlink == 1
                and stat.S_IMODE(st.st_mode) == 0o400 and 0 < st.st_size <= MAX_BYTES,
                "unsafe simulation record")
        raw = stream.read(MAX_BYTES+1)
        now = os.stat(filename(index), dir_fd=directory, follow_symlinks=False)
        require(os.path.samestat(st, now) and now.st_ctime_ns == st.st_ctime_ns
                and len(raw) == st.st_size, "record changed")
        return raw


def append(directory, index, raw):
    """One atomic link publishes the entire envelope and original WAV together."""
    require(index < MAX_RECORDS and len(raw) <= MAX_BYTES, "record limit")
    fd = os.open(".", os.O_TMPFILE | os.O_RDWR, 0o600, dir_fd=directory)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fchmod(fd, 0o400)
        os.fsync(fd)
        os.link(f"/proc/self/fd/{fd}", filename(index), dst_dir_fd=directory,
                follow_symlinks=True)
        os.fsync(directory)
    require(read(directory, index) == raw, "check status before retrying")


class Replay:
    """Temporary shadow layout, never an existing operator session."""
    def __init__(self, initial):
        meta = layout.parse(initial)
        layout.r.fields(meta, "schema profile nonce")
        require(meta["schema"] == SCHEMA and canonical(meta) == initial and
                type(meta["nonce"]) is str and len(meta["nonce"]) == 32 and
                all(c in "0123456789abcdef" for c in meta["nonce"]), "invalid start")
        config = configuration(meta["profile"])
        self.plan = layout.manifest(config)
        self.head = self.identity = sha(initial)
        self.pending = None
        self.profile = meta["profile"]
        first = dict(config=config, nonce=meta["nonce"], plan_id=self.plan["plan_id"])
        with open(layout.name(0), "xb") as f:
            f.write(canonical(dict(first, checksum=sha(canonical(first)))))
            os.fchmod(f.fileno(), 0o400)
        self.state = layout.session("status")

    def step(self, event):
        self.state = layout.session(event, self.state["revision"], self.state["token"])

    def record(self, action, signal=None, receipt_sha256=None):
        require(self.state["current"] and not self.state["retry_exhausted"], "closed rehearsal")
        event = dict(schema=SCHEMA, previous=self.head, action=action)
        data = b""
        if action == "stage":
            require(self.pending is None and receipt_sha256 is None, "already staged or unexpected receipt")
            if self.state["current"]["status"] == "failed":
                self.step("retry")
            self.step("start")
            state = self.state
            slot = state["slot"]
            data = generate(self.plan, slot, state["token"], signal)
            raw = go.receipt(data, authorized=True, plan_id=state["plan_id"],
                             revision=state["revision"], token=state["token"],
                             root=slot["root"], velocity=slot["velocity"], wav_sha256=sha(data))
            receipt = layout.parse(raw)
            require(raw == canonical(receipt), "noncanonical receipt")
            self.pending = dict(signal=signal, wav_sha256=sha(data), receipt_sha256=sha(raw),
                                status=receipt["report"]["status"], reasons=receipt["report"]["reasons"])
            event.update(**self.pending, receipt=receipt)
        else:
            require(action in ("simulate-accept", "simulate-reject") and signal is None
                    and self.pending and self.pending["receipt_sha256"] == receipt_sha256,
                    "explicit simulation decision and current receipt required")
            accept = action == "simulate-accept"
            require(not accept or (self.pending["signal"] == "decay" and
                    self.pending["status"] == "diagnostic_match"), "failed diagnostic cannot advance")
            event.update(receipt_sha256=receipt_sha256, token=self.state["token"],
                         wav_sha256=self.pending["wav_sha256"])
            self.step("mock-pass" if accept else "fail")
            self.pending = None
        raw = canonical(event)+data
        self.head = sha(raw)
        return raw

    def summary(self):
        current = self.state["current"]
        if self.pending:
            current = dict(current, status="awaiting_simulation_decision")
        return dict(schema=SCHEMA, simulation_only=True, session=self.identity,
                    profile=self.profile, head=self.head, plan_id=self.plan["plan_id"],
                    current=current, review=self.pending,
                    simulated_accepted=self.state["mock_passed"], remaining=self.state["remaining"],
                    exhausted=self.state["retry_exhausted"], capture_authorized=False,
                    assignment_authorized=False, export_authorized=False, midi_authorized=False,
                    physical_provenance=False, captured=False, audio_validated=False)


def run(action, *, head=None, profile=None, signal=None, receipt_sha256=None):
    require(action in ("init", "status", "stage", "simulate-accept", "simulate-reject"),
            "unknown action")
    require((action == "init") == (profile is not None) and
            (action == "stage") == (signal is not None) and
            action.startswith("simulate-") == (receipt_sha256 is not None) and
            (head is None) == (action in ("init", "status")), "invalid arguments")
    directory = os.open(".", os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        st = os.fstat(directory)
        require(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o700, "private directory required")
        names = set()
        with os.scandir(".") as entries:
            for entry in entries:
                require(len(names) < MAX_RECORDS, "too many records")
                names.add(entry.name)
        n = len(names)
        require(names == {filename(i) for i in range(n)}, "unexpected entry or gap")
        require((n == 0) == (action == "init"), "expected separate initialized simulation directory")
        if not n:
            configuration(profile)
            initial = canonical(dict(schema=SCHEMA, profile=profile, nonce=secrets.token_hex(16)))
        else:
            initial = read(directory, 0)
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
            replay = Replay(initial)
            if not n:
                append(directory, 0, initial)
            for i in range(1, n):
                raw = read(directory, i)
                line = layout.parse(raw.split(b"\n", 1)[0])
                require(type(line) is dict, "invalid record")
                rebuilt = replay.record(line.get("action"), line.get("signal"),
                                        None if line.get("action") == "stage" else line.get("receipt_sha256"))
                require(raw == rebuilt, "changed WAV, receipt or history")
            if action not in ("init", "status"):
                require(head == replay.head, "stale session head")
                append(directory, n, replay.record(action, signal, receipt_sha256))
            return replay.summary()
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("action", choices=["init", "status", "stage", "simulate-accept", "simulate-reject"])
    parser.add_argument("--profile", choices=PROFILES)
    parser.add_argument("--head")
    parser.add_argument("--signal", choices=SIGNALS)
    parser.add_argument("--receipt-sha256")
    try:
        sys.stdout.buffer.write(canonical(run(**vars(parser.parse_args()))))
    except (ValueError, OSError, RecursionError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
