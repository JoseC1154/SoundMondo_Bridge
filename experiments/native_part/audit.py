# FILE: experiments/native_part/audit.py
"""Report-only structural replay of one observed FM-X relocation. No output files."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

DONOR = 'e51069af3e959f5c4997ecefb1e242f4e890412d92b91ef75bb3f12cc1e76524'
REFERENCE = '067a60915d776cd079cb02c7926bd3c1aabb1b40adef44fb5b1940e9f8e90791'
# Exact source identity pins all payloads. Separate ordered address/size manifests
# cover the entire Performance, including the unrelated Parts and Common.
PROFILES = {
    DONOR: (29171, 429, 'c008fd101291b589338df4c1856cdbff9e5af6802450524e0f2b236bfe27971b'),
    REFERENCE: (82025, 1191, '46c1288f1aaeacceb05d63d3859c43151ab0180e1427100935b99576a4334c84'),
}


def _check(f):
    if (len(f) < 14 or f[:5] != bytes.fromhex('f043007f1c') or f[7] != 13
            or f[-1] != 247 or max(f[1:-1]) > 127 or sum(f[7:-1]) % 128
            or 128*f[5] + f[6] != len(f)-9):
        raise ValueError('Invalid frame')


def _parse(data, identity):
    size, count, manifest = PROFILES[identity]
    if type(data) is not bytes or len(data) != size or data[-1] != 247:
        raise ValueError('Wrong input size or boundary')
    frames = {}
    layout = sha256()
    for raw in data[:-1].split(b'\xf7'):
        frame = raw + b'\xf7'
        _check(frame)
        key = tuple(frame[8:12])
        if key in frames:
            raise ValueError('Duplicate block')
        frames[key] = frame
        layout.update(frame[8:12] + (len(frame)-14).to_bytes(2, 'big'))
    if len(frames) != count or layout.hexdigest() != manifest:
        raise ValueError('Unexpected ordered inventory')
    if sha256(data).hexdigest() != identity:
        raise ValueError('Unexpected source identity')
    return frames


def _part(frames, top):
    # Data List pp. 219–221. Top is the Part Common address, not a UI number.
    if top not in (0x11, 0x16):
        raise ValueError('Unknown slot')
    part = {k: f for k, f in frames.items() if k[0] >= 16 and k[0] % 16 == top % 16}
    fm = {(top+32, 0, 0, 0): 82, (top+32, 0, 1, 0): 70}
    for row, size in ((1, 39), (2, 76)):
        for operator in range(8):
            fm[top+32, row, operator, 0] = size
    if (sum(k[0] == top for k in part) != 98 or
            {k: len(f)-14 for k, f in part.items() if k[0] != top} != fm):
        raise ValueError('Incomplete or mixed engine')
    return part


def _relocate(frame, reverse=False):
    _check(frame)
    mapping = {0x16: 0x11, 0x36: 0x31} if reverse else {0x11: 0x16, 0x31: 0x36}
    if frame[8] not in mapping:
        raise ValueError('Unexpected slot or engine')
    trial = bytearray(frame)
    trial[8] = mapping[frame[8]]
    trial[-2] = -sum(trial[7:-2]) % 128
    _check(trial)
    return bytes(trial)


def _compare(moved, target):
    # Reference-specific exceptions, never inferred replacements. Offset 0A
    # remains opaque. Only the two exact known files qualify for this proof.
    allowed = {0: set(range(20)), 1: {10}, 2: {17, 21, 23}}
    changes = set()
    for key, frame in moved.items():
        other = target[key]
        if len(frame) != len(other):
            raise ValueError('Resized block')
        diff = {i for i, (a, b) in enumerate(zip(frame[12:-2], other[12:-2])) if a != b}
        if diff:
            if key[:2] != (0x16, 0) or not diff <= allowed.get(key[2], set()):
                raise ValueError('Unexpected payload difference')
            changes.add(key)
    if changes != {(0x16, 0, i, 0) for i in range(3)}:
        raise ValueError('Unexpected exception set')
    return changes


def audit(donor: bytes, reference: bytes) -> dict:
    source = _parse(donor, DONOR)
    destination = _parse(reference, REFERENCE)
    original = _part(source, 0x11)
    target = _part(destination, 0x16)
    moved = {}
    for key, frame in original.items():
        relocated = _relocate(frame)
        if _relocate(relocated, reverse=True) != frame:
            raise ValueError('Relocation not reversible')
        if relocated[8] != key[0]+5 or relocated[9:-2] != frame[9:-2]:
            raise ValueError('Unexpected address or payload change')
        moved[tuple(relocated[8:12])] = relocated
    if moved.keys() != target.keys():
        raise ValueError('Slot inventory mismatch')
    exceptions = _compare(moved, target)
    # Replay only identical blocks in reference order. Keep all three target
    # exceptions verbatim; never serialize a novel hybrid Performance.
    replay = b''.join(f if k in exceptions else moved.get(k, f) for k, f in destination.items())
    if replay != reference:
        raise ValueError('Reference reconstruction failed')
    return dict(relocated=len(moved), identical=len(moved)-len(exceptions),
                preserved_exceptions=len(exceptions), unrelated=len(destination)-len(target),
                exact_reference=True, exact_inverse=True, single_part_host_qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('donor', type=Path)
    parser.add_argument('reference', type=Path)
    args = parser.parse_args()
    try:
        inputs = []
        for path, identity in ((args.donor, DONOR), (args.reference, REFERENCE)):
            if not path.is_file():
                raise ValueError('Expected regular files')
            with path.open('rb') as stream:
                inputs.append(stream.read(PROFILES[identity][0]+1))
        print(json.dumps(audit(*inputs), sort_keys=True))
    except OSError:
        parser.error('Cannot read inputs')
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
