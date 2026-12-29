# FILE: experiments/sound_match/render_verify.py
# SoundMondo Bridge | synthetic receipt verifier | source signature: smbridge-verify-v2
"""Single-use verification against trusted local expectations, never a worker verdict."""
from hashlib import sha256
import json
import secrets
import threading
import time

if __package__:
    from .compare import decode, measure
    from .render_job import CHANGED, EXPECTED, PLAN, REVISION, STAGES, fixture
else:
    from compare import decode, measure
    from render_job import CHANGED, EXPECTED, PLAN, REVISION, STAGES, fixture

SIZE = 1536044
CAP = 16384
START = 44 + 4*120000
LABEL = "untrusted-synthetic-v2"


def protocol_snapshot():
    # Pin v2 independently of mutable legacy module globals, even at import.
    return dict(note=60, velocity=80, sustain_pedal=False, start_ms=2000,
                end_ms=3000, duration_ms=8000, rate=48000, channels=2)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def marker(identity, stage):
    return sha256(canonical([LABEL, identity, stage, REVISION, PLAN])).digest()


class Rejected(ValueError):
    pass


def require(ok):
    if not ok:
        raise Rejected("receipt_rejected")


class Challenge:
    """Parent-owned ticket. Only the public identity travels to the child."""
    def __init__(self, timeout_ms):
        require(type(timeout_ms) is int and 100 <= timeout_ms <= 10000)
        self.identity = (secrets.token_hex(16), secrets.token_hex(32), timeout_ms)
        self.deadline = time.monotonic() + timeout_ms/1000
        self._once = threading.Lock()

    def verify(self, raw, waves):
        require(self._once.acquire(blocking=False))
        require(time.monotonic() < self.deadline)
        require(type(raw) is bytes and 0 < len(raw) <= CAP)
        require(type(waves) is tuple and len(waves) == len(STAGES))
        expected = []
        for stage, data in zip(STAGES, waves, strict=True):
            require(type(data) is bytes and len(data) == SIZE)
            changed = stage == "changed"
            base = fixture(changed)
            require(sha256(base).hexdigest() == EXPECTED[changed])
            # Recover the exact pinned fixture by undoing only the challenge bits.
            recovered = bytearray(data)
            for i, byte in enumerate(marker(self.identity, stage)):
                for bit in range(8):
                    recovered[START+4*(8*i+bit)] ^= (byte >> bit) & 1
            require(recovered == base)
            x, bits, digest = decode(data)
            require(bits == 16)
            metrics, _ = measure(x)
            expected.append(dict(stage=stage, state=CHANGED if changed else REVISION,
                                 size=SIZE, wav=sha256(data).hexdigest(), pcm=digest,
                                 measurements=metrics))
        delta = expected[2]["measurements"]["sustain_dbfs"]-expected[0]["measurements"]["sustain_dbfs"]
        receipt = dict(identity=self.identity, evidence=LABEL, source=REVISION, plan=PLAN,
                       protocol=protocol_snapshot(), captures=expected, changed_db=delta,
                       restore="synthetic_match", authenticated=False, gain_authorized=False)
        # Exact canonical bytes reject duplicate keys, type coercions and extra claims.
        require(raw == canonical(receipt))
        require(time.monotonic() < self.deadline)
        return receipt
