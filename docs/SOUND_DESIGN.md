<!-- FILE: docs/SOUND_DESIGN.md -->
# Designing and validating a MONTAGE M Performance

This guide carries forward the project's tested musical and engineering lessons.
It is not an exhaustive Yamaha parameter dictionary. A Performance may contain
thousands of distinct parameter instances, so use the official data rather than
assuming one short list covers every engine and configuration. Read the
repository's [AGENTS.md](../AGENTS.md) first.

## 1. Design a playable instrument

Start with a sonic goal and a musical role for each layer. For a warm, expressive,
layered EP, the main EP needs to respond promptly and remain prominent at both
soft and firm playing. A genuine stock grand and native FM-X EP can provide
natural articulation/body, while a quieter pad or strings sustain behind it.
Stereo attack layers can be velocity-gated so they enhance stronger accents
without making every note harsh. Do not use protected compositions as design
fixtures. A timbre, patch or layer is not a song; use original parameter settings
or edit only supplied sound material. Do not copy samples or proprietary preset
assets from another application.

For **every** Part and enabled engine component, review the checklist:

| Area | Things to evaluate |
| --- | --- |
| Performance Common | Master level, pan, EQ, global effect switches, reverb/variation type, return, routing, dry vs wet, master compression/level and sidechain, tempo and scenes. Stored effect type alone is not proof the effect is on. |
| Part roles | Engine, factory/preset dependencies, on/mute, Keyboard Control, note limits, velocity limits and crossfades, pan/stereo spread, tuning, mono/poly, glide, priority of foreground/background, MIDI zones and output routing. |
| Gain staging | Element/operator output levels and carrier/modulator roles, velocity sensitivity/offset/curve, filter gain, Part level, dry level, insertion gain and dry/wet, per-Part sends, Common returns/master gain. Check the whole layered chord for headroom and muddiness, not just one isolated fader. |
| AWM2 Elements | Actual waveform bank/ID/name, enable/group/XA, stereo mapping, sample dynamics, note/velocity ranges, key-on delay, pitch/bend/PEG, filter type/cutoff/resonance/velocity influence/FEG, amplifier velocity response/AEG levels/times, key scaling, EQ, LFO and insert routing. |
| FM-X | Native algorithm and actual carrier/modulator graph, ratios/coarse/fine, oscillator/spectral shape, feedback, operator levels (carrier gain vs modulator timbre), operator key and velocity sensitivity, operator envelopes/rates/levels, pitch/frequency scaling, common amp/filter envelopes, effects/output. Do not treat FM operator level as a simple independent layer volume. |
| AN-X | Oscillator waveform/shape/tuning/level, noise, oscillator sync/FM/ring modulation, filter, drive, amplitude and modulation envelopes/LFO, key tracking, stereo/unison and voice behavior. Keep these out of an unverified legacy conversion route. |
| Playing response | Attack and release for EACH layer, note hold/decay, key-on delay (small values only for supporting layers), sustain/half-damper, pitch/portamento, velocity crossovers, response to soft/medium/firm notes, repeated chords, sustained transitions and note-off. Avoid guessing milliseconds from raw envelope values. |
| Effects | Part insertion A/B type, parameter table, routing and enable switches, system reverb/variation send vs return, rate/depth/feedback and dry/wet for chorus/pan/delay. Use subtle effects where a dry initial attack is needed. Check stereo as well as mono. |
| Controls | Common/Part assign knobs, Super Knob links, physical initial values, controller offsets, pedal/expression/aftertouch/mod wheel/ribbon, scene memory, Arp/Motion Sequence enable and routing, and controller destinations after a Part is replaced. |
| Polyphony | Count actually sounding AWM2 Elements including overlaps/release tails; manage layering and sustain. FM-X, AN-X and AWM2 use different voice pools. More Parts/elements is not always a fuller usable sound. |

The player generally wants a ready-to-play mix that can be adjusted further
on the M6. Favor real dynamic/touch behavior over a flattering static sound.
A request to change one Part should preserve other Parts and Common state
unless the player also asks to rebalance the entire Performance.

### Stock-level loudness and gain calibration (required)

The player noticed some newly authored Parts were much quieter than equivalent
factory Parts. This can happen even when their Part volume numbers look high:
a Part fader is only one stage in a signal chain, not a decibel or perceived
loudness measurement. An AWM2 sample's source level, number of simultaneously
sounding Elements and level scaling, or the FM-X algorithm's actual audible
carriers and amplitude envelopes, are foundational. A basic oscillator/test
template may have low or atypical values that sound weak when a stock waveform
is inserted. A factory *Performance* has been shaped as a whole instrument;
using a factory waveform by itself does not reproduce its gain structure.

