<!-- FILE: docs/GAIN_CALIBRATION.md -->
<!-- SoundMondo Bridge | offline gain decisions | source signature: smbridge-gain-docs-v1 -->
# Offline Performance Volume calibration

The controller proposes a test value or identifies a supplied observation
within tolerance. It never renders, launches a host, accesses audio, writes
settings or verifies the source. The private endpoint report motivates
63 and 127 only. The controller contains no stored ESP measurements, gain
curve, ABI or Yamaha parameter address. All examples and tests are synthetic.

## Run locally

From the repository root using Python 3.10+ and the standard library, run

```sh
python3 -B -m unittest discover -s experiments/sound_match -p test_gain.py
cd experiments/sound_match
python3 -B -c 'from test_gain import fixture,json; print(json.dumps(fixture()))' | python3 -B gain.py
```

The example asks for −6 dB relative to the first control. The first proposal
is 95, the midpoint in **parameter space**. The output gives no predicted
level. For private use supply one local JSON object on stdin to
`python3 -B gain.py`. Read the single JSON object on stdout. The input limit
is 8192 UTF-8 bytes including whitespace. Duplicate, extra and missing keys
are invalid. Keep the complete original log and append one fresh observation
only when requested. Never promote an example to real evidence.

## Exact input

| Required job key | Meaning |
|---|---|
| session | Opaque ASCII identifier matching `[A-Za-z][A-Za-z0-9_-]{0,31}`. Bind externally to one immutable setup, target and limit. |
| evidence | Exactly `synthetic-test`, `user-authorized-render` or `user-authorized-hardware`. Declaration only. |
| parameter | Exactly `performance_volume`. No Part edits, FX, normalization or other compensation. |
| target_db | Finite number −60 through 0. Desired RMS change from first 127, inside the inclusive measured bracket. |
| peak_limit_dbfs | Finite number −60 through −1. All readings including baseline must already satisfy this ceiling. |
| readings | Array of 3–9 objects in order. First 127, independent repeat 127, then 63, then the exact proposals in sequence. |

Every reading requires all keys below. Numbers exclude booleans.

| Required reading key | Meaning |
|---|---|
| id | Unique pass identifier with the session ID syntax. |
| session, evidence | Exact copies of job fields. Never mix runs or evidence sources. |
| volume, readback | Integer setting and independently checked actual setting. They must agree with the expected step. |
| verified | Boolean true attests to a completed pass with verified control identity and readback. In simulations this is a mock assertion only. |
| clean | Boolean true attests to an isolated comparable pass with no clipping anywhere, no dropout, silence, timing or noise issue, and unchanged setup. |
| rms_dbfs, peak_dbfs | Finite absolute stereo RMS in the fixed active window and whole-pass sample peak. Require −60 ≤ RMS ≤ peak ≤ ceiling, in dBFS. |
| shape | Maximum of the four normalized distances from the first 127 (envelope, spectrum, time-frequency and stereo). First row zero, repeat 0–1e-10, others 0–0.001. |

Use the [paired comparison procedure](AUDIO_ANALYSIS.md#compare-a-private-pair-of-wav-exports)
only for its supported protocol. Keep the same A and independent A2 across
comparisons. Require comparable inputs, reviewed flags and no repeat shape
warning. Use sustained RMS, peak and the maximum of each relevant normalized
distance object. Other note sequences require a separately validated equivalent
measurement protocol. Keep test notes, velocity, timing, sustain, preset,
routing, effects, controllers, render mode, meter and gain fixed. Reject
unverified data upstream. Never infer readback or authorization from a WAV.

Supply raw JSON decimal literals directly. Use at most 64 characters per
numeric token and a stored decimal exponent from −40 to 40 inclusive
(explicit exponent minus fractional digit count). The parser rejects
nonfinite values and extreme scales such as ±1e−999. Decisions use 64-digit
decimal arithmetic with inclusive limits and no extra slack on peaks.
Only final display numbers convert to floating point. Pre-rounding through
another parser may lose information the controller cannot recover.

## Decision and stop rules

Repeat RMS and peak may each drift at most 0.05 dB. Peak minus active RMS
must stay within 0.1 dB of the initial difference. Both levels must strictly
increase with distinct settings across all observations. These conservative
prototype screens can reject benign quantization or natural variation.
They cannot establish perceived loudness, true peak, unchanged tone or safety
of an unmeasured trial. Review monitoring and headroom independently.

Each valid response carries the session, declared evidence, current integer
bracket, number of intermediate observations and `independently_verified=false`.
Exit 0 covers the following outcomes.

- `needs_render_and_readback` gives one unverified `proposed_volume`. Obtain
  separate authorization, a fresh render and actual readback before appending.
  Stop if any cannot be obtained. A proposal confers no permission.
- `observed_in_tolerance` reports the closest measured bracket endpoint
  (lower on ties), its observed signed RMS delta within ±0.1 dB and sample
  headroom to full scale. Repeat the selected value independently before use.
- `indeterminate` stops before accepting a match or proposing another trial.
  For each neighboring pair of measured settings in volume order, compare
  both RMS and peak gaps with the larger absolute RMS or peak drift of the
  two 127 passes. Include each 127 pass against its lower neighbor. If any
  strictly positive gap is at or below that drift, the observed ordering
  may reflect repeat variation. This includes neighbors dropped from the
  current bracket. Zero or reversed gaps remain invalid. One repeat gives
  a conservative screen, never a statistical noise bound.
- `unresolved` means adjacent levels miss tolerance. Do not extrapolate.

Invalid inputs, changes inconsistent with prior proposals and extra readings
after a stop yield `invalid` with an error and exit 2. The search halves a
64-step interval, so a complete history permits at most six intermediate
proposals. The program is stateless. A trusted caller must retain the log,
enforce the budget across restarts and verify measurement provenance and
independence. It cannot detect rewritten histories or false attestations.
No renderer connection or real intermediate value has been tested here.

## Synthetic regressions

With baseline −12 dBFS, repeat −12.05 passes. For target −6 dB both −18.1
and −17.9 stop in tolerance. Endpoints −12.16 and −12 tie at target −0.08
and select 63. With 0.04 dB repeat drift, −20 and −19.999999 at 95 and 111
stop as indeterminate. So do −18.11 and −18.09 despite entering tolerance.
The smooth nonlinear mock sweep resolves all 65 targets. A second synthetic
curve with a 0.02 dB rise across 95–111 and 0.04 dB drift stops 15 of 65
as indeterminate. The other 50 meet the numeric criterion. These counts
describe the fixtures only.
