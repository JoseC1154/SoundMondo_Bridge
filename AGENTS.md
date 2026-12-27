<!-- FILE: AGENTS.md -->
# SoundMondo Bridge — agent handoff

Read this file **before** designing a Yamaha Performance, changing conversion logic,
or interpreting a hardware test. It is the shared project guidance, not a list of
things the user should manually program. Read [the sound-design guide](docs/SOUND_DESIGN.md)
for the parameter checklist, design recipe, verified field mappings, and evidence.
Keep both files current as real findings are verified; do not erase previous
working behavior, upstream notices, or known limitations.

## Product roadmap

The approved direction is **SynthKitchen Studio — MONTAGE Edition**, an evolution
of this repository. Read [the master project handoff](docs/PROJECT_HANDOFF.md) for
workstream ownership, design requirements, ESP feasibility, integration gates,
and evidence standards. Preserve existing working Bridge behavior throughout.

For ESP, start with the [private findings and manual feedback proof](docs/ESP_INTEGRATION.md).
Use approved Studio One exports with the M6 disconnected. The restricted
CLI remains blocked. Keep the [paired WAV checks](docs/AUDIO_ANALYSIS.md#compare-a-private-pair-of-wav-exports)
and [gain proposals](docs/GAIN_CALIBRATION.md) offline. Verify caller-declared
evidence independently. No integrated renderer or hardware parity is established.

## What the player actually wants

- Primary workflow: the player describes a sound; the agent designs it and
  delivers a checked, separate `.syx` download. The player imports it into
  Library Builder, auditions it on the MONTAGE M6, and makes any fine adjustments
  on the keyboard. The browser mixer is optional, not the goal.
- A good Performance must be **playable, expressive and enjoyable**, not merely
  syntactically valid or named correctly. Design the entire Performance,
  including every contributing Part and every enabled Element/Operator/Oscillator.
- For romantic Latin ballad / layered worship-style keyboard sounds, prefer a
  warm, natural and dynamic electric piano, with real factory/native EP and
  grand-piano Parts when available. The main keyboard attack should be clear;
  the strings and pads should bloom behind it. Avoid harsh metallic or pan-like
  timbre, artificially flat velocity response, excessive release/FX wash and
  unexpectedly quiet output. Raise levels intelligently with headroom, not by
  taking every volume/gain to maximum.
- **Stock-level gain calibration is required.** A volume number is not
  acoustic loudness. Compare each custom Part against a comparable authorized
  factory Part or the player's known-good reference at equivalent note/velocity,
  output and controller settings. Audit the full internal signal chain before
  changing faders; prefer preserving factory Part and engine gain structure
  over starting from a basic test-tone template. Where audio/readback is
  available, compare relative output and headroom for solos and the combined
  Performance. Mark acoustic loudness and feel as unverified until auditioned.
- If the player supplies a preferred sound as a reference, compare **the complete
  gain structure, engine, velocity behavior, operator/element shaping, envelopes,
  panning, effects, sends/returns, control assignments and scene state**. Do not
  duplicate an unrelated instrument just because it exists in the reference;
  add bass, organ, guitar, splits or extra layers only when requested.
- **Every newly designed Performance must include a suggested Super Knob
  flow**: define the musical purpose and expected sound at low, middle and
  high positions, the starting position, the linked Part controls/destinations,
  and intentional curves/inversions. Keep the lead playable across the sweep;
  check the entire level and effect trajectory for smoothness and headroom.
  Program it only through a verified supported mapping; clearly distinguish
  a proposed flow from an implemented and hardware-tested one. Deliver the
  short flow with the SYX file, even if the mappings are still suggestions.
  Also provide a **complete performance-control map**: Mod Wheel, Ribbon,
  Assignable Switches 1/2, Pitch Bend, sustain/expression/foot controls and
  useful Common/Part assignable knobs or Scenes. Document the purpose, target,
  default/resting state, range or on/off behavior, and mapping verification.
  Leave a control intentionally unassigned when it has no musical job.
- Run the [required control preflight](docs/SOUND_DESIGN.md#required-control-preflight)
  for every new sound and Part replacement. Start unused controls unassigned.
  Check Common and Part routes, Ribbon Grid, labels, receive switches and
  Scenes even when the copied Part matches its donor exactly. Preserve saved
  player files, including the Jose Edit, unless a separate edit is requested.
- Normal keys should start with Portamento off. Preserve intentional glide in
  imported sounds and synth leads; do not silently change them globally.
- Create a separate named revision; preserve the original file. Provide a
  short explanation of intended differences and an easy one-step-at-a-time
  audition procedure. Do not require the player to stay at the keyboard during
  offline work. Let the player's listening feedback drive the next revision.

## Verified capabilities, not promises

- Current development/preview branch: `bridge/library-builder`. Do not change
  `main`, force-push, or publish unapproved preview changes. Check the actual
  branch head and the latest README/test files before relying on this summary.
- Local server: `python3 bridge.py` (Python 3.10+, localhost port 8765); use the
  pinned YSFC Forge v1.74 converter and upstream Library Builder v15.93.
  GitHub Pages is not the MIDI conversion server. Preserve licensing, checksum
  pins, browser sandboxing and local-only processing.
- Hardware capacity is distinct from conversion coverage: MONTAGE M
  Performances have up to 16 Parts; up to eight can be keyboard-controlled
  together. AWM2 allows up to 128 Elements per Part on M; FM-X has eight
  Operators and 88 algorithms; AN-X has three Oscillators and noise. A legacy
  MODX AWM2 Part has at most eight Elements.
- General legacy Check & Sync currently supports recent pure MODX AWM2,
  contiguous Parts 1–8, with strictly verified waveform/effect/parameter
  mappings. It does not mean any eight-Part Performance is compatible.
  Mixed engines, unknown mappings/banks/effects/fields, external waveforms,
  active Arp/Scene/Motion Sequence or unsupported zones are still rejected.
  MODX+, original MONTAGE, and arbitrary legacy FM-X/AN-X are not supported by
  the general gate. Keep previously pinned successful routes intact.
- Native `Check & Sync` / `Audition` supports reviewed exact native
  fingerprints, including the current FM-X / CFX keyboard variants. It is
  **not** a generic native file loader. For a new native draft, explicitly
  verify and add its exact fingerprint and packet inventory to the reviewed
  route; request preview publication approval before changing the remote.
  Do not loosen the guard just to make a file load.
- Known real M6 results: one-Part generic 261/261, two-Part 399/399, three-Part
  537/537; prior pinned/native successes are documented in README.
  See the [two additional M6 trials](README.md#m6-hardware-results-on-2026-12-27).
  JC Eight Layer Test matched all expected packets with two extras. JC FM
  Velvet Grand matched exactly. The player restored the silent Stock FM EP
  by lowering Part 7 Assignable Knob 1 on the M6. The private Jose Edit
  preserves the full adjustment. Its M6 readback matched 1,191/1,191 packets.
  Grid Clean is a separate offline-only revision.
  For every new layer [trace donor controls, screen each knob-to-Volume
  route and solo the layer](docs/SOUND_DESIGN.md#checking-a-transplanted-layer).
  Never conflate simulated MIDI, valid file bytes, hardware recall and
  subjective audible quality.

## Before touching a MIDI or conversion path

1. Read [README.md](README.md) and [docs/SOUND_DESIGN.md](docs/SOUND_DESIGN.md);
   use Yamaha's official Data List/Operation Manual and the existing independent
   mappings rather than guessing a parameter's meaning, width, range or unit.
2. Use only original synth parameter designs or user-provided/authorized sound
   material. Obtain an actual authorized capture when the requested stock Part
   or native engine is not available; do not invent or reconstruct missing
   data. Keep user captures, samples, raw dumps, converter HTML and fixture
   binaries outside the public repository.
3. All sound-design edits are offline and reversible. Check source and output
   checksums, address inventory, sizes, engine/Part count, waveforms, routing,
   source-derived parameter values and exact candidate SHA-256. Reject unknowns.
4. Only the player-confirmed, selected local Port 1 audition may write the
   temporary edit buffer. No Store, overwrite of saved sounds, backup restore,
   unsolicited MIDI write, or silent modification of the current Performance.
   Save existing edits first and monitor at low volume.
5. Native and legacy Sync request fresh readback automatically. Keep each
   download tied to the checked reply and originating ports. After manual
   edits, **Read current sound → wait for completion → Download capture**.
   Verify the title. Never compare an old download to a new patch.
6. Test independently before publication. Do not regress the existing native,
   pinned legacy, generic AWM2, automatic Init, library export or draft paths.
   Record exact tested commit, separate hardware verification and outstanding
   blockers. Ask before publishing a new preview; do not bundle raw sound data.