Before approving a sound:

1. Choose a comparable **authorized stock Part or user-authored reference** for
   each important layer (or a captured entire factory Performance). Record its
   engine, Part/Element/operator settings, actual output conditions and
   expected musical role. When available, prefer the complete stock
   Part and its engine/insert setup, rather than transplanting a waveform
   into a generic Init/test template. No copying samples or unprovided data.
   For example, reuse an already-authorized capture of the factory CFX + FM EP
   donor for its corresponding grand and FM EP Parts, and a known-good user
   FM-X EP reference for custom keyboard-core layers, rather than asking for
   another capture of the same sound.
2. Compare matching notes and dynamics. For actual audio verification use the
   same instrument, output routing, master knob/mixer/interface gain, control
   position, active Scene, sustain state and reproducible note velocities/registers.
   Compare soft, medium and hard single notes, held notes and ordinary chords
   (original test exercises, no song needed). Solo each Part by muting the
   others; a supporting Part should be deliberately quiet, not accidentally
   inaudible. Restore the full mix and test the loudest chord/swell and note-off
   tails at the saved starting position and the fullest end of the Super Knob.
   Check Main L&R stereo headroom and that the lead stays clear. Keep automatic
   gain/normalization off in comparative recordings. If the player provides
   audio, compare peak and sustained RMS or
   short-term loudness in the same conditions, **and** ask how it feels.
3. Diagnose where level is being lost or altered:
   - **Source/engine:** sample output and enabled Element count, velocity zones
     and crossfade, level/velocity sensitivity, keyboard scaling, amplitude
     envelope and gain; for FM-X identify the algorithm's audible carriers,
     their output levels and envelopes. Modulator level changes brightness,
     not necessarily loudness. For AN-X verify oscillator/mixer and amp level.
   - **Tone stage:** filter type/cutoff/resonance/gain and envelope depth,
     key/velocity tracking, EQ cuts/boosts and insertion-effect output level
     or dry/wet settings.
   - **Part stage:** mixer level, pan, mute/Keyboard Control, dry level,
     note/velocity restrictions, output destination, controller offsets and
     active Scene, assignable knob and expression pedal state.
   - **Common stage:** master level, system reverb/variation sends and returns,
     EQ, compressor/master effect switch and true output gain, stereo/mono
     summing, Super Knob and linked controls. Distinguish the stored Common
     master value from the physical output knob and external PA/mixer gain.
     An effect preset can be stored while its enable switch is off.
4. Adjust origin/engine and gain staging where the difference is found, using
   documented engine settings; don't compensate for a weak carrier or filter
   by blindly maximizing all Part or master levels. Match the *role* of each
   reference Part, then rebalance the combined Performance. Headroom matters
   with layered chords, sustain, resonance or boost, and with all assigned
   controls at their loudest positions. If a strong stock Part is a better
   starting point, use it rather than constructing every layer from scratch.
5. Store the comparison and intended gain changes in the sound manifest. If
   only SysEx parameter data is available, compare those exact fields and
   label **gain structure checked; acoustic level and response not measured**.
   Do not claim a numerical Part volume or passing byte-level test proves
   equivalent SPL, a clipping-free mix or a natural feel. For unresolved
   loudness, request a simple isolated user-supplied capture/audio comparison
   rather than repeating arbitrary increases.

This requirement applies to *all* Parts, not just the lead. The lead and
supporting layers should be individually usable, and the full combination
should sound like an intentionally mixed factory-quality instrument.

### Suggested Super Knob flow (required for every new Performance)

The Super Knob should have a musical job tailored to the requested sound.
Do not make it an arbitrary collection of simultaneous effects or a master
volume knob. Give the player a useful continuous move for a phrase, worship
build, ballad, solo, accompaniment, or transition. Plan the flow even if the
current transfer route cannot encode it safely. Identify whether the supplied
file actually contains the assignments or whether the plan is a suggestion.

For a warm EP/grand/strings/pad Performance, a possible progression is:

| Position (MONTAGE M value) | Musical role | Suggested behavior |
| --- | --- | --- |
| 0% (0, fully left) | Intimate verse or solo keys | Main warm EP forward and relatively dry; supporting piano at a natural level; pad/strings almost hidden. |
| 25% (256) | More body | Introduce a little grand/secondary EP and soft strings; keep the main EP attack unchanged. |
| 50% (512, middle) | Balanced accompaniment | Blend the grand and EP, add a gentle pad; moderate stereo width and reverb, with clear notes. |
| 75% (768) | Lift into a chorus | Gradually open pad filter and add strings/pad, increase ambience modestly; maintain lead definition and headroom. |
| 100% (1023, fully right) | Full expressive swell | Rich, sustained textures and a wider mix, without a loudness jump, excessive release or drowned piano. |

