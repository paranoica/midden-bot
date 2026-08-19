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

## Updating

Migrations run at startup and are **forward-only** — there is no down-migration. A bad one cannot be
undone, only restored from a copy taken before it ran. So every update backs up first:

```bash
deploy/update.sh          # systemd install
```

It records the current revision, copies the database with SQLite's backup API, pulls, syncs
dependencies, restarts, and waits for `Run polling` in the journal. If the bot does not come up it
rolls the code back automatically and prints the exact command to restore the database — which is
only needed if a migration already ran.

Under Docker the equivalent is:

```bash
tools/backup.sh backups && git pull && docker compose up -d --build && docker compose logs -f
```

Because a schema change is the only irreversible part of an update, glance at
`midden/db/migrations/` before pulling: if nothing new appeared there, the update is trivially safe
and the worst case is restarting the old revision.

## Without Docker (small servers)

On a 512 MB box, building the image on the server can run out of memory, and the Docker daemon
itself costs memory Midden could use. Running it directly is simpler there:

```bash
sudo useradd --system --create-home --home-dir /opt/midden midden
sudo -u midden git clone <repo> /opt/midden
cd /opt/midden && sudo -u midden cp .env.example .env   # fill it in
curl -LsSf https://astral.sh/uv/install.sh | sudo sh -s -- --install-dir /usr/local/bin
sudo -u midden uv sync --locked --no-dev

sudo cp deploy/midden.service /etc/systemd/system/
sudo systemctl enable --now midden
journalctl -u midden -f     # expect "Run polling for bot @..."
```

The unit restarts on failure, drops privileges and confines writes to the data directories. Add swap
first if the box has 512 MB or less — a Python build is the usual thing that runs it out:

```bash
sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

A spinning disk instead of NVMe is fine here: SQLite writes are a few milliseconds slower, and at
three users that is invisible.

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

Voice audio is deliberately excluded from the backup, and there is normally none to exclude: the file
is deleted the moment its transcript is stored (`decision:audio-retention`). Only recordings whose
transcription failed sit on disk, waiting to be retried.

## Backups

A systemd timer takes the snapshot every night (`decision:backup-destination`); install it once:

```bash
install -m 644 deploy/midden-backup.service /etc/systemd/system/
install -m 644 deploy/midden-backup.timer /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now midden-backup.timer
systemctl list-timers midden-backup.timer   # confirm the next run
```

Snapshots land in `backups/` and anything older than thirty days is pruned. They stay **on the host**:
losing the machine loses them too, and pulling a copy elsewhere is a manual act:

```bash
rsync -az -e "ssh -i <key> -o IdentitiesOnly=yes" \
  root@<host>:/opt/midden/backups/ ~/backups/midden/
```

**Restoring.** Stop the bot, put the snapshot where the database lives, start it again:

```bash
systemctl stop midden
cp /opt/midden/backups/midden-<stamp>.db /opt/midden/data/midden.db
chown midden:midden /opt/midden/data/midden.db
systemctl start midden
```

Verify a snapshot before trusting it — this was run against a real one, and it is the check that makes
the procedure tested rather than written:

```bash
sqlite3 <snapshot> 'pragma integrity_check; pragma foreign_key_check;'
sqlite3 <snapshot> 'select count(*) from messages;'   # compare against the live database
sqlite3 <snapshot> 'delete from messages;'            # must fail: the triggers travel with the copy
```

## Speech-to-text

Transcription runs on this host, with no key and no third party (`decision:transcription-provider`).
Set `MIDDEN_TRANSCRIBER=local` and fetch the model **before** starting the bot — a message must never
wait on a 1.6 GB download:

```bash
uv run python -c "
from faster_whisper.utils import download_model
print(download_model('large-v3-turbo', output_dir='models/large-v3-turbo'))
"
```

`large-v3-turbo` resolves to the community conversion `mobiuslabsgmbh/faster-whisper-large-v3-turbo`
on Hugging Face — a third-party repository, not an OpenAI or Systran one. Nothing pins its revision, so
the honest statement is that this trusts that account; fetch it once, keep the directory, and do not
re-download on every deploy. Point `MIDDEN_WHISPER_ROOT` at the directory that holds it. The model is loaded lazily on the first
voice message and then stays resident: expect the process to grow by roughly a gigabyte and to stay
there. On four cores a minute of speech takes some fifteen seconds, which nobody waits for — the
message is already in the raw log before transcription starts.

## What is still undecided

Committing export bundles to a private git repository (`decision:export-git-remote`) is unresolved,
so exports currently live in the volume and are delivered in chat on `/export`.
