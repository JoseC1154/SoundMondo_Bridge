<!-- FILE: docs/SAMPLE_PROJECT.md -->
# Reopen a Sample Kitchen map

Use the local Bridge in Designer → Sample Kitchen → **Save or reopen a sample project**.
Assign at least one eligible original WAV, then choose **Save project JSON**.
The download contains basenames and hashes, which may be sensitive. Keep the
unchanged JSON and the exact WAVs together. No audio or private paths are
embedded. Nothing is saved automatically.

**Reopen from one ZIP.** In **Project ZIP or JSON**, select the original
portable ZIP by itself. The matching WAV picker switches off. Confirm
your rights and assignments and choose **Check WAVs and reopen**. Wait
for the checked count. Loading a ZIP never starts a conversion or download.
If you already have a map, confirm replacement after all checks pass.

This local reader accepts only the fixed uncompressed ZIP32 layout from
Sample Kitchen. It rebuilds the headers, CRCs, offsets and directory and
checks every byte. It never extracts to disk. The only entries allowed are:

* One canonical project JSON up to 32 KiB. Use `SK_Nine.json` for a full
  map, `Partial.json` for fewer than nine slots, or `Project.json` for either.
* Exactly one matching WAV per declared slot, with generated names such
  as `SK60v80.wav`, up to 64 MiB combined. A partial project stays partial.
* Only with `SK_Nine.json`, an optional `SK_Nine.sfz` up to 4 KiB that must
  exactly match the regions regenerated from the checked map. No SFZ
  commands or paths are interpreted.

A ZIP repacked by another program may fail even with intact WAVs. For
diagnostic bundles with extra review files or withheld crops, keep the
bundle intact and use the separate-file flow with just the project JSON
and accepted WAVs. Do not import a bundle of uncertain origin. Internal
checksums cannot authenticate a recording or grant rights.

**Reopen from separate files.** Select the JSON and all its WAVs in any order. Confirm rights and
assignments again and choose **Check WAVs and reopen**. Filenames can change.
The app matches whole-file SHA-256 and uses the newly selected basenames on
the next save. It never opens a path in JSON. Each file must pass today's
[assignment checks](LONG_SAMPLE_PITCH.md), including the pitch check.
A WAV with different metadata has a different hash even if the samples match.

A failed or cancelled relink keeps the current map. Successful replacement
of an occupied map requires confirmation and clears the previous inspector.
Save any older map first. Closing Sample Kitchen or leaving Designer still
ends the session. No playback, external upload or device transfer occurs.

## Portable sampler archive

In the local Bridge, open Designer → Sample Kitchen. Assign all nine authorized
originals or reopen a complete project. Review the declared notes and strikes
by ear. Choose **Download SFZ + WAVs** and confirm permission to include audio.
Save with a fresh filename and extract into an empty folder. Browser save and
overwrite prompts are outside the app. The existing JSON-only action still
works for partial maps.

