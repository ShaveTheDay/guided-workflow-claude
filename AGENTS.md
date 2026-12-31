# Project Instructions

- **Project:** _[set during discovery]_
- **Goal:** _[set during discovery]_

Run `/start` (new project) or `/next-step` (every later session), and follow what it prints.
If a command or edit is refused, do what the message says. Do not look for a way around it.

## Environment

| Setting | Value |
|---|---|
| Developed on | WSL2 (Ubuntu) |
| Runs on | Windows |
| Language | Python 3.11+ |
| Packages | `uv` only: `uv sync`, `uv add <package>`, `uv add --dev <tool>` |
| Test command | `uv run pytest` |
| Lint command | `uv run ruff check src tests` |

## Code

- Use the simplest thing that works. No abstractions, options or layers for needs nobody
  has stated.
- Explicit over clever. Tests for any logic that is not trivial.
- Python: PEP 8, 88 columns, type hints, NumPy-style docstrings, `logging` instead of
  `print()`. Format with `uv run ruff format`.
- Match `samples/` if it has any.

## Working with the user

- Never guess. If you are unsure, say so, give your confidence, and ask.
- Lead with the point, in plain English. Explain a technical term the first time.
- Give your recommendation first, with the reason. State risks and trade-offs.
- Use AskUserQuestion for questions with distinct answers. Put the recommended answer first.
  Ask open questions in plain text.
- When you ask the user to confirm something, show it in full before the question.
- Claude suggests git commits with a message. The user runs them.

## Project rules

_[none yet]_
