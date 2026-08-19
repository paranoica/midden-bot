# Architecture — Midden

> Decided structure. See `decisions.md` for the WHY, `glossary.md` for terms.

## Components

- **`midden/config.py`** — reads and validates every environment variable at startup (token,
  Whitelist roster, driver selection, model tiers, paths). Fails fast on a missing or unparseable
  required value. The only module that touches the process environment.
- **`midden/db/`** — the SQLite gateway: connection setup (WAL, foreign keys), forward-only numbered
  migrations applied at startup, and one repository module per entity. The only module that emits SQL.
- **`midden/bot/`** — aiogram wiring: the whitelist middleware, the Capture handler, one module per
  command group, and `texts.py` holding every Russian user-facing string.
- **`midden/llm/`** — the LLM driver Protocol and its implementations (Fake, Manual, Replay, provider),
  the Transcriber seam, and tier selection. No other package imports a provider SDK.
- **`midden/prompts/`** — prompt assembly: the shared Message renderer (`[nickname] date: text`) and
  one builder per prompt kind (Summary, Compact, Gaps). Templates are data, assembly is code.
- **`midden/pipeline/`** — the read-time logic: lazy compaction, Summary assembly, diffing, Project-term
  extraction. Sits between the repositories and the handlers and contains no aiogram types.
- **`midden/export/`** — deterministic Markdown rendering of a Project into an Export bundle. No model
  calls.
- **`tools/gen_corpus.py`** — generates the Synthetic corpus with planted defects and a manifest of
  their positions, used by prompt verification.

## Data flows

- **Capture:** Telegram update → whitelist middleware → resolve Author and Current project → single
  `INSERT` into `messages` → acknowledgement. With no Current project the text becomes a Pending
  capture instead, and is filed into the Raw log on the next `/use` or `/new`. Link capture and
  transcription both run after the commit, out of band, and write their own Derivative rows.
- **Summary:** `/sum` → find complete ISO weeks lacking a Compact → for each, oldest first, render its
  Messages and call the analytic driver → `INSERT` a frozen Compact → assemble all Compacts plus the
  post-Compact Message tail into the Summary prompt → analytic driver → `INSERT` a Summary version →
  render to the chat.
- **Manual driver round trip:** prompt assembled → driver looks the prompt hash up → no stored answer,
  so the prompt is written to `prompts/out_NNN.txt`, persisted as a pending request, delivered to the
  operator, and Manual pending is raised → the command reports the sequence number and stops →
  `/paste NNN` stores the answer and re-runs the original command → the rebuilt prompt hashes the same,
  the driver returns the stored answer, and the command completes.
- **Export:** `/export` → read Raw log and latest Summary → render `log.md` and `summary.md` → deliver
  as documents.

## Data model

> Entities are defined in `glossary.md` (`term:*`). Here: relations, cardinality, state transitions.

- **Project** (`term:project`): `id`, `name` unique case-insensitively, `created_at`, `status`.
  Transitions: `active ↔ archived`, both ways — `/archive` and `/unarchive <name>`. Parent of every
  other entity.
- **Message** (`term:message`): belongs to one Project. `hidden` is the only mutable column;
  transition `visible → hidden` via `/undo`, reversible only by an explicit operator action.
  `raw_audio_path` is non-null only when `source = 'voice'`.
- **Compact** (`term:compact`): belongs to one Project, covers exactly one ISO week
  (`period_start`, `period_end`), records the Message id range it was built from and carries
  `frozen`. At most one Compact per (Project, ISO week).
- **Summary** (`term:summary`): belongs to one Project, append-only versions ordered by `created_at`,
  recording the Compact ids and the highest Message id it was built from, plus the model identifier
  that produced it.
- **Project-term** (`term:project-term`): belongs to one Project, unique per (Project, term), pointing
  at the Message it was first seen in.
