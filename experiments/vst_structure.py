# FILE: experiments/vst_structure.py
"""Read-only geometry of one observed VST3 profile. No vendor state decoding."""
import re
from struct import Struct

from . import ax_op1 as ax

LIMIT = 1024 * 1024  # Local inspection budget, not a format limit.
_HEADER = Struct("<4sI32sQ")
_DIRECTORY = Struct("<4sI")
_ENTRY = Struct("<4sQQ")
_INDEX_SIZE = _DIRECTORY.size + 3 * _ENTRY.size
_INFO = 152
_PREFIX = 72
_SUFFIX = 80
_PAYLOAD = _PREFIX + _DIRECTORY.size


def component(data):
    """Inspect a separately supplied Comp chunk. Offsets are component-relative."""
    ax.require(type(data) is bytes and _PAYLOAD + _SUFFIX < len(data)
               <= LIMIT - _HEADER.size - _INFO - _INDEX_SIZE, "Unsupported Comp size")
    tag, size = _DIRECTORY.unpack_from(data, _PREFIX)
    end = _PAYLOAD + size
    ax.require(tag == b"DPFM" and end + _SUFFIX == len(data)
               and data[end:end+4] == b"UIDT", "Unsupported DPFM boundary")
    return dict(component_size=len(data), payload_offset=_PAYLOAD,
                payload_size=size, uidt_offset=end)


def inspect(data):
    """Inspect an immutable preset. Offsets in this report are file-relative."""
    ax.require(type(data) is bytes and _HEADER.size + _INDEX_SIZE <= len(data) <= LIMIT,
               "Unsupported preset size")
    magic, version, cid, index = _HEADER.unpack_from(data)
    ax.require(magic == b"VST3" and version == 1 and re.fullmatch(b"[0-9A-Fa-f]{32}", cid),
               "Unsupported VST3 header")
    ax.require(index + _INDEX_SIZE == len(data) and _DIRECTORY.unpack_from(data, index) == (b"List", 3),
               "Invalid list boundary or count")
    cursor = _HEADER.size
    for i, name in enumerate((b"Comp", b"Cont", b"Info")):
        tag, offset, length = _ENTRY.unpack_from(data, index + _DIRECTORY.size + i * _ENTRY.size)
        ax.require(tag == name and offset == cursor and length <= index - cursor,
                   "Unexpected chunk order or bounds")
        if name == b"Cont":
            ax.require(length == 0, "Unsupported controller state")
        if name == b"Info":
            ax.require(length == _INFO, "Unsupported Info size")
        cursor += length
    ax.require(cursor == index, "Unindexed data")
    info = index - _INFO
    geometry = component(data[_HEADER.size:info])
    # Cross-check known exact revisions with the original fixed parser.
    fingerprint = ax.digest(data)
    if fingerprint in (ax.BASE, ax.EXPECTED, ax.WARM, ax.BRIGHT):
        ax.validate(data, fingerprint)
    return dict(profile="observed-vst3/1", file_size=len(data), list_offset=index,
                component_offset=_HEADER.size, component_size=geometry["component_size"],
                payload_offset=_HEADER.size + _PAYLOAD, payload_size=geometry["payload_size"],
                uidt_offset=_HEADER.size + geometry["uidt_offset"], info_offset=info)


def compare_components(before, after, *, anchor=None):
    """Locate an optional independently supplied opaque sequence inside both payloads."""
    a, b = component(before), component(after)
    left, right = before[_PAYLOAD:-_SUFFIX], after[_PAYLOAD:-_SUFFIX]
    report = dict(component_delta=len(after)-len(before), payload_delta=len(right)-len(left),
                  prefix_equal=before[:_PREFIX] == after[:_PREFIX],
                  payload_equal=left == right, uidt_region_equal=before[-_SUFFIX:] == after[-_SUFFIX:])
    if anchor is not None:
        ax.require(type(anchor) is bytes and 16 <= len(anchor) <= min(a["payload_size"], b["payload_size"]),
                   "Invalid anchor size")
        positions = []
        for payload in (left, right):
            start = payload.find(anchor)
            ax.require(start >= 0 and payload.find(anchor, start+1) < 0, "Missing or ambiguous anchor")
            positions.append(start)
        x, y = positions
        report["anchor"] = dict(size=len(anchor), before_payload_offset=x, after_payload_offset=y,
                                delta=y-x, trailing_size_delta=len(right)-len(left)-(y-x))
    return report


def compare(before, after, *, anchor=None):
    """Report structural differences only. Never infer parameter locations."""
    a, b = inspect(before), inspect(after)
    ax.require(before[8:40] == after[8:40], "Different class identifiers")
    report = compare_components(before[_HEADER.size:a["info_offset"]],
                                after[_HEADER.size:b["info_offset"]], anchor=anchor)
    report.update(before=a, after=b, file_delta=len(after)-len(before),
                  info_equal=before[a["info_offset"]:a["list_offset"]] ==
                  after[b["info_offset"]:b["list_offset"]])
    return report
