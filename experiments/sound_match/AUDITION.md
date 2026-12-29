<!-- FILE: experiments/sound_match/AUDITION.md -->
<!-- SoundMondo Bridge | private audition workflow | source signature: smbridge-audition-doc-v1 -->
# One Studio One audition job

Use the existing activated Studio One and ESP session only with approval.
This experiment prepares files and analyzes prints locally. It never opens
ESP, sends MIDI, changes a sound, runs a host or contacts a service.

## Prepare once per pair

From the repo root, in a macOS zsh or bash session with Python 3.10+ and
NumPy, point the array at a **new** job directory and two distinct approved
single-Performance libraries (A first, B second). Use an existing trusted,
private, unsynced local parent outside the repo. Confirm this manually.
Use absolute physical paths for all three arguments without symlinks or
parent traversal. The job parent and job must belong to you with mode 0700.
For example, create a new private folder with `mkdir -m 700 "$HOME/Private"`
only if that location is local, unsynced and does not already exist.
Ancestors must belong to root or you and prohibit group and other writes
except in sticky directories. Avoid other writers and changing paths. Each regular source must be 1–8,000,000 bytes.
The hash covers the whole file. Format and compatibility remain operator checks.

```sh
tool=experiments/sound_match/audition.py
job=("$HOME/Private/try-01" "$HOME/Private/A.Y2L" "$HOME/Private/B.Y2L")
python3 -B "$tool" prepare "${job[@]}"
```

Keep the printed plan_sha256 separately. The fresh random job ID keeps
export names separate across runs. For a given ID and source bytes, the
canonical AF plan and filenames are deterministic. The MIDI bytes are
constant and checked independently against the built-in sequence.
The private directory contains plan.json and test-note.mid. Source files
are read in place. Never take a replacement digest from a changed job.

## In Studio One

1. Use an isolated disposable Song with one internal instrument track, low
   monitoring and hardware disconnected. Disable external MIDI and sync.
   Import test-note.mid at bar 1 and check the event in the editor.
   Format 0, 480 PPQ, 120 BPM, 4/4, channel 1, MIDI 60 velocity 80,
   from 2.1.1 to 2.3.1 (2–3 seconds). No pedal, program or controller data.
   Some imports trim silence. Explicitly check the start and set the export
   range from 1.1.1 to 5.1.1 regardless of clip length. Reuse this verified
   empty test arrangement in later sessions, checking timing each time.
2. Render all three prints fresh for this job. Never reuse a WAV from
   another job, even for the same sources. Manually identify and load A in licensed ESP. Stop on overwrite or
   replacement prompts. Never Store or save over the source project.
   Export a fresh A and then an independent A2 after decay. Load B,
   verify the selection again and export B. Use the three exact filenames
   from prints in the job directory. Keep the same track, routing and level.
   Export offline 48 kHz stereo float32 WAV with normalization, dither,
   automation, click, additional processing and extra tail disabled.
   Use a steady tuned test sound with over 1 dB sample headroom.
3. Check the prints and operator declarations before attesting. For three
   unedited Studio One float32 files of **383,998 frames** with matching
   fact counts, run the following in the same shell. For **384,000 frames**
   omit the final flag. Both wrapper modes require float32. The standalone
   generic comparator retains its existing PCM options. Never pad, trim or mix lengths.

```sh
token='paste the original plan_sha256 here'
python3 -B "$tool" finish "${job[@]}" --plan-sha256 "$token" --attest-manual-prints --studio-one-383998
```

## Local file safeguards

The wrapper walks directories without following links and pins the job and
parent with open descriptors. It creates outputs exclusively relative to the
job descriptor, checks the named location again, and requires regular,
single-link, owner-only files (0600) for the plan, MIDI and receipt.
It rejects conflicts, changed output identities and unexpected permissions.
These checks cover POSIX ownership and mode bits. They cannot detect cloud
sync, ACL sharing, backups or malicious processes using the same account.
AF and AJ still read paths. Use a trusted directory throughout. A race or
interruption can leave partial files in a moved directory. Stop and inspect
the private directory before starting a new job. Never use partial outputs.

## Interpret the result

