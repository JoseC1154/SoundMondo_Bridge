# FILE: experiments/sample_kitchen/derivative.py
"""Offline derivative of the accepted M1 C4 diagnostic only."""
import argparse
import os
import stat
import struct

if __package__:
    from . import proof as p
else:
    import proof as p

WAV = 'trim-C4-v1.wav'
RECORD = 'trim-C4-v1.json'
CUT = 3528  # 80 ms from each 100 ms silent margin
STOP = p.N - CUT
FADE = 220


def accepted():
    directory = os.stat('.')
    p.require(directory.st_uid == os.getuid() and stat.S_IMODE(directory.st_mode) == 0o700,
              'use a trusted private 0700 job directory')
    plan = p.read(p.PLAN)
    p.require(plan == p.manifest(), 'unexpected M1 plan')
    raw = p.read(p.ORIGINAL)
    p.require(p.sha(raw) == p.PIN and p.read(p.SOURCE) == raw, 'wrong original or source')
    metrics = p.inspect(raw)
    receipt = p.canonical(dict(plan_sha256=p.sha(plan), status='fixture-only',
                               original=p.ORIGINAL, metrics=metrics))
    p.require(p.read(p.RECEIPT) == receipt, 'stale M1 receipt')
    return raw, metrics, receipt


def edge_guard(samples):
    # Integer, symmetric, round to nearest. Only used inside proven silence.
    for i in range(FADE):
        for j in (i, -1-i):
            value = samples[j]
            magnitude = (abs(value)*i + (FADE-1)//2)//(FADE-1)
            samples[j] = magnitude if value >= 0 else -magnitude


def build():
    raw, metrics, receipt = accepted()
    x = list(struct.unpack(f'<{p.N}h', raw[44:]))
    margin = p.RATE//10
    p.require(CUT+FADE <= margin and not any(x[:margin]+x[-margin:]), 'unsafe margins')
    kept = x[CUT:STOP]
    edge_guard(kept)
    pcm = struct.pack(f'<{len(kept)}h', *kept)
    # Prove even the quietest attack/release samples survive bit for bit.
    pad = bytes(2*CUT)
    p.require(pad+pcm+pad == raw[44:], 'signal changed')
    header = bytearray(p.HEADER)
    struct.pack_into('<I', header, 4, 36+len(pcm))
    struct.pack_into('<I', header, 40, len(pcm))
    wav = bytes(header)+pcm
    record = p.canonical(dict(
        schema='sk-derivative/1', status='fixture-only',
        source=p.ORIGINAL, source_sha256=p.PIN, receipt_sha256=p.sha(receipt),
        recipe=dict(version='quiet-trim/1', start_frame=CUT, stop_exclusive=STOP,
                    silent_frames_each_end=margin-CUT, fade_frames_each_end=FADE,
                    fade='linear-integer', normalization=False),
        output=WAV, frames=len(kept), channels=1, encoding='PCM16', rate=p.RATE,
        wav_sha256=p.sha(wav), pcm_sha256=p.sha(pcm),
        pitch_hz=metrics['pitch_hz'], peak_dbfs=metrics['peak_dbfs'],
        held_dbfs=metrics['held_dbfs'], hold_frames=[13230-CUT, 48510-CUT],
        dc_sum_pcm16=sum(kept)))
    return wav, record


def verify(name, expected):
    # M1 read() applies its owner/mode check only to M1 output names.
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        def identity(st):
            return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_nlink,
                    st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        st = os.fstat(fd)
        p.require(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode) == 0o400
                  and st.st_uid == os.getuid() and st.st_nlink == 1
                  and st.st_size == len(expected), 'unsafe derivative entry')
        p.require(f.read(len(expected)+1) == expected and
                  identity(st) == identity(os.fstat(fd)) ==
                  identity(os.stat(name, follow_symlinks=False)), 'changed derivative')


def run(consent=False):
    p.require(consent is True, 'fixture consent required')
    wav, record = build()
    if not os.path.lexists(RECORD):
        if not os.path.lexists(WAV):
            p.ensure(WAV, wav)
        verify(WAV, wav)
        accepted()
        p.ensure(RECORD, record)
    verify(RECORD, record)
    verify(WAV, wav)
    accepted()
    return record.decode().strip()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--allow-fixture', action='store_true', required=True)
    try:
        print(run(parser.parse_args().allow_fixture))
    except (ValueError, OSError) as error:
        parser.error(str(error))
