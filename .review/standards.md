# Accepted conventions — Midden

Repo conventions confirmed during review. A change that violates one of these is itself a finding;
a reviewer flagging one of these as a defect is producing noise.

- **Russian user-facing strings live in `midden/bot/texts.py`.** Project rule (`AGENTS.md`), not a
  finding. Identifiers, logs, exception messages and commits stay English.
- **No explanatory comments in Python.** Deliberate (`decision:python-toolchain`). "Missing
  comments/docstrings" is not a finding here.
- **`f`-string in `midden/db/migrate.py:61`** interpolates a migration version that already passed
  `int()` in `_version_of`. Not SQL injection — the value cannot be non-numeric.
- **Every model call goes through `midden/llm/`.** Enforced mechanically by
  `tests/test_llm_drivers.py::test_no_module_outside_midden_llm_imports_a_provider_sdk`, which walks
  the AST of every module.
- **`ManualPending` is control flow, not an error.** It deliberately lacks an `Error` suffix
  (ruff `N818` suppressed per-file). Every model-calling handler catches it.
- **Append-only is enforced by database triggers**, not by convention — see
  `001_initial.sql` (`messages_forbid_delete`, `messages_forbid_rewrite`, `compacts_forbid_update`).
  Code that appears to "trust" this is relying on a real mechanism.
- **`Any` is allowed only in `midden/bot/*`**, at the aiogram boundary (mypy override in
  `pyproject.toml`). Elsewhere strict typing holds.
- **Search filters in Python, not SQL** (`repositories.py:344`): SQLite's `lower()` is ASCII-only and
  would silently fail on Cyrillic. The Python `casefold()` pass is the correct call, not an oversight.
