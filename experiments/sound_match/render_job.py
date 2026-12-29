# FILE: experiments/sound_match/render_job.py
# SoundMondo Bridge | mock job contract | source signature: smbridge-job-v1
"""One local synthetic job. No plug-in, external paths or parameter writes."""
from dataclasses import dataclass
from hashlib import sha256
import io
import json
import re
import signal
import sys
import time
from threading import Event
from typing import Protocol
import wave

import numpy as np

if __package__:
    from .compare import F0, FRAMES, LIMIT, PROTOCOL, RATE, decode, measure
    from .gain import unique
else:
    from compare import F0, FRAMES, LIMIT, PROTOCOL, RATE, decode, measure
    from gain import unique

ADAPTER = "synthetic-v1"
PLAN = "single-60-v80-v1"
STAGES = ("baseline", "repeat", "changed", "restore")
SOURCE = b"AE/sine/1;C4;PCM16;stereo;attack=10ms;release=200ms;peak=8192;changed=4096"
REVISION = sha256(SOURCE).hexdigest()
EXAMPLE = dict(job="demo-001", adapter=ADAPTER, source_sha256=REVISION, plan=PLAN, timeout_ms=5000)


@dataclass(frozen=True)
class Request:
    job: str
    adapter: str
    source_sha256: str
    plan: str
    stage: str


@dataclass(frozen=True)
class Capture:
    request: Request
    state_sha256: str
    wav: bytes


class Adapter(Protocol):
    def poll(self, request: Request) -> Capture | None:
        """Bounded, idempotent step. Restore supersedes all outstanding work."""
        ...


def fixture(changed):
    t = np.arange(FRAMES)/RATE - 2
    env = np.clip(np.minimum(t/.01, (1.2-t)/.2), 0, 1)
    y = np.rint((4096 if changed else 8192)*env*np.sin(2*np.pi*F0*t))
    out = io.BytesIO()
    with wave.open(out, "wb") as stream:
        stream.setparams((2, 2, RATE, FRAMES, "NONE", "NONE"))
        stream.writeframes(np.repeat(y.astype("<i2"), 2).tobytes())
    return out.getvalue()


# Pin the reviewed deterministic WAVs separately from adapter output.
EXPECTED = {
    False: "f5a9f4443695ad0a353586852c5cf7475918a6a90e8d16552806141588de19e0",
    True: "8d0b160a8b6fd1c45f46ce7800800a08c552a418724ec9a5c05a4fac70f74fa4",
}
CHANGED = sha256(SOURCE + b"/half").hexdigest()


class Synthetic:
    def __init__(self):
        self.state = REVISION

    def poll(self, request):
        if request.stage == "restore":
            self.state = REVISION
        elif request.stage == "changed":
            self.state = CHANGED
        return Capture(request, self.state, fixture(self.state == CHANGED))


class Stop(Exception):
    pass


def validate(job):
    if (type(job) is not dict or set(job) != set(EXAMPLE)
            or type(job["job"]) is not str or not re.fullmatch("[a-z0-9-]{1,40}", job["job"])
            or any(job[k] != EXAMPLE[k] for k in ("plan", "source_sha256", "adapter"))
            or type(job["timeout_ms"]) is not int or not 100 <= job["timeout_ms"] <= 10000):
        raise Stop("invalid_job")


def inspect(request, capture):
    changed = request.stage == "changed"
    if (type(capture) is not Capture or capture.request != request
            or capture.state_sha256 != (CHANGED if changed else REVISION)):
        raise Stop("unexpected_capture")
    data = capture.wav
    if type(data) is not bytes or not 44 <= len(data) <= LIMIT:
        raise Stop("invalid_wav")
    try:
        x, bits, pcm_hash = decode(data)
        summary, _ = measure(x)
    except ValueError:
        raise Stop("invalid_audio") from None
    wav_hash = sha256(data).hexdigest()
    if bits != 16 or wav_hash != EXPECTED[changed]:
        raise Stop("unexpected_audio")
    return dict(stage=request.stage, declared_state=capture.state_sha256,
                wav_bytes=len(data), wav_sha256=wav_hash,
                pcm_sha256=pcm_hash, measurements=summary)


def run(job, cancel=None, clock=time.monotonic):
    receipt = dict(status="failed", evidence="synthetic-test", gain_authorized=False,
                   engine_verified=False, hardware_verified=False, authenticated=False,
                   restore="not_started", transitions=[], captures=[])
    cancel = Event() if cancel is None else cancel
    try:
        validate(job)
    except Stop as exc:
        return dict(receipt, error=str(exc))
    job = job.copy()
    receipt.update(job=job, protocol=PROTOCOL.copy())
    return _execute(job, receipt, Synthetic(), inspect, cancel, clock)


def _execute(job, receipt, backend: Adapter, verify, cancel, clock):
    deadline = clock()+job["timeout_ms"]/1000

    def checkpoint(end, cleanup=False):
        if not cleanup and cancel.is_set():
            raise Stop("cancelled")
        if clock() >= end:
            raise Stop("timeout")

    def execute(stage, end):
        cleanup = stage == "restore"
        request = Request(job["job"], job["adapter"], job["source_sha256"], job["plan"], stage)
        receipt["transitions"].append(stage)
        while True:
            checkpoint(end, cleanup)
            response = backend.poll(request)
            checkpoint(end, cleanup)
            if response is not None:
                result = verify(request, response)
                checkpoint(end, cleanup)
                receipt["captures"].append(result)
                return
            time.sleep(.002)

    try:
        checkpoint(deadline)
        for stage in STAGES[:-1]:
            execute(stage, deadline)
    except Stop as exc:
        receipt["error"] = str(exc)
    except Exception:
        receipt["error"] = "adapter_failure"
    finally:
        if receipt["transitions"]:
            try:
                execute("restore", clock()+2)
                receipt["restore"] = "synthetic_match"
            except Exception:
                receipt["restore"] = "failed"
                receipt["error"] = "restore_failed"
    if "error" not in receipt:
        try:
            checkpoint(deadline)
        except Stop as exc:
            receipt["error"] = str(exc)
    if "error" not in receipt:
        levels = [r["measurements"]["sustain_dbfs"] for r in receipt["captures"]]
        receipt.update(status="synthetic_complete", changed_minus_baseline_db=levels[2]-levels[0])
    else:
        receipt["captures"] = []
    return receipt


def main():
    try:
        raw = sys.stdin.buffer.read(2049)
        job = json.loads(raw.decode("utf8"), object_pairs_hook=unique) if len(raw) <= 2048 else None
    except (ValueError, RecursionError):
        job = None
    cancel = Event()
    previous = signal.signal(signal.SIGINT, lambda *_: cancel.set())
    try:
        result = run(job, cancel)
    finally:
        signal.signal(signal.SIGINT, previous)
    print(json.dumps(result, allow_nan=False, indent=2))
    return int(result["status"] != "synthetic_complete")


if __name__ == "__main__":
    raise SystemExit(main())