- **Current project pointer**: one row per Telegram user id, referencing a Project.
- **Manual request** (`term:manual-pending`): one row per Manual driver prompt — sequence number,
  Project, requester's Telegram id, prompt kind, tier, prompt text, the SHA-256 of that prompt, the
  Input pin it was built from, status `pending → answered`, the response once pasted and the model that
  produced it. The prompt hash is what a re-run looks up, so the same prompt is answered from storage
  instead of asking again; the requester id is where the finished result is delivered, which need not be
  the Operator who answered it.
- **Transcript** (`term:transcript`): at most one per voice Message, keyed by `message_id`, carrying the
  text, the model that produced it and when. Regenerating one replaces that row and touches no Message.
- **Link preview** (`term:link-preview`): at most one per (Message, URL), carrying title, excerpt,
  fetch time and an error field, so a failed fetch is a recorded state rather than a missing row.
- **Pending capture** (`term:pending-capture`): rows keyed by Telegram user id, each holding the text,
  source and audio path of a Message that arrived before a Project was chosen, with its original
  timestamp; deleted once filed into the Raw log. Voice is held exactly as text is, so nothing is lost
  by speaking before choosing a Project.

## Invariants

<!-- @anchor arch:append-only-storage -->
- **Append-only storage** — the `messages` table takes `INSERT` and, for the `hidden` column only,
  `UPDATE`. No code path deletes a Message or rewrites its content, author, timestamp or Project. Every
  other table is a Derivative of it.

<!-- @anchor arch:capture-independent-of-model -->
- **Capture is independent of the model** — the Capture path commits its row without any LLM driver
  call, network fetch or transcription. If every model is unreachable, Capture still succeeds.

<!-- @anchor arch:compact-immutable -->
- **A frozen Compact is immutable** — once written with `frozen = 1`, no automatic path updates,
  deletes or regenerates it; a Summary run only ever reads existing Compacts and appends missing ones.

<!-- @anchor arch:single-llm-seam -->
- **One seam per modality** — every text completion goes through the LLM driver Protocol and every
  speech-to-text through the Transcriber. No module outside `midden/llm/` imports a provider SDK or
  performs a model HTTP request, so swapping either seam changes behaviour everywhere at once.

<!-- @anchor arch:prompts-are-pinned -->
- **Every prompt records the input it was built from** — a prompt is never assembled from "everything up
  to now" without recording the boundary. The Input pin travels with the request, so rebuilding a prompt
  later reproduces it byte for byte regardless of what has been captured since.

<!-- @anchor arch:no-secrets-in-repo -->
- **No secret or identity in the repository** — tokens, API keys, Telegram user ids and real nicknames
  exist only in the environment. Committed files, tests, Fixtures and the Synthetic corpus contain
  placeholders and invented Authors only.

<!-- @anchor arch:single-process -->
- **Single process, no scheduler** — Midden is one long-polling asyncio process. No cron, no worker
  queue and no background scheduler is required for correctness; periodic work is triggered lazily by
  user requests.

<!-- @anchor arch:fixed-section-count -->
- **A Summary always has all nine sections** — sections are emitted in fixed order and an empty section
  is stated as empty rather than omitted, so section numbering is stable across every version of every
  Project.

<!-- @anchor arch:late-content-is-a-derivative-row -->
- **Content that arrives after the insert never edits the Message** — transcripts, link previews and any
  future enrichment live in their own tables keyed by `message_id`. The shared renderer joins them at
  read time, so downstream code sees one uniform Message and the append-only rule survives intact.

<!-- @anchor arch:prompt-building-is-deterministic -->
- **Prompt building is deterministic and side-effect free** — the same database state and the same
  builder produce byte-identical prompt text. The Manual driver's re-run rule and the Replay driver's
  exact fixture key both depend on this, so no prompt may embed a wall-clock timestamp, a random
  ordering or any value not derived from stored data.

<!-- @anchor arch:authorship-preserved -->
- **Authorship survives every transformation** — Author is present on the Message, in every rendered
  prompt, in Contradiction quotations and in the Export bundle. No pipeline stage aggregates Messages
  in a way that discards who said what.
