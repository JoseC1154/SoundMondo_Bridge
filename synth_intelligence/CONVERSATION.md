<!-- FILE: synth_intelligence/CONVERSATION.md -->
# Text conversation adapter experiment

This offline Python prototype has no UI, provider, microphone, network or
model dependency. Typed text and a reviewed final dictation transcript use
the same interface. The built-in mock chooses the first permitted option.
It simulates a protocol, without interpreting arbitrary natural language.

```python
from synth_intelligence.conversation import Conversation, MockTransport

chat = Conversation()
shown = chat.preview("I want a warm electric piano", source_epoch=0)
print(shown.decode("ascii"))
# In this test only, simulate a fresh affirmative click after disclosure.
proposal = chat.submit(shown, MockTransport(), source_epoch=0, consent=True)
print(proposal)
```

## Host contract

- Keep one instance per session. Start at local epoch zero. Call
  `reset(next_epoch)` with a strictly increasing integer on any edit that
  invalidates review, source change (even reselection), target change,
  navigation, cancellation or session end. Discard stale visible results.
  Never use filenames or fingerprints as epochs. Drop the instance on exit.
- Call preview for every new final turn. It cancels any previous preview.
  Show the exact returned JSON verbatim. It contains only normalized text,
  a random per-turn nonce, MONTAGE M, schema, permitted choices and optionally
  one prior tone direction. No original source, hash, transcript history,
  recording or approval goes to the mock. Declining consumes the turn.
  Only submit that same immutable disclosure after fresh affirmative consent.
  A later real integration must separately show recipient, privacy terms
  and cost before consent. No standing permission or silent fallback.
- Only after the existing BS host independently verifies an exact original
  and reviews a tone, call `chat.reviewed("warmer", source_epoch=1)` or its
  brighter equivalent for the current nonzero epoch. Reject late BS events
  in the host. The adapter trusts this local notification and cannot inspect
  the original. A proposal cannot establish context. One follow-up such as
  “Make it brighter” consumes context even on failure. The five-minute
  context deadline caps the follow-up deadline. A new topic drops context.
- The synchronous mock consumes one pending preview under a lock. It accepts
  only MockTransport, with optional fixed response bytes for testing. A real
  asynchronous implementation would also need cancellation, an absolute
  timeout and fresh epoch checks after every wait. Nonces detect stale turns
  and do not authenticate senders.

## Boundaries

Only complete supported descriptions up to 96 ASCII characters qualify.
A few conversational prefixes are accepted. Unrecognized requests remain
local and raise ValueError. Ask users to describe the sound without names,
personal information, song titles, media or paths. Never retrieve a recording
or promise a match. A restricted vocabulary cannot guarantee privacy.

A reply is bounded to 1024 bytes and contains exactly schema
`turn-response/1`, the current turn nonce and a single advertised choice.
Clarification uses a fixed local question. The adapter rejects extra fields,
duplicate keys, prose, unsupported choices and stale replies. Returned text
never supplies executable actions or settings.

- “Warm electric piano” or “bright EP” proposes one [BS direction](../experiments/AX_OP1.md).
  Only the separate Designer can qualify a source or accept a download review.
- “Warm romantic ballad EP with pad layer and subtle chorus” projects only
  explicit [BM listening goals](TIMBRE_PLAN.md). It cannot create layers or FX.
- “Bright keys with slow pad” and “soft strings” use the [BI contract](PLANNER_CONTRACT.md)
  locally for Performance planning and Part requests. These stay advisory.
  No balance, gain, file, MIDI or Store authority exists in this adapter.

## Future dictation

Prefer editable text and optional OS dictation when users can verify
on-device processing for their OS and language. OS dictation may otherwise
use a remote service. Leave voice disabled if uncertain. Cloud speech would
need a separate choice and disclosure before recording or sending audio,
including destination, retention and charges. Review the final transcript
before a separate planner consent. Never treat speech as authorization.

Run `python3 -B -m unittest synth_intelligence.test_conversation`.
