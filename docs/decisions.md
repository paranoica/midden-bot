# Decisions — Midden

> **Source of truth (highest wins):** this file → `architecture.md` → `glossary.md` → `open-questions.md`.
> `project-context/` is historical, NOT a source of truth.
> _Last updated: 2026-08-19._

<!-- @anchor decision:raw-log-immutable refs:term:raw-log,term:message,term:derivative,term:hidden -->
### D-001 — The Raw log is append-only; everything else is a Derivative
- **Context:** The product's value accrues over months. Anything that rewrites history as it goes
  produces, after a year, a document nobody actually wrote — the failure mode that kills every
  "living document" tool.
- **Decision:** Messages are `INSERT`-only. No `UPDATE` of `text`, `author`, `ts` or `project_id`, no
  `DELETE`, ever. `/undo` sets `hidden = 1` and nothing else. Every other stored artifact is declared a
  Derivative and must be reproducible by re-running a model over the Raw log.
- **Consequences:** A corrupted or unsatisfying Summary is always fixable by regeneration, which makes
  prompt iteration safe. Backup policy simplifies to "the messages table is the asset". `/undo` is
  recoverable, since the row survives.

<!-- @anchor decision:frictionless-capture refs:term:capture,term:message,term:current-project -->
### D-002 — Any non-command message is captured verbatim, with no prefix
- **Context:** Every capture tool that requires `/idea` or `/note` before the thought is abandoned
  within weeks: the tax is paid at the exact moment the user is least willing to pay it.
- **Decision:** A plain message from a whitelisted user is stored in that user's Current project with
  no prefix, no parsing, no classification and no model call. Commands are the exception, not the
  rule; there is deliberately no `/add`, `/idea` or `/note`.
- **Consequences:** The bot cannot infer intent at write time, so all intelligence moves to read time.
  A message sent with no Current project set must be handled explicitly rather than dropped.

<!-- @anchor decision:capture-never-blocks refs:term:capture,term:llm-driver,term:raw-log -->
### D-003 — Capture never depends on the model being reachable
- **Context:** Capture is the one operation whose failure loses data outright; a Summary that fails can
  simply be re-requested.
- **Decision:** The Capture path performs a database write and nothing else. No LLM driver call, no
  network fetch, no transcription runs before the row is committed. Enrichment such as Link capture
  runs after the commit and its failure is logged, never surfaced as a capture failure.
- **Consequences:** An expired API key, a rate limit or an offline host degrades Midden to a plain
  logbook rather than breaking it.

<!-- @anchor decision:two-tier-summarization refs:term:compact,term:summary,term:raw-log,term:iso-week -->
### D-004 — Summaries are assembled from Compacts plus a Raw log tail, not from the whole log
- **Context:** Feeding the entire Raw log on every request is correct for the first two months and
  breaks after that: the log reaches a size where the model drowns, early decisions get diluted, and
  each run reads the material differently so the group cannot tell whether the idea changed or the
  model did.
- **Decision:** Summarisation is two-tier. Tier one turns one ISO week of Messages into a Compact. Tier
  two builds a Summary from every Compact of a Project plus the Messages written after the last
  compacted week.
- **Consequences:** Input size grows with weeks rather than messages — roughly fifty Compacts a year
  instead of an unbounded log. The Summary prompt must handle two input kinds (dense Compacts and raw
  Messages) and weight them correctly.

<!-- @anchor decision:frozen-compacts refs:term:compact,term:derivative -->
### D-005 — A written Compact is frozen and never regenerated
- **Context:** If Compacts were rebuilt on each run, every Summary would rewrite its own history, and
  the drift the two-tier design exists to prevent would re-enter through the back door.
- **Decision:** A Compact is written once with `frozen = 1` and is thereafter read-only. Regeneration
  requires an explicit, deliberate operator action, never an automatic path.
- **Consequences:** This is the one exception to D-001's "Derivatives are regenerable": a Compact is
  regenerable in principle but deliberately not regenerated, because the value is that it fixes what a
  week meant while it was still understood. A bad Compact stays bad until a human orders otherwise —
  accepted, since the Raw log behind it is intact.

