<!-- FILE: experiments/AX_OP1.md -->
# Private Studio One OP1 reload study

Run the review locally with Python 3 on macOS or Linux. Supply the exact AX A
Baseline song or its exact standalone VST3 preset, and a proposed new absolute
filename inside an existing private directory you own (0700). Use a trusted
local directory with no symlink ancestors. Keep the report private as it
contains paths.

```sh
python3 -B experiments/ax_op1.py "$source" "$private_dir/AX OP1 Trial.vstpreset"
```

The default run computes the result in memory. Compare the paths, source and
expected SHA-256, and the single change. Only after separate approval, repeat
with `--approve-export REVIEW_SHA256` using the reported review digest.
It binds the proposal and destination directory identity, but cannot
authenticate the reviewer. The CLI creates a new 0600 file exclusively.
A failed write may leave a partial file. Use only a successful readback with
the expected digest. No source is replaced or extracted to disk.

The observed CFX + FM EP baseline, repeat and restored VST3 presets matched.
The independently saved Part 2 FM-X OP1 Level change from 70 to 71 differed
at just byte 24251 (zero-based). DPFM starts at 120. Its little-endian
length 25020 excludes the eight-byte header, with payload at 128 and UIDT at
25148. The changed payload byte is 24123. These are measurements for this
revision only. The full input and expected result hashes are mandatory.

## Studio One recall evidence

The generated 25,448-byte preset recalled through Studio One’s **Load Preset File**
in a separate song with ESP VST3. CFX + FM EP Part 2 showed OP1 at 71 and OP2
at 90. The saved song’s embedded preset matched the generated file byte for
byte, including metadata. SHA-256 was
`2b4a727b94f783319088e5761cdc62cf78b37b5fca57cf062cfad3a300ed25f9`.
This supports only OP1 on the exact baseline. The OP2 edit has separate
project-state evidence but no standalone recall test and is unavailable here.
No playback, sound quality, Y2L mapping, MIDI or hardware result is implied.

## Local Designer

Choose **Change an existing Performance** and **MONTAGE M**, then use
**CFX + FM EP · FM-X preset** independently of the planning form. Choose the
exact 48,663-byte AX A Baseline song or its original 25,448-byte .vstpreset.
A matching display name is insufficient. Review the file and change, confirm
authorization, then request the download. Save to a new private location.
The browser controls download names and permissions. For exclusive 0600
output of the original one-step revision only, use the CLI above.

### Electric piano tone trials

In the local Designer, enter one short phrase such as **Make the EP warmer**,
**Rounder EP**, **Less bright electric piano**, **Brighter EP** or **Give the
electric piano more bite**. The browser selects one fixed recipe and keeps
the wording local. Mixed instructions and arbitrary parameter values are
unsupported. The original 71 trial is a separate selection. A ticket binds
the chosen recipe. Changing the wording or selection clears the UI review.

Prior ESP trials on this exact layered Performance identified Part 2
Algorithm 67 with OP1 modulating OP2. On firm attacks the baseline spectral
centroid was 712–773 Hz and the measured high band was 15.6–17.8%.

- Warmer uses 70 → 64. Observed centroid 613–700 Hz and high band
  12.1–15.2%, with slightly higher RMS. Recalled preset SHA-256
  `53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05`.
- Brighter uses 70 → 76. Observed centroid 965–1025 Hz and high band
  24.4–26.1%, with RMS about 0.6 dB lower. Recalled preset SHA-256
  `e73f17b3be1491c2320af6e0197f431f46ac27e445360b0fb3829d1ad791fe8b`.

These observations describe the earlier trials, not a listening guarantee.
Both edits replace only byte 24251. No gain compensation, controller,
mixer, effect or acoustic piano edits are applied. Load a separate preset
in ESP VST3 and turn Super Knob fully clockwise to hear the electric piano.
At zero the FM-X layer is silent. Compare soft and firm attacks. The
download is a layered preset, not a standalone Part or a match to a song.
The browser regression uses synthetic geometry and substitute hashes only.

The browser checks the selected file digest before sending its bytes to the
loopback Bridge for each step. No filename or server path is sent. The server
checks both full preset hashes and the exact reverse comparison in memory.
A random page nonce, exact origin and source digest bind each one-use ticket.
Tickets expire after five minutes or earlier on eviction, replacement or server
restart. The UI clears approval when the selection or workflow changes.
Revocation is best effort, so treat the nonce and ticket as private until expiry.
This is a local confirmation mechanism and provides no authentication against
other software on the same computer. Keep browser downloads and reports private.

Run `CHROMIUM_PATH=/path/to/chromium python3 -B -m unittest test_ax_op1 test_designer_op1`
for synthetic coverage. Browser tests substitute synthetic hashes in the test
page and server only. They do not load ESP.
