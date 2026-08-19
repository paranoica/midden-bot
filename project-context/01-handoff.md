# Handoff — state at the end of the first build

> History, not a source of truth. Current task state lives in `genesis.tasks.json` / `PLAN.md`.

## What is built and verified

Sprints S1–S4 are done: capture, projects, the whitelist, the driver seam with the Fake, Manual and
Replay drivers, prompts, `/sum`, lazy ISO-week compaction with frozen compacts, `/gaps`, `/diff`,
`/export`, `/log`, `/find`, `/undo`, `/q`, `/team`, `/pitch`, project-term extraction, and link
enrichment. The whole surface is exercised against a generated three-month, 300-message corpus with
planted contradictions.

## What is deliberately not built

S5 — the real provider driver, voice transcription, and deployment — rests on five decisions that
only the owners can make. They are recorded in `docs/open-questions.md` and wired into the
`spec_refs` of T027, T028 and T029, so the gate reports those tasks as not execution-ready rather
than letting someone guess.

## No design handoff

Midden has no visual web surface, so no `design-brief` was produced and design-creator was not
involved. The only interface is Telegram text.
