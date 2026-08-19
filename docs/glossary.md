# Glossary — Midden

> Unambiguous domain vocabulary. **If code uses a term differently, that is a bug.**

<!-- @anchor term:midden -->
**Midden** — the whole system: a Telegram bot that accepts an unstructured stream of thoughts from a
small fixed group and grinds it into structured documents on demand. Named after the archaeological
refuse heap: what a civilisation is reconstructed from is its rubbish pile, not its palaces.

<!-- @anchor term:project -->
**Project** — a named container for one idea and everything ever said about it. Fields: `id`, `name`
(unique, case-insensitive), `created_at`, `status ∈ {active, archived}`. Every Message, Compact,
Summary and Project-term belongs to exactly one Project.

<!-- @anchor term:message -->
**Message** — one captured entry in the Raw log. Fields: `id`, `project_id`, `author`, `ts`, `text`,
`source ∈ {text, voice}`, `raw_audio_path` (nullable, set only for `voice`), `hidden` (boolean).
A Message is written once and never rewritten: the only column that may change after insert is
`hidden`.

<!-- @anchor term:capture -->
**Capture** — the act of storing an incoming non-command message into the current Project's Raw log
verbatim, with no parsing, classification, enrichment or model call in the request path. Any required
prefix would be friction, and friction ends the habit within a week; therefore plain text is the
default and commands are the exception.

<!-- @anchor term:raw-log -->
**Raw log** — the ordered sequence of a Project's non-hidden Messages. It is the single source of
truth of the system and the only thing that cannot be regenerated. Every other stored artifact is a
Derivative.

<!-- @anchor term:derivative -->
**Derivative** — any artifact rebuildable by running a model over the Raw log again: a Compact, a
Summary, a Project-term, an Export bundle. Losing all Derivatives costs money and time; losing the
Raw log loses the product.

<!-- @anchor term:hidden -->
**Hidden** — a Message flagged as excluded from the Raw log and from every prompt built from raw
Messages, set by `/undo` when someone posts into the wrong Project. The row itself is never deleted,
so the log stays append-only and an accidental `/undo` is recoverable. Hiding only reaches prompts
built from the Raw log: a Message already absorbed into a frozen Compact stays inside that Compact's
text, which is why `/undo` is confined to the Undo window.

<!-- @anchor term:undo-window -->
**Undo window** — the span in which `/undo` is still effective: Messages written after the last
Compact of their Project. Once a week is compacted its Messages have been absorbed into frozen text
that is never rewritten, so hiding one afterwards would remove it from the Raw log while leaving it
in every Compact-derived prompt — a half-deletion that is worse than none. Outside the window `/undo`
refuses and says why.

<!-- @anchor term:author -->
**Author** — the human behind a Message, resolved from the Telegram `from_user.id` through a roster
supplied in the environment (`id:nickname` pairs). The nickname, not the numeric id, is what reaches
a prompt and an Export bundle, so a reader a year later sees who proposed what.

<!-- @anchor term:whitelist -->
**Whitelist** — the fixed set of Telegram user ids allowed to interact with Midden, read from the
environment at startup. It is the entire authorisation model: no registration, no roles, no
permissions. An update from an id outside the set is ignored.

<!-- @anchor term:current-project -->
**Current project** — the per-user pointer naming which Project a user's Captures land in. Because
Midden is used in private chats, each user carries an independent pointer while the Projects
themselves are shared.

<!-- @anchor term:iso-week -->
**ISO week** — the compaction period boundary: the ISO-8601 week (Monday-based) of a Message's
timestamp in UTC. A Compact covers exactly one ISO week, which makes "which period does this belong
to" a pure function of the timestamp rather than a stored decision.

<!-- @anchor term:compact -->
**Compact** — a dense, frozen digest of one ISO week of a Project's Raw log: the decisions taken, the
forks considered, what was rejected and what stayed open — not a retelling. Fields: `id`,
`project_id`, `period_start`, `period_end`, `body`, `msg_id_from`, `msg_id_to`, `frozen`. Once
written, a Compact is never regenerated; it is the snapshot of a week taken while the context was
still understood.

