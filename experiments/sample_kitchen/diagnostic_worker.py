# FILE: experiments/sample_kitchen/diagnostic_worker.py
"""Single-process, interactive Linux proof for two pinned synthetic maps only."""
import argparse
import hashlib
from dataclasses import asdict
import os
from pathlib import Path
import platform
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time

from . import conversion_plan as plan, moss


LAUNCHER = "e257e978f63e28d1d6ad4a1234513aa80353406d154aaaf298e3cf0fc9148fe9"
RUNTIME = "f8c494c5f02ecd60dafdb48843e92a89ad8946ece588be9f692e452609523f10"
LOCAL = plan.PROFILES[0]
PROFILES = {
    "mono": (plan.CAPABILITY, 1, moss.FC, moss.REFERENCE),
    "stereo": (plan.STEREO, 2, moss.STEREO_ARCHIVE, moss.STEREO_REFERENCE),
}


def private(folder):
    moss.trusted(folder)
    info = folder.lstat()
    moss.require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid()
                 and stat.S_IMODE(info.st_mode) == 0o700, "Need owned private directory")
    return (info.st_dev, info.st_ino)


def sync(folder):
    fd = os.open(folder, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create(path, data):
    # An interrupted/partial claim is still spent. Never truncate or unlink.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(fd)
    sync(path.parent)


def runtime_pin(root):
    """Pin the whole extracted package including JVM, config and symlink text."""
    rows = []
    total = 0

    def visit(folder, depth):
        nonlocal total
        moss.require(depth < 16)
        with os.scandir(folder) as entries:
            for entry in entries:
                path = Path(entry.path)
                info = entry.stat(follow_symlinks=False)
                moss.require(len(rows) < 400 and info.st_uid in (0, os.getuid()))
                name = str(path.relative_to(root))
                if stat.S_ISLNK(info.st_mode):
                    rows.append((name, "link", os.readlink(path)))
                    continue
                moss.require(not info.st_mode & 0o6022)
                if stat.S_ISDIR(info.st_mode):
                    rows.append((name, "dir", ""))
                    visit(path, depth+1)
                else:
                    total += info.st_size
                    moss.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                                 and total <= 160*moss.MIB)
                    with path.open("rb") as f:
                        rows.append((name, "file", hashlib.file_digest(f, "sha256").hexdigest()))

    moss.trusted(root / "opt")
    visit(root, 0)
    return moss.sha(moss.canonical(sorted(rows)))


def original(home, profile):
    expected = PROFILES[profile][2]
    raw = moss.read(home / (profile + ".zip"), 2*moss.MIB)
    moss.require(moss.sha(raw) == expected, "Only the pinned synthetic ZIP is allowed")
    return raw


