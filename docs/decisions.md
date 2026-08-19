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

<!-- @anchor decision:manual-driver-workflow refs:term:manual-driver,term:fixture,term:llm-driver,term:manual-pending -->
### D-011 — Prompt development runs through the Manual driver before any key is bought
- **Context:** Prompt quality — specifically section-8 quality — decides whether Midden is worth
  running. It is also the one thing that cannot be tested with a Fake driver.
- **Decision:** The Manual driver writes each assembled prompt to `prompts/out_NNN.txt`, delivers it to
  the operator, and accepts the answer back via `/paste NNN`, storing it against the prompt it answers.
  Accepted answers are recorded as Fixtures for the Replay driver.
- **Consequences:** The full round trip is exercised, and prompts are tuned against a strong model from
  day one. A pending Manual request is persisted, so it survives a process restart; how the interrupted
  work continues is settled by the re-run rule in `decision:manual-pending-replay`.

<!-- @anchor decision:model-tiering refs:term:model-tier,term:llm-driver -->
### D-012 — Model choice is split into a cheap tier and an analytic tier
- **Context:** Project-term extraction and similar short passes are mechanical and frequent; Summary,
  Compact and Contradiction hunting are rare and decide the product's value.
- **Decision:** Two independently configured tiers for text completion. Cheap-tier work may use the
  cheapest adequate model; analytic work always uses the strongest configured model. The tier is a
  property of the call site, not of the driver, and is expressed by asking the registry for a driver of
  that tier — which is what keeps the driver Protocol to a single method. Tiers do not cover speech-to-
  text (see `decision:transcription-seam`) or link fetching, which involves no model.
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

<!-- @anchor decision:link-enrichment refs:term:link-capture,term:link-preview,term:message,term:capture,term:derivative -->
### D-017 — URLs are stored with their fetched title and opening paragraph
- **Context:** A year-old log full of bare links is a log full of dead pointers: the reader cannot tell
  what was being referred to, and half the targets are gone.
- **Decision:** When a captured Message contains a URL, the title and first paragraph are fetched after
  the commit and stored as a Link preview keyed to that Message — never appended to the Message text,
  which is append-only — so prompts and Export bundles render the content rather than the pointer.
  Fetch failures are recorded on the Link preview and never block Capture.
- **Consequences:** Introduces the only outbound HTTP in the capture path, kept strictly asynchronous
  to the write and bounded by a timeout. A failed fetch can be retried later without touching the
  Message.

<!-- @anchor decision:markdown-export-durability refs:term:export-bundle,term:raw-log,term:summary -->
### D-018 — Long-term durability is Markdown in git, not the database file
- **Context:** A SQLite file on one host is a single point of failure in a format the group may not
  reach for in two years; the material is meant to be readable long after the bot stops running.
- **Decision:** `/export` writes a Project to `projects/<name>/log.md` and `projects/<name>/summary.md`
  on disk, for committing to a private repository, and delivers the same two files in the chat. The
  Export bundle is plain Markdown, self-contained, with authors, dates, Transcripts and Link previews
  preserved and no dependency on Midden to be read.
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

<!-- @anchor decision:voice-deferred refs:term:message,term:capture,term:transcript -->
### D-020 — Voice is out of the first milestone, but its schema ships from the first migration
- **Context:** Voice raises capture frequency materially, since ideas arrive while walking, but it adds
  a transcription dependency to the riskiest part of the system.
- **Decision:** `source`, `raw_audio_path` and the Transcript table exist in the schema from the first
  migration; the voice handler is a separate later task. Until then only `source = 'text'` is written.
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
  Raw log write path, migrations or secret handling. CI enforces mechanically what it can: commit
  message shape, and the spec-to-backlog consistency gate that fails a build on a dangling reference,
  a duplicate anchor or a hand-edited plan.
- **Consequences:** History stays readable as a list of units of work, and the high-risk surfaces are
  named explicitly rather than judged case by case.

<!-- @anchor decision:transcript-as-derivative refs:term:transcript,term:message,term:derivative,term:capture -->
### D-025 — A voice Message's transcript is a Derivative, never a rewrite of the Message
- **Context:** Voice capture collides head-on with two settled rules. Transcribing before the insert is
  forbidden, because Capture may not depend on a model (D-003). Transcribing after the insert and
  writing the result into the Message's text is forbidden, because the Raw log is append-only (D-001).
  Taken together they leave voice with no legal write path, so the rule that resolves them must be
  stated rather than left to whoever implements the handler.
