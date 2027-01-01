<!-- FILE: docs/SAMPLE_PROJECT.md -->
# Reopen a Sample Kitchen map

Use the local Bridge in Designer → Sample Kitchen → **Save or reopen a sample project**.
Assign at least one eligible original WAV, then choose **Save project JSON**.
The download contains basenames and hashes, which may be sensitive. Keep the
unchanged JSON and the exact WAVs together. No audio or private paths are
embedded. Nothing is saved automatically.

To resume, select the JSON and all its WAVs in any order. Confirm rights and
assignments again and choose **Check WAVs and reopen**. Filenames can change.
The app matches whole-file SHA-256 and uses the newly selected basenames on
the next save. It never opens a path in JSON. Each file must pass today's
[assignment checks](LONG_SAMPLE_PITCH.md), including the pitch check.
A WAV with different metadata has a different hash even if the samples match.

A failed or cancelled relink keeps the current map. Successful replacement
of an occupied map requires confirmation and clears the previous inspector.
Save any older map first. Closing Sample Kitchen or leaving Designer still
ends the session. No playback, external upload or device transfer occurs.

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
