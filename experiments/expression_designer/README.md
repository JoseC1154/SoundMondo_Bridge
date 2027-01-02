<!-- FILE: experiments/expression_designer/README.md -->
# DX · Pressure intent for one MONTAGE M6 Normal Part

Offline planning only. Python 3.10+, standard library. From the repository root run

```sh
python3 -B experiments/expression_designer/pressure.py matrix
echo '{"schema":"dx-pressure/1","engine":"AWM2","routes":[{"source":"external_poly","table":"key_specific","slot":1,"target":"element_level","id":2}]}' | python3 -B experiments/expression_designer/pressure.py check
python3 -B -m unittest experiments.expression_designer.test_pressure
```

The example proposes changing an Element's level while one key is held.
Note-on velocity describes the initial strike. Channel pressure is shared
on a channel. The M6 keybed provides channel pressure only. External
polyphonic pressure can address one note. See the [single measured ESP configuration](../../docs/SAMPLE_KITCHEN_EXPRESSION_DESIGNER.md#acceptance-b--expression-on-a-synthesized-voice).

[Yamaha MONTAGE M Data List H0](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=198)
lists ordinary After Touch source 2 on p. 198, ordinary destinations on
pp. 199–201 and separate Key Controller Box destinations on p. 207.
See p. 244 for four Key Controller Sets and p. 257 for MIDI reception.
See also [Common After Touch](https://manual.yamaha.com/mi/synth/montage_m/en/om02screenparameters0060.html).
Decimal IDs are scoped list entries, never addresses. A null ID means no
direct key-specific equivalent listed. Unlisted routes are outside this subset.

Check reads one UTF-8 JSON object (4096 bytes maximum). Use slots 1–4
per table. The ordinary cap is a prototype limit. Slots are proposed
positions only. Repeated slots within a table or repeated targets anywhere
are refused conservatively, even if different Operators might be intended.
Invalid input exits 2. Success validates documented vocabulary only.
The [Dusk Glass observation](../../README.md) at fa13b09 is source-specific
Super Knob evidence. The planner cannot verify a sketch’s pressure response.

Before a separate approved test, inspect actual sets, selectors, polarity,
depth, curves, Scenes and receive switches. Check headroom and simultaneous
voice use under sustain. Velocity switching alone need not add voices.
Compare two held notes at fixed velocity, targeting each independently
against repeated baselines. No live state inspection, playback, gain,
export, device control or write permission is provided.