- **Decision:** A voice Message is inserted immediately with `source = 'voice'` and its audio path, and
  its text left empty. Transcription runs afterwards and stores a Transcript row keyed to that Message.
  The shared Message renderer substitutes the Transcript wherever it exists, so every prompt, command
  and Export bundle reads a voice Message as fully as a typed one — but never silently as the same
  thing: rendered Transcript text carries a marker saying it was recognised from speech, because a
  Contradiction is reported by quoting both sides verbatim and a recognition error quoted that way puts
  words a person never said into their mouth, with a date and an author attached.
- **Consequences:** A Message with neither text nor Transcript renders as an explicit "not transcribed
  yet" marker rather than as an empty line. Because the marker travels with the text, an analytic prompt
  can weigh a spoken claim slightly lower than a typed one instead of treating a mis-heard word as
  evidence.

<!-- @anchor decision:undo-window refs:term:undo-window,term:hidden,term:compact,term:message -->
### D-026 — `/undo` is confined to the messages written since the last Compact
- **Context:** Hiding a Message removes it from the Raw log, but a Message already absorbed into a
  frozen Compact remains inside that Compact's text, and every later Summary is built from Compacts. So
  hiding an old Message would produce a half-deletion: gone from the log, still present in every
  document derived from it — the most misleading of the available outcomes.
- **Decision:** `/undo` acts only within the Undo window — Messages written after the last Compact of
  their Project. A request outside the window is refused with an explanation, and neither the Message
  nor the Compact is touched.
- **Consequences:** The guarantee "hidden means absent from every prompt" holds exactly and provably.
  The window is a natural consequence of frozen Compacts (D-005) rather than an extra rule, and it is
  wide in practice: compaction only happens on a Summary request, so the recent tail is almost always
  still undoable.

<!-- @anchor decision:manual-pending-replay refs:term:manual-pending,term:manual-driver,term:llm-driver -->
### D-027 — Manual work is re-run after `/paste`, not suspended and resumed
- **Context:** The driver seam is a single call, `complete(prompt) -> str`. A human answer arrives
  minutes or hours later, possibly after a restart, by which time the call stack that was waiting no
  longer exists. Keeping the seam single-shot and claiming the pipeline "resumes" would be a promise no
  code could keep.
- **Decision:** The Manual driver answers from storage when the prompt already has a stored answer, and
  raises Manual pending otherwise. The command that triggered it reports the sequence number and stops.
  `/paste` stores the answer against its prompt and then re-runs the original command, which rebuilds
  the same prompt and this time receives the stored answer.
- **Consequences:** The Protocol stays exactly one method, nothing is held in memory across a restart,
  and prompt building must be deterministic and free of side effects, since it is re-executed. A
  multi-call operation such as compacting several weeks surfaces one prompt at a time, each `/paste`
  advancing it by one step — slower, but honest and restart-proof.

<!-- @anchor decision:pending-capture refs:term:pending-capture,term:capture,term:current-project -->
### D-028 — A thought sent with no Current project is held, never dropped
- **Context:** Capture is the one path whose failure loses data outright. Refusing a Message because no
  Project is selected — precisely when a new user first writes — discards exactly what the product
  exists to keep.
- **Decision:** A Message from a user with no Current project is stored as a Pending capture with its
  original timestamp, and the user is asked to pick or create a Project. On the next `/use` or `/new`
  that user's Pending captures are written into the Raw log with the timestamps they arrived with, in
  arrival order, and the user is told how many were filed.
- **Consequences:** The first message a new user ever sends survives their onboarding. Pending captures
  belong to no Project yet, so they are held in their own table and are not part of any Raw log until
  filed.

<!-- @anchor decision:project-terms-feed-prompts refs:term:project-term,term:summary,term:compact -->
### D-029 — The Project-term lexicon is fed back into every analytic prompt
- **Context:** Extracting the group's private vocabulary is only worth doing if something reads it.
  Stored and never used, it is write-only work; used, it is what stops a model from silently
  misreading "that approach with the middle layer" a year after the phrase was coined.
