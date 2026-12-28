<!-- FILE: experiments/native_volume/README.md -->
# Offline Part 7 volume audit

Run from the repository root using Python 3.10+ and an authorized local
copy of the original Jose Edit Performance. Keep it outside the repository.
Set SMBRIDGE_JOSE_EDIT to that file's path. The module prints JSON only.
It never saves a derivative, opens MIDI, registers a fingerprint or serves a request.

```sh
python3 -B -m experiments.native_volume.audit "$SMBRIDGE_JOSE_EDIT" --volume 67
python3 -B -m unittest -v experiments.native_volume.test_audit
```

Run the test module explicitly. Without the fixture variable, the seven
fixture tests skip and only the three input checks run. A provided but
incorrect fixture fails. The CLI exits 2 on rejection.

## Evidence and constraints

The input must be the reviewed 82,025-byte Jose Edit with all 1,191 packets.
Grid Clean, the older blend and any edited source fail the source check.
The [MONTAGE M Data List](https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf#page=240)
documents Part Volume at payload offset 0x10 of the Part two-byte block.
For Part 7 this is address 16 00 02 00 in hexadecimal. See also pp. 219–221
for address families and block sizes. Its 94-byte payload contains the
two-byte, 7-bit packed value. For 0–127 the high byte stays zero.

Both streams must pass framing, device/model, boundary, packing, length,
checksum, uniqueness and ordered inventory checks. The inventory SHA-256
covers the concatenation, in wire order, of each four-byte address and
its payload length encoded as an unsigned two-byte big-endian integer.
This pins the observed layout without bundling private payloads. The source
also has an independent whole-file SHA-256 check.

For this exact input only, the zero-based volume low byte is 48237 and
the packet checksum is 48314. The forward pass recomputes the checksum
from the model through the payload. The inverse uses the volume delta.
The experiment requires the exact allowed difference set and byte-for-byte
restoration. Trials 78 → 67 → 78, 78 → 0 → 78 and 78 → 127 → 78 each
change two bytes on the forward pass. A trial of 78 changes none.

This is a structural check. It cannot establish loudness, safe monitoring
level or playability. The negative Volume route, controller positions,
Scenes, effects, other Parts and inherited Grid remain untouched.
No single-Part host is qualified here. A host would need its own reviewed
engine inventory, routing, controller dependencies, external resource
checks and independent reference capture. See the
[transplant checklist](../../docs/SOUND_DESIGN.md#checking-a-transplanted-layer).