<!-- @anchor decision:lazy-compaction refs:term:compact,term:iso-week,term:summary -->
### D-006 — Compaction is lazy, triggered by the first Summary request of a new ISO week
- **Context:** Weekly compaction implies a schedule, and a schedule implies either an in-process
  scheduler or an external cron — a second moving part that can silently die, for a three-person tool.
- **Decision:** On a Summary request, any complete ISO week that has Messages but no Compact is
  compacted first, oldest to newest; the current, incomplete week is never compacted. No scheduler and
  no background process exist.
- **Consequences:** The deployment stays a single polling process. A Summary request after a long
  silence may compact several weeks at once and therefore take longer, which must be signalled in the
  chat. A Project that is never summarised is never compacted, which is harmless — its Raw log is
  intact and compaction happens on first request.

<!-- @anchor decision:fixed-summary-schema refs:term:summary-schema,term:summary -->
### D-007 — Every Summary uses the same nine fixed sections
- **Context:** A model asked to "structure this" invents a different shape each run, and two documents
  with different shapes cannot be compared, which destroys the ability to see how an idea evolved.
- **Decision:** The nine sections of the Summary schema are fixed, ordered and mandatory. A section
  with no material is emitted with an explicit "nothing on this yet" rather than dropped, so section
  numbering is stable across versions.
- **Consequences:** `/diff` reduces to a section-by-section comparison of two Summaries. Prompt edits
  must preserve the schema; a schema change is a versioned event affecting comparability of everything
  before it.

<!-- @anchor decision:contradiction-first refs:term:contradiction,term:discarded-option,term:summary-schema,term:model-tier -->
### D-008 — Sections 8 and 9 are the product; prompts are optimised for them
- **Context:** Retelling is not a service the group needs — they can retell their own idea. What no one
  does is re-read three weeks of chat to find where Monday contradicts Thursday, or why an alternative
  was dropped six months ago.
- **Decision:** Prompt design, model-tier choice and prompt evaluation all optimise section 8
  (Contradictions) and section 9 (Discarded options) first. A Contradiction must quote both sides with
  their dates and Authors, never paraphrase them. A model that produces a polite précis with an empty
  section 8 has failed regardless of how well the other sections read.
- **Consequences:** Analytic calls take the strongest available model. Prompt verification measures
  planted-Contradiction recall against the Synthetic corpus rather than general summary quality.

<!-- @anchor decision:authorship-in-prompt refs:term:author,term:message,term:summary -->
### D-009 — Authorship is preserved end to end and always reaches the prompt
- **Context:** With three people, "who proposed this" matters for pitching, for settling "did we
  actually agree or did you alone think so", and for making a Contradiction legible.
- **Decision:** Every Message carries its Author; every prompt renders messages as `[nickname] text`
  with a date; every Export bundle keeps both. Nicknames come from an environment roster, so the public
  repository never contains a Telegram id.
- **Consequences:** Rendering messages for a prompt is a single shared function, since the format is
  part of the contract rather than a per-command detail.

<!-- @anchor decision:llm-driver-seam refs:term:llm-driver,term:fake-driver,term:manual-driver,term:fixture -->
### D-010 — All model access goes through one driver Protocol selected by environment
- **Context:** The group has no API key yet and does not want to buy one before knowing the thing
  works. Meanwhile the parts that actually take time to get right — routing, ranges, freezing, export —
  need no model at all.
- **Decision:** One Protocol, `complete(prompt: str) -> str`, is the only way any code reaches a model.
  Four implementations ship: Fake, Manual, Replay and a real provider driver, chosen by a single
  environment variable. No module may call a provider SDK directly.
- **Consequences:** Roughly eighty percent of the system is debuggable with zero spend, tests run
  offline against Fixtures, and enabling a real provider is a one-line environment change rather than a
  refactor.

<!-- @anchor decision:manual-driver-workflow refs:term:manual-driver,term:fixture,term:llm-driver -->
### D-011 — Prompt development runs through the Manual driver before any key is bought
- **Context:** Prompt quality — specifically section-8 quality — decides whether Midden is worth
  running. It is also the one thing that cannot be tested with a Fake driver.
- **Decision:** The Manual driver writes each assembled prompt to `prompts/out_NNN.txt`, delivers it to
  the operator, and accepts the answer back via `/paste NNN`, storing it exactly where an API response
  would land. Accepted answers are recorded as Fixtures for the Replay driver.
