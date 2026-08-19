# Where Midden came from

> History, not a source of truth. On any conflict, `docs/` wins.

## The originating conversation

Three people, an idea backlog with no shape, and this exchange:

> — короче нужны люди
> — идей миллион
> — Надо агента напилить нам
> — Чтобы идеи ему скидывать, а он их пережёвывал и выдавал структурированную инфу
> — Ты в него чисто как в кучу все сваливаешь

That last line is the whole product brief: **you dump, it digests**. Everything in `docs/` is an
attempt to keep that property while making the output survive a year.

## Where the name came from

A midden is an archaeological refuse heap. What we know about most vanished civilisations comes from
their rubbish piles, not their palaces — the discarded, undignified, accumulated material is what
carries the information. Alternatives considered and dropped: Компост (same metaphor, warmer, but
less specific), Отстойник (accurate about `/sum`, unpleasant to say daily), Гумус (names the output
rather than the process).

## Constraints that shaped the design

- **Three named users, forever.** No registration, no roles, no scaling. A whitelist of Telegram ids
  in the environment is the entire authorisation model.
- **No API key at the start, and no wish to buy one before the thing works.** This produced the
  driver seam and the Manual driver: the parts that take real time to get right — routing, ranges,
  freezing, export — need no model at all, and prompt quality gets tuned against a strong model by
  hand before a key is bought.
- **The repository is public.** Every secret and every real identity lives only in `.env`.
- **The value is contradiction-finding, not retelling.** The group can retell its own idea; nobody
  re-reads three weeks of chat to find where Monday contradicts Thursday.

## Decisions taken during the interview

| Question | Answer |
|----------|--------|
| Group chat or private chats? | Private chats; the current-project pointer is per user |
| When do compacts get written? | Lazily, on the first summary request of a new ISO week — no scheduler |
| Voice in the first milestone? | No; the schema ships ready, the handler comes later |
| Where does it run? | Locally first, with a Dockerfile written up front so relocating is a copy |

## What the spec gate changed

Two rounds of independent fresh-context review rewrote parts of this design before any of it was
built. The findings worth remembering, because they were all invisible from inside:

1. **Voice had no legal write path.** Transcribing before the insert breaks "capture never depends on
   a model"; writing the transcript into the message breaks append-only. Resolved by making the
   transcript a separate derivative row (D-025).
2. **`/undo` was a half-truth after compaction.** A hidden message still lives inside the frozen
   compact, so it would vanish from the log and persist in every document derived from it. Resolved
   by bounding `/undo` to the uncompacted tail (D-026).
3. **The manual round trip could not survive a restart** with a single-shot `complete()`. Resolved by
   re-running the command after `/paste` rather than suspending it (D-027) — which then exposed that
   a re-run assembles a *different* prompt if anyone wrote in the meantime, resolved by pinning the
   input boundary (D-032).
4. **A thought sent before choosing a project was dropped** — in the one path whose failure loses data
   outright. Resolved by holding it as a pending capture (D-028).
5. **Nothing wrote fixtures**, though two tasks read them. Resolved by making recording part of
   accepting an answer (D-033).
