<!-- FILE: docs/SAMPLE_KITCHEN_EXPRESSION_DESIGNER.md -->
# Sample Kitchen and Expression Designer

**M0 · Research and acceptance plan only.** This optional expansion branches from
[the stereo preview](https://github.com/JoseC1154/SoundMondo_Bridge/commit/fa13b0979500a2cc772839eb464382f2450232fc).
The [core roadmap](PROJECT_HANDOFF.md), Designer recipes, Sound Match, Library
and guarded temporary audition remain active. This plan grants no device,
installation, purchase, storage or publication permission.

The first question is whether one original sample survives independent Library
recall. In parallel, test expressive pressure on a synthesized sound with no
sample dependencies. Combine the two only after each works independently.

## What travels where

| Route | Evidence | Decision |
|---|---|---|
| A · Performance settings | **Observed** in prior supervised M6 trials. Velvet Relay matched 241/241 packets and Dusk Glass matched 379/379. **Documented** ESP Edit Buffer exchange uses Port 4 IN/OUT. | Match applies to the captured parameters. A DAW project recalls Edit Buffer state. Neither result establishes embedded sample audio. Keep Bridge's confirmed Port 1 flow separate. |
| B · Waveform data | **Documented** in the [ESP 3.0.1 manual, January 2026](https://data.yamaha.com/files/download/other_assets/0/2232310/ESP_manual_En_v301_D0.pdf#page=21), p. 21. WAV/AIF feeds User Waveform memory on each side. | **Unverified** ESP click sequence, encoding limits, resampling and loop behavior. A Waveform reference alone cannot recover missing audio. |
| C · Isolated Library | **Documented** in the same manual, pp. 4, 6–8 and 17–21. Save from the User area to a Library file (`.Y2L`). Load into the Library area. Data Transfer also supports an individual installed Library over Port 4. | **Unverified** custom-sample round trip. Treat Save as bank-wide. User (`.Y2U`) and Backup (`.Y2A`) carry broader state. A scratch DAW song does not isolate ESP User storage. |
| D · USB fallback | **Documented** [M6 formats](https://manual.yamaha.com/mi/synth/montage_m/en/om01basicoperation0240.html) and [Element Edit](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0090.html). | Prefer loading the qualified Library from USB. Direct WAV/AIF via AWM2 Element → Osc/Tune → New Waveform changes User storage and requires its own approval. It cannot prove ESP export. |

**Blocked for automation.** No supported public sample-authoring CLI or API was
established in the reviewed materials. No raw parameter writes, Port 4 replay,
automatic Store, automatic gain or general Sync eligibility. See
[ESP integration](ESP_INTEGRATION.md) and [control preflight](SOUND_DESIGN.md#required-control-preflight).

## Resource checks before any trial

Record actual ESP build, host, M6 firmware, free waveform memory and free slots.
[Yamaha's synchronization guidance](https://yamahasynth.com/learn/montage-m/blakes-take-exploring-esp-iii/)
requires matching versions. Confirm compatibility before connecting. The
[3.01 updater](https://usa.yamaha.com/support/updates/montagem-os-updater-lw.html)
warns of memory initialization. No update is part of this plan.

- [M6 OS 3.0 specifications](https://usa.yamaha.com/musical-instruments/keyboards/products/synthesizers/montagem/specs.html)
  list 3.7 GB User waveform storage and 16 internal Parts. Keyboard Control
  groups Parts 1–8. ESP sounds Parts 1–8 only. Up to 24 Libraries and 640
  Performances per Library apply to the documented generation.
- Hardware maximum voice pools are [128 AWM2 preset and 128 AWM2 User](https://shop.sg.yamaha.com/products/keyboards/montage-m6.html),
  FM-X 128 and AN-X 16. ESP in MONTAGE M mode lists AWM2 128 total, FM-X 128
  and AN-X 16 (manual p. 8). Buffer cache size is separate from hardware capacity.
  Budget simultaneous Elements, overlapping layers, held notes and release tails
  per pool. Verify actual note stealing with sustain on the target build.
- An [AWM2 Normal Part](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0080.html)
  has eight ordinary Elements or up to 128 extended. Each Element selects one
  Waveform. Its mono/stereo Key Banks map samples by note and velocity. Verify
  root, range boundaries, gaps, overlaps and duplicate triggers. The current
  [operation manual](https://data.yamaha.com/files/download/other_assets/2/2172442/MONTAGE-M_operation_manual_En_v300_K0.pdf#page=325)
  describes mapping and full-memory errors. Numeric M-series Waveform and Key
  Bank ceilings remain unresolved. Do not substitute legacy limits.

## Acceptance A · One original tone

1. **Rights and isolation.** Use an original, non-musical test tone. Record
   owner, license, permitted sampling, transformation, storage and distribution
   separately. Stop on missing rights. Keep audio and receipts private. Obtain
   approval for a disposable licensed ESP environment with a demonstrably clean
   User bank and no unrelated assets. Use one DAW at a time. Never clear a
   working bank to make room. Stop if isolation or rollback is uncertain.
2. **Minimal librarian trial.** After approval, test one short 44.1 kHz PCM16
   mono WAV. This is a proposed input. Record the actual import screen and
   any conversion. Use one initialized AWM2 Part, one active Element, one new
   User Waveform and one Key Bank. Set the known root, narrow key range and
   velocities 1–127. Disable looping and unintended modulation. Check root,
   adjacent keys, silence outside range, soft/firm response and release.
3. **Prove portability.** Within the disposable environment only, store under
   a unique new name and save a new Library file. Inventory one Performance,
   its Waveform and Key Bank, with no other user content. Hash the file.
   In a second approved clean environment without the source WAV, original
   User Waveform or cached project, load the Library, restart and recall.
   Verify Library-bank reference, pitch, duration, level, envelope and audible
   identity against repeated source prints. Reject silence, fallback waves,
   missing dependencies, unexplained differences or any overwrite prompt.
4. **Separate M6 decision.** No working Library or instrument changes before
   independent recall and explicit approval. Record the starting inventory,
   owner-confirmed backup and recoverable saved baseline. Protect unsaved
   edits. Load into a free slot via USB → Utility → Contents → Load → Library
   File. Avoid Library Import, which copies dependencies into User memory.
   Repeat the listening checks and compare inventories. Test individual ESP
   Library transfer only as a separate approved alternative.
5. **Rollback.** Recall the saved baseline. Confirm no other sound depends on
   the test Library. With removal approval, delete only that uniquely identified
   test entry in [Data Utility](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0320.html).
   Compare the original inventory, storage and baseline sound. Stop on any
   discrepancy. Never run a blanket restore, optimize or initialize automatically.

### Audio evidence and reuse

Keep a separate versioned manifest for each immutable original and each derived
revision. Include parent and output hashes, rights, format, frames, source
pitch/velocity, root, loop points, trim/fade/resampling history, destination
mapping, versions, approvals and recall results. Preserve raw files separately.
Counts **45 / 180 / 1,056** are proposed capture profile counts only. Estimate
PCM bytes from frames × channels × bytes per sample plus measured container
overhead. Neither count nor file size establishes playable capacity.

**Reported synthetic audit**, separate from the librarian trial above. An
original mathematical C4 probe (8 s, 48 kHz stereo PCM16) measured −12.041 dBFS
peak, −15.911 dBFS held RMS and 261.809 Hz on a stable interval. Six negative
cases were rejected. Strict full-note pitch analysis refused this probe.
Keep that refusal. Qualify the stable-window method separately and log its
boundaries and uncertainty. It grants no ranking, tuning or export approval.

| Existing component | Reuse boundary |
|---|---|
| [Reference worker](../reference_worker.js) | Local segment screening and rejection reasons. Keep strict pitch and comparison gates. |
| [compare.py](../experiments/sound_match/compare.py) and [match.py](../experiments/sound_match/match.py) | Fixed-protocol paired prints and one-second synthetic probes respectively. Neither is a general sample importer. |
| [daw_handoff.py](../experiments/sound_match/daw_handoff.py), [audition.py](../experiments/sound_match/audition.py) and [browser handoff](../audition.js) | Reuse operator-attested A/A2/B receipts and repeat checks. Qualify new timings and pressure stimuli separately. |
| [render_job.py](../experiments/sound_match/render_job.py) | Mock job contract only. No live host or authenticated playback evidence. |

## Acceptance B · Expression on a synthesized voice

Track each route separately as **D** (documented), **V** (verified setting
on the named build) and **T** (tested musical response). Record evidence for
each column. A documented destination or successful recall alone cannot prove
an audible response. Velocity describes the initial strike. Pressure changes
during a held note.

| Input and scope | D | V | T |
|---|---|---|---|
| M6 keybed → channel pressure | Shared by notes on the receiving channel | Pending | Pending |
| External polyphonic aftertouch (PAT) → M6 | Key pressure recognized. M6 keybed supplies channel pressure only | Pending | Pending |
| Host → ESP 3.0.1 | Ordinary and key-specific Elem Level | Single AWM2 CS80 Sine Element, level 80, Standard Uni +20 | Repeated CAT and PAT level response in this configuration only |

In Designer → Expression Designer, expand **See the pressure steps and level
changes** for the reported measurements. CAT raised both held notes and
returned to baseline. PAT raised each target separately while the other
changed by less than 0.003 dB. Re-export shifted pressure events by +9.375 ms
and changed PAT 96/127 to 95/126. Exact event preservation remains unverified.
These measurements do not validate a player's sketch, other sounds or hardware.

[Yamaha H0 Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=198),
pp. 198–207, 244 and 257, distinguishes ordinary After Touch source 2 from
four separate Key Controller Sets per applicable Part. Inspect each set's
enable, destination, curve, polarity and ratio, receive switches and competing
routes. These decimal IDs belong to different tables and are never write addresses.

| Destination | Ordinary | Key-specific |
|---|---:|---:|
| Part Volume | 55 | No PAT equivalent listed |
| AWM2 Element Level | 60 | 2 |
| AWM2 Element Cutoff | 85 | 9 |
| FM-X Operator Output Level | 106 | 26 |
| AN-X Oscillator Output Level | 136 | 39 |

Start later with one initialized synthesized Part and one intentional route
in a disposable copy. Use an unchanged baseline and repeat, then a candidate
at fixed note-on velocity 80. Step pressure through 0, 32, 64, 96, 127 and
back to zero, with equal holds and at least two passes. Capture input events
and compare peak, held RMS, brightness, pitch, attack, release, clipping and
repeat spread. Hold two separated notes on one channel, target each in turn
and measure both notes independently. Require the untargeted note to remain
within baseline variation for PAT. Expect shared response for channel pressure.
Reject stuck modulation, wrong-note response, clipping or ambiguous routing.
Release pressure and notes, restore the saved baseline and verify repeat recall.
Retain player feedback separately from measurements.

## Tool choices and roadmap

- [SampleRobot promotion](https://yamahasynth.com/learn/montage-m/samplerobot-montage-edition/)
  ended March 31, 2025. Verify any existing license. The [vendor catalog](https://samplerobot.com/pages/products)
  lists legacy X7L/X7U. Native Y2L export remains unconfirmed.
- [John Melas M-specific Waveform Editor 1.0.2](https://www.jmelas.gr/montagem/wave.php)
  advertises WAV/AIFF, Key Bank mapping and dependency copying for OS 3.00+.
  Confirm licensing and actual file output before a trial.
- [YSFC Forge](https://github.com/YSFCforge/ysfc-forge/tree/d0dcf02242970ebaa0e6efca09c5248ffe064c31)
  documents library dependencies and conversion. Review MIT and legacy LGPL-3.0
  components separately. Existing Builder 15.93 and Converter 1.74 pins do
  not establish supported raw WAV authoring.

| Stage | Exit evidence |
|---|---|
| M0 · Scope | Review this evidence register, unknowns and stop conditions. |
| M1 · Intake | Rights, immutable source, derivative manifest and negative tests. |
| M2 · Expression | Synth-only pressure matrix, repeat and isolation checks. |
| M3 · Librarian | One-tone isolated export and clean independent ESP recall. |
| M4 · Hardware | Approved M6 Library trial, audible recall and verified rollback. |
| M5 · Multisampling | Small mapped set passes key/velocity boundaries, loops and resource tests before scaling. |
| M6 · Hybrid | Sampled and synthesized layers pass solo, blend, controller, headroom and sustain tests. |
| M7 · Conversation | A request such as “let the held notes bloom” asks whether one note or the whole chord should change. Offer only qualified routes for the available controller and sources. Keep unverified ideas plan-only and require fresh review before export or audition. |