* Open `SK_Nine.sfz` beside the nine generated WAV names in a compatible
  sampler or choose the extracted folder as SFZ input in the separate
  [ConvertWithMoss](https://github.com/git-moss/ConvertWithMoss) application.
  Use a new, empty output folder for each conversion. The SFZ sets only
  sample, pitch center and inclusive key/velocity bounds. Playback defaults
  such as envelopes and pitch shifting depend on the reader.
* Roots 48, 60 and 72 cover 48–54, 55–66 and 67–72 respectively. Strikes
  40, 80 and 120 cover 1–60, 61–100 and 101–127. Manual pitch hints cannot
  qualify an assignment. No normalization, trimming, loops or fades are applied.
* Reopen the ZIP directly or select `SK_Nine.json` and the nine extracted WAVs. ZIP entries use
  fixed ASCII names derived from grid positions, fixed timestamps and stable
  ordering. Each original WAV is included byte for byte. Protect the ZIP
  as audio. The 64 MiB map limit still applies and building the ZIP can
  require another copy plus browser overhead.

### Offline qualification

The original nine 44.1 kHz mono PCM16 FB diagnostic takes were assigned through
Chromium. The extracted SFZ converted twice to identical legacy X7L with
ConvertWithMoss 22.2.0. For a separate local CLI test with fresh directories,
use the following arguments after the converter executable.

```text
-s sfz -d ysfc -t preset -l SK_Nine -pYsfcOutputFormatPreset=X7L -pYsfcCreateOnlyWaveforms=0 INPUT OUTPUT
-s ysfc -d sfz -pYsfcSourceType=0 OUTPUT WAVEFORM_CHECK
-s ysfc -d sfz -pYsfcSourceType=1 OUTPUT PERFORMANCE_CHECK
```

Both reverse reads recovered nine exact PCM payloads and regions. Across all
16,384 MIDI note/velocity combinations, 3,175 triggered one region each and
13,209 triggered none. This diagnostic does not establish conversion for
other WAV formats, native Y2L generation, ESP or M6 playback, or any transfer
authority. The browser neither bundles nor invokes the converter. Before any
redistribution, review the applicable LGPL terms, notices, source availability,
relinking requirements and bundled runtime/dependency licenses separately.

## Version 1

The existing synthetic nine-cell proof requires one exact fixture. The live
schema `sk-session-map/1` reuses its inclusive `root`, `velocity`, `notes`
and `velocities` fields and allows partial maps. Rows follow grid order,
highest strike first and ascending root within each strike. The player
declares the root, strike and rights. Neither source nor strike is authenticated.

Each row includes the current WAV basename, SHA-256, byte count, PCM encoding,
sample rate, channels, frame count and advisory frequency rounded to 0.01 Hz.
The source is the entire selected WAV. Earlier trims and processing are unknown
and `processing_history` stays null. Downloading a trim never changes the map.
Explicitly analyze and assign that file to include it.

Use only the exact UTF-8 export (two-space JSON, LF ending). The last field
`metadata_sha256` covers the same serialization before that field was added.
It catches accidental edits. Anyone can recompute it. The app checks the
entire canonical document against fresh results before swapping the map.
Future estimator changes or different rounding can prevent restoration.
A project is an abstract plan with no hardware readiness claim.

## Limits and future library metadata

* One JSON up to 32 KiB, one to nine plain WAVs up to 8,640,044 bytes each
  and 64 MiB total. No automatic file search. Only simple WAV basenames
  up to 255 UTF-16 units are accepted. Avoid separators and control characters.
* One worker at a time with a 15-second timeout per take. Atomic replacement
  can retain both the prior 64 MiB and staged 64 MiB plus the current inspector,
  transient decoding, digest copies and browser overhead. Cancel or clear
  the inspector before restoring to reduce memory use.
* Version 1 requires `library_files: []`. Reserve a later schema for a list
  of primary and companion records with group identifier, role, basename,
  actual byte count and SHA-256 for each file. The reported MONTAGE M
  hardware split above roughly 2 GB (.Y2L plus .Y2M) motivates grouping.
  ESP split behavior remains unverified. This workflow implements no Yamaha
  library reader, writer, split threshold or capacity check.

Run `CHROMIUM_PATH=/path/to/chromium python3 -B -m unittest test_sample_project`
with the existing local test environment. Fixtures are synthetic isolated notes.

## If reopening stops

Under **Check a single note**, look for **Sample UI map-3**. The analyzer
starts as unknown. A current response shows **Analyzer note-2** and
**sk-note/1 compatible** even when the WAV itself fails a check. These
are release labels of the running scripts. They cannot establish a Git
revision, authenticity or whether a newer release exists. Settings and
the Bridge startup message describe the server separately.

Each note check requires the expected worker version and protocol plus a
fresh request ID. If the labels are missing, incompatible or stale, save
any current map and keep its originals first. Restart the intended updated
local Bridge, reload without cache, then retry. An old tab can still run
old code, and an old UI cannot enforce this check. Keep the analyzer label
in both scripts in sync when changing analysis behavior, bump the UI label
for changed validation behavior and version incompatible message formats.
Legacy offline callers can still make unversioned requests.

A timeout or unavailable worker leaves audio quality unresolved. After a
valid project is read, a WAV failure shows a shortened basename and, when
matched by hash, the declared MIDI root and velocity. “Expected by name”
is only a hint if the hash failed. Re-select the unchanged original for
a hash error. For clipping, low level or uncertain pitch, review the named
take before building a new map. The previous map stays intact on failure.

The UI independently checks each assignable plain PCM snapshot against the
selected bytes, WAV header, sample peak, RMS, clipping count, active span
and all 600 waveform bins. A contradictory or incomplete reply stops the
check. Quiet diagnostic patterns and harmonic review estimates are for
manual review only and cannot accompany an assignable pitch. A long-note
estimate still requires the existing continuous analysis and root checks.
Non-plain files remain inspection-only.

This detects inconsistent replies from a trusted local analyzer. It does
not authenticate same-origin code or independently prove the spectral
estimate, marker identity, recording source or declared velocity.
