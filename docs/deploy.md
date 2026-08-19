# Deploy

Midden uses long polling, so it needs no public address, no domain and no TLS — only a machine that
stays on and a disk that survives a restart. Three users generate a few thousand rows a year, so the
cheapest tier of anything is oversized.

## What to run it on

- **A small VPS** is the chosen target (`decision:deploy-target`). The lowest tier anywhere is enough:
  256 MB of memory and a gigabyte of disk leaves years of headroom.
- **Oracle Cloud Always Free** works and costs nothing, with two caveats: sign-up is fussy, and idle
  resources may be reclaimed. Acceptable for an idea heap, not for anything you must not lose —
  which is what the backup below is for.
- **Do not** use a free PaaS tier that sleeps idle instances (Railway, Render, Fly free plans). A
  sleeping bot is a dropped long poll. Serverless does not apply at all: it needs webhooks, which are
  out of scope by `decision:local-first-deployment`.

Verify prices before paying — they change, and this file is written from memory.

## Running it

```bash
git clone <repo> && cd midden-bot
cp .env.example .env    # fill in MIDDEN_BOT_TOKEN and MIDDEN_AUTHORS
docker compose up -d --build
docker compose logs -f  # expect "Run polling for bot @..."
```

The container runs as an unprivileged user (`uid 10001`). All state lives in the named volume
`midden-data`, mounted at `/data`: the database, prompt files, fixtures, audio and exports. Nothing
persistent is written into the image.

Update:

```bash
git pull && docker compose up -d --build
```

Migrations run at startup, so an update never needs a manual database step.

## Backups

The raw log is the only thing that cannot be regenerated — every summary, compact and glossary entry
can be rebuilt by running the model over it again. So the backup is small and the schedule can be lazy.

```bash
docker compose exec midden python -c "import sqlite3;s=sqlite3.connect('/data/midden.db');t=sqlite3.connect('/data/backup.db');s.backup(t)"
docker compose cp midden:/data/backup.db ./backups/
```

Or, running outside Docker, `tools/backup.sh [dest]` — it uses SQLite's own `.backup`, which is the
only safe way to copy a live WAL database (a plain `cp` can catch a torn write), keeps 30 days and
also archives the export bundles.

Voice audio is deliberately excluded from the backup: retention is still an open decision
(`decision:audio-retention`).

## What is still undecided

Committing export bundles to a private git repository (`decision:export-git-remote`) is unresolved,
so exports currently live in the volume and are delivered in chat on `/export`.