class Diagnostic:
    """Trusted local caller only. No serialized job or restart/resume interface."""

    def __init__(self, home, profile):
        moss.require(sys.platform == "linux" and platform.machine() == "x86_64")
        moss.require(type(profile) is str and profile in PROFILES)
        self.home = Path(home)
        self.root_id = private(self.home)
        self.profile = profile
        self.cli = self.home / "pkg/opt/convertwithmoss/bin/ConvertWithMoss"
        moss.trusted(self.cli)
        moss.require(moss.sha(moss.read(self.cli, 32*moss.MIB)) == LAUNCHER, "Wrong launcher")
        moss.require(runtime_pin(self.home / "pkg") == RUNTIME, "Unverified runtime")
        raw = original(self.home, profile)
        self.preview = plan.Preview()
        self.review = self.preview.prepare(raw, LOCAL, capability=PROFILES[profile][0])
        self.deadline = time.clock_gettime_ns(time.CLOCK_BOOTTIME) + plan.TTL_NS
        self.folder = Path(tempfile.mkdtemp(prefix="proof-", dir=self.home))
        self.folder_id = private(self.folder)
        self.target = self.folder / "SK_Nine.X7L"
        self.document = self._document()
        self.binding = moss.sha(self.document)
        create(self.folder / "review.json", self.document)
        sync(self.home)

    def _document(self):
        return moss.canonical(dict(
            scope="local-linux-diagnostic-only/v1", ticket=self.folder.name,
            profile=self.profile, plan=asdict(self.review), plan_binding=self.review.binding,
            expected_sha256=PROFILES[self.profile][3], launcher=str(self.cli),
            launcher_sha256=LAUNCHER, runtime_sha256=RUNTIME, destination=str(self.target),
            root_id=self.root_id, folder_id=self.folder_id, boot_deadline_ns=self.deadline))

    def _check(self):
        moss.require(private(self.home) == self.root_id and private(self.folder) == self.folder_id)
        moss.require(self._document() == self.document ==
                     moss.read(self.folder / "review.json", 8192)
                     and self.binding == moss.sha(self.document), "Review changed")
        moss.require(not os.path.lexists(self.target), "Destination occupied")
        self._check_deadlines()

    def _check_deadlines(self):
        boot = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        monotonic = time.monotonic_ns()
        moss.require(boot < self.deadline and monotonic < self.review.expires_ns, "Expired")

    def execute(self, binding, *, consent, remote_audio=False):
        self._check()
        # The durable claim wins across separate processes even with a copied
        # in-memory review. Failed consent, conversion and cancellation burn it.
        create(self.folder / "spent", self.binding.encode("ascii"))
        moss.require(type(binding) is str and binding == self.binding, "Wrong ticket")
        moss.require(threading.active_count() == 1, "Run in a dedicated process")
        self.preview.approve(self.review.binding, consent=consent, remote_audio=remote_audio)
        raw = original(self.home, self.profile)
        capability, channels, expected, output = PROFILES[self.profile]
        self.preview.consume(self.review.binding, raw, LOCAL, capability=capability)
        self._check()
        with tempfile.TemporaryDirectory(dir=self.folder) as temp:
            work = Path(temp)
            source, result = work / "approved.zip", work / "verified.X7L"
            create(source, raw)
            moss.require(runtime_pin(self.home / "pkg") == RUNTIME, "Runtime changed")
            self._check()
            digest = moss.convert(source, expected, self.cli, LAUNCHER, result, channels=channels)
            payload = moss.read(result, 2*moss.MIB)
            moss.require(digest == output == moss.sha(payload))
            self.preview.compare_fixture(self.review.binding, payload)
            moss.library(payload, moss.validate(raw, channels)[1], channels)
            moss.require(original(self.home, self.profile) == raw, "Source changed")
        # Release a fresh copy of precisely the checked bytes after scratch cleanup.
        with tempfile.NamedTemporaryFile(dir=self.folder) as tmp:
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
            moss.require(moss.read(self.folder / "spent", 64) == binding.encode("ascii"))
            self._check()
            os.link(tmp.name, self.target)
        sync(self.folder)
        # The link or directory sync may have crossed either deadline.
        # Keep the completed file and spent marker even when withholding success.
        self._check_deadlines()
        return dict(scope="diagnostic-bytes-only", ticket=binding, sha256=digest,
                    bytes=len(payload), channels=channels, blocks=9*channels,
                    reverse_profiles=["waveform", "performance"], playback_verified=False,
                    destination=str(self.target))


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("profile", choices=tuple(PROFILES))
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, moss.interrupt)
    try:
        job = Diagnostic(os.environ.get("SK_DIAGNOSTIC_HOME", ""), args.profile)
        print(job.document.decode(), end="")
        print("To run this local synthetic conversion once, type APPROVE " + job.binding, flush=True)
        line = sys.stdin.buffer.readline(74)
        receipt = job.execute(line[8:-1].decode("ascii"),
                              consent=line.startswith(b"APPROVE ") and line.endswith(b"\n"))
        print(moss.canonical(receipt).decode(), end="")
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, subprocess.SubprocessError, moss.wave.Error,
            moss.struct.error, EOFError):
        print("Proof stopped. Check the destination. A retry needs a fresh review.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
