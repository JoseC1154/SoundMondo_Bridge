<!-- FILE: docs/PROJECT_HANDOFF.md -->
# SynthKitchen Studio — MONTAGE Edition: master project handoff

**Create. Blend. Refine. Play.**

Product-owner direction confirmed December 27, 2026. This is a roadmap and
engineering contract, not a claim that proposed capabilities already work.

## 1. Product and current base

Evolve SoundMondo Bridge into an intelligent synthesizer workstation: browse,
convert, create, edit, audition, organize, optimize and export playable Yamaha
MONTAGE Performances from natural-language requests and authorized references.
The primary target is MONTAGE M, with the M6 on Apple Silicon macOS as the
physical validation instrument. Yamaha Expanded Softsynth Plugin (ESP) is a
candidate virtual engine, subject to verification.

Keep the existing repository name and deployment URL while rebranding the
application itself. Do not imply affiliation with Yamaha or copy proprietary
logos/assets. Design the architecture so other instrument families can have
future editions without a complete rewrite. Trademark/domain availability is
not yet verified.

The integration baseline for the initial parallel workstreams is the published
`bridge/library-builder` commit `5e081514e83cc2b5b33f1ce715a62a577a5b5271`.
Re-check the current branch and actual implementation before making changes.
Read [AGENTS.md](../AGENTS.md) and [SOUND_DESIGN.md](SOUND_DESIGN.md) for the
verified workflow, important safeguards and sound-design standards. Preserve
existing SoundMondo browsing and retrieval, supported SysEx conversion and
legacy MODX/MONTAGE compatibility, MIDI synchronization, auto-reconnection,
library and export. General legacy Sync is compatibility-gated, not arbitrary
cross-model conversion; do not expand write support without verification.

## 2. Parallel workstreams and ownership

Brain coordinates scope, architecture, dependencies, evidence, integration and
decisions; the product owner makes product decisions and approves publication
or merge. Each implementation team works from a verified common base in an
isolated worktree/local branch, owns its paths and interfaces, and reports
changes and test results. A branch below is a proposed ownership boundary, not
a claim of publication.

| Workstream | Proposed branch | Initial scope and deliverable |
| --- | --- | --- |
| A. Visual shell | `ui/esp-redesign` | Branding, persistent navigation, shell layout/components, truthful module views and browser tests. Only presentation/shell files; preserve DOM IDs and existing event bindings. |
| B. ESP integration | `engine/esp-integration` | Official capability research, local host/DAW proof plan, authenticated companion protocol and go/no-go evidence. Isolated experiments and ESP docs first. |
| C. Synth intelligence | `ai/synth-intelligence` | Versioned Performance schema, evidence records, engine-specific validation, controller and gain recommendations. Isolated modules/docs; no unsupported writes. |
| D. Bridge/library | `core/bridge-improvements` | Stabilize MIDI/Sync, compatibility and library/export. Initial task fixes port pairing, stale capture integrity, busy state and asynchronous staging. Own existing MIDI/Builder changes. |
| E. Sound Match | `ai/sound-match` | Local timbre feature extraction, similarity metrics and bounded optimization research/prototype using synthetic tests or authorized material. No dependency on unproven ESP. |

Do not wait for A to finish before B, C, D or E begin. Coordinate overlapping
files before editing; prioritize small scoped changes, reviews and tests. No
force-push, unapproved merge/publish, or updates to main. Do not modify the
keyboard, perform hardware writes, install software on the owner's computer,
buy licenses, or disclose private material without the relevant authorization.

Independent review should report suspected, statically verified, mock-reproduced
and hardware-verified findings distinctly. The current independent mock audit
confirmed ambiguous port pairing, stale download after native audition, and
busy/staging UI-state issues; no double MIDI transmission was observed. Real
M6 readback/listening for five-to-eight Part general Sync and the revised native
stock EP/grand blend is still pending. Use the existing fixture-backed tests
locally if available; do not reconstruct or publish private fixtures.

## 3. Mandatory visual design