- **Decision:** Every analytic prompt — Summary, Compact, Gaps and the derived views — is prefixed with
  the Project's known terms and their meanings. The lexicon also appears in the Export bundle.
- **Consequences:** Term extraction and prompt assembly are coupled by contract, so a term's meaning
  changing changes later documents. The preamble is bounded, since a Project's vocabulary is small
  compared with its log.

<!-- @anchor decision:project-archival refs:term:project,decision:project-deletion -->
### D-030 — A Project is archived, never deleted, and archiving only hides it from the picker
- **Context:** The `archived` status exists in the data model with no way to reach it and no stated
  effect, which is exactly the kind of half-specified flag that later gets interpreted three different
  ways.
- **Decision:** `/archive` sets the current Project to `archived` and `/unarchive <name>` sets it back:
  the transition runs both ways and nothing is deleted. An archived Project is hidden from the `/use`
  picker and skipped by lazy compaction, while `/use <name>` still reaches it by name so its Raw log,
  Compacts and Summaries stay readable.
- **Consequences:** After a year of dead ends the picker stays short without any data being lost, which
  matters because a dead end plus its reason is precisely what section 9 of a Summary is for.

<!-- @anchor decision:transcription-seam refs:term:transcriber,term:llm-driver,term:model-tier,term:transcript -->
### D-031 — Speech-to-text has its own seam, so the LLM driver stays one method
- **Context:** The LLM driver's whole surface is `complete(prompt: str) -> str`, and audio cannot travel
  through it. Calling transcription a cheap-tier model call, as an earlier draft did, quietly demanded
  either a second method on the Protocol or a hidden path around it — both of which break the one seam
  the whole no-API-key strategy rests on.
- **Decision:** Transcription goes through its own Transcriber seam, `transcribe(audio_path) -> str`,
  selected by its own environment variable and implemented independently of the LLM driver. Model tiers
  apply to completion calls only. The single-seam invariant is stated precisely: every *text completion*
  passes through the LLM driver, and every *speech-to-text* through the Transcriber.
- **Consequences:** A local transcription model and a hosted completion provider can be mixed freely,
  which is the likely end state. Neither seam grows a second method to accommodate the other.

<!-- @anchor decision:pinned-prompt-input refs:term:input-pin,term:manual-pending,term:manual-driver,term:summary -->
### D-032 — A prompt's input boundary is pinned when the prompt is first built
- **Context:** The re-run rule assumes a rebuilt prompt is byte-identical, but "the Compacts plus
  everything since" is not stable: any thought captured between the pending request and the `/paste`
  changes the tail, changes the bytes, changes the hash. The re-run would then miss its own answer and
  ask the human again — forever, on an actively used Project.
- **Decision:** Whenever a prompt is built, its Input pin — Project, highest included Message id and the
  Compact ids used — is recorded with it. A rebuild uses the pin rather than the current head, so the
  same request always produces the same prompt. Later Messages are simply outside that request and are
  picked up by the next one.
- **Consequences:** Manual driver re-runs terminate. A Summary states the Message id it covers, which is
  what `/diff` already needs. Prompt builders take an explicit boundary argument rather than reading
  "everything".

<!-- @anchor decision:fixture-recording refs:term:fixture,term:manual-driver,term:llm-driver -->
### D-033 — Every accepted Manual answer is recorded as a Fixture
- **Context:** The Replay driver and the prompt-scoring harness both read a Fixture store, and nothing
  was writing one. A store with no producer strands the entire offline-testing strategy.
- **Decision:** `/paste` writes the accepted answer to `fixtures/` keyed by the prompt hash and the model
  identifier the operator names, in the same step that stores it. Recording is part of accepting an
  answer, not a separate chore.
- **Consequences:** Ordinary use of the Manual driver builds the test corpus as a side effect. Because
  the key carries the model, two candidate providers answering the same prompt sit side by side, which
  is exactly the comparison `decision:llm-provider` must be resolved by.

<!-- @anchor decision:unsupported-message-kinds refs:term:capture,term:message,term:pending-capture -->
### D-034 — Only text and voice are captured; anything else is refused out loud
- **Context:** "Any non-command message" also covers photos, documents, stickers and forwards. None has
  a text body, so capturing them naively writes empty rows into the one table that may never be
  rewritten.
