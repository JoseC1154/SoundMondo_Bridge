<!-- SoundMondo Bridge | documentation | source signature: smbridge-docs-v9 -->
# SoundMondo Bridge

**Working on sound design or conversion?** Start with [AGENTS.md](AGENTS.md) and the [Performance sound-design guide](docs/SOUND_DESIGN.md). They contain the shared design checklist, verified workflow, and test handoff.

Enter a SoundMondo profile number, browse that user's public sounds, and export a selected Performance as a MONTAGE M .Y2L library. Browsing and export use public data and send no MIDI. Local Check & Sync is a separate, confirmed temporary audition.

## Run locally

Requires Python 3.10 or later. The default mode needs an internet connection. Download this repository, open Terminal in the extracted folder and run:

```sh
python3 bridge.py
```

Open <http://127.0.0.1:8765> and enter the number at the end of a SoundMondo profile link. Pick **Export .Y2L** beside a sound. No archive download is needed. To use an already-downloaded copy of the verified converter, run `python3 bridge.py --forge-html /path/to/ysfc_forge_sysex_converter_v1_74.html`.

## Strict offline startup

Use a trusted local folder with two already obtained, unmodified converter
files. Name the Forge v1.74 copy `forge.html` and Library Builder v15.93
copy `merger.html`, or pass both paths directly. Run one of these commands.

```sh
python3 bridge.py --offline --cache-dir ./engines
python3 bridge.py --offline --forge-html ./converter.html --merger-html ./builder.html
```

Both SHA-256 pins in `bridge.py` must match before startup. Explicit paths
override the corresponding cache entries. A missing, changed or unreadable
engine stops startup. No download, automatic cache creation or fallback occurs.
Keep the upstream files outside Git. Use regular local files of at most
5,000,000 bytes on a POSIX system with descriptor-relative no-follow support.
Use physical paths without symlinks or `..` components. Avoid remote mounts
and cloud placeholders, which can trigger operating system transfers.

Open the printed loopback URL. Use **Library** for local files. Public
SoundMondo queries return HTTP 503 in offline mode. The page restricts
network requests to its own origin and disables external links. Existing
MIDI permissions and confirmation steps still apply. This mode controls
Bridge operations, not other software or operating system network activity.
Use a trusted Python environment and application directory.

**Cache alone still permits catalog access.** With `--cache-dir` alone,
Bridge requires both local engines but keeps the catalog enabled. Without
either switch the usual startup Forge and on-demand Merger behavior remains.

### Readiness and build identity

Settings shows a runtime snapshot at page load. The local read-only
`GET /api/capabilities` reports offline mode, each engine's verified source
or unloaded status, a startup NumPy import and array check, and an optional
manifest result. A verified cache means the in-memory engine passed its
pin on load. Restart to check replaced files. NumPy is optional for core
Bridge tasks. Its check does not qualify audio software or hardware.

Offline startup skips Git and reports unknown revision and checkout state
in `/api/build`. An optional `--build-manifest PATH` accepts at most 512
UTF-8 bytes with exactly three unique JSON keys. Set `schema` to
`bridge-pair/1`, and `bridge.py` and `index.html` to their lowercase
SHA-256 hex digests. The unsigned match ID derives from both local files
at startup. It covers neither other files nor the browser's cached page.
It never establishes authenticity, Git revision or clean status. Bad input
reports `unverified` without returning supplied fields or file paths.

## Load on MONTAGE M

Copy the downloaded .Y2L to a USB drive and load it as a **Library File**, not a backup. Audition the imported Performance on the instrument before relying on it. Some sounds reference user waveforms, arpeggios, or other content not contained in the public SysEx. The converter can block those instead of guessing at missing data. Only supported MONTAGE/MODX-family input is offered for export here.

## What runs where