Finish runs AF on the original files, creates a receipt exclusively if
absent, and remeasures. The same command checks an existing receipt without
overwriting it. Keep receipt-studio-one-383998.json or receipt.json private.
A rejected or interrupted job can leave files behind. Ignore them unless
finish returns exit 0 with remeasured_match. If settings or sources changed,
prepare another job. No path is accepted for arbitrary output.

Read B_minus_A.sustain_db alongside A2_minus_A and all repeat warnings.
Positive means a higher held RMS. The short mode also runs AJ on A/A2,
showing whether every sample is at most one binary32 step apart and the
relative RMS residual is at most 2⁻²³. This never overrides AF warnings.
The strict checks can reject genuine identical prints, slow attacks, evolving
pads, long releases and sounds with weak fundamentals. A single note cannot
qualify playability, timbre, a keyboard range or gain. Hashes cannot establish
pre-measurement freshness, selection, capture order, MIDI timing or ESP origin.
The result always reports `fresh_capture_verified=false`. There is no
cross-job history or authenticated renderer.
The receipt covers AF's plan and captures. The separate MIDI checksum reports
the tested input file, with no proof of DAW playback.

## Why this path

[Host evidence](../../docs/ESP_INTEGRATION.md) records the 2.1.0 restricted
AU initialization failure. Reported 3.0.1 DAW imports and exports support
manual trials. Its network declaration alone establishes neither traffic nor
restricted host compatibility. No supported unattended selection and export
path was established here. Keep licensing and network restrictions unchanged.
A next authorized Mac check is one import of the generated MIDI, inspection
of note timing and an A/A2/B print cycle in the isolated Song.

Run synthetic CLI regressions with
`python3 -B -m unittest discover -s experiments/sound_match -p test_audition.py`.

## Without Terminal in an already running local Bridge

Open **Sound Match** over HTTP on localhost or 127.0.0.1. NumPy is optional
for the rest of Bridge and required here. Keep the tab open. Use **Clear
session** when finished. Reloading, leaving the page or preparing again
discards the active session. A saved plan is a private checklist and cannot
restore it. Save all downloads to a private unsynced directory. Browser
downloads are subject to your browser's folder, permissions and duplicate
name rules. The CLI directory and mode checks above apply only to the CLI.

1. Select two authorized single-Performance libraries in baseline and
   candidate order. Choose **Prepare audition**. Only SHA-256 digests
   leave the tab for the same-origin local Bridge. The extension, size
   and Yamaha header checks cannot validate the contents or prove ownership.
2. Download the MIDI and plan. Follow the Studio One steps above. The MIDI
   is always the same. Copy each fresh job filename into the export dialog.
   Keep the full name with exactly one .wav extension.
3. Select all three WAVs together, in any order. Use the short option
   only for three original 383,998-frame prints. Confirm the settings and
   choose **Compare exports**. The three selected WAVs travel only to the
   same-origin loopback Bridge for analysis in RAM. Each is limited to
   4 MiB. The server accepts one bounded audition request at a time.
   It accepts no file paths, writes no outputs, and runs no plug-in.
4. Read the repeat warning first. Download the exact AF receipt for
   private retention. The optional receipt picker checks the precise file
   hash against a fresh measurement within this session. The first successful
   result also pins subsequent comparisons in this tab. To compare another
   set of exports prepare a new job. A renamed or swapped WAV before the
   first measurement cannot in general be detected. There is no cross-job
   history. Hashes and operator declarations provide no authentication.

The browser adapter reconstructs the canonical AF plan from the random job
ID and two client-declared hashes. It checks its digest and attestation,
runs the shared AF checks twice over the same upload and compares canonical
receipts. These are repeat computations on one snapshot. They cannot
establish independent acquisition. AJ short-mode context is shown separately.
Exact equality on the same installation is expected. A different numerical
environment can invalidate a saved receipt.

From the checkout root with existing Python Playwright and a Chromium
executable, run the following synthetic tests. The UI test uses an ephemeral
loopback server, inert Forge frame, dummy library headers and generated
tones. The browser test skips when CHROMIUM_PATH is absent.

```sh
CHROMIUM_PATH=/absolute/path/to/chromium python3 -B -m unittest test_audition_web -v
python3 -B -m unittest discover -s experiments/sound_match
```
