# FILE: experiments/sample_kitchen/map_qualification.py
"""Private Linux lab only. CLI inputs are synthetic recipe numbers, never uploads."""
import argparse
from dataclasses import asdict
import io
import math
import os
from pathlib import Path
import platform
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
import zipfile

from . import conversion_plan as plan, diagnostic_worker as fw, moss
from .moss import require, sha, canonical


def tone(root, strike, channels, variant):
    """Isolated test signal. Common fixed scale, independent stereo phase and harmonics."""
    frequency = 440 * 2**((root-69)/12)
    frames = 22050 + (variant*7391 + root*97 + strike*31) % 44100
    level = (strike/120) * (0.34 + 0.02*(variant % 9))
    pcm = bytearray()
    for i in range(frames):
        phase = 2*math.pi*frequency*i/44100
        envelope = min(1, i/220, (frames-1-i)/440) * math.exp(-(variant % 4)*i/frames)
        for side in range(channels):
            partial = 2 + (variant + side) % 4
            value = math.sin(phase + side*0.2) + 0.21*math.sin(partial*phase)
            pcm.extend(struct.pack("<h", round(32767*level*envelope*value)))
    out = io.BytesIO()
    with wave.open(out, "wb") as stream:
        stream.setparams((channels, 2, 44100, 0, "NONE", ""))
        stream.writeframes(pcm)
    return out.getvalue(), round(frequency, 2)


def synthetic(channels, variant):
    require(type(channels) is int and channels in (1, 2))
    require(type(variant) is int and 0 <= variant <= 999)
    files, rows, lines = {}, [], []
    for v, lo, hi in reversed(moss.STRIKES):
        for r, a, b in moss.ROOTS:
            name = f"SK{r}v{v}.wav"
            wav, hz = tone(r, v, channels, variant)
            files[name] = wav
            rows.append(dict(root=r, velocity=v, notes=[a,b], velocities=[lo,hi],
                             name=name, sha256=sha(wav), bytes=len(wav), encoding="PCM16",
                             rate=44100, channels=channels, frames=(len(wav)-44)//(2*channels),
                             pitch_hint_hz=hz, rights="user-declared",
                             source="whole-selected-wav", processing_history=None))
            lines.append((r, v, f"<region> sample={name} pitch_keycenter={r} "
                          f"lokey={a} hikey={b} lovel={lo} hivel={hi}\n"))
    body = dict(schema="sk-session-map/1", abstract_only=True, library_files=[], slots=rows)
    files["SK_Nine.sfz"] = "".join(line for _, _, line in sorted(lines)).encode()
    files["SK_Nine.json"] = canonical(dict(body, metadata_sha256=sha(canonical(body))))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, data)
            info.external_attr = 0
    return out.getvalue()


def audit(payload, zones, channels, cli, parent):
    """Fresh reverse processes with only the artifact in the input directory."""
    moss.library(payload, zones, channels)
    for mode in (0, 1):
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            work = Path(tmp)
            src, dest = work / "only", work / "reverse"
            src.mkdir()
            lib = src / "SK_Nine.X7L"
            fw.create(lib, payload)
            moss.run(cli, fw.LAUNCHER, ("-s", "ysfc", "-d", "sfz",
                     f"-pYsfcSourceType={mode}"), src, dest, work)
            require(moss.read(lib, 32*moss.MIB) == payload)
            require(dest.is_dir() and not dest.is_symlink())
            moss.reverse(dest, zones, mode, channels)


