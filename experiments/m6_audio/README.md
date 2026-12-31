<!-- FILE: experiments/m6_audio/README.md -->
# EJ · Offline M6 audio evidence

This is a private check of existing snapshots. No ESP, recorder, MIDI,
device connection, gain correction, sample conversion or file output.
The only hardware pair in scope is the exact Classic 80's DX7 EP factory
and Velvet Relay native revisions pinned in designer_native.js. A and A2
declare the same factory state. B declares the separate draft. The
[readback checker](../native_part/READBACKS.md) validates file identity,
packet order and mapped changes (algorithm 13 retained, OP7 80 to 72,
Reverb Send 12 to 21). Those checks cannot associate a WAV with a device,
time or Performance. A cached readback can pass. No independent freshness
or event proof. Do not label synthetic data as hardware.

## Smallest later supervised session

1. Obtain Jose's separate authorization first. Protect the current sound
   and unsaved edits. Use a blank, private session with low monitoring,
   input monitoring off, no loopback, mic, backing, external effects,
   processing or other instruments. Leave global settings alone. Stop
   if any route or recoverability is uncertain.
2. [Yamaha's MONTAGE M computer setup](https://manual.yamaha.com/mi/synth/montage_m/en/om01basicoperation0310.html)
   documents USB TO HOST audio and OUTPUT jacks. Choose one already
   supported 48 kHz stereo path. Confirm the actual stereo pair on
   meters, including both sides and silence at rest. For an interface
   verify its own line-input documentation and calibration first. Do
   not assume USB channel numbers or driver availability. The onboard
   [flash-drive recorder](https://manual.yamaha.com/mi/synth/montage_m/en/om01basicoperation0210.html)
   uses 44.1 kHz and is outside this protocol.
3. After approval, start on the exact factory sound. Obtain a fresh
   A.syx through Bridge Read current sound and disconnect Bridge.
   Record two separate raw takes A.wav and A2.wav at fixed routing,
   gain, effects and controller positions. One isolated original strike
   per take, note 60, velocity 80, no pedal, 2.000–3.000 s in an
   8.000 s window. Use a separately approved controlled event source
   or manual strike with independent event verification. If timing or
   velocity is unknown, stop at a meter check. No MIDI is generated here.
4. Only under separate authorization for a temporary change, use the
   existing supervised workflow for Velvet Relay. Never bypass a
   same-name or unsaved-edit guard. Stop on refusal. No Store. Check
   fresh B.syx, disconnect Bridge and repeat exactly once for B.wav.
   Restore and verify the prior state under the agreed procedure.
   No normalization, dither, time correction, padding or reused audio.
   Listen separately at a safe fixed monitor level if approved.
5. In a trusted, private, stationary local directory keep the five
   fixed names above. From the repository root on POSIX with NumPy run

```sh
python3 -B -m experiments.m6_audio.receipt JOB --route usb-stereo --confirm-matched-protocol
```

Use interface-stereo for the documented external path. Confirmation
attests authorization, the exact order, equal conditions and independent
takes. The receipt hashes what it reads. It cannot authenticate claims,
detect a mislabeled take or rule out an unrelated signal at the same
pitch. The synthetic route takes only the three WAVs and skips all
native checks. Never use it to clear a failed hardware check.

## Interpretation and synthetic checks

Only standard Sound Match stereo 48 kHz WAV (384000 frames, matched
PCM16, PCM24 or float32). No short-host exception. Exit 2 means invalid.
Exit 0 means descriptive measurements only. Inspect repeat_quality,
warnings and A2 minus A before B minus A. The strict shape warning at
1e-10 is unchanged. Even a quiet repeat difference can invalidate
interpretation. No winner or automatic decision follows.

The existing [comparison](../sound_match/compare.py) checks noise,
headroom, sustain, pitch-band energy and release. EJ additionally
checks each channel for an onset in the first 20 ms after 2 s at 1%
peak, held RMS at least −60 dBFS (2.1–2.9 s), sustained activity through
the last 10 ms before 3 s, dominant Hann FFT bin within 4 Hz of C4,
and 10 ms blocks below 10% of held RMS from 4 s onward. Peak must stay
below −1 dBFS. Baseline held drift over 0.5 dB overall or per channel
stops comparison. These are pilot screens. Slow attacks, long tails,
strong overtones or very quiet layers can fail. The screens do not
establish exact release time, musical quality or absence of upstream
clipping. A quiet or blank-looking waveform warrants checking routing
and raw levels before trying to infer modulation. The earlier nine-second
quarter/eighth pulse exercise needs its own long hold and analysis.
This one-second strike cannot resolve that question.

Run the isolated synthetic suite including the real CLI with

```sh
python3 -B -m unittest experiments.m6_audio.test_receipt
```
