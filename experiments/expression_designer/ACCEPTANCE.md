<!-- FILE: experiments/expression_designer/ACCEPTANCE.md -->
# FK · Held pressure rehearsal

From the repository root, use Python 3.10+ with the existing NumPy dependency.

```sh
python3 -B -m experiments.expression_designer.acceptance plan cat 1
python3 -B -m experiments.expression_designer.acceptance plan pat 16 | python3 -B -m experiments.expression_designer.acceptance validate pat 16
python3 -B -m experiments.expression_designer.acceptance controls pat 1 brightness expected
python3 -B -m experiments.expression_designer.acceptance controls cat 1 level leak
python3 -B -m unittest experiments.expression_designer.test_acceptance experiments.expression_designer.test_pressure experiments.pressure_response.test_diagnostic experiments.expression_audit.test_conflicts
```

This offline extension of the [pressure plan](../../docs/SAMPLE_KITCHEN_EXPRESSION_DESIGNER.md)
prints JSON only. No SMF file, playback, routing, device or audio file access.
Validate takes a UTF-8 JSON plan up to 16 KiB on stdin. Supply the expected
mode and one-based channel independently. Exit 2 rejects malformed or altered
plans. Exit 0 validates exact plan content or reports synthetic measurements.
An intentional negative control can exit 0 with synthetic_pattern_matches false.
The hash identifies canonical content, never permission or physical provenance.

## What should happen

Two simultaneous sustained diagnostic notes (62 and 69) share one channel.
Each trial is repeated twice from rest, including a zero-only control.
Events are [frame, decimal MIDI 1.0 bytes] in order at 48000 frames/s.
At 1 s both notes start once at velocity 80, then pressure steps through
0, 32, 64, 96, 127 and 0 at one-second intervals. Hold the final zero
through 7 s, then release both notes with explicit note-offs. Observe through
8 s. No retrigger, sustain or configuration events. Each trial assumes
initially clear pressure. Using n = channel minus one, status bytes in hex
are 9n for note on, 8n for off, Dn followed by one pressure value for CAT,
An followed by key and value for PAT. PAT clears both keys initially.
See the [MIDI message table](https://midi.org/summary-of-midi-1-0-messages)
and [DX evidence and limits](README.md). Example AWM2 Element Level uses
ordinary ID 60 versus key-specific ID 2. These describe possible destinations
only. No controller slot is claimed.

| Later queue item | Positive level example | Failure or uncertainty |
|---|---|---|
| 6 · M6 physical CAT | Both held notes respond together on the channel | Only one changes, no reliable pressure trace, or another controller moves |
| 7 · external PAT | Hold both, target 62 only, then in a fresh trial target 69 only | Either untargeted note moves beyond baseline spread or the target fails to respond |

## Synthetic controls

The [EH analyzer](../pressure_response/README.md) supplies timing and a separate
single-tone flat/rising check. FK interprets planned pressure bytes and
constructs two phase-distinct repetitions of the central 600 ms of each
stage. Two mathematical tones and their second harmonics are summed in
memory. Hann-window projections at the four known frequencies estimate
relative two-component level and second-harmonic/fundamental ratio in dB.
The brightness exercise uses a harmonic ratio proxy, independent of DX's
level example. It makes no prediction about an actual filter or patch.

Use level or brightness and expected, flat (no response), leak (shared PAT
or partial CAT), or drift (failed return in repeat two). The artificial
response curve is 0/1/2/3/4/0 dB. A positive screen requires steps above
0.10 dB and at least 0.50 dB total in both repeats. Both axes must return
within 0.10 dB and agree between repeats within 0.10 dB. A flat control
must also stay within 0.10 dB throughout on both axes. Other evidence
is inconclusive or a pattern mismatch. These limits exercise synthetic
logic only. The windows omit attack and release and cannot prove a real
note was held, a MIDI event arrived or a device responded.

## Later evidence gate

Read-only review first. Inventory existing assignments, Scenes, receive
switches, controller sources and conflicts using the [audit](../expression_audit/README.md).
Leave Part 8, mixer, gains, global settings, routing and live sounds untouched.
Only proceed with separate approval, an already isolated safe test setup,
known restore procedure and a disposable single synthesized Part. No Store.
If exact physical key velocity or pressure steps cannot be independently
observed, log a qualitative observation only. External CAT cannot certify
the physical keyboard. PAT requires an independently verified external
key-pressure source. The [single ESP test](README.md) cannot certify either hardware path.

Record the version, exact source identity, route, channel, timestamped
input trace and independent take identities privately. Compare repeated
unchanged and zero-pressure baselines with repeated positive trials. Verify
one strike and release per note, stable input velocity, pressure type,
timing and return. Check both channels for clipping, dropouts, pitch,
attack, sustain, release and residual sound. Measure each note against
its own baseline and repeat spread on both axes. Require independently
resolvable notes and isolated-note controls before interpreting a mix.
If harmonics overlap, repeats disagree, pressure is missing or an unrelated
effect moves, withhold attribution. Flat level alone cannot exclude a
timbre change. Keep musician feedback separate.

On interruption stop the stimulus. The separate abort description clears
pressure, releases both keys and lists channel-wide All Notes Off and All
Sound Off (CC123 and CC120). These can silence unrelated notes. Never apply
on a shared setup or without separate authorization. Verify silence,
controller return and original state before any retry. No action is automated.
