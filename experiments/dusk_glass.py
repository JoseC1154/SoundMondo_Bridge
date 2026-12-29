# FILE: experiments/dusk_glass.py
"""Exact ESP 3.0.1 two-source experiment. Bytes in, canonical bytes out."""
from hashlib import sha256
from struct import pack, pack_into, unpack_from

from . import ax_op1

WARM = "53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05"
PAD = "f31fe7f75bfe57de1c0362a160c4eb07a128125314039feb243d3bd35da65249"
SWAP = "653594cc34f7e42a6e2673b09a65b8b45290edc6e17be7b676293ef2bdf1cc2d"
CANONICAL = "1ffe8dffdf4303053e3efe835299597b76a9764e035d181d4a64f2d339a1552c"


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _index(size):
    info = size - 220
    return pack("<4sI", b"List", 3) + b"".join(
        pack("<4sQQ", *row) for row in (
            (b"Comp", 48, info - 48), (b"Cont", info, 0), (b"Info", info, 152)))


def _layout(data, size):
    _require(len(data) == size and data[:8] == pack("<4sI", b"VST3", 1)
             and unpack_from("<Q", data, 40)[0] == size - 68
             and data[-68:] == _index(size), "VST3 boundary mismatch")
    _require(data[120:124] == b"DPFM" and data[-300:-296] == b"UIDT"
             and all(unpack_from("<I", data, pos)[0] == size - overhead
                     for pos, overhead in ((48, 332), (80, 384), (124, 428))),
             "Component boundary mismatch")


def _check(data, size, pin):
    _require(type(data) is bytes and len(data) == size, "Expected exact preset bytes")
    _require(sha256(data).hexdigest() == pin, "Unqualified preset revision")
    _layout(data, size)


def _swap(host, pad):
    _require(host[:40] == pad[:40] and host[-300:-68] == pad[-300:-68]
             and host[24251] == 64 and pad[6833:6846] == b"Dark Atmo Pad"
             and (pad[6959], pad[6963], pad[6965]) == (71, 54, 33),
             "Unexpected donor or host")
    # Observed Part Category Search boundaries only. Preserve host Part 2.
    out = bytearray(host[:6833] + pad[6833:12592] + host[12592:18357]
                    + pad[12592:15098] + host[23993:25148] + bytes(2)
                    + host[-300:-68] + _index(22320))
    _require(len(out) == 22320, "Unexpected assembled length")
    pack_into("<Q", out, 40, len(out) - 68)
    for pos, overhead in ((48, 332), (80, 384), (124, 428)):
        pack_into("<I", out, pos, len(out) - overhead)

    # These exceptions reproduce one observed transfer, not a general schema.
    out[194] = 16  # Common selected
    out[616] = pad[616]
    out[7049] = host[7049]
    for start in range(7503, 7503 + 8 * 84, 84):
        for offset, before, after in ((0, 100, pad[6959]), (4, 12, pad[6963]),
                                      (6, 0, pad[6965]), (44, 0, 1)):
            _require(out[start + offset] == before, "Unexpected repeated record")
            out[start + offset] = after
    return bytes(out)


def _finish(swap):
    out = bytearray(swap)
    # Assign 1 endpoint, current Common and linked EP values; pad at rest.
    for pos, expected in ((802, 1023), (312, 1023), (12764, 1023), (6999, 512)):
        _require(unpack_from("<H", out, pos)[0] == expected, "Controller mismatch")
        pack_into("<H", out, pos, 0)
    for pos, old, new in (
        (8375, 34, 55),   # Part 1 Assign 1: InsB Dry/Wet to Volume
        (8385, 1, 0),     # Bi to Uni
        (8387, 192, 140), # +64 to +12
        (8393, 1, 0),     # disable stale destination 3 (Var Send)
        (6959, 71, 36), (6965, 33, 0),  # pad volume and variation send
    ):
        _require(out[pos] == old, "Pad edit mismatch")
        out[pos] = new
    _require(out[132:153] == b"CFX + FM EP".ljust(20) + bytes(1)
             and out[2429:2446] == b"Assigned".ljust(16) + bytes(1)
             and out[21121] == 64 and out[22010:22012] == bytes(2),
             "Unexpected label, operator or export state")
    out[132:153] = b"Dusk Glass EP".ljust(21, bytes(1))
    out[2429:2446] = b"Assigned".ljust(17, bytes(1))
    return bytes(out)


def assemble(host: bytes, pad: bytes) -> bytes:
    """Use authorized extracted VST3 bytes only. Audition required. No gain approval."""
    _check(pad, 15408, PAD)
    _require(type(host) is bytes and len(host) == 25448, "Expected host preset bytes")
    if sha256(host).hexdigest() == ax_op1.BASE:
        host = ax_op1.candidate(host, b"W")
    _check(host, 25448, WARM)
    swap = _swap(host, pad)
    _check(swap, 22320, SWAP)
    result = _finish(swap)
    _check(result, 22320, CANONICAL)
    return result
