<!-- FILE: experiments/sample_kitchen/LOCAL_MAP.md -->
# One portable map to one private legacy X7L

Experimental terminal handoff. Sample Kitchen still exports SFZ. The
[diagnostic worker](DIAGNOSTIC_WORKER.md), browser rehearsals and exchange
remain restricted as before. None of their approvals can start this command.
No web route, installer, transfer, playback or native writer is involved.

## Review and run

1. Use a trusted, dedicated offline Linux x86-64 account without sensitive
   files, Python 3.11+, a trusted system bubblewrap at /usr/bin/bwrap and
   a private **absolute** directory LOCAL on a stable local filesystem
   (0700, no path symlinks, no concurrent writers, hard links and fsync).
   Use only an independently permitted and verified extracted 22.2.0
   package at $LOCAL/pkg as in the [kit instructions](DIAGNOSTIC_WORKER.md).
   See [license precautions](MOSS.md). No distribution rights are assumed.
   The full package and launcher pins must match. If namespaces or the
   package are unavailable, stop. Never disable isolation.
2. Review all nine original WAVs, pitch hints, strike assignments and
   permissions. Use Sample Kitchen's complete [portable export](../../docs/SAMPLE_PROJECT.md)
   and record the ZIP SHA-256 at export. Stage an exact private copy at
   $LOCAL/SK_Nine.zip (mode 0400, owned, single link, no overwrite).
   Keep the original. Use a trusted terminal and checkout. From repo root
   run with mono or substitute stereo for nine stereo sources.

       python3 -B -m experiments.sample_kitchen.local_map "$LOCAL" mono --archive-sha256 "$ZIP_SHA256"

3. Compare all nine rows, digest, profile, local destination and generated
   name. Confirm permission for every source and runtime by typing the
   complete displayed phrase with its ticket within the 120 s review
   window. Otherwise interrupt. The generated S plus six hex digits is
   reserved by exclusive directory creation within this kit. Check names
   separately before any future import. Global uniqueness is unknown.
4. Only a successful exit with final printed receipt counts. Find the named
   X7L and receipt.json beside review.json in the printed private directory.
   Compare SHA-256 before handling the file. Keep it private as sample data.
   A failed or interrupted run may leave scratch, a claim, a linked file
   or even receipt bytes. Disregard them and start a new review. No resume,
   path from a manifest, automatic retry or overwrite. Neither receipt nor
   review authenticates rights or authorizes installation.

## Evidence boundary

The fixed ZIP profile checks canonical SFZ, CRC, JSON and every original
WAV hash. Roots 48/60/72 cover 48–54, 55–66, 67–72. Strikes 40/80/120
cover 1–60, 61–100, 101–127. Plain PCM16 at 44100 Hz only, at most
30 s mono or 15 s stereo each, 24 MiB ZIP, distinct zones and stereo sides.
No mixed channels, loops, PCM24 reduction, retuning, normalization or trim.
Pitch hints and rights are declarations. Actual notes and levels need review.

Both monotonic and boot-time expiry apply through the final receipt check.
An exclusive spent marker precedes conversion. Each call checks the runtime
and needs at least 192 MiB free scratch, uses a private input and output,
isolated network and PID namespaces, 60 s timeout, 32 MiB per-file limit
and accepts logs up to 64 KiB. No unsandboxed fallback. The deadline gates
success and may elapse during a call. Assume trusted OS, package, /usr and
/etc mounts and no hostile same-user activity. There is no total disk quota
or defense against wholesale replacement of the kit.

Two forward passes use identical original WAVs and SFZ content. The named
output must match the SK_Nine control byte for byte by digest except the
[six observed labels](NAMED_LOOP.md), with the observed sample section offset
and exact ordered PCM in both. No library bytes are edited. Each reverse pass
sees only the named bytes under an unrelated filename. Waveform and
Performance reads must recover the entire expected no-loop SFZ and every
original PCM frame in order. A shared converter bug may affect all four
passes. Free hardware resources, import, tone and playback remain unknown.

Run the tests from the repository root.

    python3 -B -m unittest experiments.sample_kitchen.test_local_map
    SK_LOCAL_TEST_KIT="$LOCAL" python3 -B -m unittest experiments.sample_kitchen.test_local_map.Integration

The first run uses synthetic WAVs with stubbed forward output and reverse
directories. The optional second command explicitly runs the pinned tool
against generated mono and stereo maps in temporary directories. Before
adoption, run that check and the interactive command on both synthetic
profiles in an authorized offline kit. No runtime or audio ships here.
