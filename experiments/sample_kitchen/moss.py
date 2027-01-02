# FILE: experiments/sample_kitchen/moss.py
"""Local Linux pilot. Only a trusted, separately installed 22.2.0 launcher."""
import io
import wave
import argparse
from contextlib import nullcontext
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time
import zlib


MIB = 1024 * 1024
LIMIT = 30 * 44100 * 2
ROOTS = ((48, 48, 54), (60, 55, 66), (72, 67, 72))
STRIKES = ((40, 1, 60), (80, 61, 100), (120, 101, 127))
NAME = "SK_Nine"
FC = "6e77fe4cf8daa480164e785bcaa8173409f55b604a8354588c1fbd133716e2e4"
REFERENCE = "4584592361709141c3a13ab0cf969d9b8f6bf42d3c1b7a508c42feb905ef902d"
STEREO_ARCHIVE = "ccbe262c0f1f1f6e4f5a4cd8d069e551aa988ba221aeb50348e7550f03effce7"
STEREO_REFERENCE = "83a3d519a9505a3a0ffb0760daac4e6dc4e8ae097b94c37e9d97f874a77025c8"
FORWARD = ("-s", "sfz", "-d", "ysfc", "-t", "preset", "-l", NAME,
           "-pYsfcOutputFormatPreset=X7L", "-pYsfcCreateOnlyWaveforms=0")


def require(ok, message="unsupported or inconsistent package"):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, maximum):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                0 < info.st_size <= maximum, "unsafe file or size")
        data = f.read(maximum + 1)
        require(len(data) == info.st_size, "file changed")
        return data


def archive(raw):
    # Exact FC ZIP32 layout. Never extract paths or decompress arbitrary records.
    names = [f"SK{r}v{v}.wav" for v, *_ in reversed(STRIKES) for r, *_ in ROOTS]
    names += [NAME + ".sfz", NAME + ".json"]
    files, directory, pos = {}, bytearray(), 0
    for name in names:
        label = name.encode()
        size, = struct.unpack_from("<I", raw, pos + 18)
        require(size <= (LIMIT + 44 if name.endswith(".wav") else 16384))
        start = pos + 30 + len(label)
        data = raw[start:start + size]
        fields = struct.pack("<5H3I2H", 20, 0, 0, 0, 33, zlib.crc32(data),
                             size, size, len(label), 0)
        require(raw[pos:start] == b"PK\x03\x04" + fields + label and len(data) == size)
        directory += b"PK\x01\x02\x14\x00" + fields + bytes(10) + struct.pack("<I", pos) + label
        files[name] = data
        pos = start + size
    directory += struct.pack("<I4H2IH", 0x06054b50, 0, 0, 11, 11, len(directory), pos, 0)
    require(raw[pos:] == directory)
    return files


def pcm(wav, channels=1):
    require(type(channels) is int and channels in (1, 2))
    stride = channels * 2
    n = len(wav) - 44
    require(0 < n <= LIMIT and not n % stride and wav[:44] == struct.pack(
        "<4sI8sIHHIIHH4sI", b"RIFF", n+36, b"WAVEfmt ", 16, 1, channels, 44100,
        44100*stride, stride, 16, b"data", n),
        f"requires plain 44.1 kHz {channels}-channel PCM16 within byte limit")
    return wav[44:]


