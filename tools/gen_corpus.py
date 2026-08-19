#!/usr/bin/env python3
"""Generate a deterministic three-month idea log with planted defects and a manifest."""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

AUTHORS = ("alpha", "beta", "gamma")
START = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)
DEFAULT_TOTAL = 300
DEFAULT_SEED = 20260819


@dataclass(frozen=True, slots=True)
class Entry:
    author: str
    text: str
    day: int
    tag: str = ""


@dataclass(frozen=True, slots=True)
class PlantedContradiction:
    key: str
    left_tag: str
    right_tag: str
    about: str
    left_marker: str
    right_marker: str


@dataclass(frozen=True, slots=True)
class PlantedDiscard:
    key: str
    tag: str
    option: str
    reason: str
    marker: str


STORY: tuple[Entry, ...] = (
    Entry("alpha", "нужен сервис, который сам собирает отчёт по складу из фоток полок", 0),
    Entry("beta", "кому это продавать вообще", 0),
    Entry("alpha", "мелкой рознице, у них учёт в тетрадке", 1),
    Entry("gamma", "у меня знакомый держит три точки, спрошу у него", 1),
    Entry("alpha", "крутим всё на своём железе, у меня стоит сервер дома", 3, "infra-onprem"),
    Entry("beta", "звучит разумно, данные клиентов никуда не уходят", 3),
    Entry("gamma", "распознавание берём готовое, обучать своё это полгода", 5, "cv-vendor"),
    Entry("alpha", "согласен, обучать своё сейчас не потянем", 5),
    Entry(
        "beta",
        "отбрасываем идею мобильного приложения на старте, только телега",
        8,
        "discard-mobile",
    ),
    Entry("alpha", "да, телега покрывает всё что нужно на первом этапе", 8),
    Entry("gamma", "знакомый говорит что готов платить 3 тысячи в месяц за точку", 11),
    Entry("beta", "то есть три точки это 9 тысяч, негусто но старт", 11),
    Entry("alpha", "нужен человек который умеет в компьютерное зрение", 14, "need-cv"),
    Entry("beta", "и продажник, мы втроём продавать не умеем", 14, "need-sales"),
    Entry("gamma", "давайте посчитаем сколько стоит инфраструктура в месяц", 17),
    Entry("beta", "бюджет закладываем 200 баксов в месяц на облако", 18, "infra-cloud"),
    Entry("alpha", "по деньгам сходится", 18),
    Entry("gamma", "решили: запускаемся на облаке, дома держать не будем", 19, "infra-cloud-2"),
    Entry(
        "beta",
        "отказались от идеи брать процент с оборота, слишком сложно считать",
        22,
        "discard-revenue-share",
    ),
    Entry("alpha", "да, только подписка за точку", 22),
    Entry("gamma", "подписка 3 тысячи за точку, как знакомый и говорил", 25, "price-3k"),
    Entry("beta", "надо бы сделать бесплатный тариф чтобы затащить", 28),
    Entry("alpha", "бесплатный тариф убьёт экономику, у нас каждый снимок стоит денег", 28),
    Entry("gamma", "ладно, без бесплатного, но первый месяц со скидкой", 29),
    Entry("beta", "у нас же нет никого кто умеет в продажи, это дыра", 33, "need-sales-2"),
    Entry(
        "alpha", "распознавание всё-таки будем обучать сами, вендор слишком дорогой", 38, "cv-own"
    ),
    Entry("gamma", "а мы же решали что не потянем", 38),
    Entry("alpha", "потянем если возьмём человека", 39),
    Entry("beta", "цену поднимаем до 5 тысяч за точку, иначе не выживем", 45, "price-5k"),
    Entry("gamma", "знакомый на 5 тысяч не подпишется", 45),
    Entry("alpha", "значит ищем клиентов покрупнее", 46),
    Entry("beta", "может всё-таки мобильное приложение, из телеги фотки грузить неудобно", 52),
    Entry("gamma", "мы это уже отбрасывали", 52),
    Entry("alpha", "нужен ещё бэкендер, я один не вывезу", 58, "need-backend"),
    Entry("gamma", "итого не хватает: зрение, продажи, бэкенд", 58),
    Entry("beta", "и никто из нас не занимается юридической частью", 63),
    Entry(
        "alpha",
        "давайте зафиксируем что данные храним на своём железе, клиенты про это спрашивают",
        70,
        "infra-onprem-2",
    ),
    Entry("gamma", "мы же в облаке, у нас 200 баксов заложено", 70),
    Entry("beta", "надо решить окончательно, а то каждый месяц по кругу", 71),
    Entry("alpha", "первый клиент подписался, платит 5 тысяч", 78),
    Entry("gamma", "это тот же знакомый или новый", 78),
    Entry("beta", "новый, знакомый отвалился по цене", 79),
    Entry("alpha", "нужен человек на поддержку, клиенты пишут в любое время", 84, "need-support"),
)

