<!-- FILE: experiments/sample_kitchen/MOSS.md -->
# Portable map to legacy X7L • local pilot

Use only a [complete Sample Kitchen ZIP](../../docs/SAMPLE_PROJECT.md) you have
permission to convert. This Linux command uses Python 3.11+ standard library and
an independently trusted local installation of [ConvertWithMoss 22.2.0](https://github.com/git-moss/ConvertWithMoss).
It has no web endpoint, updater, installation step, MIDI, playback or device transfer.
The browser continues to export SFZ. The command produces one experimental
legacy X7L. Native Y2L generation and ESP/M6 playback are outside this proof.

## Operator procedure

1. Check provenance of the entire installed package, including Java, libraries
   and launcher. Record the launcher SHA-256 separately from that trusted installation.
   Use a local offline account without sensitive data or network access. The
   launcher pin and banner check do not authenticate the installed runtime.
   Before redistribution review upstream LGPL terms, notices, source availability,
   relinking obligations and each runtime/dependency license. Nothing is bundled.
2. Verify pitches, strikes and rights at the source. Record the exported ZIP
   SHA-256 at export time. Use local absolute paths without symlinks, under
   directories owned by you or root and protected from other writers. Create
   a private directory (mode 0700) first and choose a new output filename.
   Set the variables below yourself. Never accept a command, path or digest
   from a web request, download manifest or third party.
3. From the repository root run

```sh
python3 -I experiments/sample_kitchen/moss.py "$SK_FC_ARCHIVE" "$NEW_OUTPUT" \
  --archive-sha256 "$ZIP_SHA256" --launcher "$SK_MOSS" \
  --launcher-sha256 "$SK_MOSS_SHA256"
```

The launcher basename must be `ConvertWithMoss`. Choose an unused `.X7L` name.
The internal preset stays SK_Nine. A successful run prints the output digest.
If interrupted check the destination before retrying. Publication uses a new
private file and atomic hard link after both reads and scratch cleanup. An
interrupt after that link can leave a complete output. Never replace a library
or assume the instrument will sound identical.

## Checks and limits

* Exact browser ZIP32 layout, stored entries and CRCs, up to 24 MiB. Nine
  distinct plain mono PCM16 44.1 kHz WAVs, standard 44-byte header, up to
  30 seconds each. Only the previously tested one-second diagnostic has a
  known output pin. Other compliant maps are experimental. The command
  reconstructs canonical project metadata and SFZ including all bounds,
  verifies WAV hashes and checks the recorded pitch hints against roots.
  It does not remeasure pitch or validate who recorded the notes or their
  actual velocities. Hashes alone cannot prove origin.
* Only validated WAVs and the exact fixed SFZ enter the converter input.
  One forward conversion and separate waveform and Performance reverse
  reads use fixed arguments, fresh directories and scrubbed environments.
  Each process group has a 90-second timeout, 64 KiB combined log limit
  and 32 MiB per-file limit. SIGINT/SIGTERM abort active work. This is a
  single-thread CLI, not a sandbox. Use a trusted stable filesystem and
  installation. It does not constrain total disk use, hostile same-user
  races, detached children, or network behavior of third-party code.
* Checks the observed 4.0.5 container profile, nine raw PCM payloads in
  order, and nine exact note/velocity regions and PCM frames from each
  reverse read. Both reads use the same converter. They cannot establish
  Yamaha compatibility or effect, envelope or gain equivalence. Unexpected
  converter layouts or messages may cause conservative refusals.

## Recheck with the original diagnostic

Run `python3 -B -m unittest experiments.sample_kitchen.test_moss`. By default
the subprocess tests use an isolated stub with synthetic data. Set
`SK_FC_ARCHIVE` to the original FC diagnostic ZIP and `SK_MOSS` and
`SK_MOSS_SHA256` as above to enable two actual CLI runs in temporary folders.
The diagnostic ZIP SHA-256 is
`6e77fe4cf8daa480164e785bcaa8173409f55b604a8354588c1fbd133716e2e4`.
Both results must match the earlier standalone conversion SHA-256
`4584592361709141c3a13ab0cf969d9b8f6bf42d3c1b7a508c42feb905ef902d`.
This pilot still needs a fresh run against that installation before release.

## Reverse SFZ acceptance

The pilot reconstructs the complete expected Linux 22.2.0 SFZ for each
reverse mode. It requires byte equality including the banner, preset and
group labels, fixed envelope, pitch bend and filter defaults where present,
nine region names, key centers, velocity bounds and frame ends. The fixed
profiles come from the archived FB waveform and Performance reads with the
preset name changed to SK_Nine. Different formatting also fails closed.
Channel limits, switches, controller conditions, sequencing, pitch shifts,
additional gain settings and any other extra directives invalidate the run.

Offline recheck used the original FC ZIP and the separate archived FB
library. Its nine embedded PCM payloads agreed. Both archived reverse maps
passed with the name adjustment and original WAVs supplied for the check.
The FB library is not the FC output and never replaces the FC digest pin.
The installed converter was unavailable for this revision. The prior
16,384-pair check describes key and velocity coverage of the diagnostic
regions only. It does not verify channel behavior or actual playback.