These are five suggested **listening checkpoints**, not five assignment
anchor fields. MONTAGE M uses 0–1023; original MODX uses 0–127. Use percentage
positions for model-neutral descriptions; use the verified model's raw values
when programming. MONTAGE M Common Assignable Knob link anchors are Left,
optional Mid, and Right; shaping between them depends on the actual curves
and destinations. The precise progression must follow the
Performance's actual layers. A solo piano might instead morph between clean,
warm and brighter/wider sounds, while keeping volume consistent. An organ/bass
split might alter expression, rotary or drawbar-related mappings rather than
automatically adding pads. Do not force every Performance to use this example.

Programming and validation checklist:

1. State the intended musical progression, useful starting/resting position,
   and what must remain constant (e.g. stable main EP level and attack).
2. Identify each exact **Super Knob → Common Assignable Knob (link enabled)
   → Part Assignable Knob → destination parameter** path, using the correct
   native/legacy Data List destination codes. For a Common-level parameter,
   the Common Assignable Knob may directly target it. Do not assume a Part
   Assignable Knob automatically follows the Super Knob. Preserve separate
   physical knob control unless the design calls for linking it.
3. Record the destination's base setting, minimum/midpoint/maximum intended
   effect values, curve, ratio, polarity and direction. Decide whether layers
   are blended or crossfaded, avoid abruptly switching unless intentional,
   and avoid unintentionally muting the lead at zero. Use complementary gains
   rather than simply piling every Part at maximum.
4. Choose appropriate mapping targets per engine: Part Volume and filter
   cutoff for pad/strings; carefully chosen carrier or modulator level for
   FM-X (gain vs timbre distinction), verified effects such as send/width.
   Consider envelope/release only when musically useful. Don't use a
   destination that is not supported by the target engine or current guard.
5. Check existing assignments, Common link switches, starting knob values,
   Scene memory and pedals (FC2 if the player wants hands-free Super Knob
   control). Make sure a replaced Part's old assignments don't control a
   different instrument by accident. Do not invent live controller semantics
   from readback data alone.
6. Test low/middle/high and intermediate positions with soft and firm chords,
   sustained notes, scene changes and (when assigned) continuous pedal
   movement. Confirm smooth transitions, useful gain range, no clipping,
   unwanted pitch glide, stuck notes, abrupt jumps, or lost lead attack.
   Independently verify the encoded destinations, links and initial state;
   only the actual M6 listening test proves the live response.
7. For an unsupported encoding, leave the working sound intact and provide
   the intended flow clearly labeled **Suggested, not programmed**. When
   mapped and checked offline, label **Programmed, live test pending** until
   the player confirms it. Never claim the Super Knob works merely because
   the Performance data passed compatibility.

Include a small Super Knob card (low → mid → full, plus start position) with
every delivered sound file. If a richer mapping is needed, include a table
of Part/parameter and intended low–high values. Make it easy for the player
or a future agent to understand what turning the knob should do.

### Performance control map: mod wheel, ribbon, assignable switches and more

Every new Performance also needs a succinct **control map**. The Super Knob
is the main continuous mix/morph; other controls should have separate,
musically useful jobs instead of fighting the Super Knob. Don't give every
control a redundant assignment simply because it is available. Wherever
appropriate tell the player what they can do with their hands or pedals
without entering the edit menu.

Example for a warm EP/grand/strings/pad blend (a suggestion, not a universal
factory mapping):

| Control | Rest/default | Suggested musical purpose |
| --- | --- | --- |
| Super Knob | Middle or chosen starting position | Continuous main layer blend and tasteful atmospheric lift as described above. |
| Mod Wheel | Fully down | Gradually add subtle EP/pad expression, tremolo or vibrato only to selected Parts; keep acoustic piano tuning stable. |
| Ribbon | Defined neutral/release behavior | Momentary brightness/opening or texture sweep on the pad/strings; avoid accidental pitch bends or held values on normal keys. |
| Assignable Switch 1 | Off | Enable an extra expressive attack, shimmer or alternate timbre only when requested; choose latch vs momentary to suit the job and define both states. |
| Assignable Switch 2 | Off | Enable a distinct texture or effect on selected Parts (e.g. a wider pad or a more pronounced EP chorus); no surprise volume spike. |
| Pitch Bend | Center | Natural piano unchanged where appropriate; musically useful range only for intended synth/lead Parts. |
| Sustain/half-damper | Released | Natural piano/EP response; prevent excessive stacking and stuck sustained pad notes. |
| Foot Controller / expression | Defined starting position | Hands-free layer expression or Super Knob (e.g. FC2 when desired), without accidentally changing all sounds' gain. |
| Part/Common Assign Knobs | Documented initial values | Useful independent fine adjustments such as EP color, pad level, release, reverb send; record which knobs are linked to the Super Knob. |
| Scenes / sliders | Documented initial scene/slider mode | Optional musical snapshots or quick layer balancing; preserve controller state and intended smoothness. |

