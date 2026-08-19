# Open questions — Midden

> Unresolved decisions. Each is anchored with the `decision:` slug it will graduate to.

<!-- @anchor decision:llm-provider -->
TODO(decision: which provider and model back the analytic tier in production — candidates discussed
were an Anthropic Sonnet-class model and a Gemini Pro-class model, with the choice to be made by
comparing section-8 (Contradiction) recall on the Synthetic corpus rather than on price, since at this
volume the analytic tier costs single-digit dollars a month; no key has been purchased yet and no
leaning was stated; affects the provider driver task and the cheap-tier configuration, and is the last
step before Midden runs unattended).

<!-- @anchor decision:transcription-provider -->
TODO(decision: what transcribes voice messages — a local whisper.cpp/faster-whisper model, which needs
no key and keeps raw thoughts off third-party servers but adds a heavy dependency and a model file, or
a hosted transcription API, which is less code but needs the key that does not yet exist; no leaning
stated; affects the deferred voice task only, per D-020).

<!-- @anchor decision:deploy-target -->
TODO(decision: where Midden runs once it leaves the developer's machine — a VPS with systemd, a
container host, or a home machine that is always on — and consequently where the SQLite file lives and
how it is backed up; the first milestone deliberately runs locally, per D-021; affects the deployment
task and the backup task, not any handler).

<!-- @anchor decision:export-git-remote -->
TODO(decision: which private repository receives the Export bundle and whether the commit is automated
from Midden or performed by a human; automating it means giving the bot process a write credential,
which conflicts with keeping the deployment credential-light; no leaning stated; affects only the
automated-export half of the deployment task — `/export` itself writes the bundle to disk and delivers
it in chat, and does not depend on this).

<!-- @anchor decision:audio-retention -->
TODO(decision: how long a voice message's original audio file is kept once transcribed — indefinitely,
which preserves the ability to re-transcribe with a better model later, or deleted after successful
transcription, which bounds disk use and stops raw voice accumulating on a shared host; no leaning
stated; affects the voice task, which must implement the chosen retention, and the backup task, which
must state whether audio is included; note that D-025 makes a transcript a regenerable Derivative, which
is an argument for keeping the audio, since regeneration is only possible while it exists).