- **Decision:** Text and voice are captured. Any other message kind is refused with a short Russian
  explanation naming what Midden accepts, and nothing is written. A caption on a photo is not silently
  harvested — the user is told to send it as text.
- **Consequences:** The Raw log never contains a row that renders as nothing. The refusal is explicit, so
  a thought is never lost silently, which is the failure mode that matters here.

<!-- @anchor decision:long-output-as-file refs:term:summary,term:summary-schema,term:export-bundle -->
### D-035 — Output too long for a chat message is delivered as a Markdown file
- **Context:** A nine-section Summary over months of material will exceed Telegram's per-message limit.
  Truncating it silently would hide exactly the later sections — Contradictions and Discarded options —
  that the product exists for.
- **Decision:** Any command output that does not fit one Telegram message is sent as a `.md` document
  with a one-line message saying what it is. Sections are never truncated and never split mid-section.
- **Consequences:** Every read command shares one delivery helper. The document is the same Markdown the
  Export bundle uses, so what a user reads in chat and what lands in git are the same text.

<!-- @anchor decision:web-research-seam refs:term:llm-driver,term:transcriber,term:summary-schema,term:summary -->
### D-036 — External facts come from a separate research seam and are always labelled
- **Context:** A Summary is only as good as what the group wrote, and some questions cannot be
  answered from the log at all — regulation, what a component costs, whether someone already built
  this. The obvious shortcut is to let the model answer from memory, which is the fastest way to get
  confident nonsense: a model cannot tell recall from invention, and its knowledge has a cutoff.
- **Decision:** Analytic prompts forbid supplying external facts from model memory. Instead a
  separate research seam — `search(query) -> results`, selected by its own environment variable and
  independent of the LLM driver, exactly as the Transcriber is — fetches material for the open
  questions of a Project. Everything it returns is written into the prompt as a clearly fenced block
  and rendered in the Summary with its source and retrieval date, marked as external and unverified.
  A fact whose source cannot be named is not used.
- **Consequences:** The Summary gains a third input kind alongside Compacts and the raw tail, so the
  Input pin must cover the research block too, or a re-run stops being byte-identical. Where no
  research seam is configured, external questions stay in section 7 as things to check.
- **How it runs, settled later:** the seam is implemented on the provider's own server-side search,
  so it needs no second vendor and no second key. While a Summary is being assembled, the cheap tier
  is asked what in the material cannot be settled from the text and would change a decision if the
  outside answer differed; those queries — at most three, never one already asked for this Project —
  go through the seam. A claim is kept only when its url is one the search actually visited, which is
  how "a fact whose source cannot be named is not used" is enforced mechanically rather than trusted.
  The Summary then ends with a sources postscript rendered from the stored findings, not written by
  the model, so what a reader sees cited is exactly what was pinned. A re-run from an Input pin never
  searches again — otherwise the rebuilt prompt would differ from the original.

<!-- @anchor decision:deploy-target refs:term:midden,term:raw-log,decision:backup-destination -->
### D-037 — Midden runs on a small VPS in a container, with the raw log backed up off the host
- **Context:** Nobody in the group has a machine that stays on, so the local-first stage
  (`decision:local-first-deployment`) has no home. The requirements are tiny — long polling needs no
  public address, and three users produce a few thousand rows a year.
- **Decision:** The bot runs on the cheapest available VPS tier as a Docker container defined by
  `docker-compose.yml`, restarting unless stopped, with all state in one named volume. The container
  runs as an unprivileged user. Backups copy the database with SQLite's own backup API — never a
  plain file copy of a live WAL database. Where those copies live is settled separately by
  `decision:backup-destination`.
- **Consequences:** Relocating between providers is copying one volume. Because the host is now
  someone else's machine, the raw log leaves the group's own hardware, which raises the value of the
  Export bundle as an independent copy. Audio is excluded from backups until retention is settled.

