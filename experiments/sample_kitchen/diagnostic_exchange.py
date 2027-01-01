# FILE: experiments/sample_kitchen/diagnostic_exchange.py
"""A browser request identifies a fixture. Only the operator can launch FW."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time

from . import diagnostic_worker as worker, moss, conversion_plan as plan

ID = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}")
WINDOW_MS = 600_000


def inspect_request(home, name):
    worker.private(home)
    moss.require(type(name) is str and name.endswith(".json") and ID.fullmatch(name[:-5]))
    path = home / name
    info = path.lstat()
    moss.require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                 and not info.st_mode & 0o022)
    raw = moss.read(path, 4096)
    doc = json.loads(raw.decode("ascii"))
    moss.require(type(doc) is dict)
    profile, issued = doc.get("profile"), doc.get("issued_ms")
    moss.require(type(profile) is str and profile in worker.PROFILES and type(issued) is int)
    cap, _, source, output = worker.PROFILES[profile]
    now = time.time_ns() // 1_000_000
    moss.require(issued <= now < issued + WINDOW_MS, "Request outside its start window")
    expected = dict(schema="sk-diagnostic-request/1", id=name[:-5], profile=profile,
                    capability=cap, worker=worker.LOCAL, archive_sha256=source,
                    destination=plan.POLICY, output="SK_Nine.X7L", expected_sha256=output,
                    issued_ms=issued, expires_ms=issued+WINDOW_MS, execution_authorized=False)
    moss.require(raw == moss.canonical(expected), "Invalid request")
    return expected, moss.sha(raw)


def exchange(home, name, stdin):
    request, digest = inspect_request(home, name)
    # No path from JSON. A failed attempt also consumes this ID in this home.
    claim = home / ("spent-" + request["id"])
    worker.create(claim, digest.encode("ascii"))
    job = worker.Diagnostic(home, request["profile"])
    approval = moss.canonical(dict(scope="sk-local-approval/1", request_sha256=digest,
                                   worker_review_sha256=job.binding))
    ticket = moss.sha(approval)
    print(job.document.decode(), approval.decode(), sep="", end="")
    print("Compare the request SHA-256 with Sample Kitchen. To run once, type APPROVE " +
          ticket, flush=True)
    line = stdin.readline(74)
    moss.require(line == b"APPROVE " + ticket.encode("ascii") + b"\n", "Denied")
    moss.require(inspect_request(home, name) == (request, digest)
                 and moss.read(claim, 64) == digest.encode("ascii"), "Changed request")
    result = job.execute(job.binding, consent=True)
    payload = moss.read(job.target, 2*moss.MIB)
    moss.require(result["ticket"] == job.binding and result["destination"] == str(job.target)
                 and len(payload) == result["bytes"] and
                 moss.sha(payload) == result["sha256"] == request["expected_sha256"])
    receipt = dict(schema="sk-diagnostic-receipt/1", request_sha256=digest,
                   ticket=ticket, profile=request["profile"], destination=plan.POLICY,
                   output=request["output"], sha256=result["sha256"], bytes=len(payload),
                   playback_verified=False)
    worker.create(job.folder / "receipt.json", moss.canonical(receipt))
    print("Diagnostic complete. Compare receipt.json and SK_Nine.X7L in", job.folder)
    print("Comparison ticket", moss.sha(moss.canonical(receipt)))


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("request_name")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, moss.interrupt)
    try:
        exchange(Path(os.environ.get("SK_DIAGNOSTIC_HOME", "")), args.request_name, sys.stdin.buffer)
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError,
            moss.wave.Error, moss.struct.error, EOFError):
        print("Stopped. Check the private directory. Use a fresh request for retry.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
