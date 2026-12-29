# FILE: experiments/ax_op1.py
"""Offline review of one AX Studio One VST3 preset revision. POSIX only."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import stat
import struct
import zipfile

BASE = "c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2"
EXPECTED = "2b4a727b94f783319088e5761cdc62cf78b37b5fca57cf062cfad3a300ed25f9"
SONG = "b41dbf386dd5249ec4cfb7e299107c8341599e0b5ef54cd8e336dc86233f5e0b"
WARM = "53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05"
BRIGHT = "e73f17b3be1491c2320af6e0197f431f46ac27e445360b0fb3829d1ad791fe8b"
OFFSET = 24251
SIZE = 25448


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def read_source(path):
    song = path.suffix.lower() == ".song"
    require(song or path.suffix.lower() == ".vstpreset", "Expected .song or .vstpreset")
    limit = 48663 if song else SIZE
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        require(stat.S_ISREG(os.fstat(fd).st_mode), "Regular file required")
        data = stream.read(limit + 1)
    require(len(data) <= limit, "Oversize input")
    return unpack(data, song)


def unpack(data, song):
    if not song:
        return data, digest(data)
    # Pin the entire archive before parsing any ZIP metadata.
    require(digest(data) == SONG, "Expected exact AX A Baseline song")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        presets = [f for f in archive.infolist() if f.filename.lower().endswith(".vstpreset")]
        require(len(presets) == 1, "Expected one embedded preset")
        f = presets[0]
        require(f.filename.startswith("Presets/Synths/") and f.flag_bits == 0
                and f.compress_type == zipfile.ZIP_STORED and f.file_size == f.compress_size == SIZE,
                "Unexpected embedded preset")
        return archive.read(f), digest(data)


def validate(data, pin):
    require(len(data) == SIZE and data[:8] == b"VST3\x01\x00\x00\x00"
            and struct.unpack_from("<Q", data, 40)[0] == 25380, "Unexpected VST3 header")
    require(data[25380:] == struct.pack("<4sI", b"List", 3) + b"".join(
        struct.pack("<4sQQ", *entry) for entry in (
            (b"Comp", 48, 25180), (b"Cont", 25228, 0), (b"Info", 25228, 152))),
        "Unexpected VST3 index")
    require(struct.unpack_from("<4sI", data, 120) == (b"DPFM", 25020)
            and data[25148:25152] == b"UIDT", "Unexpected DPFM boundary")
    require(digest(data) == pin, "Unqualified preset revision")


def candidate(source, recipe=b"R"):
    approved = {b"R": (71, EXPECTED), b"W": (64, WARM), b"B": (76, BRIGHT)}
    require(recipe in approved, "Unknown revision")
    level, pin = approved[recipe]
    validate(source, BASE)
    require(source[OFFSET] == 70, "Unexpected OP1 level")
    result = source[:OFFSET] + bytes([level]) + source[OFFSET + 1:]
    validate(result, pin)
    require(result[:OFFSET] + bytes([70]) + result[OFFSET + 1:] == source,
            "Reverse comparison failed")
    return result


@contextmanager
def destination(path):
    # Descriptor-relative traversal follows the existing esp_balance private-output policy.
    require(path.anchor == "/" and ".." not in path.parts and path.suffix == ".vstpreset",
            "Use a new absolute .vstpreset destination")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in path.parent.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            st = os.fstat(fd)
            require(st.st_uid in (0, os.geteuid()) and
                    (not st.st_mode & 0o022 or st.st_mode & stat.S_ISVTX), "Untrusted ancestor")
        st = os.fstat(fd)
        require(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o700,
                "Use your own private 0700 directory")
        yield fd
    finally:
        os.close(fd)


def exclusive(parent, path, data):
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path.name, flags, 0o600, dir_fd=parent), "w+b") as stream:
        fd = stream.fileno()
        os.fchmod(fd, 0o600)
        require(stream.write(data) == SIZE, "Short write")
        stream.flush()
        os.fsync(fd)
        stream.seek(0)
        require(stream.read(SIZE + 1) == data, "Readback failed")
        with destination(path) as current:
            st = os.fstat(fd)
            require(os.path.samestat(os.fstat(parent), os.fstat(current))
                    and os.path.samestat(st, os.stat(path.name, dir_fd=current, follow_symlinks=False))
                    and st.st_nlink == 1 and stat.S_IMODE(st.st_mode) == 0o600, "Output changed")


def run(source, target, approval=None):
    original, input_sha = read_source(source)
    result = candidate(original)
    report = dict(revision="AX/1 CFX + FM EP", source=str(source.absolute()),
                  input_sha256=input_sha, preset_sha256=BASE, destination=str(target),
                  expected_sha256=EXPECTED, preset_bytes=SIZE, dpfm_bytes=25020,
                  change="Part 2 FM-X OP1 Level 70 -> 71", changed_bytes=1,
                  preset_offset=OFFSET, dpfm_offset=OFFSET - 128, reverse_exact=True,
                  evidence="Matches native saved VST3 preset. OP1 reload confirmed in Studio One. Audio untested. No Y2L or MIDI.")
    with destination(target) as parent:
        try:
            os.stat(target.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise ValueError("Destination already exists")
        st = os.fstat(parent)
        report["parent_identity"] = [st.st_dev, st.st_ino]
        token = digest(json.dumps(report, sort_keys=True).encode())
        if approval is not None:
            require(approval == token, "Fresh matching review digest required")
            exclusive(parent, target, result)
    return dict(report, review_sha256=token, exported=approval is not None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path, help="proposed new absolute .vstpreset path")
    parser.add_argument("--approve-export", metavar="REVIEW_SHA256", action="append")
    args = parser.parse_args(argv)
    if args.approve_export and len(args.approve_export) != 1:
        parser.error("Only one approval accepted")
    try:
        print(json.dumps(run(args.source, args.destination,
                             args.approve_export[0] if args.approve_export else None), indent=2))
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "File check failed. Do not use partial output.")


if __name__ == "__main__":
    main()