- **Consequences:** The full round trip is exercised, and prompts are tuned against a strong model from
  day one. A pending Manual request must survive a process restart, so it is persisted rather than held
  in memory.

<!-- @anchor decision:model-tiering refs:term:model-tier,term:llm-driver -->
### D-012 — Model choice is split into a cheap tier and an analytic tier
- **Context:** Transcription, Project-term extraction and link titles are mechanical and frequent;
  Summary, Compact and Contradiction hunting are rare and decide the product's value.
- **Decision:** Two independently configured tiers. Cheap-tier work may use the cheapest adequate
  model; analytic work always uses the strongest configured model. The tier is a property of the call
  site, not of the driver.
- **Consequences:** At the group's volume the analytic tier costs single-digit dollars a month, so cost
  is not an input to that choice. Each call site must declare its tier explicitly.

<!-- @anchor decision:whitelist-auth refs:term:whitelist,term:author -->
### D-013 — Authorisation is a whitelist of Telegram ids in the environment
- **Context:** The audience is three named people and will stay three named people. Registration,
  roles and permissions would be pure cost.
- **Decision:** Allowed ids and their nicknames come from the environment at startup. Any update from
  an id outside the Whitelist is ignored without a reply, since replying confirms the bot exists to a
  stranger. An empty or unparseable roster is a fatal startup error, never a silent open door.
- **Consequences:** Authorisation is a single middleware, applied before any handler. Adding a fourth
  person is an environment edit and a restart.

<!-- @anchor decision:per-user-current-project refs:term:current-project,term:project,term:capture -->
### D-014 — Midden runs in private chats; the Current project pointer is per user
- **Context:** The group chose to write to the bot privately rather than in a shared group chat.
- **Decision:** Projects are shared across all whitelisted users, while the Current project pointer is
  stored per Telegram user id. A user with no pointer set is prompted to choose one instead of having a
  Project guessed for them.
- **Consequences:** Two people may write into different Projects at the same time. Group-chat updates
  are not a supported surface; if that changes, the pointer's key changes with it.

<!-- @anchor decision:sqlite-single-file refs:term:raw-log,term:derivative,term:project -->
### D-015 — Storage is a single SQLite file with schema migrations from the first commit
- **Context:** Three users, a few thousand rows a year, one writer process. A server database would be
  operational cost with no benefit.
- **Decision:** One SQLite file, WAL mode, foreign keys enforced, accessed through one module. Schema
  changes go through numbered, forward-only migrations applied at startup from the first commit, since
  the Raw log must survive every later schema change.
- **Consequences:** Backup is a file copy plus the Export bundle. A future move to another engine is a
  rewrite of one module rather than of the handlers.

<!-- @anchor decision:secrets-env-only refs:term:whitelist,term:author -->
### D-016 — The repository is public; every secret and every identity lives only in the environment
- **Context:** The code is published while the bot token, the roster of real Telegram ids and any API
  key must not be.
- **Decision:** Configuration is read exclusively from environment variables, loaded from an untracked
  `.env`. A tracked `.env.example` documents every variable with placeholder values. No token, id,
  nickname or key appears in code, tests, Fixtures or committed documentation. Configuration is
  validated at startup and missing required values are fatal.
- **Consequences:** Fixtures and the Synthetic corpus use invented Authors. `.gitignore` correctness is
  a security property here, not housekeeping.

<!-- @anchor decision:link-enrichment refs:term:link-capture,term:message,term:capture -->
### D-017 — URLs are stored with their fetched title and opening paragraph
- **Context:** A year-old log full of bare links is a log full of dead pointers: the reader cannot tell
  what was being referred to, and half the targets are gone.
- **Decision:** When a captured Message contains a URL, the title and first paragraph are fetched after
  the commit and stored beside the Message text, so prompts and Export bundles carry the content rather
  than the pointer. Fetch failures are recorded and never block Capture.
- **Consequences:** Introduces the only outbound HTTP in the capture path, kept strictly asynchronous
  to the write and bounded by a timeout.

<!-- @anchor decision:markdown-export-durability refs:term:export-bundle,term:raw-log,term:summary -->
### D-018 — Long-term durability is Markdown in git, not the database file
- **Context:** A SQLite file on one host is a single point of failure in a format the group may not
  reach for in two years; the material is meant to be readable long after the bot stops running.