<!-- @anchor term:summary -->
**Summary** — the full structured document for a Project, assembled from every Compact plus the Raw
log tail written after the last compacted week. Fields: `id`, `project_id`, `created_at`, `body`,
`based_on_compacts`, `based_on_msg_to`, `model`. Each Summary is kept as a version, so two Summaries
can be laid side by side to see how the idea moved.

<!-- @anchor term:summary-schema -->
**Summary schema** — the fixed nine sections every Summary contains, always in this order: (1) the
gist in one paragraph, (2) the problem and whose it is, (3) the solution and how it works, (4) stack
and what is still unchosen, (5) money, (6) team — roles covered and people missing, (7) open
questions, (8) Contradictions, (9) Discarded options. The schema is fixed precisely so that two
versions are comparable; a Summary that invents its own sections is worthless for diffing.

<!-- @anchor term:contradiction -->
**Contradiction** — a pair of statements from the Raw log that cannot both hold, reported in section
8 of the Summary schema with both sides quoted and dated ("Monday: on-prem hardware. Thursday: $200/mo
budget."). Contradiction detection is the reason Midden exists: the group can retell its own idea, but
will not re-read three weeks of chat to find where it contradicted itself.

<!-- @anchor term:discarded-option -->
**Discarded option** — an approach the group considered and rejected, recorded in section 9 of the
Summary schema together with the reason for rejection. What decays first over a year is not the idea
but why an alternative was dropped, which is what makes the group re-litigate a settled question.

<!-- @anchor term:transcript -->
**Transcript** — the text produced from a voice Message's audio, stored as a Derivative keyed to that
Message rather than written into the Message's own text, because the Raw log is append-only and the
audio arrives before any transcription may run. Fields: `message_id`, `text`, `model`, `created_at`.
A Transcript may be regenerated by a better model later without touching the Message; the renderer
substitutes it wherever the Message would otherwise render as bare audio.

<!-- @anchor term:pending-capture -->
**Pending capture** — a Message that arrived from a user with no Current project set, held verbatim
with its original timestamp, source and audio path until that user picks a Project, at which point it
is written into the Raw log exactly as it arrived. It holds voice as faithfully as text, since a
spoken thought is the one most likely to arrive before anyone has set up a Project. It exists because
Capture is the one path whose failure loses data outright, so "no project selected" must never mean
"the thought is gone".

<!-- @anchor term:link-preview -->
**Link preview** — the title and opening paragraph fetched for a URL found in a Message, stored as a
Derivative keyed to that Message rather than appended to the Message text, since the Raw log is
append-only. Fields: `message_id`, `url`, `title`, `excerpt`, `fetched_at`, `error`.

<!-- @anchor term:project-term -->
**Project-term** — a piece of the group's private vocabulary (a coinage, an abbreviation, "that
approach with the middle layer") extracted into a per-Project lexicon with its meaning and the id of
the Message it first appeared in. Fields: `id`, `project_id`, `term`, `meaning`, `first_seen_msg_id`.

<!-- @anchor term:llm-driver -->
**LLM driver** — the single seam through which every model call passes, a Protocol whose whole surface
is `complete(prompt: str) -> str`. The concrete driver is chosen by environment variable at startup,
so the rest of the code never knows which one is behind it.

<!-- @anchor term:fake-driver -->
**Fake driver** — an LLM driver returning a deterministic canned response derived from the prompt's
shape (its length, the Project, the message range) without any network call. It exists so that
routing, message-range selection, Compact freezing, versioning and export can be debugged with no API
key and no cost.

<!-- @anchor term:manual-driver -->
**Manual driver** — an LLM driver that puts a human in the model's place: the assembled prompt is
written to `prompts/out_NNN.txt` and delivered to the operator, who pastes a real model's answer back
with `/paste NNN`. It answers a repeated prompt from storage and raises Manual-pending for a prompt it
has not seen answered, so the full round trip runs before any key is bought — and prompt quality,
which decides whether Midden is useful at all, is tuned against a strong model from day one.

<!-- @anchor term:manual-pending -->
**Manual pending** — the signal the Manual driver raises instead of returning text when the prompt it
was handed has no stored answer yet. It carries the request's sequence number, the command that
triggered it reports that number to the user, and the work stops there rather than blocking. A
`complete` call cannot wait hours across a process restart for a human, so the pipeline is not
suspended and resumed — it is simply re-run after `/paste`, and the driver returns the stored answer
at the point the prompt is rebuilt.

<!-- @anchor term:fixture -->
**Fixture** — a recorded `prompt → response` pair stored under `fixtures/` and keyed by the SHA-256 of
the exact prompt text together with the model identifier that answered it, replayed by the Replay
driver so tests are deterministic, free and offline,
and so a prompt edit shows exactly what it changed in the output. The key is exact rather than fuzzy:
a near-miss must fail loudly, since silently replaying the response to a different prompt is the one
failure that would make every test meaningless. Exactness is affordable because the Synthetic corpus
is seed-deterministic, so the same corpus and the same prompt builder produce byte-identical prompts.
The model belongs in the key because comparing two candidate providers means holding one prompt and two
answers; a prompt-only key would make them collide.

<!-- @anchor term:model-tier -->
**Model tier** — the split of text completion calls into two classes: `cheap` for mechanical work
(Project-term extraction and similar short, low-judgement passes) and `analytic` for work where
quality decides the product's value (Summary, Compact, Contradiction hunting). Analytic calls number
five to fifteen a month, so saving money there buys nothing and costs the one capability weaker models
lack. Tiers describe completion calls only: speech-to-text goes through the Transcriber, and fetching
a link's title is plain HTTP with no model involved.

<!-- @anchor term:transcriber -->
**Transcriber** — the seam for speech-to-text, separate from the LLM driver because audio cannot travel
through an interface whose input is a prompt string. Its surface is `transcribe(audio_path) -> str`,
it is selected by its own environment variable, and it is the only place audio reaches a model. Keeping
it separate is what lets the LLM driver stay exactly one method.

<!-- @anchor term:operator -->
**Operator** — the one whitelisted user who receives Manual driver prompts and answers them with
`/paste`, named by environment variable and defaulting to the first Author in the roster. The Operator
is a workflow role for the pre-API-key period, not a permission level: every whitelisted user has
identical rights, and the result of a re-run is always delivered to the user who asked for it, never
to the Operator.

<!-- @anchor term:input-pin -->
**Input pin** — the exact input boundary recorded when a prompt is first built: the Project, the
highest Message id included, and the Compact ids used. Any later rebuild of that prompt uses the pin
instead of "everything up to now", so a prompt is byte-identical when rebuilt even if the Project has
grown in the meantime. Without it a Manual driver re-run after `/paste` would assemble a different
prompt, miss its own stored answer, and ask the human again forever.

<!-- @anchor term:link-capture -->
**Link capture** — the enrichment applied when a captured Message contains a URL: the page title and
first paragraph are fetched and stored alongside the Message text. A bare URL rots; in a year a link
without its content is a dead pointer with no context.

<!-- @anchor term:export-bundle -->
**Export bundle** — the Markdown rendering of a Project written as `projects/<name>/log.md` (the full
Raw log with authors and timestamps) and `projects/<name>/summary.md` (the latest Summary), intended
to be committed to a private repository. Markdown in git outlives both the SQLite file and the host it
sits on.

<!-- @anchor term:synthetic-corpus -->
**Synthetic corpus** — a generated three-month Raw log of roughly 300 Messages from three Authors,
containing planted Contradictions, abandoned threads, noise and Discarded options with known
positions. It is the only way to test Compact hierarchy behaviour and section-8 quality before a year
of real usage has accumulated.
