#!/usr/bin/env python3
"""Fail when a commit message breaks the project's one-line conventional form."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys

SUBJECT_PATTERN = re.compile(r"^[a-z]+(\([a-z0-9._/-]+\))?: [^\s].*$")
FORBIDDEN_TRAILERS = ("co-authored-by:", "signed-off-by:", "generated with")
SEPARATOR = "\x1e"


def commit_messages(revision_range: str) -> list[tuple[str, str]]:
    output = subprocess.run(
        ["git", "log", "--format=%H%x1f%B%x1e", revision_range],
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    commits: list[tuple[str, str]] = []
    for block in output.split(SEPARATOR):
        entry = block.strip("\n")
        if not entry:
            continue
        sha, _, message = entry.partition("\x1f")
        commits.append((sha[:8], message))
    return commits


def problems_in(sha: str, message: str) -> list[str]:
    lines = [line for line in message.splitlines() if line.strip()]
    if not lines:
        return [f"{sha}: empty commit message"]

    found: list[str] = []
    subject = lines[0]
    if not SUBJECT_PATTERN.match(subject):
        found.append(f"{sha}: subject must be 'action(scope): description' — got {subject!r}")
    if len(lines) > 1:
        found.append(f"{sha}: commit must be a single line, found {len(lines)} non-empty lines")
    lowered = message.lower()
    for trailer in FORBIDDEN_TRAILERS:
        if trailer in lowered:
            found.append(f"{sha}: message must not contain {trailer!r}")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("range", nargs="?", default="HEAD~1..HEAD")
    arguments = parser.parse_args()

    problems: list[str] = []
    for sha, message in commit_messages(arguments.range):
        problems.extend(problems_in(sha, message))

    if not problems:
        return 0

    for problem in problems:
        print(problem, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
