# FILE: experiments/native_volume/audit.py
"""Offline, report-only Part 7 Volume experiment on the exact Jose Edit."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

SOURCE = 'f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa'
INVENTORY = '46c1288f1aaeacceb05d63d3859c43151ab0180e1427100935b99576a4334c84'
SIZE = 82025
PACKETS = 1191
TARGET = bytes.fromhex('16 00 02 00')
START = 78


def _inspect(data: bytes, volume: int) -> tuple[int, int]:
    """Verify the complete wire inventory and return volume LSB and checksum positions."""
    if type(data) is not bytes or len(data) != SIZE:
        raise ValueError('Expected exactly 82025 immutable bytes')
    seen = set()
    layout = sha256()
    pos = 0
    target = None
    for index in range(PACKETS):
        if data[pos:pos+5] != bytes.fromhex('F0 43 00 7F 1C') or pos + 14 > SIZE:
            raise ValueError('Invalid frame start or device')
        # Yamaha byte count includes the model ID and four address bytes.
        count = data[pos+5] * 128 + data[pos+6]
        end = pos + count + 9
        if count < 5 or end > SIZE or data[end-1] != 0xF7 or data[pos+7] != 13:
            raise ValueError('Invalid length, terminator or model')
        if max(data[pos+1:end-1]) > 127 or sum(data[pos+7:end-1]) % 128:
            raise ValueError('Invalid packing or checksum')
        addr = data[pos+8:pos+12]
        if addr in seen:
            raise ValueError('Duplicate block')
        seen.add(addr)
        layout.update(addr + (count - 5).to_bytes(2, 'big'))
        if index in (0, PACKETS - 1):
            expected = bytes((4 if index == 0 else 5, 4, 0, 0))
            if addr != expected or count != 5:
                raise ValueError('Invalid Performance boundary')
        if addr == TARGET:
            # Yamaha MONTAGE M Data List p. 240, Part 2byte offset 10h.
            word = pos + 12 + 0x10
            if count != 99 or data[word:word+2] != bytes((0, volume)):
                raise ValueError('Unexpected Part 7 mix layout or volume')
            target = word + 1, end - 2
        pos = end
    if pos != SIZE or target is None or layout.hexdigest() != INVENTORY:
        raise ValueError('Unexpected ordered address and size inventory')
    return target


def _verify(source: bytes, trial: bytes, volume: int) -> int:
    if type(volume) is not int or not 0 <= volume <= 127:
        raise ValueError('Expected integer volume 0 through 127')
    low, check = _inspect(source, START)
    if sha256(source).hexdigest() != SOURCE:
        raise ValueError('Unrecognized source fingerprint')
    if _inspect(trial, volume) != (low, check):
        raise ValueError('Moved target')
    changed = {i for i, (a, b) in enumerate(zip(source, trial)) if a != b}
    if changed != (set() if volume == START else {low, check}):
        raise ValueError('Unexpected byte changes')
    # Independently reverse by checksum delta, without accepting a derivative
    # as a new source or returning either byte stream.
    undo = bytearray(trial)
    undo[low] = START
    undo[check] = (undo[check] + volume - START) % 128
    if undo != source:
        raise ValueError('Failed byte-exact reversal')
    return len(changed)


def audit(source: bytes, volume: int) -> dict:
    """Only a volume is selectable. No address, engine, output or MIDI options."""
    if type(volume) is not int or not 0 <= volume <= 127:
        raise ValueError('Expected integer volume 0 through 127')
    low, check = _inspect(source, START)
    if sha256(source).hexdigest() != SOURCE:
        raise ValueError('Unrecognized source fingerprint')
    trial = bytearray(source)
    trial[low] = volume
    # The 94-byte payload follows the model ID and address.
    trial[check] = -sum(trial[check-99:check]) % 128
    changed = _verify(source, bytes(trial), volume)
    return dict(part=7, field='volume', start=START, trial=volume, restored=START,
                packets=PACKETS, changed_bytes=changed, byte_exact_reversal=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('source', type=Path)
    parser.add_argument('--volume', type=int, required=True)
    args = parser.parse_args()
    try:
        if not args.source.is_file():
            raise ValueError('Expected a regular file')
        with args.source.open('rb') as stream:
            report = audit(stream.read(SIZE + 1), args.volume)
    except OSError:
        parser.error('Cannot read source')
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