<!-- @anchor decision:llm-provider refs:term:llm-driver,term:model-tier,term:synthetic-corpus,term:contradiction,term:compact,term:summary -->
### D-038 — The analytic tier runs on DeepSeek V4 Pro, chosen by measured Contradiction recall
- **Context:** The provider was deliberately left open until it could be settled by measurement
  rather than taste, and `decision:model-tiering` already established that at this volume cost is not
  an input to the choice. The deciding procedure was fixed in advance: score candidates on planted
  Contradiction recall over the Synthetic corpus, through the same two-tier path production uses.
- **Decision:** The analytic Model tier runs `deepseek-v4-pro` and the cheap tier `deepseek-v4-flash`,
  reached over DeepSeek's Anthropic-Messages-compatible endpoint. The provider driver speaks that one
  wire shape, so the provider is chosen by two environment variables and no code change. Measured on
  300 messages across thirteen weeks, compacted week by week and then summarised from those Compacts:
  DeepSeek V4 Pro recovered every planted Contradiction and every discarded option (1.00 and 1.00),
  emitted all nine schema sections in order and quoted 59 of 59 citations verbatim — level with an
  Opus-class model at roughly a quarter of the cost, where a Sonnet-class model scored 0.75 because
  one planted Contradiction survived in none of its thirteen Compacts.
- **Consequences:** A Compact is frozen forever, so the compaction step, not the Summary step, is what
  a provider is judged on — a weaker model bakes a permanent hole into the project's memory. Two
  properties of this provider follow the group into production: its terms permit training on API
  inputs by default and it processes data in the PRC, which the group accepted for now without making
  privacy a selection criterion; and it spends most of its output budget on reasoning before writing,
  so the output ceiling must stay far above the visible answer or a call returns nothing at all.
  Reversing the choice is changing the base URL and the two model identifiers.

<!-- @anchor decision:transcription-provider refs:term:transcriber,term:transcript,term:llm-driver,term:message -->
### D-039 — Speech-to-text runs locally on the host, on a Whisper model, with no key and no third party
- **Context:** The Transcriber seam (`decision:transcription-seam`) left the implementation open between
  a local model and a hosted transcription API. The host turned out to have four cores and 7.6 GB of
  memory against a bot that uses 150 MB, so the constraint that would have forced a hosted API — a box
  too small to run a model — does not exist here.
- **Decision:** Transcription runs in-process on the host through `faster-whisper` on CPU with int8
  quantisation, selected by its own environment variable exactly as the seam requires, with a Fake
  implementation for tests. The model file is fetched at deploy time and loaded with local files only,
  so no request ever waits on a download, and the work runs off the event loop so long polling is never
  blocked. No transcription key exists and no audio leaves the host.
- **Consequences:** Adding speech-to-text costs a heavy dependency and a model file of about 1.6 GB, and
  raises resident memory while a model is loaded — all affordable on this host and none of it touching
  the LLM driver, which stays one method. Because a hosted API was not chosen, adding a third provider
  relationship was avoided; reversing that is implementing a second Transcriber, not rewriting callers.

<!-- @anchor decision:audio-retention refs:term:transcript,term:derivative,term:message,term:raw-log -->
### D-040 — The audio file is deleted once its Transcript is stored
- **Context:** `decision:transcript-as-derivative` treats a Transcript as a regenerable Derivative,
  which argues for keeping the audio; against it stands raw voice of three people accumulating on a
  rented host that the group does not own. Disk was not the deciding factor — a year of voice costs
  under two gigabytes against 131 free.
- **Decision:** After a Transcript is stored successfully the audio file is deleted. The Message's audio
  path is left exactly as written, because the Raw log is append-only and the path records what was
  captured rather than pointing at something that must still exist; the presence of a Transcript is what
  says the audio is gone. A failed transcription keeps its audio, which is what makes a retry possible,
  so a Message with an audio path and no Transcript is precisely the retry queue. Backups therefore
  contain no audio, and the backup procedure states so.
- **Consequences:** A stored Transcript is final: re-transcribing that Message with a better model later
  is impossible, so the model chosen is the best the host can run rather than the fastest. The Raw log is
  untouched — deleting audio removes a Derivative's input, never a Message, and needs no migration. This
  narrows the regeneration half of `decision:transcript-as-derivative` to the window before the
  Transcript exists.

