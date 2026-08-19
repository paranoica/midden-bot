# Midden

A Telegram bot for a small fixed group that swallows an unstructured stream of ideas and grinds it
into structured, comparable documents. Named after the archaeological refuse heap — a civilisation is
reconstructed from its rubbish pile, not its palaces.

> Status: in development. Source of truth: `docs/`. Plan: `PLAN.md`. Rules: `AGENTS.md`.

## What it does

- **Swallows anything.** Any message that is not a command is stored verbatim in your current
  project. No prefix, no tagging, no parsing — a capture tax is what kills the habit.
- **Keeps the raw log forever.** Messages are append-only; `/undo` hides a message, nothing deletes
  one. Everything else the bot stores is regenerable from that log.
- **Grinds on demand.** `/sum` produces a nine-section document with the same sections every time, so
  two versions can be laid side by side and read as a diff.
- **Hunts contradictions.** Section 8 quotes both sides of anything that cannot both be true
  ("Monday: on-prem. Thursday: $200/mo."), and section 9 records what was rejected and why — the two
  things nobody reconstructs by re-reading three weeks of chat.
- **Survives a year.** Weekly compacts are frozen once written, so history is never quietly rewritten;
  `/export` renders plain Markdown that outlives the database and the host.

## Getting started

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # install dependencies
cp .env.example .env         # then fill in the bot token and the author roster
uv run python -m midden      # start the bot (long polling)
```

Run the test suite with `uv run pytest -q`, and regenerate the synthetic test corpus with
`uv run python tools/gen_corpus.py`.

`MIDDEN_LLM_DRIVER=fake` needs no API key and is enough to exercise capture, projects, ranges,
freezing and export. `manual` puts a human in the model's place: the bot writes the assembled prompt
to `prompts/out_NNN.txt` and you feed a real model's answer back with `/paste NNN`.

## Commands

| Command | Purpose |
|---------|---------|
| *(any plain message)* | captured into your current project, verbatim |
| `/new <name>` | create a project and switch to it |
| `/use` | pick your current project from a list |
| `/sum` | full nine-section summary |
| `/gaps` | contradictions and holes only |
| `/diff` | what changed since the previous summary |
| `/q` · `/team` · `/pitch` | open questions · roles needed · pitch-shaped condensation |
| `/log <n>` · `/find <word>` · `/undo` | read and correct the raw log |
| `/archive` · `/unarchive <name>` | hide a dead end from the picker, or bring it back |
| `/export` | Markdown bundle of the log and the latest summary |
| `/paste <n>` | supply a model response when running the manual driver |

## How this project is organised

- `docs/` — decisions, architecture, glossary, open questions (the spec; source of truth).
- `PLAN.md` — the task plan (generated; change task state via the backlog tool, not by hand).
- `AGENTS.md` / `CLAUDE.md` — the rules every coding session follows.