class Qualification:
    """Trusted offline harness. Callers supply locally generated diagnostic maps only."""

    def __init__(self, home, raw, profile, *, synthetic_only):
        require(synthetic_only is True and sys.platform == "linux" and platform.machine() == "x86_64")
        require(type(profile) is str and profile in fw.PROFILES)
        self.home = Path(home)
        self.root_id = fw.private(self.home)
        self.cli = self.home / "pkg/opt/convertwithmoss/bin/ConvertWithMoss"
        self.runtime()
        self.capability, self.channels = fw.PROFILES[profile][:2]
        self.preview = plan.Preview()
        self.review = self.preview.prepare(raw, fw.LOCAL, capability=self.capability)
        self.deadline = time.clock_gettime_ns(time.CLOCK_BOOTTIME) + plan.TTL_NS
        self.folder = Path(tempfile.mkdtemp(prefix="qualification-", dir=self.home))
        self.folder_id = fw.private(self.folder)
        self.target = self.folder / "SK_Nine.X7L"
        self.source = self.folder / "SK_Nine.zip"
        fw.create(self.source, raw)
        self.document = self.describe()
        self.binding = sha(self.document)
        fw.create(self.folder / "review.json", self.document)
        fw.sync(self.home)

    def runtime(self):
        moss.trusted(self.cli)
        require(sha(moss.read(self.cli, 32*moss.MIB)) == fw.LAUNCHER and
                fw.runtime_pin(self.home / "pkg") == fw.RUNTIME, "Runtime mismatch")

    def describe(self):
        return canonical(dict(scope="synthetic-map-qualification/1", plan=asdict(self.review),
                              channels=self.channels, destination=str(self.target),
                              root=self.root_id, ticket=self.folder_id, launcher=str(self.cli),
                              runtime=fw.RUNTIME, boot_deadline_ns=self.deadline))

    def check(self):
        require(fw.private(self.home) == self.root_id and fw.private(self.folder) == self.folder_id)
        require(self.describe() == self.document == moss.read(self.folder / "review.json", 8192)
                and sha(self.document) == self.binding and not os.path.lexists(self.target))
        self.fresh()

    def fresh(self):
        require(time.monotonic_ns() < self.review.expires_ns and
                time.clock_gettime_ns(time.CLOCK_BOOTTIME) < self.deadline, "Expired")

    def execute(self, binding, *, consent):
        self.check()
        marker = self.folder / "spent"
        fw.create(marker, self.binding.encode("ascii"))
        require(type(binding) is str and binding == self.binding and threading.active_count() == 1)
        self.preview.approve(self.review.binding, consent=consent)
        raw = moss.read(self.source, 24*moss.MIB)
        self.preview.consume(self.review.binding, raw, fw.LOCAL, capability=self.capability)
        _, zones = moss.validate(raw, self.channels)
        self.runtime()
        self.check()
        with tempfile.TemporaryDirectory(dir=self.folder) as tmp:
            result = Path(tmp) / "verified.X7L"
            digest = moss.convert(self.source, self.review.archive_sha256, self.cli,
                                  fw.LAUNCHER, result, channels=self.channels)
            payload = moss.read(result, 32*moss.MIB)
            require(sha(payload) == digest)
        self.check()
        audit(payload, zones, self.channels, self.cli, self.folder)
        receipt = dict(scope="local-format-proof/1", ticket=binding,
                       archive_sha256=sha(raw), x7l_sha256=digest, bytes=len(payload),
                       channels=self.channels, reverse=["waveform", "performance"],
                       playback_verified=False, provenance_verified=False,
                       pcm_sha256=[sha(block) for block in moss.blocks(zones, self.channels)])
        with tempfile.NamedTemporaryFile(dir=self.folder) as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
            require(moss.read(self.source, 24*moss.MIB) == raw and
                    moss.read(marker, 64) == binding.encode("ascii"))
            self.check()
            os.link(out.name, self.target)
        fw.sync(self.folder)
        require(moss.read(self.target, 32*moss.MIB) == payload)
        self.fresh()
        return receipt


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("profile", choices=tuple(fw.PROFILES))
    parser.add_argument("variant", type=int)
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, moss.interrupt)
    try:
        raw = synthetic(fw.PROFILES[args.profile][1], args.variant)
        job = Qualification(os.environ.get("SK_DIAGNOSTIC_HOME", ""), raw, args.profile,
                            synthetic_only=True)
        print(job.document.decode(), end="")
        print("Local synthetic map only. Type APPROVE " + job.binding, flush=True)
        line = sys.stdin.buffer.readline(74)
        receipt = job.execute(job.binding, consent=line == f"APPROVE {job.binding}\n".encode())
        print(canonical(receipt).decode(), end="")
        return 0
    except KeyboardInterrupt:
        return 130
    except (ValueError, OSError, EOFError, struct.error, wave.Error, subprocess.SubprocessError):
        print("No success receipt. Inspect any retained files. Retry with a new review.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
