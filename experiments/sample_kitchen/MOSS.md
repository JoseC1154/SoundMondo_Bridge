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

For stereo add `--stereo` to this standalone command. It requires **all nine**
originals to be stereo. Without it the command accepts mono only. Mixed maps,
PCM24 and 48 kHz are refused. No reduced copies are made. The separate
[workflow preview](CONVERSION_PLAN.md) can rehearse either profile locally.

The launcher basename must be `ConvertWithMoss`. Choose an unused `.X7L` name.
The internal preset stays SK_Nine. A successful run prints the output digest.
If interrupted check the destination before retrying. Publication uses a new
private file and atomic hard link after both reads and scratch cleanup. An
interrupt after that link can leave a complete output. Never replace a library
or assume the instrument will sound identical.

## Checks and limits

* Exact browser ZIP32 layout, stored entries and CRCs, up to 24 MiB. Nine
  distinct plain PCM16 44.1 kHz WAVs, standard 44-byte header. The same
  2,646,000 PCM byte ceiling allows 30 seconds mono or 15 seconds stereo per
  file. Only the one-second diagnostic sets below have known output pins.
  Other compliant maps are experimental. The command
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
* Checks the observed 4.0.5 container profile, nine mono or eighteen stereo PCM blocks in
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
The Linux stereo pilot rechecked both mono runs with the pinned package.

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
The prior 16,384-pair check describes key and velocity coverage of the diagnostic
regions only. It does not verify channel behavior or actual playback.

## Standalone stereo evidence

Set `SK_STEREO_ARCHIVE` in addition to the installation variables above
to run the stereo CLI twice. The diagnostic uses the nine synthetic
S16_44100 WAVs from FQ, renamed SK48v40.wav etc. without sample changes.
It uses the FC layout and SK_Nine preset name. The worker and archive
writer were exercised under Node, without a new browser session.

| SHA-256 subject | Digest |
|---|---|
| Linux amd64 22.2.0 package | `b68906afb017d009f5606b1838f1d9686db50f1722292afa4a52df8a2bd43efe` |
| Launcher | `e257e978f63e28d1d6ad4a1234513aa80353406d154aaaf298e3cf0fc9148fe9` |
| FQ SHA256SUMS | `44bf7b4f273df1f792fb9b59523f9f57c688075261c4dc144401f9e1fa473846` |
| FQ SK_S16_44100.X7L | `7d228170e447427240326d14d6e8846aba5a4673367776d079449633612378da` |
| Stereo SK_Nine.zip | `ccbe262c0f1f1f6e4f5a4cd8d069e551aa988ba221aeb50348e7550f03effce7` |
| Stereo SK_Nine.X7L | `83a3d519a9505a3a0ffb0760daac4e6dc4e8ae097b94c37e9d97f874a77025c8` |

The output is 1,596,207 bytes. Compared with FQ, four variable labels
shrank by five bytes each. Two fixed labels changed with NUL and space
padding respectively. Only these labels, lengths and directory offsets
differ. DWFM and DWIM are byte-identical.

Stereo requires 18 distinct channel blocks, even across different takes.
This deliberately refuses dual mono and repeated single sides. Each block
must match the original little-endian words in ascending root, velocity,
then left/right order. The extracted stereo inputs are discarded before
the reverse runs. Each mode starts with the X7L as its sole input, checks
the exact SFZ profile, the observed stereo WAV wrapper (20-byte fmt and
empty LIST/INFO), and every interleaved PCM byte. Reject other wrappers
even if they might be valid elsewhere. These checks establish sample
preservation in this converter only. A separate review and actual isolated
playback test are needed before any runtime integration.
