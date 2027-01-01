# FILE: experiments/sample_kitchen/conversion_plan.py
"""In-memory rehearsal only. No execution, transport, persistence or file release."""
from dataclasses import asdict, dataclass, replace
import itertools
import struct
from threading import Lock
from time import monotonic_ns

from . import moss


# Identity labels for two fictional placements. Capability must also be selected.
PROFILES = ("local-linux-preview", "remote-linux-preview")
CAPABILITY = "FD-v2/linux-amd64/ConvertWithMoss-22.2.0/44100-mono-PCM16"
STEREO = "FR/linux-amd64/ConvertWithMoss-22.2.0/44100-stereo-PCM16"
POLICY = "separate-private-X7L/no-overwrite/no-install"
TTL_NS = 120_000_000_000
_SEQUENCE = itertools.count(1)  # Correlation only, no identity across processes.


@dataclass(frozen=True, slots=True)
class Review:
    sequence: int
    expires_ns: int
    archive_sha256: str
    worker: str
    capability: str = CAPABILITY
    destination: str = POLICY
    requested_library: str = moss.NAME
    requested_performance: str = moss.NAME
    actual_library: None = None
    actual_performance: None = None
    warning: str = "Names may collide. Verify both inside the library before any install."

    @property
    def binding(self):
        return moss.sha(moss.canonical(asdict(self)))


def inspect(raw, *, capability=CAPABILITY):
    """Only the canonical FC archive profile. No claim about recorded pitch."""
    if type(raw) is not bytes or not 0 < len(raw) <= 24 * moss.MIB:
        raise ValueError("Expected a bounded nine-slot FC archive.")
    if type(capability) is not str or capability not in (CAPABILITY, STEREO):
        raise ValueError("Unknown conversion profile.")
    stereo = capability == STEREO
    try:
        moss.validate(raw, channels=2 if stereo else 1)
    except (ValueError, TypeError, struct.error, OverflowError, RecursionError) as exc:
        profile = "stereo (15 s, 18 distinct sides)" if stereo else "mono (30 s)"
        raise ValueError(f"Check nine original 44.1 kHz PCM16 files, {profile}, hashes and map.") from exc
    return moss.sha(raw)


class Preview:
    """One current job per session. Caller must replace/cancel on context changes."""

    def __init__(self):
        self._lock = Lock()
        self._state = "empty"
        self._review = None

    def _current(self):
        if self._state in ("review", "approved", "consumed"):
            if monotonic_ns() >= self._review.expires_ns:
                self._state = "expired"
        return self._state

    @property
    def state(self):
        with self._lock:
            return self._current()

    def prepare(self, raw, worker, *, capability=CAPABILITY):
        with self._lock:
            # Even a rejected replacement invalidates the old approval.
            self._state = "ineligible"
            self._review = None
            if type(worker) is not str or worker not in PROFILES:
                raise ValueError("Unknown preview profile.")
            digest = inspect(raw, capability=capability)
            self._review = Review(next(_SEQUENCE), monotonic_ns()+TTL_NS, digest, worker, capability)
            self._state = "review"
            return replace(self._review)

    def _check(self, state, binding):
        if self._current() != state:
            raise ValueError("Wrong stage, expired or already used.")
        if type(binding) is not str or binding != self._review.binding:
            self._state = "failed"
            raise ValueError("Review changed.")

    def approve(self, binding, *, consent, remote_audio=False):
        with self._lock:
            self._check("review", binding)
            remote = self._review.worker == PROFILES[1]
            if consent is not True or remote_audio is not remote:
                self._state = "cancelled"
                raise ValueError("Require per-job consent and separate consent only for remote audio.")
            self._state = "approved"

    def consume(self, binding, raw, worker, *, capability=CAPABILITY):
        """Simulate using the approval once. Nothing is dispatched."""
        with self._lock:
            self._check("approved", binding)
            self._state = "failed"
            if (type(worker) is not str or worker != self._review.worker or
                    type(capability) is not str or capability != self._review.capability or
                    inspect(raw, capability=capability) != self._review.archive_sha256):
                raise ValueError("Archive or worker changed.")
            if monotonic_ns() >= self._review.expires_ns:
                self._state = "expired"
                raise ValueError("Expired during validation.")
            self._state = "consumed"

    def compare_fixture(self, binding, payload):
        """Only an independently pinned test pair can reach byte agreement."""
        with self._lock:
            self._check("consumed", binding)
            self._state = "failed"
            archive, size, expected = {
                CAPABILITY: (moss.FC, 801795, moss.REFERENCE),
                STEREO: (moss.STEREO_ARCHIVE, 1596207, moss.STEREO_REFERENCE),
            }[self._review.capability]
            if (self._review.archive_sha256 != archive or type(payload) is not bytes
                    or len(payload) != size or moss.sha(payload) != expected):
                raise ValueError("No verified fixture pair or result differs.")
            if monotonic_ns() >= self._review.expires_ns:
                self._state = "expired"
                raise ValueError("Expired during comparison.")
            self._state = "fixture-bytes-only"

    def stop(self, binding, reason="cancelled"):
        with self._lock:
            state = self._current()
            if (state not in ("review", "approved", "consumed") or
                    type(reason) is not str or reason not in ("failed", "cancelled")):
                raise ValueError("Invalid stop or terminal state.")
            self._check(state, binding)
            self._state = reason