For each assignment, write: exact source/controller and Part scope; exact
destination parameter and verified destination code; curve, ratio, polarity,
minimum/mid/maximum or off/on target values; initial stored value; behavior on
release, latch/momentary/hold setting if applicable; interactions with Common
knob links, Scenes, pedal assignment and existing Part destinations; whether
the mapping is suggested, encoded and independently checked, or tested on the
real M6. Check the correct model/engine controller receive enable and
destination table in the Data List. In particular, the ribbon's hold/return
and control assignment, and the Assignable Switches' momentary/latch and XA
behavior must be **deliberate**, not copied unknowingly from a reference.
Avoid assigning the same parameter to conflicting controllers unless the
combined behavior is designed and tested.

Verify that ordinary piano sounds have sensible pitch, natural dynamics and
no unintended glide even when a mod wheel, ribbon or switch is moved. Check
each controller independently and then with the Super Knob at several
positions, after Scene recall, while holding/releasing notes and with sustain
or expression if present. Ensure controls return to their intended values
and do not cause stuck notes, abrupt jumps, or clipping. A suggested map is
not proof of a programmed assignment; when the current Bridge route cannot
verify a mapping, retain the playable patch and provide the plan rather than
bypass conversion checks.

Deliver a short control card alongside the sound file: Super Knob progression
plus the intended behavior of the Mod Wheel, Ribbon and both Assignable
Switches, and any pedal/knob/Scene functions that matter. Say explicitly which
controls are intentionally unused or not yet programmed.

### Required control preflight

For every new sound or Part substitution, start with all unused controls
**unassigned**. Keep only routes with an explicit musical purpose. Apply
this check to a separate design copy. Preserve the saved Jose Edit exactly
unless the player separately requests a revision.

1. Inventory every Common and Part control at startup and after each Scene
   recall. Mark each **intentional** or **unassigned**. For intentional
   routes record the source, slot, destination, purpose, starting value,
   range, return behavior and receive switch. Track display names separately.
2. Trace Super Knob links through Common and Part assignable knobs. Check
   Mod Wheel, Ribbon, Assignable Switches 1/2, sustain, expression, foot
   controllers and switches, pitch bend and aftertouch. Check Ribbon Grid
   mode, target Part, destination and step values independently of each
   Part's Ribbon assignment. A receive switch alone establishes no route.
3. Compare the removed Part, donor and final slot. Follow incoming Common
   links and outgoing Part routes to the actual engine and effect type.
   Recheck every parameter number against the new effect. Inspect disabled
   rows, knob nicknames and Scene overrides for stale targets or labels.
4. Clear verified unintended routes and stale labels using only documented,
   supported addresses and unassigned values for the target format. Never
   guess a reset byte. Decode the result and check the inventory again.
   An unresolved inherited route fails preflight. Leave unsupported new
   ideas **unprogrammed** and describe them only as proposals.
5. With player approval, audition each layer solo and in the blend. Test
   intended controls and confirm unused controls cause no unintended change
   at recall, through the Super Knob sweep and after Scene changes. Record
   what the player verified and leave untested responses pending.

**Why the Grid needs its own check.** The original Organ in Part 7 used
Ribbon Grid in three-step mode targeting Insert A Parameter 16, Rotary
Speaker 1 Speed Control (Slow/Fast). The original Velvet Grand and Jose Edit retain that
Common Grid target. Their G Chorus effect has no defined parameter 16.
The separate Part 7 Ribbon route matches the donor's Part 2 assignment
to FM-X Filter Cutoff (102). Common Knob 7 also still reads “Organ” even
though its two former links to Part 7 knobs 8 and 6 are disabled. These
are capture and [Yamaha Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf)
findings. The audible Grid response remains unverified.

### What actual feedback taught us

- Simply substituting a sampled DX waveform into a sine-test template sounded
  unnaturally bright/metallic and felt wrong. A Rhodes-like multisample with
  more natural dynamics helped, but became too piano-like and quiet compared
  with the preferred native FM-X reference. A passing compatibility check never
  means the player likes the sound.
- Initial template sources had Portamento on globally and per Part; the Bridge
  intentionally preserved them. Explicitly turn glide off for newly designed
  piano patches, unless requested. This is a patch design decision, not a
  reason to change all incoming sounds.
