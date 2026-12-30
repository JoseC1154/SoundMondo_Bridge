<!-- FILE: experiments/sound_match/VELVET_PREFLIGHT.md -->
<!-- SoundMondo Bridge | source signature: smbridge-cm-guide-v1 -->
# Check a supervised Velvet Relay job locally

This read-only experiment checks the existing Designer downloads, then
remeasures the three exports against the saved receipt. Python 3.10+ and
the project's NumPy environment are needed. No host is started. Automatic
rendering stays disabled on every outcome.

## One job

1. In the local Designer, use the reviewed Classic 80s DX7 EP to Velvet
   Relay recipe. Keep this browser session open. Save its draft, plan and
   test note. Use a fresh, trusted, unsynced 0700 job folder under a private
   0700 parent outside the repo. No other writers. Stage only four ordinary
   files there. Use authorized local copies A.vstpreset (original) and
   B.vstpreset (downloaded draft), test-note.mid and the unchanged
   JOB-plan.json download. Never overwrite originals. JOB is the full
   32-character lowercase hex ID from that filename. Avoid Finder metadata,
   links, writable shares and symlinks. Use physical absolute paths.
2. From the repo root set DIR and JOB in your shell. Run

       python3 -B -m experiments.sound_match.velvet_preflight preflight "$DIR" "$JOB"

   Keep the printed plan_sha256 separately as TOKEN. Check the current
   Designer print names against all three rows. A files_only result checks
   exact preset fingerprints in order, note bytes and the original browser
   instructions and plan. It cannot detect replay of a complete old kit.
3. Only with separate owner approval, disconnect the keyboard and external
   MIDI/sync, close other hosts, use one activated ESP 3.0.1 VST3 instance
   in a disposable native Studio One Song. Stop on warnings or activation
   prompts. First confirm preset-file recall of A and B separately by file
   and visible settings (OP7 level 80 to 72, reverb send 12 to 21).
   The internal names coincide. If either cannot be distinguished, stop.
   Return to A. Import the checked note at bar 1, monitor quietly and
   follow the downloaded instructions. Render fresh A, A2, B offline with
   unchanged routing. Stop on overwrite prompts. Keep the Song elsewhere.
   Close the disposable Song without saving after verifying return to A.
   An uncertain restore requires operator review. Never kill the DAW.
4. Add only the three exactly named WAVs to DIR. In the same Designer
   session attest only facts personally confirmed, compare, and save its
   JOB-receipt.json there. For 384000 frames run

       python3 -B -m experiments.sound_match.velvet_preflight verify "$DIR" "$JOB" --plan-sha256 "$TOKEN"

   Append --studio-one-383998 only for that exact observed shorter mode
   on all three files. Use the original local analysis environment. No
   padding or conversion. On error, interruption, timeout or uncertainty
   disregard the result, isolate the job and investigate. Never reuse the
   folder for a new run.

measurement_reproduced requires exact saved receipt bytes from the existing
Designer measurement path, including a second measurement. A needs-review
repeat remains unresolved. No independent DSP implementation, authentication,
loaded-state proof, freshness, MIDI execution, listening result, restoration
or gain approval follows. The job contains private files and fingerprints.

## Host boundary

See [ESP evidence and licensing](../../docs/ESP_INTEGRATION.md). Yamaha's
[3.0.1 manual p. 4](https://data.yamaha.com/files/download/other_assets/0/2232310/ESP_manual_En_v301_D0.pdf)
warns against concurrent DAWs. [Apple offline rendering](https://developer.apple.com/documentation/avfaudio/performing-offline-audio-processing)
does not confer [AU process isolation](https://developer.apple.com/documentation/audiotoolbox/migrating-your-audio-unit-host-to-the-auv3-api).
Steinberg documents [state synchronization](https://steinbergmedia.github.io/vst3_dev_portal/pages/FAQ/Persistence.html)
and [processing](https://steinbergmedia.github.io/vst3_dev_portal/pages/FAQ/Processing.html).
These APIs provide no proof of ESP state recall in a confined standalone worker.

Keep the synthetic AE runner separate. A future real adapter needs approval
and licensing clearance, pinned signed module and class, demonstrated
network denial for every process, one-use authenticated jobs and independently
verified state and PCM, bounded process-tree cancellation with quarantine
and verified restoration. A timeout must never imply restoration. No
sandbox exceptions, license changes or automatic retries.
