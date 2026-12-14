# SoundMondo Bridge

Enter a SoundMondo profile number, browse that user's public sounds, and export a selected Performance as a MONTAGE M .Y2L library. The Bridge reads Yamaha's public listing and the exact public sound selected; it does not sign in, retrieve private sounds, or send MIDI to a keyboard.

## Run locally

Requires Python 3.10 or later and an internet connection. Download this repository, open Terminal in the extracted folder and run:

```sh
python3 bridge.py
```

Open <http://127.0.0.1:8765> and enter the number at the end of a SoundMondo profile link. Pick **Export .Y2L** beside a sound. No archive download is needed. To use an already-downloaded copy of the verified converter, run `python3 bridge.py --forge-html /path/to/ysfc_forge_sysex_converter_v1_74.html`.

## Load on MONTAGE M

Copy the downloaded .Y2L to a USB drive and load it as a **Library File**, not a backup. Audition the imported Performance on the instrument before relying on it. Some sounds reference user waveforms, arpeggios, or other content not contained in the public SysEx. The converter can block those instead of guessing at missing data. Only supported MONTAGE/MODX-family input is offered for export here.

## What runs where

The server binds to localhost only and requests public Yamaha data without credentials. A checksum pins the exact [YSFC Forge v1.74 converter](https://github.com/YSFCforge/ysfc-forge/blob/main/tools/ysfc_forge_sysex_converter_v1_74.html) used for binary writing. The unmodified source is fetched at startup (or read from your local copy), and a small in-memory adapter runs the conversion in an isolated browser frame. The converter is not bundled or redistributed here; see [upstream licensing and attribution](https://github.com/YSFCforge/ysfc-forge/blob/main/NOTICE.md). No sound files are stored by the Bridge or included in this repo. This is an independent project, not a Yamaha product. If Yamaha changes its public listing interface, browsing may stop until the connector is updated.
