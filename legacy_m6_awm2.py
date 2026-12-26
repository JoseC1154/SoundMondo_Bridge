# SoundMondo Bridge | offline AWM2 field encoding | source signature: smbridge-legacy-m6-awm2-v1
"""Translate documented element fields. Does not open MIDI or build Performances."""

def _widen(values: bytes) -> bytes:
    return bytes(b for value in values for b in (0, value))


def _check(data: bytes, size: int) -> None:
    if len(data) != size or any(b > 127 for b in data):
        raise ValueError("Invalid AWM2 data size or MIDI value.")


def _breakpoints(values: bytes) -> None:
    if len(values) != 4 or not all(a < b for a, b in zip(values, values[1:])):
        raise ValueError("Invalid AWM2 scaling breakpoints.")


def _word_range(words: bytes, max_msb: int) -> None:
    if len(words) % 2 or any(x > max_msb for x in words[::2]):
        raise ValueError("Invalid AWM2 two-byte value.")


def pitch(source: bytes) -> bytes:
    _check(source, 103)
    if not 16 <= source[73] <= 112 or source[97] > 4 or source[100] > 4:
        raise ValueError("Invalid AWM2 pitch envelope value.")
    _word_range(source[86:96], 1)
    # Legacy 41 ep 00, 49..66; native 2p 03 ee 00.
    return (_widen(source[73:76] + source[77:86]) + source[86:96]
            + _widen(source[96:103]))


def amplitude(source: bytes) -> bytes:
    _check(source, 103)
    if source[43] > 4 or source[55] > 4:
        raise ValueError("Invalid AWM2 amplitude envelope value.")
    _breakpoints(source[59:63])
    _word_range(source[63:71], 1)
    # Legacy 41 ep 00, 28..48, skipping the two documented reserved bytes.
    # Produce a literal translation; fine differences from a Forge import
    # in scaling breakpoint policy are measured instead of hidden.
    return (_widen(source[40:44] + source[45:54] + source[55:63])
            + source[63:71] + _widen(source[71:73]))


def _cutoff_m_candidate(source: bytes) -> bytes:
    # The documented native range is 0..1023 versus 0..255 on MODX.
    # Compare a range-normalized candidate, not an asserted acoustic mapping.
    value = source[0] * 128 + source[1]
    return bytes(divmod((value * 1023 + 127) // 255, 128))


def filter_fields(source: bytes) -> bytes:
    _check(source, 70)
    if (source[0] > 21 or source[30] > 4 or source[33] > 4
            or source[50] > 5 or source[51] > 31
            or source[58] > 2 or source[59] > 1 or source[61] > 63 or source[66] > 5):
        raise ValueError("Invalid AWM2 filter, EQ or LFO value.")
    _breakpoints(source[36:40])
    for start, stop in ((1, 3), (7, 9), (10, 14), (19, 29), (40, 48), (52, 54), (55, 57)):
        _word_range(source[start:stop], 1)
    # Shared semantic fields on legacy 42 ep 00 and native 2p 04 ee 00.
    # Do not invent M-only Extended LFO speed or the undocumented wire tail.
    return (_widen(source[:1]) + _cutoff_m_candidate(source[1:3])
            + _widen(source[3:4] + source[5:7]) + _cutoff_m_candidate(source[7:9])
            + source[10:14] + _widen(source[14:19]) + source[19:29]
            + _widen(source[29:40]) + source[40:48] + _widen(source[48:52])
            + source[52:54] + _widen(source[54:55]) + source[55:57] + _widen(source[57:70]))

def forge_v174_breakpoint_comparison(payload: bytes, start: int) -> bytes:
    """Diagnostic only: model the caps in Forge v1.74, not M6 wire limits."""
    if start not in (0x22, 0x32) or len(payload) < start + 8:
        raise ValueError("Invalid scaling comparison block.")
    out = bytearray(payload)
    for gap, limit in enumerate((47, 59, 71, 127)):
        field = start + gap * 2
        if out[field] != 0:
            raise ValueError("Invalid breakpoint word.")
        out[field + 1] = min(out[field + 1], limit)
    return bytes(out)


def forge_v174_filter_comparison(source: bytes) -> bytes:
    """Compare the pinned Forge cutoff quantization, not exact acoustic identity.

    Forge v1.74 documents thresholds 47, 134, 227 (its empirical fit).
    Keep the rounded independent filter_fields diagnostic separate.
    """
    result=bytearray(forge_v174_breakpoint_comparison(filter_fields(source),0x32))
    for offset,src in ((2,1),(10,7)):
        v=source[src]*128+source[src+1]
        mapped=v*4+sum(v>=threshold for threshold in (47,134,227))
        result[offset:offset+2]=bytes(divmod(mapped,128))
    return bytes(result)
