# Fixtures

Recorded `prompt → response` pairs, keyed by the SHA-256 of the exact prompt text plus the model
identifier that answered it. Written by `/paste` when an answer is accepted, read by the replay
driver so tests run offline, free and deterministic.

A near-miss is a miss: a prompt differing by one byte fails loudly rather than replaying a
neighbouring response. That is affordable because prompt building is deterministic and pinned to a
recorded input boundary.

The model is part of the key so two candidate providers answering the same prompt sit side by side —
which is how `decision:llm-provider` gets resolved.

Fixtures are committed. They must contain no real Telegram id, nickname, token or key.
