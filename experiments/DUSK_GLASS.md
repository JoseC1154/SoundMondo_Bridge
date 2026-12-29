<!-- FILE: experiments/DUSK_GLASS.md -->
# Dusk Glass EP canonical assembly

Offline experiment for one authorized ESP 3.0.1 VST3 pair. Call
`experiments.dusk_glass.assemble(host, pad)` from Python with immutable
extracted preset bytes. It returns 22,320 bytes in memory or raises ValueError.
There is no file writer, song parser, endpoint, UI, MIDI or device access here.
Use only locally authorized material. User audition is required. No automatic
gain, hardware compatibility or musical equivalence is certified.

## Exact inputs and checkpoints

Full SHA-256 is mandatory at every step, including all text padding.
The 25,448-byte host is either the warm OP1 64 preset or the exact original
accepted by [ax_op1](ax_op1.py). For the original, its existing W recipe must
produce that same warm host. No OP1 71 or bright variant qualifies.

| Revision | SHA-256 |
|---|---|
| Original CFX + FM EP | c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2 |
| Warm | 53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05 |
| Untouched Dark Atmo Pad, 15,408 bytes | f31fe7f75bfe57de1c0362a160c4eb07a128125314039feb243d3bd35da65249 |
| Immediate replacement, embedded song state | 653594cc34f7e42a6e2673b09a65b8b45290edc6e17be7b676293ef2bdf1cc2d |
| Canonical, also immediate ESP re-export | 1ffe8dffdf4303053e3efe835299597b76a9764e035d181d4a64f2d339a1552c |

## Scope of the observed transfer

Zero-based half-open slices reproduce the isolated Part Category Search
replacement of Part 1 with Mixing, Arp/MS and Scene on, Zone off. Keep warm
[0,6833), donor [6833,12592), warm [12592,18357), donor [12592,15098),
warm [23993,25148), two zero alignment bytes, then the shared UIDT/Info
region and rebuilt VST3 index. Recompute lengths at 40, 48, 80 and 124.
Use Common selection 16, donor byte 616 and host byte 7049. For eight
84-byte records starting at 7503, relative offsets 0/4/6 take the donor's
71/54/33 and +44 becomes 1. Those transfer exceptions are empirical for
this pair only. The records are not a verified general Scene schema.
The direct intermediate export varied at 22010. Only the pinned embedded
intermediate qualifies. Never ignore or overwrite arbitrary export-state bytes.

Common Assign 1 endpoints become 0/0. Reset the current value and linked
Part 2 Assign 1 to zero too. This preserves the EP at rest without deleting
its routing. Common Assign 2 retains 0/1023, linked to pad Assign 1 at rest
zero. Replace its InsB Dry/Wet destination with Volume, Standard, Uni, +12,
parameter 5. Remove the stale pad Assign 2 Variation send route. Pad volume
36, reverb 54, variation 0. Keep REV-X Hall and shared Variation No Effect.
OP1 remains 64 at relocated offset 21121.

The name [132,153) and second Assigned label [2429,2446) use zero fill
after their visible ASCII. The original hand-edited preset differs at seven
post-NUL positions (148–152, 2441, 2445). Two editor dismissal cycles
regenerated those tails in the same instance. The first also changed
22010–22011. No inference about the contents of these tails is required.

## Evidence and checks

Prior isolated Studio One 7.2.1 and ESP 3.0.1 build 427 tests verified
byte-identical canonical recall/re-export, both Parts and controller settings.
Twelve diagnostic prints at minimum and maximum included shared effects on
and bypassed. No clipping was observed. Some normalized spectrum and
dynamic changes exceeded the two-original repeat spread. Only Scene 1
and the tested Super Knob behavior are supported by this evidence.

Run `python3 -B -m unittest test_dusk_glass test_ax_op1 test_designer_op1`.
Two tests skip without private fixtures. For an authorized local run, set
`test_dusk_glass.Private.fixtures` to the five extracted immutable byte
strings in table order before loading the suite. The last two are independent
comparison fixtures only. Neither is an assembly input. Keep all presets,
songs and recordings outside Git.