<!-- @anchor decision:backup-destination refs:term:raw-log,term:derivative,term:export-bundle,term:midden -->
### D-041 — Backups stay on the host, on a nightly timer, and the owner accepts what that does not cover
- **Context:** `decision:deploy-target` assumed copies kept off the host. Making that automatic needs
  either a write credential sitting on the server — the thing the deployment was designed not to have —
  or a paid store at a provider, for a database that weighs 120 KB. The owner weighed both and declined
  the extra moving part.
- **Decision:** A systemd timer runs the backup script nightly and writes snapshots into `backups/`
  beside the database, pruning anything older than thirty days. There is no automated copy off the
  machine. Pulling those snapshots elsewhere is a manual act by the owner, on the owner's schedule, and
  the deployment holds no credential for it. This is the owner's explicit call, recorded as such.
- **Consequences:** This covers what actually happens often — a bad forward-only migration, a wrong
  command, a corrupted live file — because a snapshot taken before the damage sits right there. It does
  not cover losing the machine: an instance deleted for an unpaid card, a wiped disk or a suspended
  account takes the database and every snapshot of it in the same motion. The residual copy in that
  case is whatever `/export` has already delivered into the chat, which is a Derivative in Markdown and
  cannot rebuild the database. The restore path is verified rather than assumed: a snapshot restores
  with matching row counts and its append-only triggers intact, so a restored copy still refuses to
  delete a Message.

<!-- @anchor decision:project-deletion refs:term:project,term:raw-log,term:hidden,term:message -->
### D-042 — `/delete` takes a Project out of sight without taking anything out of the database
- **Context:** Three people share one heap, and a heap needs a bin: a project started by mistake or
  abandoned in a day should be removable by anyone, without asking. But the Raw log is append-only and
  the database enforces it with a trigger, so "delete" had to mean one of two very different things —
  gone from view, or gone from disk.
- **Decision:** `/delete <name>` marks a Project deleted and `/undelete <name>` takes the mark off.
  Anyone on the whitelist may run either; there is no owner and no confirmation beyond having to type
  the name in full. A deleted Project vanishes from the `/use` picker, from selection by name, from
  unarchiving, and from every prompt and Export that follows, and every user's current-project pointer
  is cleared so nobody keeps writing into it. Because that clearing changes what the other two see
  without them doing anything, the bot tells them who removed which Project and how to bring it back;
  an author the bot cannot reach is skipped rather than failing the command. Not one row is removed: Messages, Compacts, Summaries and
  Transcripts stay exactly as they were, which is why the mark lives in its own table rather than in the
  `status` column — that column's CHECK constraint would have needed the projects table rebuilt, and a
  rebuild of a table other rows point at is the riskiest possible migration for the cheapest possible
  reason.
- **Consequences:** Deletion is reversible and losing a project to a mistyped command costs one
  `/undelete`. The trade is honest and must be said plainly: nothing is erased. Disk is not freed, and
  a thought written in anger is still on disk after `/delete` — this is a bin, not a shredder. A deleted
  name stays taken, so `/new` with it refuses and points at `/undelete` rather than silently creating a
  second project with the same name. This narrows nothing in `decision:append-only-log`: the trigger
  still refuses every delete, and no code path asks it to.

<!-- @anchor decision:export-git-remote refs:term:export-bundle,term:summary,term:raw-log,term:midden -->
### D-043 — The Export bundle is delivered, never pushed: no repository receives it automatically
- **Context:** The bundle was meant to be an independent, readable copy of a Project outside Midden, and
  the open question was which repository receives it and who commits. Automating the commit means giving
  the bot process a write credential, which is the same thing `decision:backup-destination` already
  declined for backups.
- **Decision:** `/export` writes `log.md` and `summary.md` to disk and delivers both files into the
  chat. Nothing is committed anywhere by the bot. Putting a bundle into a repository is a human act, on
  a human's schedule, with the human's own credential. The deployment therefore holds exactly one
  secret family — the bot token and the model key — and nothing that can write to anyone's repository.
- **Consequences:** The durable off-machine copy of a Project's readable form is whatever Telegram keeps
  of the delivered files, which survives losing the host but is a Derivative and cannot rebuild the
  database. Because the bundle renders byte-identically from unchanged state, a human committing it
  periodically produces a clean diff rather than noise, so the manual path stays workable. This closes
  the last open question in the specification.