An original professional synthesizer workstation, inspired by ESP workflow:
dark charcoal backgrounds, metallic-gray surfaces, compact information-rich
controls, blue illuminated active states, hardware-inspired knobs/faders,
clear numeric values, engine colors and meters when truly supported. Use
familiar Yamaha terminology, keyboard-accessible interactive controls and
responsive desktop-first layout. No fabricated live signals.

The sidebar occupies the **entire viewport height** and stays permanently
visible; no horizontal header above it. Three sections:

- Top: fixed SynthKitchen Studio / MONTAGE Edition branding.
- Middle: exactly six equally sized, vertically expanding buttons (entire
  surface clickable): **Home, Bridge, Designer, Sound Match, Editor, Library**.
  They occupy all available height between fixed top and bottom, shrinking
  proportionally when resized within practical usability limits.
- Bottom: fixed Settings, connected instrument identification, hardware and
  audio engine status. Clearly label disconnected and unavailable states.

Only the workspace changes/scrolls. Preserve existing browse, import,
conversion, sync, export and library functionality during the shell migration.
Visually test several viewport heights and widths, navigation, focus, current
entry points, and clipping. Do not present unimplemented module functionality
as working.

## 4. Modules and capability contract

| Module | Intended features |
| --- | --- |
| Home | Current Performance, target model, Part names/engines, volume faders, meters if measured, Keyboard Control, mute/solo, internal/external Part state, Scenes, Super Knob and assignable controls. Represent the 16-Part architecture and verified keyboard-control limitations. |
| Bridge | Existing SoundMondo search, details, SysEx retrieval, legacy compatibility reporting, safe direct synchronization, import/export. |
| Designer | Description-to-validated, editable settings and checked `.syx` downloads for supported paths. Natural, expressive keyboard sounds that the owner can fine-tune on the hardware. |
| Sound Match | Authorized audio reference range and target-instrument selection, optional isolation, timbre analysis, comparison and refinement; save/export a playable original setting when supported. |
| Editor | Verified General/Pitch, Filter/Amp, Effects, Arpeggio, Motion Sequence, Mod/Control and engine-specific AWM2/FM-X/AN-X parameters; unknown mappings are not editable writes. |
| Library | Saved versions, collections, favorites, search/filter, audition, compatibility, export/sync and provenance. |

UI must be truthful regarding capability: placeholder state is acceptable
during incremental delivery, not an enabled control that simulates a success.
Keep the proven native and legacy pathways fail-closed; do not bypass safeguards.

## 5. ESP feasibility before a full engine

Proposed system: SynthKitchen browser application ↔ authenticated local
companion ↔ licensed Yamaha ESP (or physical MONTAGE over verified USB
MIDI/audio). Candidate native plugin-host technologies are JUCE/VST3 SDK, not
yet selected. The companion must expose restricted, explicit operations,
authentication/local-only transport, validated MIDI and audio capture;
do not expose arbitrary remote commands or public services.

Prove independently, in this order:

1. ESP loads in the actual authorized host/environment.
2. ESP receives MIDI test notes.
3. Produced audio can be captured programmatically.
4. At least one meaningful supported parameter can be changed programmatically.
5. The change causes a measurable audio difference.
6. The modified Performance can be saved/transferred through a supported path.
7. The experiment is repeatable.

Research manufacturer documentation and licensing, Apple Silicon support,
supported DAWs, the plugin automation parameter surface, SysEx outside Cubase,
offline/faster-than-real-time rendering, plugin instances, file transfer and
authorization. Use the owner's current DAW for validation if appropriate;
do not assume browser hosting, SysEx or automation availability. If direct
control is blocked, continue using supported physical hardware and documented
file workflows. Do not install/purchase or use credentials without approval.
Mock host tests must be labeled synthetic and do not prove ESP support.

## 6. Performance intelligence and acoustic feedback

Initial approach: existing reasoning model + verified parameter documentation
+ authorized/native templates + bounded mathematical optimization. Do not
train a custom model from scratch. The long-term loop is description/reference
→ candidate Performance → parameter validation → supported ESP or hardware
renderer → original test notes → audio capture → acoustic analysis → safe
parameter adjustment → repeat → reviewed Performance.