- **Decision:** `/export` renders a Project to `projects/<name>/log.md` and `projects/<name>/summary.md`
  for committing to a private repository. The Export bundle is plain Markdown, self-contained, with
  authors and dates preserved and no dependency on Midden to be read.
- **Consequences:** The export renderer is deterministic and testable with no model involved.
  Automating the commit depends on an unresolved decision about the target repository.

<!-- @anchor decision:synthetic-corpus-testing refs:term:synthetic-corpus,term:contradiction,term:compact,term:fixture -->
### D-019 — Prompt and hierarchy behaviour is tested against a Synthetic corpus with planted defects
- **Context:** Compact hierarchy and section-8 quality only reveal themselves over months of real
  usage, which would mean discovering the design is wrong a year from now.
- **Decision:** A generated three-month, three-Author, ~300-Message corpus with Contradictions,
  Discarded options and abandoned threads planted at known positions is committed as test data. Prompt
  verification is scored as recall of the planted defects.
- **Consequences:** Gives an objective measure for comparing prompt revisions and, later, providers.
  The corpus contains only invented content and invented Authors, per D-016.

<!-- @anchor decision:voice-deferred refs:term:message,term:capture -->
### D-020 — Voice is out of the first milestone, but its schema ships from the first migration
- **Context:** Voice raises capture frequency materially, since ideas arrive while walking, but it adds
  a transcription dependency to the riskiest part of the system.
- **Decision:** `source` and `raw_audio_path` exist in the schema from the first migration; the voice
  handler is a separate later task. Until then only `source = 'text'` is written.
- **Consequences:** Adding voice needs no migration and no change to the Raw log contract. Transcription
  provider and audio retention remain unresolved and are recorded as open questions.

<!-- @anchor decision:local-first-deployment refs:term:midden -->
### D-021 — The bot runs locally first; a container image ships anyway
- **Context:** Hosting is not yet chosen, and choosing it is not on the critical path to a working bot.
- **Decision:** The first milestone targets a local run with long polling. A Dockerfile and an untracked
  volume layout for the database, prompts and audio are written alongside, so relocating is a copy
  rather than a port. Webhooks are explicitly out of scope.
- **Consequences:** The deployment target stays an open question without blocking any code, and no
  handler may assume a public address.

<!-- @anchor decision:python-toolchain refs: -->
### D-022 — Python 3.14 with uv, aiogram 3.x, strict typing, and no explanatory comments
- **Context:** The team's toolchain preference is fixed and the project must not drift from it; aiogram
  3.30 declares support through Python 3.14.
- **Decision:** Python 3.14, dependencies and virtualenv managed by uv with a committed lockfile,
  aiogram 3.x with async handlers. Formatting is black plus isort, linting is ruff, type checking is
  mypy in strict mode. `Any` is not used; annotations are complete on every function. Code carries no
  explanatory comments — naming and structure carry the meaning — and early returns replace nested
  conditionals.
- **Consequences:** Lint, format check and type check are all enforced in CI, so style is mechanical
  rather than a review topic.

<!-- @anchor decision:language-split refs:term:midden -->
### D-023 — Bot-facing text is Russian; code, logs and errors are English
- **Context:** The three users are Russian-speaking; the repository is public and read by tooling and
  outside readers.
- **Decision:** Every string a user sees in Telegram is Russian. Identifiers, log lines, exception
  messages, commits, code and documentation are English. Prompts are English instructions operating over
  Russian content, and Summaries are produced in Russian.
- **Consequences:** User-facing strings live in one module so the split is auditable rather than
  scattered.

<!-- @anchor decision:commit-and-review-discipline refs: -->
### D-024 — One-line conventional commits, and review scaled to risk before each commit
- **Context:** The team's git and review conventions are fixed and apply to every change here.
- **Decision:** Commits are single-line, `action(scope): description`, with no body and no
  co-authorship trailer of any kind. One commit is one logical unit; no "fix lint" or "fix typo"
  commits — those are squashed into the change that caused them. A code-review gate runs before
  committing, scaled to risk: light for a trivial diff, full for anything touching the Whitelist, the
  Raw log write path, migrations or secret handling.
- **Consequences:** History stays readable as a list of units of work, and the high-risk surfaces are
  named explicitly rather than judged case by case.