def blocks(zones, channels):
    # Ascending root, then velocity, then L/R. Preserve both bytes of each word.
    require(len(zones) == 9 and channels in (1, 2))
    for _, samples in sorted(zones.items()):
        if channels == 1:
            yield samples
        else:
            require(len(samples) > 0 and len(samples) % 4 == 0)
            for offset in (0, 2):
                side = bytearray(len(samples)//2)
                side[::2] = samples[offset::4]
                side[1::2] = samples[offset+1::4]
                yield bytes(side)


def canonical(obj):
    return (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()


def validate(raw, channels=1):
    files = archive(raw)
    manifest = files.pop(NAME + ".json")
    doc = json.loads(manifest.decode("ascii"))
    require(type(doc) is dict and type(doc.get("slots")) is list and len(doc["slots"]) == 9)
    rows, zones, lines = [], {}, []
    for v, low, high in reversed(STRIKES):
        for r, left, right in ROOTS:
            name = f"SK{r}v{v}.wav"
            wav = files[name]
            samples = pcm(wav, channels)
            slot = doc["slots"][len(rows)]
            require(type(slot) is dict)
            hz = slot.get("pitch_hint_hz")
            require(type(hz) in (int, float) and 0 < hz < 1000 and round(hz, 2) == hz and
                    abs(1200 * math.log2(hz / 440) - 100*(r-69)) <= 35, "pitch hint conflict")
            rows.append(dict(root=r, velocity=v, notes=[left, right], velocities=[low, high],
                             name=name, sha256=sha(wav), bytes=len(wav), encoding="PCM16",
                             rate=44100, channels=channels, frames=len(samples)//(2*channels),
                             pitch_hint_hz=hz, rights="user-declared",
                             source="whole-selected-wav", processing_history=None))
            zones[r, left, right, low, high] = samples
            lines.append(((r, v), f"<region> sample={name} pitch_keycenter={r} "
                          f"lokey={left} hikey={right} lovel={low} hivel={high}\n"))
    body = dict(schema="sk-session-map/1", abstract_only=True, library_files=[], slots=rows)
    require(len(set(zones.values())) == 9 and
            manifest == canonical(dict(body, metadata_sha256=sha(canonical(body)))))
    require(files[NAME + ".sfz"] == "".join(line for _, line in sorted(lines)).encode())
    if channels == 2:
        require(len({sha(b) for b in blocks(zones, channels)}) == 18,
                "stereo requires 18 distinct channels")
    return files, zones


def library(data, zones, channels=1):
    require(data[32:36] == struct.pack(">I", 128) and data[:21] == b"YAMAHA-YSFC" + bytes(5) + b"4.0.5")
    end = None
    for i, tag in enumerate((b"EPFM", b"EWFM", b"EWIM", b"DPFM", b"DWFM", b"DWIM")):
        label, start = struct.unpack_from(">4sI", data, 64 + 8*i)
        kind, size, count, record, length = struct.unpack_from(">4sII4sI", data, start)
        require(label == kind == tag and start >= 192 and (end is None or start == end))
        end = start + size + 8
        require(count == 1 and record == (b"Entr" if i < 3 else b"Data") and
                length + 12 == size and end <= len(data))
    pos = start + 20
    require(data[pos:pos+4] == struct.pack(">I", 9*channels))
    pos += 4
    view = memoryview(data)
    for block in blocks(zones, channels):
        require(data[pos:pos+4] == struct.pack(">I", len(block)) and
                view[pos+4:pos+4+len(block)] == block, "embedded samples differ")
        pos += 4 + len(block)
    require(pos == end)
    for i, tag in enumerate(b"EARP DARP ESOM ESPG DSOM DSPG ECRV DCRV ELST DLST".split(), 6):
        require(struct.unpack_from(">4sI", data, 64+8*i) == (tag, end) and
                struct.unpack_from(">4sII", data, end) == (tag, 4, 0))
        end += 12
    require(end == len(data))


def contents(folder, limit):
    names = set()
    for item in folder.iterdir():
        require(not item.is_symlink() and len(names) < limit, "unexpected converter output")
        names.add(item.name)
    return names


# Exact Linux 22.2.0 reverse profiles observed for the diagnostic, with
# the fixed FC preset name. Preserve even the trailing space on loop_mode.
_BANNER = "/" * 77 + "\n////\n//// Category: Unknown\n////\n" + "/" * 77
_GLOBAL = _BANNER + "\n\n<global>\nglobal_label=SK_Nine\n"
_BEND = "bend_up=200\nbend_down=-200\nloop_mode=no_loop \n"
HEADERS = (
    _GLOBAL + "ampeg_release=0.7\n" + _BEND + "\n<group>\ngroup_label=Layer\n\n",
    _GLOBAL + "amp_veltrack=50.79\n"
    "ampeg_attack=0.033333335 ampeg_decay=0.4 ampeg_release=0.7 ampeg_sustain=100\n"
    + _BEND + "fil_type=lpf_2p cutoff=499.67 resonance=0.00 fil_keytrack=31\n"
    "fileg_depth=7619\nfileg_delay=0.2 fileg_attack=0.033333335 fileg_decay=1.32 "
    "fileg_release=2.1 fileg_start=0 fileg_sustain=100\n\n<group>\ngroup_label=SK_Nine\n\n",
)


def reverse(folder, zones, mode, channels=1):
    _reverse_named(folder, zones, mode, channels, NAME)


def _reverse_named(folder, zones, mode, channels, label):
    require(label == NAME or (len(label) == 7 and label[0] == "S" and
                              all(c in "0123456789ABCDEF" for c in label[1:])))
    samples = folder / f"{label} Samples"
    require(contents(folder, 2) == {samples.name, label + ".sfz"} and samples.is_dir())
    remaining = contents(samples, 9)
    require(mode in (0, 1) and len(zones) == 9)
    # Generate the complete file from the validated input. No unparsed text,
    # inherited conditions, duplicate opcodes or converter-supplied paths.
    regions = []
    for root, left, right in ROOTS:
        for suffix, (_, low, high) in zip(("", " 2", " 3"), STRIKES):
            name = f"{label}_{root}_C{root//12-2}{suffix}.wav"
            key = root, left, right, low, high
            require(name in remaining and key in zones)
            remaining.remove(name)
            expected = zones[key]
            frames = len(expected)//(2*channels)
            velocity = " ".join(x for x in (f"lovel={low}" if low > 1 else "",
                                            f"hivel={high}" if high < 127 else "") if x)
            regions.append(f"<region>\nsample={label} Samples/{name}\npitch_keycenter={root}\n"
                           f"lokey={left} hikey={right}\n{velocity}\noffset=0 end={frames}\n")
            wav = read(samples / name, LIMIT + 65536)
            if channels == 2:
                # Exact observed 22.2.0 stereo envelope. Reject partial frames,
                # alternate format fields, ancillary directives and trailing data.
                n = len(expected)
                require(len(wav) == n+60 and wav[:48] == struct.pack(
                    "<4sI8sIHHIIHHI4sI", b"RIFF", n+52, b"WAVEfmt ", 20, 1, 2,
                    44100, 176400, 4, 16, 0, b"data", n) and
                    wav[-12:] == b"LIST\x04\x00\x00\x00INFO", "unexpected stereo WAV")
            with wave.open(io.BytesIO(wav)) as stream:
                require(stream.getparams()[:5] == (channels, 2, 44100, frames, "NONE") and
                        stream.readframes(frames) == expected)
    require(not remaining and read(folder / f"{label}.sfz", 16384) ==
            (HEADERS[mode].replace(NAME, label) + "\n".join(regions)).encode("ascii"), "unexpected reverse SFZ")


def trusted(path):
    require(path.is_absolute() and ".." not in path.parts, "use absolute local paths")
    for parent in reversed(path.parents):
        st = parent.lstat()
        require(stat.S_ISDIR(st.st_mode) and st.st_uid in (0, os.getuid()) and
                (not st.st_mode & 0o022 or st.st_uid == 0 and st.st_mode & stat.S_ISVTX),
                "untrusted directory")


def limits():
    resource.setrlimit(resource.RLIMIT_FSIZE, (32*MIB, 32*MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def run(cli, pin, args, source, dest, scratch, timeout=90):
    trusted(cli)
    info = cli.lstat()
    require(cli.name == "ConvertWithMoss" and info.st_uid in (0, os.getuid()) and
            not info.st_mode & 0o6022 and sha(read(cli, 32*MIB)) == pin, "untrusted launcher")
    dest.mkdir()
    deadline = time.monotonic() + timeout
    env = dict(HOME=str(scratch), PATH="/usr/bin:/bin", LANG="C.UTF-8",
               JAVA_TOOL_OPTIONS="-Duser.home=. -Djava.io.tmpdir=.")
    with subprocess.Popen([cli, *args, source, dest], cwd=scratch, env=env,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, start_new_session=True,
                          umask=0o077, preexec_fn=limits) as proc:
        try:
            log = bytearray()
            with selectors.DefaultSelector() as selector:
                selector.register(proc.stdout, selectors.EVENT_READ)
                while True:
                    left = deadline - time.monotonic()
                    require(left > 0 and selector.select(left), "converter timeout")
                    block = os.read(proc.stdout.fileno(), 8192)
                    if not block:
                        break
                    log.extend(block)
                    require(len(log) <= 65536, "excess converter output")
            require(proc.wait(timeout=deadline-time.monotonic()) == 0, "converter failed")
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    versions = [line for line in log.splitlines() if line.startswith(b"ConvertWithMoss")]
    require(versions == [b"ConvertWithMoss 22.2.0"] and log.rstrip().endswith(b"Finished."),
            "unsupported converter or incomplete run")
    if args[-1] == "-pYsfcSourceType=1":
        require(log.count(b"Analyzing Performance: SK_Nine\n") == 1 and
                b"does not contain performances" not in log, "performance fallback")


def convert(source, source_sha, cli, pin, output, *, channels=1):
    trusted(source)
    trusted(output)
    parent = output.parent
    require(output.suffix == ".X7L" and parent.stat().st_uid == os.getuid()
            and not parent.stat().st_mode & 0o077 and not os.path.lexists(output),
            "choose a new .X7L file in an owned private directory")
    raw = read(source, 24*MIB)
    require(sha(raw) == source_sha, "wrong archive digest")
    files, zones = validate(raw, channels)
    with tempfile.TemporaryDirectory(dir=parent, prefix=".sk-") as temp:
        work = Path(temp)
        result = work / "library"
        # Stereo reads get only the X7L. Discard the extracted ZIP first.
        with (tempfile.TemporaryDirectory(dir=work) if channels == 2
              else nullcontext(work)) as stage:
            inputs = Path(stage) / "input"
            inputs.mkdir()
            for name, data in files.items():
                (inputs / name).write_bytes(data)
            run(cli, pin, FORWARD, inputs, result, work)
        target = result / "SK_Nine.X7L"

        def inspect():
            require(stat.S_ISDIR(result.lstat().st_mode) and contents(result, 1) == {target.name})
            return read(target, 32*MIB)

        payload = inspect()
        library(payload, zones, channels)
        if source_sha == FC:
            require(sha(payload) == REFERENCE, "diagnostic library mismatch")
        if source_sha == STEREO_ARCHIVE:
            require(sha(payload) == STEREO_REFERENCE, "stereo diagnostic library mismatch")
        for mode in (0, 1):
            with tempfile.TemporaryDirectory(dir=work) as stage:
                check = Path(stage) / f"check{mode}"
                run(cli, pin, ("-s", "ysfc", "-d", "sfz", f"-pYsfcSourceType={mode}"),
                    result, check, work)
                require(stat.S_ISDIR(check.lstat().st_mode) and inspect() == payload)
                reverse(check, zones, mode, channels)
    # Publish only the bytes checked above, atomically and without replacement.
    with tempfile.NamedTemporaryFile(dir=parent) as out:
        out.write(payload)
        out.flush()
        os.fsync(out.fileno())
        os.link(out.name, output)
    return sha(payload)


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--launcher", required=True, type=Path)
    parser.add_argument("--launcher-sha256", required=True)
    parser.add_argument("--stereo", action="store_true",
                        help="require nine stereo PCM16 44.1 kHz WAVs, up to 15 s each")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, interrupt)
    try:
        digest = convert(args.archive, args.archive_sha256, args.launcher,
                         args.launcher_sha256, args.output, channels=2 if args.stereo else 1)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, subprocess.SubprocessError, struct.error, RecursionError,
            EOFError, OverflowError, wave.Error) as exc:
        print(str(exc) if type(exc) is ValueError else "Invalid data or local conversion failure",
              file=sys.stderr)
        return 1
    print("Legacy X7L verified offline. Playback untested. SHA256", digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
