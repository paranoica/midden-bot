from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from midden.db.repositories import LinkPreview, Message, Project, Summary
from midden.prompts.render import message_text

NO_SUMMARY = "_Саммари ещё не собирали._"
NO_TERMS = "_Словарь проекта пока пуст._"


@dataclass(frozen=True, slots=True)
class ExportBundle:
    log_path: Path
    summary_path: Path
    log: str
    summary: str


def render_log_document(
    project: Project,
    messages: Sequence[Message],
    transcripts: Mapping[int, str],
    links: Mapping[int, Sequence[LinkPreview]],
    terms: Mapping[str, str],
) -> str:
    lines = [f"# {project.name} — сырой лог", ""]

    lines.append("## Словарь проекта")
    if terms:
        lines.extend(f"- **{term}** — {meaning}" for term, meaning in sorted(terms.items()))
    else:
        lines.append(NO_TERMS)
    lines.append("")

    lines.append("## Записи")
    if not messages:
        lines.append("_Пока пусто._")
    for message in messages:
        lines.append(f"### {message.ts[:10]} · {message.author}")
        lines.append(message_text(message, transcripts))
        for link in links.get(message.id, ()):
            title = link.title or link.url
            lines.append(f"> [{title}]({link.url})")
            if link.excerpt:
                lines.append(f"> {link.excerpt}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_summary_document(project: Project, summary: Summary | None) -> str:
    if summary is None:
        return f"# {project.name} — саммари\n\n{NO_SUMMARY}\n"

    header = [
        f"# {project.name} — саммари",
        "",
        f"_Собрано: {summary.created_at} · модель: {summary.model} · "
        f"по сообщения №{summary.based_on_msg_to}_",
        "",
    ]
    return "\n".join(header) + summary.body.rstrip() + "\n"


def write_bundle(directory: Path, project: Project, log: str, summary: str) -> ExportBundle:
    root = directory.resolve()
    target = (root / project.name).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"project name escapes the export directory: {project.name!r}")

    target.mkdir(parents=True, exist_ok=True)
    log_path = target / "log.md"
    summary_path = target / "summary.md"
    log_path.write_text(log, encoding="utf-8")
    summary_path.write_text(summary, encoding="utf-8")
    return ExportBundle(log_path=log_path, summary_path=summary_path, log=log, summary=summary)