The server binds to localhost only and requests public Yamaha data without credentials. A checksum pins the exact [YSFC Forge v1.74 converter](https://github.com/YSFCforge/ysfc-forge/blob/main/tools/ysfc_forge_sysex_converter_v1_74.html) used for binary writing. The unmodified source is fetched at startup (or read from your local copy), and a small in-memory adapter runs the conversion in an isolated browser frame. The converter is not bundled or redistributed here; see [upstream licensing and attribution](https://github.com/YSFCforge/ysfc-forge/blob/main/NOTICE.md). No sound files are stored by the Bridge or included in this repo. This is an independent project, not a Yamaha product. If Yamaha changes its public listing interface, browsing may stop until the connector is updated.

## Library Builder preview

1. Run the Bridge locally as above. Search for a public Performance by ID or by its
   `https://soundmondo.yamahasynth.com/voices/...` link, or browse by numeric user ID.
2. Choose **Add to Library** for each Performance. You can also import several local
   `.syx` files; they stay on your computer. Use the arrows to set the order.
3. Name the library and choose **Export combined .Y2L**. The name is the download
   filename. On your MONTAGE M, use **Utility → Contents → Load → Library File**.
   Test in a free library slot and choose that library in Category Search.

The preview limits a collection to 32 sources. It skips byte-identical SysEx,
keeps same-named but different sounds, and stops the entire export if one
conversion fails. Download SYX saves the unconverted stream. A successful
conversion does not guarantee identical playback on hardware. This preview
does not rename individual Performances internally or export User files.

Upstream v1.74 converts one Performance per library; its bulk action returns a
ZIP of individual libraries. Bridge passes those converted files to the upstream
Library Builder v15.93, which is fetched only as needed, then checks the output
names, count and order. Both HTML files are checksum-pinned and run in sandboxed
frames; neither upstream tool is vendored or edited on disk. The standard
upstream pages remain usable independently. See the
[upstream license and notices](https://github.com/YSFCforge/ysfc-forge/blob/d0dcf02242970ebaa0e6efca09c5248ffe064c31/NOTICE.md)
and the corresponding copies here. Use `--merger-html PATH` to supply a local
copy of the verified Library Builder.

[Yamaha's MONTAGE M OS v3.0 release notes](https://usa.yamaha.com/musical-instruments/keyboards/explore/montagem-update/update.html)
confirm the installed library limit increased from 16 to 24 `.Y2L` files. That
hardware limit is separate from the Bridge's 32-source preview limit. The [MONTAGE M manual](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0320.html)
distinguishes Library (.Y2L), User (.Y2U), and Backup (.Y2A) files. Don't rename
a file to change its type or load a User file as a quick audition.

## MIDI and private sounds

The MIDI connection preview requests Web MIDI SysEx permission, lists available
input/output ports, and updates when devices reconnect. **Start capture** only listens. **Read current
sound** sends one request for the current Performance (Device Number 1) when
exactly one MONTAGE M Port 1 input and one Port 1 output are connected and
selected. The same rule applies to every audition and Sync. Connect only one
keyboard. Port names and manufacturers must match (ignoring case and extra
spaces). Use a full MONTAGE M Port 1 label, optionally prefixed by Yamaha.
Both manufacturers must be Yamaha (including Corp. or Corporation) or both
blank. Check the displayed output in the confirmation. Labels cannot
establish physical identity. A selection
change or loss of the unique pair interrupts a transfer. Other MIDI actions
are disabled during checking, confirmation, capture and transfer. Legacy
preparation waits up to 30 seconds per external step and drops late results
after cancellation. Changing the originating pair discards its capture.
Read requests ignore replies before dispatch and events timestamped earlier.
There is no transaction ID to distinguish a second dump arriving after
dispatch, so close other MIDI applications and verify the title. The response stays
local; the app checks block boundaries, lengths and checksums before enabling
`.syx` download. The read command does not write a Performance or send Store. Port
selection uses the OS port label, not hardware identity verification. See Yamaha's
[MONTAGE M Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=212)
for the M-generation message format.

### Check & Sync

Choose **Check & Sync** on the public sound or Library Builder row. The
row checks the file even with no MIDI connection. Use **Open MIDI settings**
to select ports if needed, then check again. Size alone never qualifies a file.
Native Sync requires an exact reviewed SHA-256 and packet checks. Pinned
MODX trials require exact source and Forge fingerprints. General MODX AWM2
uses the conversion preflight below. After confirmation, legacy Sync also
checks the starting state and final conversion before any write.

Save unsaved edits and lower monitoring volume. Verify the name and Port 1
destination before confirming. Keep the keyboard untouched until automatic
readback finishes. The optional Settings file picker and **Audition** use the
same guarded native transfer. No path sends Store.

**Download readback** on a row saves only that transfer's checked reply.
Compare exact, missing, changed and additional address blocks. Differences
are diagnostic. Missing or wrong-size expected blocks prevent both row
and Settings downloads. Complete replies with changed values or extra
blocks remain available for diagnosis with recall marked unverified.
Even exact blocks cannot establish how the sound plays.
Settings identifies the latest capture separately by number and origin.
Cancellation before writing can leave a previous capture available there.
Changing ports, starting a replacement capture or attempting a write
invalidates the old download. Internal Init checks never become downloads.
If interrupted, treat the buffer as unverified. Select a preset to recover.
On the same pair after a failed write or readback, a manual retry must
contain the attempted transfer's addresses and block sizes. A successful
retry saves a separate Settings snapshot and leaves the failed row unchanged.
Standalone reads and passive captures require the observed Performance and
Part Common layout and valid framing through the footer. Each Part identified
by AWM2, FM-X or AN-X data requires its own shared Part Common blocks
([MONTAGE M Data List, p. 219](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=219)).
Without a candidate, these checks cannot establish the complete engine
inventory or detect a Part absent from both Common and engine data.
For a fresh manual snapshot after edits, use **Read current sound → wait
for read complete → Download capture .syx**.

Only publicly listed sounds are available over the Bridge's browser. A
performance found by ID must also appear in its owner's public list; that
verification checks up to 10 pages. Broader name/username search, private
authenticated browsing, per-Performance renaming, and diagnostic export are
not included in this preview. GitHub Pages is an informational page, not a
conversion host: the direct web request to Yamaha doesn't grant its origin CORS
access. Keep private sounds local; no login or credentials are needed.

App source signatures: see the `source signature` markers in the application
files. Review exact changed lines against the previous version in Git.

Run `node --test test_midi_safety.cjs` for fixture-free mock MIDI checks.

### Public Sync preview

Find SoundMondo Performance **150280**, **NordLead2 Voice**. **Check & Sync** verifies the exact public native dump before asking to replace the temporary sound. Select MONTAGE M Port 1 for both directions and choose a factory
preset with no unsaved edits first. Look for **NL2 Voice** on your M6. That is the actual title
embedded in the native Performance. One public sound is enabled for this
native experiment. See the separate legacy rules below.

### Legacy Sync development probe (offline only)

`python3 legacy_sync_probe.py SOURCE-MODX.syx TARGET-MONTAGE-M.syx` checks
selected common and Part field encodings against a known-good hardware
readback. It validates MIDI framing, edit-buffer boundaries, checksums and
unique addresses; it prints a report, never writes a MIDI file, and has no
access to a MIDI device. It checks only the title, volume, pan, selected
Part switches, AWM2 Element amplitude and tuning, and Part insertion
effects (not all global effects). Pass
`--forge-waveform-map PATH` to compare preset waveform references using the
checksum-pinned external Forge table. A passing result is not proof of a complete conversion.

The Ruben Salsa reference confirmed 383 mapped fields, including 22 active preset waveform IDs and
192 insertion-effect parameters across the Performance
and Parts 1, 2, 3 and 8. The arpeggio master switch differed between the
source and the reference, so future conversion must not silently guess that
policy. Remaining AWM2 parameters, global effects, scenes and external dependencies
still need validation. Reference captures are not included.

Field and packet references: [MODX Data List](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf#page=197)
and [MONTAGE M Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=216).

### Native packet generation (offline only)

`python3 legacy_m6_blocks.py SOURCE-MODX.syx M6-READBACK.syx --forge-waveform-map PATH`
generates individual native MIDI packets from the original MODX data and
compares their wire bytes with an independent M6 capture. It prints a summary
only. It does not build, export, or send an entire Performance.

On the original Ruben Salsa pair, all **40 generated packets** matched:
five names, 13 effect parameter blocks (including global effects), and 22
active preset AWM2 oscillator blocks. All 80 checked common scene fields
also matched. These are only parts of the 1,229-packet reference; they do
not cover effect routing, complete scenes, the remaining AWM2 parameters,
external assets, or arpeggio behavior. MODX+ does not have an independent
end-to-end test yet. This tool is not used by the Bridge's Sync button.

Envelope and filter comparison extends the original 40-packet test: all 22
independently generated pitch packets match too (62 total). The same offline
run checks 12 Part insertion-routing fields. The amplitude and shared
filter/EQ/LFO candidates expose level- and filter-scaling breakpoint differences rather
than silently copying the reference. The captured filter block also has two
unmapped bytes beyond the shared fields. A matching subset never enables
MIDI output. The report lists uncovered reference addresses and other
readiness blockers, including the unresolved arpeggio master difference.

A separate comparison using the published Forge v1.74 breakpoint caps
explains every observed scaling mismatch in this fixture. It is not applied
to the generated packets; preserving the original breakpoint values and
matching the imported Forge version are different policies. See the
[upstream amplitude cap](https://github.com/YSFCforge/ysfc-forge/blob/d0dcf02242970ebaa0e6efca09c5248ffe064c31/tools/ysfc_forge_sysex_converter_v1_74.html#L3674-L3678)
and [filter cap](https://github.com/YSFCforge/ysfc-forge/blob/d0dcf02242970ebaa0e6efca09c5248ffe064c31/tools/ysfc_forge_sysex_converter_v1_74.html#L3784-L3788).

Add `--layout` to the offline block comparison to check source-derived Performance
common and per-Part switches, keyboard ranges, mix and pitch fields. This mode
does not synthesize missing native bytes. On the Ruben Salsa reference, 105 of
110 fields match. The five differences are the Performance and four active
Part Arp switches: the source has global on / Parts off; the M6 readback has
global off / Parts on. Neither enables Arp on those Parts as captured. That does
not establish how later Arp toggles or changes to Scenes will behave; the probe
does not change the switches or choose a conversion policy. Readback packet
counts are grouped by role; absence of a matching legacy Part is not evidence
that an M6 block is safe to omit. No export or Sync is enabled by this diagnostic.

### Forge intermediate experiment (offline only)

`python -B legacy_forge_readback.py path/to/forge-dpfm-record.bin path/to/m6-readback.syx`
checks the first DPFM Performance record extracted with the pinned Forge v1.74
`firstDpfmBlob(buildY2LForItem(item, gate))`. The tool expects the exact legacy
pure-AWM2 layout, not a full Y2L file. For Ruben Salsa, the original MODX bytes
were passed through Forge without giving Forge the M6 reference. Converting
the resulting element state, amplitude, pitch and filter/EQ/LFO rows into MIDI
packets matched all 256 corresponding readback packets, including disabled
elements and the 108-byte native filter rows. This is evidence for a shared
conversion path, not a complete transmit payload. The Forge record's global
Arp flag is on while the M6 readback flag is off; Part Arp flags for initialized
slots 4–7 also disagree. Do not send either set of values on the strength of
this result. Oscillators, remaining Part/common/scene blocks, dependencies and
full framing are outside this diagnostic; no export or Sync behavior changes.

The expanded experiment also reconstructs 64 preset oscillator packets and
256 Part controller packets: all 320 additional packets match the same M6
readback. The diagnostic separately checks 16 insertion side-chain values and
576 documented Part Scene words; all match, but the Scene checks do not
establish memorization behavior or cover the full Scene packet. This supersedes
the earlier exclusion of oscillators and Part controllers from the diagnostic,
not the no-Sync guard. No oscillator using an external waveform is accepted.


The earlier offline comparison recreated 1,102 of the 1,229 Ruben Salsa
readback packets exactly when run with `--original`. The expansion includes
all 64 complete Part Scene packets, Part names/mix/pitch-EQ, and Performance
name/knob labels/controllers. Thirteen verified effect packets come directly
from the original MODX source and are counted only once. The readback is a
comparison fixture, never input to packet generation. These matches do not
prove Scene recall, Arp behavior, or a complete safe temporary-buffer send.
The report lists unresolved addresses by block. No legacy Sync is enabled.


The expanded offline check recreates 1,154 packets exactly, with 70
readback addresses not generated and five generated packets different.
It adds common Scene, Part switch, Arp, LFO, zone and key-controller rows.
The original MODX vs Forge comparison finds additional Arp behavior gaps,
including trigger timing and random SFX on some Parts, and gate-time rate
on Part 8. Matching the imported M6 readback does not prove preservation
of the original sound after edits. The diagnostic rejects original MODX
User/Library Arp references rather than treating their numeric IDs as
MONTAGE M presets. Direct Sync remains disabled for this Performance.

The offline checker also reports a separate source-preserving Arp candidate.
It takes timing, switches, rate offsets and preset selections from the original
MODX dump, not from the capture. It rejects non-preset Arps, out-of-range fields,
and Arp scene recall outside this check's scope. Its comparison against the
library-loaded readback is reported separately: a byte mismatch there does not
mean the source values were wrong. This is not a complete dump or a MIDI send.

The native envelope audit checks the ordered block addresses and sizes of the
recorded eight-element AWM2 layout and lists missing candidate addresses. The
common prefix also matches the known native Soundmondo example. This check is
not evidence that any missing block can be omitted, nor authorization to send.
In particular, the Performance Flag packet contains model-specific words beyond
the documented flag; their values differ between the two native examples.

A second offline check maps the legacy Common Super Knob and A/D motion lanes
and sequences to the MONTAGE M addresses. It keeps explicit source values
(where a library import may initialize different values), uses documented
initial values for new grid, loop-start, delay and fade fields, and folds
curve direction into each step type. Missing rows, unknown lane/curve values,
unsupported Arp sync and non-preset curves are rejected. The report separates
address coverage from byte matches and checks the mapped master/Super Knob
switches separately. It does not produce a sendable Performance.

The Common core diagnostic additionally encodes six source-derived rows for
Arp settings, Master EQ, Motion offsets, Super Knob, and A/D and USB audio
routing. It preserves documented source values, including the EQ high-band
shape and LED enum, and rejects unmapped audio routing and non-neutral
motion offsets. Two of the rows differ from imported-library readback;
this remains a diagnostic, not a general converter or send list. Partial
Common mix/CC fields are checked separately instead of inventing the rest
of those blocks.

Yamaha's MONTAGE M Data List (p. 220, Bulk Dump Block) expressly permits
receiving some rather than every Performance bulk block between the
documented header and footer, provided no unrelated block is included.
This supports investigating a smaller temporary-edit-buffer audition
without manufacturing reserved Performance Flag bytes or inactive blocks.
It does not establish how omitted settings initialize, which active
settings must be supplied, or whether our candidate recalls correctly.
Do not enable legacy Sync on the basis of this documentation alone.

### Pinned partial audition candidate and guarded trial

`legacy_audition_candidate.py` assembles one candidate for the original
MODX Ruben Salsa (131049) from pinned original SysEx and the pinned Forge
v1.74 DPFM record. It accepts no capture bytes when constructing the
candidate. The exact eight-slot allowlist permits only relevant Performance
edit-buffer packets, validates each checksum and size, combines documented
version and boundary markers, and checks internal active Parts 1, 2, 3 and 8.
Common mix now includes source routing, monitor level and master-effect
envelope follower settings plus documented M-only defaults. This complete
Common mix block independently matches the M6 library-import readback.
Original Arp/motion data is retained, not replaced with imported values.

Eleven rows are deliberately omitted: Common controller bulk (contains
reserved fields), VCM rotary parameters (rotary switched off), the reserved
Performance Flag row, and insertions on four explicitly disabled Parts.
A clean, manually selected Init Normal (AWM2) preset with PART VOLUME
lit is the baseline, not the existing Ruben Salsa library. The baseline must be read
from the actual M6 and independently checked for single internal AWM2
Part, matching mapped Common controllers, rotary/grid disabled and motion
control flag off. The omitted settings' post-receive behavior is still
unknown. The Python module itself never transmits MIDI. There is a local-only,
one-sound **Check & Sync** button for public MODX Performance
131049 (owner 6460). It does not enable general legacy Sync. After an
explicit temporary-buffer confirmation, it reads the current Performance
and verifies one of two exact independently validated clean baselines, the original
SysEx, the pinned Forge record, and the generated candidate fingerprint.
A second accepted baseline differs only at one Common mix byte that is explicitly replaced; all 24 mapped controller fields must still match. It rechecks the starting state before sending 1,218 Performance-only
packets at 8 ms intervals, then requests a readback and reports the exact
block match count. No Store command is sent. Any connection change or
baseline mismatch cancels before write, or stops an in-progress transfer.
The live readback is only a diagnostic, not proof of audible equivalence.

For the first hardware trial, save all unsaved edits, select factory Init
Normal (AWM2), light PART VOLUME, set Super Knob to 512, set monitoring low, connect exactly one
MONTAGE M Port 1 input/output pair, and leave the keyboard untouched
through the readback. Click **Check & Sync**, confirm the warning, and
only play after transfer completes. Compare with the working imported
Ruben Salsa and download the readback .syx for verification. Select a
different preset if the sound is wrong. No automatic Store or overwrite;
unverified legacy sounds retain the existing export-only route.

After updating, stop the old Python Bridge server with Control+C, restart it,
then hard-refresh Chrome. The manual Ruben Salsa path was tested successfully
on Jose’s M6; this is not general MODX compatibility.

#### Optional automatic preparation (experimental, hardware test pending)

To avoid manually selecting Init and entering Super Knob 512 each time,
load one of the independently verified Init capture files into **Optional
automatic Init setup** once. The Bridge recognizes only the exact two
approved capture fingerprints. It stores the bytes locally in your
browser, never in the repository, and **Forget verified Init** clears
them. This is optional; the existing manual path still works.

When the current Performance is not already one of the verified clean
states, the Bridge confirms temporary replacement, validates the pinned
Ruben Salsa conversion before writing anything, and re-reads to catch
intervening changes. Only then does it send the remembered factory
capture, read it back, and proceed with Ruben Salsa if the actual
readback is exactly one of the verified clean states. If initialization
fails or the connection changes, the trial stops; no Store is sent.
A valid current clean state skips the initialization write entirely.
This path has passed simulated MIDI checks, including cancellation,
manual testing, automatic preparation, and failed initialization.
Automatic preparation from Dystopian Brass was hardware-verified on Jose’s
M6, and the resulting readback was byte-for-byte identical to the original
manual trial. The initial manual Ruben Salsa trial succeeded:
Jose confirmed actual playback, 1,214/1,218 transmitted blocks matched
exactly on readback, and the four differences were restricted to disabled
Parts. All 24 mapped Common controller settings matched.

### CJ Worship Pad effect audit (offline only)
Yamaha [MODX Data List](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf#page=144)
and [MONTAGE M Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=157)
document matching Rev-X Hall, G Chorus, Tempo Cross Delay, and Cross Delay
type IDs and parameter ordinals. The separate audit verifies all six
new effect rows and 144 parameters against the Forge intermediate, without
changing the live allowlist. CJ Pad uses non-default undocumented legacy
30 4B 00 trailing bytes and different Common controller values. Neither
the MODX nor MODX+ parameter table specifies those trailing byte meanings;
they cannot be inferred from a successful default-state sound. The second
trial below uses the independently verified Forge library behavior rather
than claiming full recovery of those undocumented original settings.

### Common controller audit (offline only)
The MONTAGE M Data List p. 231 identifies 43 two-byte words at 06 00 03 00.
The separate `legacy_common_control_audit.py` audit independently checks 15
legacy controller numbers and eight scaled assignable-knob values against
Forge; slider mode is checked directly from the legacy source (24 total).
It inventories the remaining 19 native words, including two reserved ones,
without building a packet. Ribbon grid destination/steps have contextual
limits; the numeric checks alone do not validate their meaning.

Initialized and imported M6 readbacks can differ from documented defaults:
the UI knob mode and multi-knob function change across reads, the grid
destination can be 1 even with grid mode off, and reserved offset 0C can be
nonzero. Do not copy these observations into a generic write sequence.
CJ Pad's eight Common knob values differ from Ruben's clean baseline.
The source-to-Forge checks pass for both sounds. The native CJ library
capture independently confirms all eight imported link switches are on,
and the entire 45-word Forge Super Knob row matches. That verifies the
imported behavior, not the undocumented original source bytes.

### Second guarded hardware trial: CJ WorShip Pad (75228)
A separate pinned candidate, not a general legacy allowlist. Source and
Forge record fingerprints, complete native packet shape and candidate
fingerprint must match. The verified factory Init capture remains required
before any write, via the tested automatic setup or the manual path.
The documented 43-word Common controller row uses 24 mapped source values
and published defaults in native-only fields (grid off and reserved words
zero), rather than copying any capture data. All 160 element blocks match
the imported M6 reference after restoring six original element groups;
all thirteen effect bodies and six further Common rows also match exactly.
The 675 candidate packets omit rotary and opaque Performance Flag. The
remaining differences from the imported library are documented source
arpeggio/motion values and native UI controller defaults; the candidate
uses imported Forge Super Knob link/LED behavior rather than guessing the
nonzero undocumented original extension. No Store command. Hardware
verification still pending; compare with your existing CJ library sound
at low monitoring volume and send the completed readback capture. Six
simulated flow cases passed for both pinned sounds. See the general compatibility gate below for other MODX rows.

### Offline compatibility classifier (development only)

`legacy_awm2_compatibility.py SOURCE.syx FORGE-DPFM.bin` checks the exact
observed legacy AWM2 source inventory, engine/slot layout, independently
verified preset-waveform pairs and effect bodies, source-vs-Forge Part,
Arp, motion, oscillator group, pitch, amplitude, filtered field and controller
state, and the full native Performance envelope. It returns a diagnostic
JSON result but does **not** expose MIDI bytes or enable a Sync button.
The two hardware-proven pinned candidates regenerate identically.
A new-source candidate remains offline until independently tested on hardware.
CJ's undocumented Super Knob import exception belongs exclusively to its
already verified source/Forge fingerprints; unknown state fails closed.

The classifier currently rejects unverified waveform ID pairs/effect parameter
combinations and unsupported mixed engines. Four previously supplied mixed
engine examples are rejected; this is not blanket MODX compatibility.
The opt-in regression suite uses separately supplied local fixtures:
`SMBRIDGE_FIXTURE_ROOT=/path/to/fixtures python3 -m unittest test_legacy_awm2_compatibility`.
The fixture recordings themselves are not included in Git.

### Third guarded one-Part hardware trial (not yet verified)

String Creator~1 (public SoundMondo tutorial ID 93680, owner 32) is a MODX
AWM2-only sound with three active Elements, no external waveforms and Arp
off. The reusable classifier builds its complete 261-packet temporary
candidate; the guarded endpoint only accepts the exact audited source,
Forge record and previously verified factory Init. It independently
checks the two additional factory waveform ID pairs against both Yamaha
waveform lists, new shared effect parameter combinations against the
published range tables and Forge records, and 13 Part plus one Common
controller destination, source, curve, polarity and ratio assignments.
VCM Compressor 376's obsolete OUT/GR meter-view cell is zero on MONTAGE M;
all audio-bearing parameters are preserved. No hardware success is claimed
until a live round-trip and audible controller check. Other unknown sources
remain offline. No Store, external port, custom waveform, or arbitrary
source is enabled.


### General MODX AWM2 experimental Sync preview (Parts 1–8)

The three hardware-verified legacy trials (Ruben Salsa, CJ WorShip Pad and
String Creator~1) retain their exact source and candidate fingerprints.
Other MODX rows offer **Check & Sync**. This is a reusable
compatibility gate, not a claim that every legacy sound is compatible.
Local MODX .syx files of a supported record size can also be queued in
the Library Builder and checked via the same button.

The local server checks the complete recent MODX AWM2 packet inventory
(contiguous Parts 1–8 with eight Element slots each), the exact Forge v1.74
record shape, documented preset waveform/effect mappings, oscillator and
controller assignment semantics per Part, Part LFO settings, and native
MONTAGE M packet envelope. The preview rejects external waveforms, mixed
engines, unknown mappings or nonzero undocumented oscillator fields,
active Arps or Arp presets, Scene recall, active Motion Sequence lanes,
external MIDI Zones, noncontiguous Parts and Parts without Keyboard Control.
The MODX+ and original MONTAGE formats are not enabled by this preview.

Preflight returns only a candidate SHA-256, byte size, packet count and
Part count. An unsupported sound is rejected before confirmation or any
MIDI write. The normal confirmation and verified clean Init checks still
apply; the server rebuilds the same candidate after checking the clean
baseline, and the browser validates its exact fingerprint and Part-specific
wire envelope before any write. The automatic Init path is unchanged.
Readback is diagnostic; there is no Store command. Save current edits
before confirming and keep monitoring volume low. Passing an offline check
does not establish audible or complete real-keyboard compatibility.

Poly Sine (SoundMondo 88583), one Part and one Element, passed the reusable
gate on real M6 hardware: all 261 transmitted packets matched and the
player confirmed the sound. The expanded 2–4 Part gate passes simulated
flows with deliberately constructed layered parameter fixtures. A new
two-Part Sine + Soft Ensemble sound, Layered Sine Pad, passed its local-file
workflow and the real M6 hardware test (all 399 transmitted blocks
matched; the player confirmed both layers played). This is a simple
original layered test sound, not a copied song or a verified public
multi-Part conversion. Independently examined public multi-Part examples
with undocumented oscillator data or Arp/Scene dependencies remain
blocked by the compatibility gate. Do not broaden this gate by ignoring
unknown values.

Test fixtures remain outside the repository; SMBRIDGE_FIXTURE_ROOT enables
fixture tests. With the verified Forge local server running, set BRIDGE_URL
and use node test_legacy_awm2_generic_browser.cjs. SMBRIDGE_SCENARIO selects
single, synthetic2, synthetic3, synthetic4, designed2, or designed3. The
last two scenarios use the same local Library Builder action the player uses.


### Expanded instrument waveform catalog (preview)

The general gate now recognizes 1,825 independently matched legacy-to-M
preset instrument waveform IDs, 1,801 more than the previous limited
mapping table. This does **not** mean 1,825 Performances are verified.
The numerical IDs are matched by unique, identical Name, Main Category,
and Sub Category in the complete Yamaha [MODX Data List](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf#page=62)
and [MONTAGE M Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=66)
waveform lists, then independently cross-checked with Forge v1.74's
EXACT_NAME mappings. The catalog excludes ambiguous names/IDs,
drum and sound-effect/loop categories, and unknown external banks.
Existing hardware-verified pairs remain intact. Every actual Forge
record must still have the exact expected target waveform, and all
other compatibility checks remain mandatory.

Reproduce the catalog using:
```bash
pdftotext -layout modx_en_dl_d0.pdf modx.txt
pdftotext -layout MONTAGE-M_data_list_En_H0.pdf m6.txt
python3 audit_waveform_catalog.py modx.txt m6.txt /path/to/verified-forge.html
```
The complete lists used contained 6,347 MODX and 7,647 MONTAGE M entries.
Only numeric ranges are stored, not manual text or sample data.
A new original three-Part Warm EP Str Pad fixture uses EP1 Sw, Sect Strgs
Soft St and Soft Ensemble St at independent Part volumes 74, 40 and 45.
It passes the full local-file simulation with 537 matching transmitted
blocks. Hardware audition is still pending. Unknown Arp, Scene, Motion,
Zone, reserved fields, controller destinations and effects continue to
reject rather than guessing. The original and converted test data stay
outside the repository.


### Designer request preview (local only)

Choose **Entire Performance** for the existing two-layer proposal using
“warm” or “bright” keys with a “slow” or “soft” pad. **Single playable Part**
accepts a free-text request. To **Change an existing Performance**, name the
source revision, choose Add (empty slot), Replace or Refine (occupied slot)
and select Part 1–16. Parts 9–16 need a separate playing strategy.

POST `/api/designer-plan` still accepts `brief` and `model` alone or with
`scope: "performance"` for a `performance/1` proposal. Scope `part` takes
the same two fields. Scope `modify` additionally requires integer `target`,
`operation` (add, replace, refine) and text `reference`. Both Part modes
return a transient `designer-request/1` receipt. They validate fields only.
The text is not interpreted and the reference never opens a file.

Other future downloads require authorized sources, model and slot
verification, gain, attack, effects, polyphony and intentional controller
checks, plus audition. For changes, require the exact source and compare a
separate revision to preserve all other Parts and shared behavior. This
planning step creates no files, saved revisions, mixer changes or MIDI messages.

### Designer single-Part export (local preview)

Select **Single playable Part** and **MONTAGE M**, type **soften the keyboard
attack**, then choose an authorized 8,682-byte one-Part MODX AWM2 source
in the separate draft panel. Use **Check source and request draft**. Review
the name, source hash, any inherited assignments and the explicit Common
Portamento change if on. Cancel if unsure. Part Portamento must be off.
The [recipe restrictions](synth_intelligence/SOFT_ATTACK.md) apply, including
rejection of direct attack assignments.

The local Bridge accepts size-limited binary requests at `/api/attack-export`
for source metadata, a provisional MODX draft and a final comparison. The
browser uses the pinned Forge frame twice. Both downloads stay hidden until
the exact draft and fresh Performance record pass independent conversion
checks. The Bridge validates the entire .Y2L against the pinned Forge v1.74
single-Part writer. It checks the six contiguous sections, one EPFM index
and its exact DPFM record, including both names, with no trailing data.
The header, gap and four ancillary chunks must match their fixed hashes.
The browser compares the full library SHA-256 with the local verification
receipt before offering either download. The only intended
payload edits are +4 attack steps per enabled Element and the confirmed
Common switch if applicable. Save the MODX .syx and MONTAGE M .Y2L as
separate files. Their internal Performance name stays unchanged. This
does not authorize Sync or establish playability, loudness or hardware recall.

Run `python3 -B -m unittest synth_intelligence.test_recipe_export` for HTTP
checks. With Playwright and Chromium available, run
`python3 -B -m synth_intelligence.test_recipe_export` (optional `CHROMIUM_PATH`).
The browser smoke test uses synthetic records, a converter stub and a
stand-in for successful candidate conversion. Set `ATTACK_FORGE_HTML` to
an existing checksum-matched converter file to also test its container writer
with synthetic records and production hashes. Real source qualification
remains separate. See [the validated layout](synth_intelligence/SOFT_ATTACK.md#library-evidence).

### Sound Designer: layer-volume mixer (preview)

1. Import an eligible local MODX AWM2 .syx file into Library Builder.
2. Click **Sound Designer** on its row. The Bridge checks the original
   with the same general compatibility gate and displays its actual
   Part names and current 0–127 volumes.
3. Adjust one or more independent layer sliders, then **Verify mix**.
   The server creates a separate checksummed draft, converts both the
   original and draft through the pinned Forge pathway, and verifies
   that the only changed native Performance parameters are exactly the
   requested Part volumes. The original file is never changed.
4. **Download draft .syx** saves a separate file. **Check & Sync draft**
   uses the reviewed candidate fingerprint and existing MIDI confirmation
   and temporary edit-buffer safety checks. Moving sliders never writes
   MIDI. Reset restores the original values; any change invalidates the
   previous verification. The server does not save files or open MIDI.
5. Keep monitoring volume low and save any current edits before you
   confirm audition. There is no Store command.

First scope: already-compatible MODX pure AWM2 Performances, contiguous
Parts 1–8, imported as local files. This is a draft mixer, not yet a
native MONTAGE M editor, an FM-X/AN-X mixer, or a real-time controller.
In the original three-layer Warm EP Str Pad test, changing Part 3 only
from 45 to 15 preserved **every other converted payload byte**, including
Warm EP 74 and Soft Strings 40, waveform IDs, Scenes and controllers.
The simulated MIDI test verifies all 537 packets and rejects a stale
review fingerprint before reading or writing the keyboard. Other
eligible layouts are not pinned by sound ID.

### Native FM-X reference audition (preview)

A reviewed, user-supplied MONTAGE M capture can contain native FM-X
operator and insert/system-effect settings that the MODX AWM2 converter
cannot reproduce. The first reviewed native draft, JC FM Romance,
preserves the user's three FM-X keyboard Parts and effects, brings in
their supporting pad, and mutes the unrelated instruments. The source
capture stays unchanged; all other Parts remain present but muted to
avoid guessing at undocumented engine/Scene links.

Import the separately supplied native SYX into Library Builder and
choose **Check & Sync**. Confirm **JC FM Romance** only after saving edits
and lowering monitoring volume. Wait for the automatic readback.
The native preview has 1,163
packets; exact hardware recall is pending. This is not a generic native
editor or a legacy FM-X converter. No raw user capture or preset data is
bundled in this repository; the browser simulation uses a separate
authorized fixture root.


### Eight-Part legacy preview and native stock keyboard blend

The general legacy AWM2 path now accepts the exact recent MODX layouts
for contiguous Parts 1–8 (instead of 1–4). The preflight and independent
browser packet-shape validation scale to this Part count; each Part is
still audited individually, including Common-to-Part knob assignments
for Parts 5–8. No acceptance change for mixed engines, unknown effects,
external samples, Arp/Scene or active Motion Sequence. For example the
user-supplied five-Part reference still fails Arp Scene verification; the
Part-count expansion alone cannot make that Performance compatible.
The separate 5–8 fixtures pass preflight, HTTP and simulated MIDI tests.
JC Eight Layer Test includes a Common assignment to Part 8 and passed
1,227-packet simulated recall before the hardware trial.

JC FM Velvet Grand is another exact reviewed native local file. It
combines the user's FM-X EP and stereo attack layers with the previously
captured factory CFX grand (full 18-element engine) and factory FM-X EP
(the complete stock native Part data). The guitar and organ slots are
replaced, bass and Syn Voice are muted, and the supporting pad remains
quiet. Former organ Common controller destinations are disabled rather
than applied to the replacement EP. The exact native 1,191-packet file
can use the same **Check & Sync** workflow.
It contains no published patch bytes and is not a generic native or
legacy FM-X converter.

#### M6 hardware results on 2026-12-27

These results cover the two tested files. The evidence comes from MONTAGE M6
readback comparisons and player feedback. Firmware was not reported.

- **JC Eight Layer Test (legacy AWM2).** The 42,219-byte source contained
  592 packets. The converted candidate contained 1,227 packets. The M6
  returned 1,229. All 1,227 expected packets matched
  exactly in order, with zero missing or changed. The two additional blocks
  were at previously omitted addresses `06 00 09 00` and `06 09 00 00`.
  The motion flag was off. This result does not authorize ignoring unexpected
  blocks in other files. All eight Parts were internal with Keyboard Control
  enabled. The inventory included 32 Part assignments, one Common assignment,
  16 insertion and five global effect blocks. Captured master volume was 55.
  Later mixer changes on the keyboard are absent from this file.
- **JC FM Velvet Grand (native).** All 1,191 packets matched byte for byte
  (82,025 bytes). The file had six layers configured for play, master volume
  127, 288 assignment rows, 16 insertion and five global effect blocks.
  The player liked the overall volume and playability but heard **no sound
  from Part 7 (Stock FM EP)** even solo and dry at Part volume 127.

**Player follow-up on the M6.** Lowering Part 7's Assignable Knob 1 made
the Stock FM EP audible. The [same knob modulates Volume and an effect
parameter](docs/SOUND_DESIGN.md#checking-a-transplanted-layer). The
1,191/1,191 result applies only to the original file.

**Jose Edit (private revision).** The player received the complete adjusted
capture. It retains the internal name `JC FM Velvet Grand`. Both versions
have 82,025 bytes and 1,191 checksummed packets. The edit changes 39 payload
bytes across 19 packets, preserving the addresses and order. Keep every
change. The reviewed edit's SHA-256 is
`f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa`.

Use **Check & Sync** and check for **JC FM Velvet Grand (Jose Edit)**
in the audition prompt before confirming the temporary Port 1 transfer.
The keyboard still shows the original name. The original fingerprint remains
available separately. Other edits require their own review. On build
`89d860e8a831`, the player used Library Builder → **Check & Sync** on
Jose Edit and downloaded the row readback. All 1,191 packets matched in
order, byte for byte, including Part 7 Knob 1 at 512. This verifies M6
data recall. A separate listening assessment remains open.

**Grid Clean (offline only).** The separate private revision restores
the inactive Ribbon Grid settings and Common Knob 7 label **Assign 7**.
It retains the Part 7 Ribbon-to-Cutoff and negative Volume assignments.
Look for **JC FM Velvet Grand (Jose Edit - Grid Clean)** in the confirmation.
The embedded name, 82,025-byte size and 1,191-packet count are unchanged.
Only SHA-256 `c4113ae89ef609a7d6a1bb2357d7a59eb95b64f316f27e86353fa9dab6704974`
identifies this revision. Hardware recall and listening remain untested.

**Velvet Relay EP (native M6 draft).** A supervised
ESP-to-M6 transfer yielded two identical readbacks per state. Each had
241 unique packets, 15,942 bytes and the internal name `Classic 80's DX7 EP`.
Algorithm 13 stayed fixed. Only OP7 level (80 → 72) and Reverb Send
(12 → 21) changed, plus their checksums. Only the draft SHA-256
`c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12`
is eligible for temporary Sync in this recipe. The subsequent supervised
Bridge transfer from a contrasting factory baseline also returned the exact
draft. The player liked it and manually stored a separate User Performance.
That renamed copy is outside this recipe.

**Create without ESP.** In local Designer → Velvet Relay EP · Native draft,
choose an authorized factory M6 readback with SHA-256
`4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a`.
Confirm the source, review the two changes and approve a separate download.
Keep the factory file. The browser rebuilds and verifies the draft at download.
Only the low bytes of the two [verified words](experiments/native_part/READBACKS.md)
and their packet checksums can differ. The entire ordered output must have
the approved draft digest. This fixed option does not execute general plans.

**Private offline qualification before publication.** With MIDI disconnected,
use both original factory repeats separately in the production UI without
test substitutions. Compare each download byte for byte with both prior
draft readbacks. Verify the hashes above, unchanged originals, 241 packets
and exactly four changed bytes. Reject the draft as input, an altered copy
and reordered packets. Stop before any transfer.

Audition is a separate Library → Check & Sync action. Use a contrasting
baseline with no unsaved edits, check the draft label and unique Port 1
destination, confirm explicitly and verify fresh readback. No automatic
restore or Store. Observed Port 4 frames were identical between samples.
Never replay them.

**Dusk Glass EP (two-engine draft).** The local Library check accepts
only the reviewed 25,541-byte native Dusk Glass EP capture with SHA-256
`5547e454c3ae686d1de0c7ff65cf5ea8669cb024d08cad7a5d38b4755b2741f4`.
Two independent M6 reads after supervised ESP transfer were byte-identical.
A separate supervised direct Bridge M6 trial matched 379/379 packets.
The player confirmed that the Super Knob swelled the pad while retaining
the EP in both trials. Dusk remains a draft.

In local Designer, try “Warm EP with a swelling atmospheric pad” or
“Warm soft EP with a spacious tone”. The Tasting Menu also offers these
destinations. For Dusk, choose ESP to assemble the two qualified presets
or M6 to check an existing exact draft and add it to the session Library.
There is no native layer assembly. For Velvet Relay, choose the original
factory capture for M6 or the original preset for ESP. Review and download
separately. None of these choices starts Sync or Store. Library checks the
file again before a separately confirmed temporary audition.

Only this fingerprint uses the exact [two-Part layout](experiments/native_part/READBACKS.md)
of 379 unique packets, including Part 1 AWM2-family and Part 2 FM-X.
The check requires the title, both keyboard controls on and unmuted,
pad volume/reverb/variation 36/54/0 and FM-X algorithm 67 with OP1 at 64.
Private inspection reported Assign 1 → Volume at +12 and no obsolete
Assign 2 → Variation Send. The digest binds those rows without establishing
the audible controller response. An ESP preset is not a native capture.

Before publication, privately stage both originals offline on the Mac
with MIDI disconnected. Confirm the label above, reject a changed copy
and verify no files changed. Stop before sending. For any later separately
authorized temporary trial, never start from Dusk. Start from a saved,
recoverable, contrasting preset with no unsaved edits. Independently verify
a fresh baseline against its expected hash (for example the reviewed
two-Part CFX + FM EP if compatible). Check the unique Port 1 destination
and draft label before confirming. Require 379 exact fresh blocks, no
extras, and verify the downloaded hash above before listening. No Store,
automatic restoration or Port 4 replay.

See the [unified Sync workflow](docs/PROJECT_HANDOFF.md#unified-sync) for the safety checks.