The candidate format must be versioned, validated and track the target
instrument/firmware, engine, Common/Part/Element/operator parameters, mappings,
controller defaults, safe ranges and evidence. Keep inferred or unsupported
settings distinct; never guess parameter addresses, file formats or capabilities.
Expose only supported values in the Editor; no raw unknown engine writes.

The [sound-design guide](SOUND_DESIGN.md) is the detailed musical quality gate:
all Parts must have well-balanced stock-comparable gain and appropriate
headroom/velocity response. Diagnose waveform/Element/operator carrier
levels, envelopes, filters, timing, dry/wet and insertion/system/master gain,
not simply maximum faders. Preserve lead attack, natural touch, intentionally
stagger support layers, control release and polyphony, and favor appropriate
native factory Parts. Design normal keys with portamento off unless requested.
Parameter comparison alone does not prove audio level, feel or clipping-free
playability; only measured audio/listening verifies those.

Every designed Performance includes a context-specific control map: Super
Knob musical flow with starting position and percentage listening checkpoints,
Common-to-Part assignments and actual curve/destination mappings; mod wheel,
ribbon, Assignable Switches 1 and 2, pitch bend, relevant foot controllers,
sustain, Scenes and aftertouch where supported. Specify default states, useful
ranges, intended behaviors, conflicts, and whether Suggested, Programmed or
Hardware-tested. Respect engine/model limits, receive switches, Keyboard
Control and polyphony; do not blindly layer every sound.

## 7. Sound Match

Target original, editable synthesizer timbres, not songs or copied samples.
Use authorized recordings provided by the user and permissioned isolated
references, with selection of the relevant time range and target instrument;
do not fetch protected music, reconstruct recognizable music or bypass
streaming restrictions. First experiments use synthetic non-musical test tones,
noise and transients or authorized isolated input. Analyze spectral/harmonic
balance, envelope, transient, dynamic response, stereo characteristics and
effects; compare candidates and bound refinement iterations. Source separation
is experimental and never presented as universally accurate.

Investigate Demucs, Librosa, Essentia, Sound2Synth/FM-SynAPSE research, Optuna
and CMA-ES as candidates only; verify current licenses, suitability and
availability. Avoid expensive external calls, keep processing local where
practical, use inexpensive measurable feature comparison before training any
model. No ESP dependency in the first analysis prototype.

## 8. Evidence, files and milestones

Maintain AGENTS.md and existing sound-design guide, plus workstream docs as
needed (DESIGN_SYSTEM, ESP_INTEGRATION, MONTAGE_PARAMETERS, AUDIO_ANALYSIS,
architecture/roadmap/testing/decisions where distinct). Do not create duplicate
documentation. Each discovery should record source, date, instrument/firmware,
engine, valid range/address only when verified, method, test evidence, and
limitations. Tag official, experimental verified, inferred, unknown or
unsupported; simulated does not mean hardware-tested.

Keep existing file signatures and upstream notices, use appropriate FILE
signature in new files (without breaking actual schema or file syntax).
Report file/line anchors, old and new code/diff, base, worktree/branch and
tests; preserve private credentials, owners' raw data and fixtures outside Git.
Avoid unrelated rewrites or canvas duplication. Separate tasks and review
integration before approval; never claim executed tests unless actually run.

**Milestone 1:** a verified stable rebranded preview with the six full-height
navigation buttons, existing Bridge/library working, shared knowledge base,
parallel workstream deliverables, regression evidence and documented ESP
feasibility, with hardware-dependent tests identified.

**Milestone 2:** one repeatable closed-loop experiment using supported ESP or
hardware: candidate, original test notes, audio measurement, one validated
parameter change, rerender and measurable result.

Brain maintains the shared project dashboard with workstream, responsible
agent, branch, current assignment, status, actual tests, blockers, dependencies,
next action and approval needs. Report meaningful milestones and blockers
rather than invented completion percentages. The product owner approves
publishing/merging, local installations, cost and hardware validation.