- Shorter AEG releases and less effect wash help repeated notes and chord
  changes. Don't kill the natural sample decay: distinguish release (after
  note-off), decay/sustain (while held) and reverb/delay tails. Strings/pad can
  use slightly slower attack than the lead EP. Tiny key-on delay offsets can
  create attack separation, but don't claim raw units are milliseconds.
- A preferred user-authored native FM-X reference had master volume 127,
  lead EP Part 88, two stereo FM-X attack Parts 83/78 gated to stronger strikes,
  centered EP with panned attacks, Symphonic variation, lower reverb return,
  and no main EP insertion FX. In contrast, the sampled blend's master was
  94 with a louder reverb return and no variation sends. These are measured
  reference values, **not** universal defaults. Match the role, dynamics and
  perceived loudness, and keep safe monitoring levels.
- A captured factory `CFX + FM EP` Performance includes an 18-element stock
  CFX and a real FM-X Part. Copying an authorized whole stock Part preserves
  much more than substituting a single waveform. In the native Velvet Grand
  preview the old guitar/organ slots were replaced with captured CFX/FM-X
  data, the original FM-X engine/attack layers preserved, and stale Common
  controller links to the replaced organ disabled. Verify the whole
  destination context, not just engine bytes.

### Checking a transplanted layer

The [Velvet Grand M6 trial](../README.md#m6-hardware-results-on-2026-12-27)
exposed a silent Stock FM EP despite exact recall and a high Part level.
In the original file Part 7 Assignable Knob 1 starts at 1023 with a −64
Volume mapping. The donor's Common-to-Part controller mapping was omitted.
**Player-confirmed control issue.** Lowering Part 7's Assignable Knob 1
on the M6 made the Stock FM EP audible. That knob also modulates an effect
parameter. The listening check did not isolate Volume's contribution or
measure the level change in dB.

**Preserve the complete Jose Edit.** The player changed the Part 7 knob
start to 512 and retained the −64 Volume assignment. Part 7 volume is 78,
reverb send 14 and variation send 33. Operator levels for 1, 3, 7 and 8 are
63, 74, 74 and 84 respectively. Master volume is 127. Six unmuted Parts
have Keyboard Control on. Part 5 remains muted with Keyboard Control on,
and Part 8 has Keyboard Control off. Part 2 portamento is off. Master and
Scene 1 arp switches are on while every Part arp switch is off. Common
assignments are unchanged. These findings describe the reviewed capture
only. Keep the entire file, including differences outside this summary.
No other native or legacy eligibility follows from its switch settings.

**Required offline check for new designs.** For every Part Assignable Knob
routed to Volume, obtain the actual start and signed depth from the instrument
or a verified mapping. Run the following check per route with those values.
The examples reproduce the original and adjusted Part 7 settings in order.

```bash
python3 -m synth_intelligence.volume_route --start 1023 --volume-depth -64
python3 -m synth_intelligence.volume_route --start 512 --volume-depth -64
```

Exit 1 flags a maximum start with negative Volume depth. Review its musical
intent, donor links and solo response before accepting that layer. Exit 0
only clears this one pattern. Missing or unverified data leaves the review
open. The tool accepts manually reviewed numbers and cannot decode native
files, check every curve or authorize MIDI. Never substitute 512 globally
or change a player's file to clear a warning.

1. Trace donor and destination routes from Super Knob through Common and
   Part assignments to each destination. Check initial values, curves,
   polarity, depth, scene overrides and remapped Part numbers. Record any
   missing links and their intended replacements.
2. For an approved listening check, monitor low in case output returns
   suddenly. Solo the layer, keep the fader fixed and vary one control at
   a time. Repeat the same note and velocity and log every linked destination.
   A single knob movement can change several parameters together.
3. Check each intended layer solo across its playable notes and velocities,
   then in the mix. Record the designed Super Knob start and low/mid/high
   behavior separately from the programmed links and what the player heard.
   Mark untested responses pending even when the bytes match.

## 2. Authoritative parameter documentation

Always use the Data List for the **correct model/firmware and engine**, and
cross-check corresponding native and legacy fields. Use the manual to learn
what a parameter does; the MIDI Data List provides addresses, widths, reserved
fields, enum mappings, ranges and defaults. Avoid assuming two generations'
identical-looking numerical IDs or raw values imply identical sound.

- [MONTAGE M Operation Manual (screens and parameters)](https://manual.yamaha.com/mi/synth/montage_m/en/)
- [MONTAGE M Data List, MIDI and Control tables](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf)
- [Original MODX Data List](https://data.yamaha.com/files/download/other_assets/2/1192592/modx_en_dl_d0.pdf)
- [MONTAGE M specifications](https://usa.yamaha.com/musical-instruments/keyboards/products/synthesizers/montagem/specs.html)
- [YSFC Forge converter](https://github.com/YSFCforge/ysfc-forge)

The validated data-list versions in the Bridge were used for the waveform
catalog, source/target block mapping and control destinations. Keep document
versions/sha checks recorded when extending a mapping. Don't include copied
manual tables or stock samples in the repository. The waveform mapping table
contains 1,825 uniquely matched instrument waveform ID pairs; that is not
1,825 independently proven Performances.

## 3. Existing code and source-to-output workflow

Use the agent's normal working checkout; user captures and test binaries are
separate local/authorized fixtures, intentionally not stored in Git.

| File | Role |
| --- | --- |
| `legacy_sync_probe.py` | `parse_dump(raw, 7)` for MODX or `parse_dump(raw, 13)` for MONTAGE M validates the complete Performance bulk framing, model, checksum, unique addresses and boundaries. Returns insertion-ordered payload rows. |
| `legacy_awm2_compatibility.py`, `legacy_awm2_generic_trial.py` | Independent source/Forge validation, exact source and target inventories, `preflight`, `candidate`, and `guarded_candidate`. The last one requires a verified Init baseline. |
| `legacy_m6_layout.py`, `legacy_m6_awm2.py`, `legacy_m6_blocks.py`, `legacy_forge_readback.py`, `legacy_m6_envelope.py` | Documented field mappings, independently generated/checksummed native packets, control/effect and envelope audits. |
| `legacy_waveform_catalog.py`, `legacy_awm2_third_audit.py`, `audit_waveform_catalog.py` | Independently matched stock waveform IDs, effect ranges, Part/common assignments. |
| `sound_designer.py` | Optional draft volume-only mixer: inspect, edit and verify; does not claim all sound parameters are editable through its UI. |
| `bridge.py`, `builder.js`, `midi_preview.js` | Local server, Library Builder/pinned Forge conversion, guarded client MIDI operation/confirmation. Never send raw unreviewed bytes just to get past an error. |

### Original or adapted legacy AWM2 design

1. Request a compatible, authorized local MODX source or use an existing
   original synth-parameter fixture with verified schema. Avoid using an
   arbitrary test template's synthesis settings as musical defaults. Determine
   the intended design roles/engine/polyphony and modify **every relevant
   parameter**, not just volume and name.
2. `parse_dump` the original; build a new ordered set of source payloads using
   documented fields, width/ranges and known waveform IDs. Preserve all
   unrelated bytes, address inventory, and original engine data. Assemble
   checksummed packet frames with the original model and header/footer
   (the original packet helper is in `test_legacy_awm2_compatibility.py`).
   Save a separate `.syx` name. Do not place captures in the repo.
3. Convert the new source using the project's checksum-pinned Forge HTML and
   the adapter in `bridge.py` / `builder.js`. The **legacy-dpfm** bridge request
   produces the actual Forge intermediate used by the independent validators.
   Do not fake Forge output by manually patching a native candidate.
4. Run independent preflight on the exact source and Forge bytes:

   ```python
   from pathlib import Path
   from legacy_awm2_generic_trial import preflight, candidate, guarded_candidate
   from legacy_sync_probe import parse_dump

   original = Path("my-draft.syx").read_bytes()
   forge = Path("forge-dpfm.bin").read_bytes()
   checked = preflight(original, forge)
   native = candidate(original, forge)        # offline expected payload bytes only
   rows = parse_dump(native, 13)
   # For authorized fixture regression only; also check the verified starting state:
   # guarded_candidate(original, forge, verified_init_capture_bytes)
   print(checked)                            # SHA-256, sizes, packet & Part counts
   ```

   Compare actual new source/expected native parameter values for all modified
   fields, especially enable, gain, key/velocity ranges, AEG timings/levels,
   filter, portamento, sends/effects, and controller destinations; verify
   untouched fields against the previous version. If the converter or gate
   rejects something, investigate the documented mapping or choose a safe
   validated alternative. Do not relax the gate to bypass a missing feature.
5. Deliver the **original MODX SysEx draft** to the player. Library Builder →
   **Check & Sync** independently builds/verifies the native
   candidate, confirms the temporary send, checks/auto-prepares verified Init,
   and reads it back. Do not deliver a native candidate as if it were legacy.
   Unsupported sources may still export through the separate Y2L library
   workflow; successful Y2L conversion is not proof of safe direct Sync.

Some confirmed raw source fields for recent MODX AWM2 (zero-based **payload**
offsets, not whole SysEx frame offsets; use the Data List, don't extrapolate):

- Common `30 40 00`: name bytes 0–19, master volume 0x38, portamento switch
  0x3a. On M, Common master level is `06 00 02 00` word at 0x06–0x07 and glide
  switch is `06 00 01 00` byte 0.
- Part `31 0p 00`: volume 0x24, pan 0x25, insertion switch 0x26,
  reverb 0x29, variation 0x2a, dry 0x2c, portamento switch 0x31;
  pitch/velocity/note fields in the existing mapping. Native volume is
  `1p 00 02 00` 0x10–0x11; native part glide `1p 00 01 00` byte 0x0a.
- Element `41 ep 00`: enable byte 0, preset bank byte 1,
  waveform ID bytes 3–4 (base-128), note and velocity limits documented in
  the oscillator block, key-on delay length 0x12 and tempo-sync 0x13.
  Connection is 0x17 (Thru, Ins A, Ins B); level 0x28, level velocity
  sensitivity 0x29, AEG attack 0x2d, decay times 0x2e–0x2f, release 0x31,
  initial/attack/decay levels 0x32–0x35. Pitch and PEG fields start at 0x49.
- Element filter `42 ep 00`: cutoff word 0x01–0x02, cutoff velocity
  sensitivity 0x03, resonance 0x05, filter gain word 0x0c–0x0d,
  FEG depth 0x1d. Native cutoff is not the same numerical range; use the
  verified legacy↔native conversion.
- Effect types use documented two-byte IDs, effect preset index and the
  specific table of parameter ranges. Native and source payload encodings
  differ. Verify insert routing and activation in addition to effect type.
- A 7-bit SysEx word of two bytes represents `hi * 128 + lo`; any encoded
  MIDI data byte must be 0–127. Do not confuse raw units, displayed values,
  signed offsets, or physical units. Refer to the relevant tables.

Current general shape for contiguous `p` (1–8) Parts:
source bytes `8682 + 4791*(p-1)`; verified Forge bytes
`14969 + 8273*(p-1)`; native candidate bytes `17418 + 9599*(p-1)`;
candidate packets `261 + 138*(p-1)`. These are only structural filters.
Waveforms/effects/Arp/Scene/motion/zones/controller/engine dependencies must
also pass.

### Native FM-X / AWM2 stock-Part approach

Use a native MONTAGE M source that the player provides or has authorized.
A capture can preserve full FM-X / native stock AWM2 data that the legacy
converter can't produce. Prefer an actual saved and auditioned source when
the player has already found the natural sound they want.

1. Capture only after explicit player action: `Read current sound`, wait
   for completion, `Download capture .syx`. Inspect title, native version,
   exact checksum, complete address inventory, engine type, Part name and
   dependencies. Don't mistake a performance title for a stock Part name.
2. Transplant or adapt only verified native engine/Part structures; keep
   complete matching payloads, relocate addresses carefully when Part slots
   change, preserve packet order and verify the new inventory. If a stock
   engine uses more Elements than the original, the envelope changes; don't
   force it into the wrong size. Inspect Common control destinations,
   insert routing, Scenes, motion, external libraries and key ranges so
   controls from removed Parts do not target unrelated replacement sounds.
3. Use original/reference operator and Element bytes only from authorized data,
   change clearly documented target settings, retain the original capture,
   create a separate title and checksummed file. For native files current
   safe sending is restricted to a reviewed exact hash, count, byte length,
   complete native frame checks and target address families. Any new variant
   requires a reviewed local native guard entry and regression test in the
   current implementation; **don't just add an arbitrary hash to bypass the
   gate**.
4. Use Library Builder → **Check & Sync** → explicit confirmation.
   Save unsaved edits, monitor low, and send only to the temporary edit buffer.
   Wait for automatic readback. After further edits, **Read current sound,
   wait until complete, Download
   capture**. A write attempt disables the old download until a fresh
   read completes. Check title and compare native addresses/payloads, then ask
   about playability. No Store.

## 4. Testing and recording evidence

Run the normal checks first and again before releasing:

```bash
python3 -m unittest discover
# If separately authorized fixtures are available:
SMBRIDGE_FIXTURE_ROOT=/path/to/fixtures python3 -m unittest discover
# Run local server with the checksum-pinned Forge HTML, then:
SMBRIDGE_FIXTURE_ROOT=/path/to/fixtures BRIDGE_URL=http://127.0.0.1:8765 \
  SMBRIDGE_SCENARIO=designed8 node test_legacy_awm2_generic_browser.cjs
SMBRIDGE_FIXTURE_ROOT=/path/to/fixtures NATIVE_SCENARIO=stock \
  node test_native_romance_browser.cjs
# Set SMBRIDGE_JOSE_EDIT to the authorized private revision outside Git.
SMBRIDGE_FIXTURE_ROOT=/path/to/fixtures NATIVE_SCENARIO=jose \
  SMBRIDGE_JOSE_EDIT="$SMBRIDGE_JOSE_EDIT" node test_native_romance_browser.cjs
```

Other generic browser scenarios include `single`, `synthetic2` through
`synthetic8`, `designed2`, `designed3`, `designer`, and `fivepart`
(the last verifies rejection of a user-provided source blocked by Arp
Scene recall, not Part count). Fixture paths are described by tests; don't
publish user binary fixtures or pretend skipped tests passed.

Evidence levels must be explicit: **offline data validation** confirms exact
mapped fields; **simulated browser/MIDI** confirms no-write failure paths,
confirmation, and packet sequence; **hardware readback** confirms the actual
recalled bytes; **player listening** confirms musical feel. A 1,191-packet
capture and its hash are not 1,191 musical settings or proof of quality.

For every new sound, retain a short manifest:
- title/version; musical goal, layer roles, actual engine and provenance;
- input/output SHA-256, byte counts, Part/Element/Operator count and exact
  expected native packet count;
- specific parameter changes with original values and intended reason;
- stock/reference-level calibration: comparable Parts, gain structure,
  measured level if available, listening/headroom status;
- Super Knob flow (start, low/mid/high positions), linked destinations and
  whether the mapping is suggested, programmed, or hardware-tested;
- full performance-control map: Mod Wheel, Ribbon, Assignable Switches 1/2,
  pitch bend, relevant pedals/assignable knobs/Scenes, defaults, on/off or sweep
  behavior, and verification status;
- validation and listening/readback status, differences and open limitations.

Update these docs when a new source mapping, engine route, parameter lesson or
audition actually changes what is known. Keep private notes and raw captures
out of Git. Let the next agent reuse evidence rather than repeat prior failures.

### Offline controller diagnostics for Part 7

Run `python3 -m synth_intelligence.controller_preflight CAPTURE.syx`
before using a reviewed Velvet Grand revision as a donor. Only the original,
Jose Edit and Grid Clean fingerprints are recognized. The CLI reads one
capture and reports JSON. It cannot edit, authorize Sync or certify a sound.
Exit 1 flags a known warning, 0 means none of these patterns and 2 rejects
an unknown or invalid input. Review remains required even on exit 0.

| Reviewed revision | Part 7 Knob 1 → Volume | Common Grid and Knob 7 label |
| --- | --- | --- |
| Original | 1023, −64 (warning) | Stale Insert A 16 and Organ |
| Jose Edit | 512, −64 | Same two stale items |
| Grid Clean | 512, −64 | Continuous reference pattern and Assign 7 |

The player heard the previously silent layer after lowering the knob.
512 is the captured edit, not a measured threshold. The knob also targets
Insert A Parameter 10. Never infer the gain change or an audible Grid
response from this check. Preserve the complete edit and audition separately.

The [Yamaha Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=231)
and `legacy_common_control_audit` define the Common row. The Grid comparison
uses offsets 40h–4Eh of 06 00 03 00. “Unassigned” means only that the
stepped target matches the inactive reference or that the nickname matches
the default with both old links disabled. It does not mean Ribbon is off.
The reviewed FM-X Part route to Filter Cutoff (102) remains enabled in all
three. G Chorus context is tied to these fingerprints, never inferred from
the destination number alone.

For a proposed change, `synth_intelligence.controller_preflight.screen`
accepts manually reviewed metadata for this same slot. Supply signed depth,
actual start, eight Grid words and effect context, nickname and disabled-link
evidence as available. Only explicit caller intent plus an enabled Cutoff
route yields “intentional”. Missing evidence and other controls stay
“unverified”. Check all other routes, scenes and receive switches using
the [full checklist](#required-control-preflight). Never auto-clear a warning.
Run `python3 -B -m unittest synth_intelligence.test_controller_preflight`.
Optionally set `SMBRIDGE_CONTROLLER_FIXTURES` to a private directory containing
only the three reviewed .syx files outside the repository.

### Library Controller Preflight

On the local Bridge, open **Library**, import a local .syx file and expand
**Controller Preflight** on its row. This reads the imported snapshot, not
the connected keyboard or a later readback. Reimport any changed file.
The browser uses its existing SHA-256 import key to show a fixed summary of
`inspect_capture` for the three exact revisions above. No upload, MIDI,
file edit or change to Check & Sync eligibility occurs. Other files show
**Unverified**. Even zero listed warnings requires an independent solo,
blend and control review.

To check the summaries against the CLI, run the private fixture test above.
With the same optional fixture directory and a trusted local Bridge, run
`node test_controller_library.cjs` with Playwright and Chromium available.
Set `BRIDGE_URL` for a nondefault loopback port and `CHROMIUM_PATH` for a
custom browser executable.
