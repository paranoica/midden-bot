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
  plus tier selection. No other package imports a provider SDK.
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
  `INSERT` into `messages` → acknowledgement. Link capture runs after the commit, out of band.
- **Summary:** `/sum` → find complete ISO weeks lacking a Compact → for each, oldest first, render its
  Messages and call the analytic driver → `INSERT` a frozen Compact → assemble all Compacts plus the
  post-Compact Message tail into the Summary prompt → analytic driver → `INSERT` a Summary version →
  render to the chat.
- **Manual driver round trip:** prompt assembled → written to `prompts/out_NNN.txt` and delivered to
  the operator → request row persisted as pending → `/paste NNN` supplies the response → the pipeline
  resumes at the point an API response would have arrived.
- **Export:** `/export` → read Raw log and latest Summary → render `log.md` and `summary.md` → deliver
  as documents.

## Data model

> Entities are defined in `glossary.md` (`term:*`). Here: relations, cardinality, state transitions.

- **Project** (`term:project`): `id`, `name` unique case-insensitively, `created_at`, `status`.
  Transitions: `active → archived`, one-way. Parent of every other entity.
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
- **Manual request**: one row per pending Manual driver prompt — sequence number, Project, prompt kind,
  prompt text, status `pending → answered`, and the response once pasted.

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
- **One LLM seam** — every model call in the system goes through the LLM driver Protocol. No module
  outside `midden/llm/` imports a provider SDK or performs a model HTTP request, so swapping the driver
  changes behaviour everywhere at once.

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

<!-- @anchor arch:authorship-preserved -->
- **Authorship survives every transformation** — Author is present on the Message, in every rendered
  prompt, in Contradiction quotations and in the Export bundle. No pipeline stage aggregates Messages
  in a way that discards who said what.
