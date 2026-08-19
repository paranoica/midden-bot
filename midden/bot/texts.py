from __future__ import annotations

NO_CURRENT_PROJECT = (
    "Пока не выбран проект — мысль сохранена и никуда не денется.\n"
    "Выбери проект через /use или заведи новый: /new <название>."
)
PENDING_FILED = "Отложенных мыслей записано: {count}."
PROJECT_CREATED = "Проект «{name}» создан и выбран."
PROJECT_EXISTS = "Проект «{name}» уже есть. Переключиться на него: /use."
PROJECT_NAME_REQUIRED = "Нужно название: /new <название>."
PROJECT_SWITCHED = "Текущий проект: «{name}»."
PROJECT_ARCHIVED = "Проект «{name}» в архиве. Ничего не удалено, он просто убран из списка."
NO_PROJECTS = "Проектов пока нет. Заведи первый: /new <название>."
PICK_PROJECT = "Выбери проект:"
CAPTURED = "Записано."
EMPTY_LOG = "В проекте «{name}» пока пусто."
WORKING = "Работаю…"
SUMMARY_AS_FILE = "Саммари по проекту «{name}» — целиком в файле."
UNSUPPORTED_KIND = (
    "Такое я не записываю — только текст и голосовые.\n"
    "Если это подпись к картинке, пришли её текстом."
)
MANUAL_PENDING = (
    "Нужен ответ модели. Промпт №{seq} лежит в {path}\n"
    "Скорми его модели и верни ответ: /paste {seq} <ответ>"
)
MANUAL_PROMPT_FOR_OPERATOR = "Промпт №{seq} ({kind}). Ответ вернуть: /paste {seq} <ответ>"
PASTE_USAGE = "Формат: /paste <номер> <ответ модели>"
PASTE_UNKNOWN = "Промпта №{seq} нет или на него уже ответили."
PASTE_ACCEPTED = "Ответ на промпт №{seq} принят."
PASTE_CANNOT_RERUN = "Ответ сохранён, но повторить исходную команду не вышло: {reason}"
NEXT_PROMPT_WAITING = "Дальше нужен промпт №{seq} — он уже записан."
GAPS_AS_FILE = "Нестыковки по проекту «{name}» — целиком в файле."
DIFF_AS_FILE = "Что изменилось в проекте «{name}» — целиком в файле."
NOT_ENOUGH_VERSIONS = "Нужны хотя бы два саммари, чтобы было что сравнивать. Пока их меньше."
COMPACTING = "Сжимаю накопившиеся недели ({count}), это займёт время…"
