# FILE: experiments/sample_kitchen/proof.py
"""One original diagnostic only. Run inside a trusted private scratch directory."""
import argparse
import hashlib
import json
import math
import os
import stat
import struct
import tempfile
from pathlib import Path

RATE = 44100
N = RATE * 2
HZ = 440 * 2 ** (-9 / 12)
HEADER = struct.pack('<4sI8sIHHIIHH4sI', b'RIFF', 36+2*N, b'WAVEfmt ', 16,
                     1, 1, RATE, RATE*2, 2, 16, b'data', 2*N)
SOURCE = 'SK-C4.wav'
ORIGINAL = 'original-C4.wav'
PLAN = 'manifest.json'
RECEIPT = 'accepted.json'
PIN = '2aa3294fe15ad4dd58a4d24ca28ad8a180da15fa69bad82901caa91ef45e5793'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def signal():
    # 100 ms lead, 30 ms raised-cosine attack, small initial decay,
    # steady body, exponential release at 1.2 s and a smooth final taper.
    def sample(i):
        t = i/RATE
        attack = .5-.5*math.cos(math.pi*min(1, max(0, (t-.1)/.03)))
        body = .23+.04*math.exp(-max(0, t-.13)/.08)
        release = math.exp(-max(0, t-1.2)/.095)
        taper = .5-.5*math.cos(math.pi*min(1, max(0, (1.9-t)/.1)))
        return round(32768*body*attack*release*taper*math.sin(math.tau*HZ*(t-.1)))
    return HEADER + struct.pack(f'<{N}h', *(sample(i) for i in range(N)))


def inspect(raw):
    require(len(raw) == 44+2*N and raw[:44] == HEADER, 'unexpected format or length')
    pcm = raw[44:]
    x = struct.unpack(f'<{N}h', pcm)
    peak = max(map(abs, x))/32768
    require(.1 < peak < 10**(-9/20), 'level or clipping')
    require(not any(x[:4410]+x[-4410:]), 'lead or tail')
    hold = x[13230:48510]
    rms = [math.sqrt(sum(v*v for v in hold[i:i+441])/441)/32768
           for i in range(0, len(hold), 441)]
    require(min(rms) > .14 and max(rms) < .18, 'unstable hold')
    crossings = [i-v/(hold[i+1]-v) for i, v in enumerate(hold[:-1])
                 if v <= 0 < hold[i+1]]
    require(len(crossings) > 2, 'missing pitch')
    hz = RATE*(len(crossings)-1)/(crossings[-1]-crossings[0])
    require(abs(hz-HZ) < .1 and all(abs(b-a-RATE/HZ) < .2
            for a, b in zip(crossings, crossings[1:])), 'unexpected pitch')
    return dict(wav_sha256=sha(raw), pcm_sha256=sha(pcm), frames=N,
                pitch_hz=round(hz, 4), peak_dbfs=round(20*math.log10(peak), 4),
                held_dbfs=round(10*math.log10(sum(v*v for v in rms)/len(rms)), 4))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'))+'\n').encode()


def manifest(grid=False):
    cells = [dict(note=n, velocity=v, rr=1, pedal=False, pressure=None)
             for n in ((48, 60, 72) if grid else (60,))
             for v in ((40, 80, 120) if grid else (80,))]
    return canonical(dict(schema='sk-proof/1', mode='dry-run' if grid else 'fixture',
                          cells=cells, source=None if grid else SOURCE,
                          sha256=None if grid else PIN, rate=RATE, channels=1,
                          encoding='PCM16', frames=N, normalization=False))


def read(name):
    with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                info.st_size <= 44+2*N, 'unsafe entry or size')
        if name in (ORIGINAL, RECEIPT):
            require(info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) == 0o400,
                    'expected owner-only read-only output')
        raw = f.read(45+2*N)
        # Check both the open object and the directory entry after the read.
        def identity(st):
            return (st.st_dev, st.st_ino, st.st_uid, st.st_mode, st.st_nlink,
                    st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        require(len(raw) == info.st_size and
                identity(info) == identity(os.fstat(f.fileno())) ==
                identity(os.stat(name, follow_symlinks=False)), 'entry changed during read')
        return raw


def ensure(name, raw):
    # Atomic no-replace publication. Never follow a destination symlink.
    if not os.path.lexists(name):
        with tempfile.NamedTemporaryFile(dir='.') as temp:
            temp.write(raw)
            temp.flush()
            os.fchmod(temp.fileno(), 0o400)
            os.fsync(temp.fileno())
            os.link(temp.name, name)
    require(read(name) == raw, 'existing file differs: '+name)


def run(command, consent=False):
    if command == 'grid':
        return manifest(True).decode().strip()
    require(command in ('generate', 'import') and consent is True, 'fixture consent required')
    directory = Path('.').stat()
    require(directory.st_uid == os.getuid() and not directory.st_mode & 0o077,
            'use your own private directory (0700)')
    if command == 'generate':
        raw = signal()
        require(sha(raw) == PIN, 'generator mismatch')
        ensure(SOURCE, raw)
        ensure(PLAN, manifest())
        return PIN
    # Exactly one canonical manifest accepted. Never interpret input paths.
    plan = read(PLAN)
    require(plan == manifest(), 'unexpected manifest')
    raw = read(SOURCE)
    metrics = inspect(raw)
    require(metrics['wav_sha256'] == PIN, 'unapproved source')
    receipt = canonical(dict(plan_sha256=sha(plan), status='fixture-only',
                             original=ORIGINAL, metrics=metrics))
    if not os.path.lexists(RECEIPT):
        ensure(ORIGINAL, raw)
        ensure(RECEIPT, receipt)
    require(read(RECEIPT) == receipt and read(ORIGINAL) == raw, 'stale acceptance')
    return receipt.decode().strip()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('command', choices=['generate', 'import', 'grid'])
    parser.add_argument('--allow-fixture', action='store_true')
    args = parser.parse_args()
    try:
        print(run(args.command, args.allow_fixture))
    except (ValueError, OSError) as error:
        parser.error(str(error))
