<!-- FILE: synth_intelligence/PLANNER_CONTRACT.md -->
# Offline planner boundary v1

This experiment tests a future optional text interface in memory. Existing Designer
remains deterministic and works without any language model. Nothing calls a
provider, adds an endpoint, reads a sound or grants permission to export.

## Caller responsibilities

Keep the feature off by default. A future integration must show the exact text,
model, scope and any ordered role labels that would leave the device, together
with the recipient. Require explicit consent for that exact payload. Reconfirm
on changes and discard pending responses on cancellation. Never include source
names, paths, media, preset bytes, credentials or approvals. Even role order
can reveal arrangement information. This vocabulary cannot guarantee privacy
for arbitrary free text. Do not silently broaden it.

Call `prepare(scope=..., model=..., text=..., authorized=True)` only with
operator-selected fields. Authorization is a local caller assertion, excluded
from the JSON. Retain the returned immutable bytes locally. Pass those bytes
as the first argument to `accept(request_bytes, response_bytes)`. Never use a
request supplied by the responder. A SHA-256 echo detects a changed request.
It provides neither authentication nor freshness for repeated identical input.
No response can authorize a write. Handle ValueError as rejection.

## Closed vocabulary

The canonical request uses sorted compact JSON with schema `planner-request/1`,
scope, model and text. Its maximum is 512 bytes. Text is ASCII, at most 96
characters, matched as a whole without regard to case. Models are MONTAGE M
and original MODX. Only balance includes an ordered list named `roles`.

The response is at most 1024 UTF-8 bytes with exactly three fields. Its schema
is `planner-response/1`, `request_sha256` is the lowercase hex digest and
`intent` contains the model plus the fields below. This first version checks
agreement with one deterministic interpretation. It cannot generate novel
settings. All strings in the returned plan come from local templates and
validated local input. Unknown keys, duplicate keys at any depth, floating
point values, unsupported models and changed constraints fail closed.

| Scope | Accepted text | Intent fields besides model | Local result |
| --- | --- | --- | --- |
| performance | (warm or bright) keys with (slow or soft) pad | schema performance/1 and lowercase brief | Existing draft and full Performance validation |
| part | One of warm, bright, soft, slow followed by piano, electric piano, pad, strings or bass | schema designer-request/1, scope part and lowercase brief | Existing Bridge part_request with requested status |
| balance | Make the supporting pads a little quieter, keep the piano as it is | schema role-proposal/1 and groups | Advisory grouping only, MONTAGE M only |

For balance, supply 2–8 anonymous Part roles in slot order using the existing
role enum. Include lead-keys and support-pad. Group by first appearance with
ascending one-based parts. Each group contains role, parts and reduce. Every
support-pad gets 4 raw steps of reduction and all other roles get zero. The
existing role-blend/2 grouping validator runs against empty synthetic bytes
for schema checks only. That internal placeholder never enters the wire or
result. No asset has been identified or qualified. A separate real review
would still require a user-confirmed original, exact fingerprints, complete
controller and reference checks, warnings and a new manual approval.

Targeted modifications, new operations, executable instructions and arbitrary
labels are outside v1. Never route proposals directly to an exporter or MIDI.

Run `python3 -B -m unittest synth_intelligence.test_planner_contract synth_intelligence.test_spec test_bridge.PlanningEndpointTests`.
