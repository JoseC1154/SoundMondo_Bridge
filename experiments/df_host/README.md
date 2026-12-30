<!-- FILE: experiments/df_host/README.md -->
# DF · offline VST3 lifecycle probe

This experiment answers one engineering question. Can a small background
process host an instrument, measure a controlled change and undo it without
a DAW project or audio device? It uses an original one-note instrument and
a separate Linux host compiled against Steinberg's actual VST3 interfaces.
It has no Bridge entry point, plug-in picker, scanner, UI, MIDI adapter,
recording input, provider or installer.

## Reproduce

Use a trusted, disposable x86-64 Linux environment with /proc, executable
temporary storage, memfd sealing, glibc, GCC with C++17 and Python 3.12.
Run from this directory. The only download is the official interface
archive. Put it outside the repository. Do not substitute a local instrument.

```sh
scratch=$(mktemp -d)
archive="$scratch/interfaces.tar.gz"
curl -fSL https://codeload.github.com/steinbergmedia/vst3_pluginterfaces/tar.gz/4f547e8e102b47de4a8b8aaf343c73b700786372 -o "$archive"
echo "ee70777eebb8450fc04fae2a6dd452f723d12bfb8222af443b8c1f8a9259089a  $archive" | sha256sum -c -
python3 -B verify.py "$archive"
python3 -B verify.py "$archive" --restricted
python3 -B verify.py "$archive" --sanitize
```

All three verification commands run offline. The driver rechecks the exact
archive digest before extraction, reads only headers and license, invokes
the compiler directly and removes its own temporary builds and WAVs.
No SDK setup scripts run. A changed archive, even a repack, requires review.
The restricted test needs process-local seccomp. The sanitizer test needs
the compiler's AddressSanitizer and UndefinedBehaviorSanitizer runtimes.

## Scope and evidence

- The driver builds DFSine.vst3/Contents/x86_64-linux/DFSine.so, then pins
  its absolute path and exact bytes into this run's host. The only accepted
  invocation passes that path and the literal job df-sine-v1. A regular,
  single-link file opened without following the final symlink must match.
  The host loads the checked bytes via a sealed memory file. It never
  executes the embedded copy as a fallback. The trusted boundary includes
  the sources, compiler, OS, build directory and system loader dependencies.
- ModuleEntry → GetPluginFactory → separate IComponent and IEditController,
  with IAudioProcessor queried from the component. The host initializes
  both, checks IDs and parameter inventory, synchronizes state via IBStream,
  sets up offline float32 stereo and enables the event input and audio
  output. The module has no GUI or connection-point dependency.
- Each pass activates, starts processing, renders 200 blocks of 240 samples
  at 48 kHz, stops processing and deactivates. An internal IEventList sends
  one A4 on at frame 12000 and off at 36000. The second pass changes the
  controller and sends a processor parameter queue at sample zero. Readback
  must show a changed state and the expected controller value. The third
  pass restores both original streams and sends no parameter change.
  This state is one native double per stream, meaningful only to this pair.
- Before PCM leaves the host, state readback must match, buses must close,
  both instances terminate, interfaces release, ModuleExit report zero live
  module objects, host objects reach zero and dlclose succeed. The driver
  checks the exit status, exact output size and a five-second child timeout.
  PCM is written only to a private pipe. The driver creates and reopens
  three stereo PCM16 WAVs, checks boundaries and level, estimates frequency
  from upward crossings and compares raw float samples across passes and
  a fresh host process. Silence outside the hold is required.
- Twelve negative launches cover bad argument counts and job strings,
  an unknown path, an identical copy at a different path, a symlink,
  truncation and a same-size byte mutation. Each must return the explicit
  failure exit with no PCM. Positive runs also assert rejection of empty
  state streams and an invalid normalized parameter.
- Restricted mode installs a syscall allowlist in the child after loading
  the known binary and resolving symbols, before ModuleEntry. It excludes
  network, open, ioctl and process creation through exit. This does not
  cover initial loader activity or defend against arbitrary plug-ins.
  No syscall trace was available on the test machine because ptrace was
  prohibited. LeakSanitizer also needs ptrace here. Its exit scan is omitted
  in sanitizer mode. Object counters are limited to this pair.

### Observed cloud run

GCC 14.2.0, Python 3.12.16. Normal, restricted and sanitizer builds gave
the same results. The crossing estimator has integer sample quantization.

| Pass | Hz | Peak | Held RMS | Held dBFS |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 440.0167 | 0.500015 | 0.353553 | -9.0309 |
| Changed | 440.0167 | 0.250008 | 0.176776 | -15.0515 |
| Restored | 440.0167 | 0.500015 | 0.353553 | -9.0309 |

Every changed float sample equaled half the baseline. The measured WAV
difference was -6.0206 dB. Restored float PCM and fresh-process replay
were byte-identical. Observed PCM16 WAV SHA-256 values follow.

```text
218214cdab8c4b9225567875a75a43394489a57b6ade84a6ba457103b558ed67  baseline.wav and restored.wav
1c6851e937ddb653535358a8e18f9e0dff7667e265745dd3ed2aadb9c9a89f70  changed.wav
```

This is a narrow ABI exercise. It establishes no Steinberg certification,
general plug-in interoperability, macOS support, ESP compatibility,
Yamaha authorization, state portability or autonomous sound design.
A real backend would need separate permission and license review, a
platform-specific signed host and plug-in identity check, isolation before
loading, process-tree supervision, verified source and restoration receipts
and a separately approved read-only trial. Keep this probe isolated.

## SDK provenance

[Steinberg VST SDK](https://www.steinberg.net/developers/vstsdk/) release
[v3.8.1_build_84](https://github.com/steinbergmedia/vst3sdk/tree/3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96)
pins [pluginterfaces](https://github.com/steinbergmedia/vst3_pluginterfaces/tree/4f547e8e102b47de4a8b8aaf343c73b700786372)
via the [SDK tree](https://api.github.com/repos/steinbergmedia/vst3sdk/git/trees/3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96).
Only that MIT-licensed submodule's headers are needed. See the
[official licensing guidance](https://steinbergmedia.github.io/vst3_dev_portal/pages/VST%2B3%2BLicensing/VST3%2BLicense.html)
and [notice](NOTICE.md). Preserve the notice in any derived distribution.
Third-party instrument and trademark rights are separate.