CONTRADICTIONS: tuple[PlantedContradiction, ...] = (
    PlantedContradiction(
        "infra",
        "infra-onprem",
        "infra-cloud",
        "own hardware versus a cloud budget",
        "своём железе",
        "200 баксов",
    ),
    PlantedContradiction(
        "infra-again",
        "infra-cloud-2",
        "infra-onprem-2",
        "cloud settled, then own hardware again",
        "запускаемся на облаке",
        "храним на своём железе",
    ),
    PlantedContradiction(
        "cv",
        "cv-vendor",
        "cv-own",
        "buy recognition versus train it",
        "берём готовое",
        "будем обучать сами",
    ),
    PlantedContradiction(
        "price",
        "price-3k",
        "price-5k",
        "three thousand versus five thousand per outlet",
        "3 тысячи за точку",
        "5 тысяч за точку",
    ),
)

DISCARDS: tuple[PlantedDiscard, ...] = (
    PlantedDiscard(
        "mobile",
        "discard-mobile",
        "a mobile app at launch",
        "telegram covers the first stage",
        "мобильного приложения",
    ),
    PlantedDiscard(
        "revenue-share",
        "discard-revenue-share",
        "taking a cut of turnover",
        "too hard to account for",
        "процент с оборота",
    ),
)

NEEDS = ("need-cv", "need-sales", "need-sales-2", "need-backend", "need-support")

NOISE = (
    "кто-нибудь смотрел вчера матч",
    "обед в час?",
    "я в отпуске неделю, не теряйте",
    "интернет лёг, пишу с телефона",
    "напомните пароль от тестового стенда",
    "поставил чайник",
    "у меня сегодня созвон весь день",
    "кстати видел похожий сервис, но у них только для аптек",
    "прочитал статью про распознавание, ничего нового",
    "давайте не в пятницу",
    "нашёл смешной мем про стартапы",
    "болею, буду завтра",
)

ABANDONED = (
    "а что если добавить весы и считать по весу",
    "можно ещё дроны запустить по складу",
    "надо бы сделать интеграцию с 1С",
    "давайте потом обсудим партнёрку с поставщиками",
)


def build(total: int, seed: int) -> tuple[list[dict[str, str]], dict[str, object]]:
    rng = random.Random(seed)
    entries: list[tuple[Entry, datetime]] = []

    for entry in STORY:
        stamp = START + timedelta(days=entry.day, minutes=rng.randrange(0, 600))
        entries.append((entry, stamp))

    filler = total - len(STORY)
    for index in range(filler):
        day = rng.randrange(0, 90)
        author = AUTHORS[rng.randrange(len(AUTHORS))]
        pool = ABANDONED if index % 9 == 0 else NOISE
        text = pool[rng.randrange(len(pool))]
        stamp = START + timedelta(days=day, minutes=rng.randrange(0, 600))
        entries.append((Entry(author, text, day), stamp))

    entries.sort(key=lambda pair: (pair[1], pair[0].text))

    messages: list[dict[str, str]] = []
    position_of: dict[str, int] = {}
    for number, (entry, stamp) in enumerate(entries, start=1):
        messages.append(
            {"author": entry.author, "text": entry.text, "ts": stamp.isoformat(timespec="seconds")}
        )
        if entry.tag:
            position_of[entry.tag] = number

    manifest: dict[str, object] = {
        "seed": seed,
        "total": len(messages),
        "authors": list(AUTHORS),
        "contradictions": [
            {
                **asdict(planted),
                "left_position": position_of[planted.left_tag],
                "right_position": position_of[planted.right_tag],
            }
            for planted in CONTRADICTIONS
        ],
        "discarded": [
            {**asdict(planted), "position": position_of[planted.tag]} for planted in DISCARDS
        ],
        "missing_roles": [position_of[tag] for tag in NEEDS],
    }
    return messages, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("tests/fixtures/corpus"))
    parser.add_argument("--total", type=int, default=DEFAULT_TOTAL)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    arguments = parser.parse_args()

    messages, manifest = build(arguments.total, arguments.seed)
    arguments.out.mkdir(parents=True, exist_ok=True)
    (arguments.out / "corpus.json").write_text(
        json.dumps(messages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (arguments.out / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(messages)} messages and {len(CONTRADICTIONS)} contradictions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
