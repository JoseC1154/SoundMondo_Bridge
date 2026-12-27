<!-- SoundMondo Bridge | ESP integration | source signature: smbridge-esp-integration-v1 -->
# SynthKitchen Studio — ESP feasibility for MONTAGE M

**Conditional go for one private DAW experiment. Hold the custom host and all
ESP-backed services.** The first useful result is a measured change in a
recalled sound with no keyboard attached. A second, independent result is
whether a DAW can automate that change. Neither proves that ESP can audition
Bridge files faithfully or control an M6.

Evidence reviewed 2026-12-27 against the Yamaha US pages and ESP manual
V3.0.1. This is a design and test procedure. No Mac, entitlement, installed
version, plug-in, audio output, automation lane or hardware result was verified.
No companion is running. Record the installed versions before applying these
findings. The product page labels some limits v3.0.

## What the vendor documents

- **Entitlement.** [Yamaha's product page](https://usa.yamaha.com/musical-instruments/keyboards/products/apps/esp_montagem/)
  includes ESP for registered MONTAGE M owners and excludes separate sale.
  Ownership alone does not confirm activation. Per the [installation FAQ](https://faq.yamaha.com/usa/s/article/000028828),
  the owner uses the supplied Download Access Code with a Steinberg ID in
  Download Assistant, activates ESP in Activation Manager and installs the
  software and content. If already installed, check activation locally.
  Never collect a code, account screenshot or credential. If missing or
  offline and unusable, pause for owner setup. Offline audio rendering says
  nothing about offline activation.
- **License boundary.** The [ESP agreement §§1–2](https://usa.yamaha.com/support/updates/license-agree-esp.html)
  limits use to equipment the licensee owns or manages and restricts copying,
  redistribution, network sharing and reverse engineering. Services based on ESP
  require Yamaha permission. Keep binaries, content and projects local.
  Before enabling an ESP-backed companion, obtain clarification on the proposed
  integration and permission from Yamaha for service use. Loopback alone does
  not resolve licensing. No remote farm, embedded engine or extracted samples.
- **Mac.** Yamaha lists macOS 14.x, 15.x and 26.x, VST3 and AU v2, Apple
  silicon with Rosetta 2 unsupported, 8 GB RAM, 10 GB free and at least
  1000 × 640 display. Check the intersection with the installed DAW's support.
  Use a native arm64 host. [Live's architecture guidance](https://help.ableton.com/hc/en-us/articles/4415807634322-How-to-open-Live-using-Rosetta-on-macOS)
  explains why host mode affects VST discovery. Do not switch to translation.
- **Scope.** Yamaha advertises DAW operation without hardware and offline
  processing/rendering. Its v3.0 exclusions include playing Parts 9–16,
  individual output settings, seamless sound switching and MIDI 2.0.
  Use one Part and stereo. Do not promise 16-Part playback, stems per Part,
  real-time parity or a headless renderer.

### Data paths and uncertainties

Page references below use the [ESP V3.0.1 manual](https://data.yamaha.com/files/download/other_assets/0/2232310/ESP_manual_En_v301_D0.pdf).

| Path | Evidence and consequence |
| --- | --- |
| DAW → ESP | Test ordinary internal note on/off first. MIDI Learn (p.18) maps up to 128 parameters using CC, pitch bend or aftertouch via right-click → Learn. This is a mapping capacity. The manual gives no exhaustive host automation IDs, per-control eligibility or guarantee of CC routing through a particular DAW. |
| ESP → DAW | Use the stereo instrument signal. The manual (p.17) narrows the product page's recall statement to Edit buffer data in the project. Test recall independently of automation. Do not assume embedded User waveforms or Libraries. |
| ESP files | Load/Save and Store (pp.6–7, 17, 20) distinguish an internal User Performance from Library `.Y2L`, User `.Y2U` and Backup `.Y2A` files. Bank-level Save is distinct from a single patch export. No documented raw `.syx` import/export found here. |
| ESP ↔ instrument | Data flow and Data Transfer (pp.4, 7, 18) describe bulk exchange, including Edit Buffer, User, Library and Backup, with Port 4 IN and OUT. Sending can destroy unsaved edits. Keep disconnected. This is separate from [Bridge's guarded Port 1 workflow](../README.md#midi-and-private-sounds). |
| Arbitrary SysEx | VST3 defines [a SysEx data event](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/structSteinberg_1_1Vst_1_1DataEvent.html). Neither that type nor Yamaha's transfer UI establishes DAW forwarding, ESP acceptance, hardware address compatibility or bidirectional readback. Treat all as unavailable pending vendor evidence. Never replay a Bridge dump into ESP. |

## Smallest decisive experiment

**Authorization needed from Jose** for a session on his Mac using his existing
activated ESP and native DAW, a new private project, internal test notes, a
temporary parameter edit and local WAV/project writes. No installation, login,
purchase, external MIDI, Store, transfer or public upload is included. The M6
can remain off. If the Mac is unavailable, mark the run pending.

1. **Isolate.** Use Ableton Live 12 first if available. Quit other hosts
   before opening ESP. Yamaha warns of User data corruption with concurrent
   DAWs (p.4). Preserve existing work. Use a blank Set, low monitoring,
   built-in audio, disabled external MIDI inputs/outputs and sync, no external
   instruments, no inserts, sends or master processing. Record OS, architecture,
   DAW and ESP builds, format, sample rate and buffer. Start at 48 kHz, 512
   frames, 120 BPM, 4/4. If only Studio One is available, use one Instrument
   Track with ESP VST3, its automation list and a soloed stereo mixdown over
   the same range. Verify available routing in that installed version.
2. **Load and play.** Insert one ESP VST3 on a MIDI track. Confirm its UI,
   content and license load without warnings. Select a simple authorized
   initialized AWM2 sound with only Part 1 active, steady sustain, no arp,
   motion, modulation or time effects. Record its name and receive settings.
   Draw one isolated note, MIDI number 60, velocity 80, channel 1 where
   selectable, from 2.1.1 to 2.3.1, then release. Play bars 1–4 once.
   Check meter activity at the instrument and decay after release. If silent,
   inspect activation, content, Part mute, key range, channel and audio routing.
   Stop on failure. Never redirect to a physical port.
3. **Establish A.** In ESP Home/Mixing locate Part 1 Volume and verify its
   displayed range. [Hardware parameter reference](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0050.html)
   suggests 0–127. Confirm in ESP before using 90 for A and 45 for B.
   If unavailable, document the discrepancy and choose a visible numeric
   level control inside ESP with two safe in-range values. Keep the DAW
   fader at unity. Allow silence before each pass. In Live route a fresh
   audio track's Audio From to the ESP track, Post FX, Monitor Off. Arm only
   that audio track and record from 1.1.1 to 5.1.1. Disable playback of
   prints so they cannot double the source. Repeat for A2.
   See [Live routing](https://www.ableton.com/en/live-manual/12/routing-and-i-o/).
4. **Change one variable.** With automation off, edit only the selected ESP
   control to B, verify the displayed value and record B identically. Save
   As a new project at B. Return to A for A3, record, then close without
   saving over B. Reopen B, check its value before playback, and print B2.
   Do not Store or load a bank. Compare B2 to B. This tests project recall
   without a lane forcing the value.
5. **Test offline separately.** Export only the ESP track at B over the same
   four bars via File → Export Audio/Video, stereo WAV, same rate, 32-bit
   float, normalization and dither off, no returns or main effects. Record
   whether rendering actually ran offline or in real time. Compare duration,
   onset, level and dropouts against B. Repeat for A in a scratch copy.
   [Live 12 manual, Exporting Audio and Video](https://cdn-resources.ableton.com/resources/pdfs/live-manual/12/2025-08-21/live12-manual-en.pdf#page=104).
6. **Probe control separately.** In a duplicate Set open Live's plug-in
   panel → Configure, touch the same ESP control, exit Configure and log the
   exposed name and range if present. Draw flat A and B lanes in separate
   passes starting before note-on. Confirm both UI response and prints.
   Check again after reopening. If absent, try ESP Learn only if offered
   and a verified unused internal CC can be routed without external output.
   Record channel, CC, collisions and observed values. Remove test assignments.
   Count a Learn result separately from native automation. If neither works,
   retain manual edits. See [Ableton's configuration limits](https://help.ableton.com/hc/en-us/articles/209067009-Automating-plug-in-parameters-that-can-t-be-configured).

### Score each run

Use identical unwarped PCM windows aligned to note onset. Inspect timing before
alignment. Over 100–900 ms after onset compute stereo RMS in dBFS as
`10 log10(mean(sample²))` across both channels with full scale 1. Take peak
over the whole print as `20 log10(max(abs(sample)))`. Silence fails. Log
pre-note noise, peak, RMS and release behavior. Use an existing local meter
or analyzer that reports this convention. No analyzer means metrics pending.

Proposed acceptance limits for this steady diagnostic sound only:

- A exceeds pre-note noise by at least 30 dB, no clipping or dropouts, all
  peaks below −1 dBFS. A/A2/A3 RMS spread ≤0.5 dB. B is at least 3 dB
  lower than the lowest A. B2 matches B within 0.5 dB and recalls its value.
  If repeats drift, simplify the sound and rerun before attributing a change.
- For each additional path require matching control values, RMS within 0.5 dB
  of the corresponding manual pass and no missing note or truncated tail.
  Report timing offsets and real-time versus offline separately. Do not
  require identical samples or infer dB from slider numbers.
- Keep one private row per pass with run ID, versions, routing, sound, control
  path/value, window, metrics, recall and failure reason. Share only approved
  summaries. This tests a level change. [Stock calibration, controller response
  and player listening](SOUND_DESIGN.md) remain separate acceptance tests.

## Decision after the run

| Observed outcome | Next move |
| --- | --- |
| No entitlement, incompatible host or no output | Keep existing Bridge conversion, library export and offline verification available. Check owner setup. Try native AU v2 in a separate project if VST3 alone fails. Report format separately. |
| Manual pass and recall succeed | Use local DAW projects and manual prints. If offline fails, record internally in real time. If recall fails, retain prints and settings notes and block repeatable project claims. |
| Automation or Learn passes | Allow only that tested control, build, format and host for a subsequent scoped trial after approval. No general patch editor claim. |
| Bridge interoperability needed | Separately authorize one reviewed, original, minimal Library Builder `.Y2L` in a disposable backed-up ESP environment. Check load warnings, Part/engine, waveforms, values, sound and reload. Stop before any overwrite. Matching extensions alone prove nothing. Keep the original and existing `.syx` workflow intact. |
| Hardware parity needed | Require a separate player-approved plan, compatible firmware, protected edits and matched M6 readback/listening. No automatic Port 4 transfer or relaxation of existing fingerprint and confirmation checks. |

## Possible companion, design only

First version reads a manually approved, redacted result summary. It never
opens ESP or a DAW. Prefer manual review until a local reader adds value.

- Explicit local launch only. Bind IPv4 `127.0.0.1` on an ephemeral port
  separate from Bridge's 8765. No LAN, discovery, forwarding or cloud relay.
  Use a native same-user client. Pass the port and a fresh 256-bit random
  bearer secret through a private inherited pipe. Memory only, expire after
  ten minutes or either process exiting. Never put tokens in URLs or logs.
- Require exact loopback Host including port and constant-time authorization
  check on every request. Reject browser Origin, proxy headers, query strings,
  request bodies and noncanonical paths. No cookies, CORS or redirects.
  Limit header size, timeouts and request rate. Return no-store JSON.
- Only `GET /v1/status` → `{"version":1,"mode":"read-only","report":false}`
  and `GET /v1/result` → fixed enums for manual, recall, automation, Learn
  and offline outcomes (`pass`, `fail`, `unknown`) plus optional finite
  delta dB. Return 404 without an approved report. Never infer live state.
  No arbitrary files, identifiers, audio, MIDI, SysEx, plug-in state,
  parameter writes, Store, render, shell commands or network fetches.
- Before use, test missing/wrong/expired auth (401), wrong Host or Origin
  (403), unknown route (404), writes (405), invalid input (400), throttling
  (429), token rotation on restart and absence of non-loopback listeners.
  No test here simulates ESP. A mock HTTP success cannot resolve this decision.

### Custom VST3 host gate

Only revisit if the DAW trial passes, a specific missing workflow justifies
the cost and licensing is cleared. A browser MIDI port cannot host a native
plug-in. A future isolated arm64 process would need to load the approved
module and class through the VST3 factory, initialize component and controller,
provide host callbacks and editor lifecycle, negotiate event and stereo audio
buses, sample format, rate and block size, then activate and process timed
note events with transport context. Handle latency, tails, offline mode,
teardown and opaque component/controller state restoration. Never open it
concurrently with another DAW using ESP.

Enumerate exported ParamIDs, flags including `kCanAutomate`, normalized
values, units and steps per build. Validate processor parameter queues and
controller feedback. Check IMidiMapping for CC translation. Avoid hardcoded
indices, guessed SysEx addresses and parsing proprietary state. Consult
Steinberg's [host requirements](https://steinbergmedia.github.io/vst3_dev_portal/pages/Technical%2BDocumentation/Host%2BRequirements/Index.html),
[parameters](https://steinbergmedia.github.io/vst3_dev_portal/pages/Technical%2BDocumentation/Parameters%2BAutomation/Index.html),
[MIDI mapping](https://steinbergmedia.github.io/vst3_doc/vstinterfaces/classSteinberg_1_1Vst_1_1IMidiMapping.html),
[processing](https://steinbergmedia.github.io/vst3_dev_portal/pages/FAQ/Processing.html)
and [persistence](https://steinbergmedia.github.io/vst3_dev_portal/pages/FAQ/Persistence.html).
These describe host responsibilities. ESP-specific behavior remains untested.
