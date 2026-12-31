"""Read and write the workflow's files: state, step plans and session data."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

OPEN = ("planned", "in-progress", "implemented")
CLOSED = ("completed", "rolled-back")
STATUSES = OPEN + CLOSED
APPROVED = re.compile(r"^## Approved Plan[ \t]*$", re.MULTILINE)
STATUS_ROW = re.compile(r"^(\|\s*Status\s*\|\s*)`?([a-z-]+)`?", re.MULTILINE)
CAPTURED = "captured from the approval"
COPIED = "copied by the model"


class StateError(Exception):
    """The state file is missing, damaged or disagrees with the plans."""


def now() -> str:
    """Return the local time as ``YYYY-MM-DD HH:MM:SS``."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def write_text(path: Path, text: str) -> None:
    """Replace a file in one move, so a crash never leaves half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(tmp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
    os.replace(tmp, path)


# ----- Step plan text -----


def plan_status(text: str) -> str | None:
    """Return the status in a plan's Meta table."""
    m = STATUS_ROW.search(text)
    return m.group(2) if m else None


def split_plan(text: str) -> tuple[list[tuple[str, str]], str]:
    """Return a plan's ``##`` sections and its Approved Plan tail."""
    m = APPROVED.search(text)
    head, tail = (text[: m.start()], text[m.start() :]) if m else (text, "")
    sections: list[tuple[str, str]] = [("", "")]
    fence = ""
    for line in head.splitlines(keepends=True):
        mark = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if mark and not fence:
            fence = mark.group(1)
        elif mark and mark.group(1).startswith(fence) and line.strip() == mark.group(1):
            fence = ""
        if line.startswith("## ") and not fence:
            sections.append((line[3:].strip(), ""))
        name, body = sections[-1]
        sections[-1] = (name, body + line)
    return sections, tail


def section(text: str, name: str) -> str:
    """Return the body of a ``##`` section whose heading starts with ``name``."""
    for heading, body in split_plan(text)[0]:
        if heading.startswith(name):
            return body.partition("\n")[2]
    return ""


def subsection(body: str, name: str) -> str:
    """Return the body of a ``###`` section inside ``body``."""
    m = re.search(
        rf"^### {re.escape(name)}[^\n]*\n(.*?)(?=^### |\Z)", body, re.M | re.S
    )
    return m.group(1) if m else ""


def is_blank(body: str) -> bool:
    """Return True if only headings, labels and placeholders are present."""
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"_\[.*?\]_", "", body, flags=re.S)
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(
                not c or re.fullmatch(r":?-+:?", c) or c.startswith("_e.g.")
                for c in cells
            ):
                continue
            if cells[0] in ("File", "#"):
                continue
            return False
        s = re.sub(r"^[-*]\s*(\[.\])?\s*", "", s) if not s.startswith("**") else s
        if s and not re.fullmatch(r"#+ .*|\*\*[^*]+\*\*:?|-+|_e\.g\..*", s):
            return False
    return True


def demote(text: str) -> str:
    """Move every heading down two levels, leaving code fences alone."""
    out, fence = [], ""
    for line in text.strip().splitlines():
        mark = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if mark and not fence:
            fence = mark.group(1)
        elif mark and mark.group(1).startswith(fence) and line.strip() == mark.group(1):
            fence = ""
        elif not fence and (m := re.match(r"^(#{1,6})(\s.*)$", line)):
            line = "#" * min(len(m.group(1)) + 2, 6) + m.group(2)
        out.append(line)
    if fence:
        out.append(fence)
    return "\n".join(out) + "\n"


def add_to_section(text: str, name: str, addition: str, intro: str = "") -> str:
    """Append to a section before Approved Plan, creating it if needed."""
    sections, tail = split_plan(text)
    for i, (heading, body) in enumerate(sections):
        if heading == name:
            sections[i] = (heading, body.rstrip() + "\n" + addition.rstrip() + "\n\n")
            break
    else:
        sections.append((name, f"## {name}\n\n{intro}{addition.rstrip()}\n\n"))
    return "".join(b for _, b in sections) + tail


def set_status(text: str, status: str, note: str = "") -> str:
    """Change the Meta status and add a dated line to the Status Log."""
    old = plan_status(text)
    text = STATUS_ROW.sub(lambda m: f"{m.group(1)}`{status}`", text, count=1)
    text = re.sub(
        r"^(\|\s*Last updated\s*\|)[^|\n]*\|",
        lambda m: f"{m.group(1)} {now()} |",
        text,
        count=1,
        flags=re.M,
    )
    row = f"| {now()} | `{old}` → `{status}` | {note} |"
    return add_to_section(
        text, "Status Log", row, "| When | Change | Note |\n|---|---|---|\n"
    )


def listed_files(text: str) -> list[str]:
    """Return the paths in the Code Plan's file table."""
    table = subsection(section(text, "Code Plan"), "Files to Create / Modify")
    found = []
    for line in table.splitlines():
        if not line.strip().startswith("|"):
            continue
        cell = line.strip().strip("|").split("|")[0].strip()
        if cell.startswith("_e.g.") or cell == "File" or re.fullmatch(r":?-+:?", cell):
            continue
        for path in re.findall(r"`([^`]+)`", cell) or [cell]:
            path = path.strip().removeprefix("./")
            if (
                path.strip("*./")
                and not path.startswith(("/", "~"))
                and ".." not in path
            ):
                found.append(path)
    return found


# ----- Project -----


class Project:
    """The files of one step-based project."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.plans = self.root / "plans"
        self.state_file = self.plans / "state.json"
        self.run = self.root / ".workflow" / "run"

    def read(self, rel: str) -> str | None:
        """Return a project file's text, or None."""
        try:
            return (self.root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    # State

    def state(self) -> dict:
        """Return the project state, checked against the plan files."""
        if not self.state_file.is_file():
            if (self.plans / "CURRENT_PLAN").is_file():
                raise StateError(
                    "plans/state.json is missing and this looks like a "
                    "version 22 project. Run: python3 .workflow/wf.py migrate"
                )
            raise StateError(
                "plans/state.json is missing. Ask the user to restore it "
                "from git: git checkout -- plans/state.json"
            )
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            steps, active = data["steps"], data["active"]
            ok = (
                isinstance(data["onboarded"], bool)
                and isinstance(steps, dict)
                and all(s in STATUSES for s in steps.values())
                and (active in steps if data["onboarded"] else active is None)
            )
        except (ValueError, KeyError, TypeError, OSError):
            ok = False
        if not ok:
            raise StateError(
                "plans/state.json is damaged. Ask the user to restore it "
                "from git: git checkout -- plans/state.json"
            )
        if active:
            text = self.read(f"plans/{active}")
            if text is None:
                raise StateError(
                    f"plans/state.json names {active}, which is missing. Ask "
                    "the user to restore that file from git."
                )
            if plan_status(text) != steps[active]:
                raise StateError(
                    f"plans/state.json says {active} is {steps[active]}, but the "
                    f"file says {plan_status(text)}. Ask the user which is right; "
                    "they correct the other one by hand."
                )
        return data

    def save_state(self, data: dict) -> None:
        """Write the state file."""
        write_text(
            self.state_file, json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        )

    def active(self) -> tuple[str | None, str | None]:
        """Return the active plan's filename and status."""
        data = self.state()
        name = data["active"]
        return name, data["steps"].get(name) if name else None

    # Uncommitted session data

    def load_run(self, name: str) -> dict:
        """Return a run file's content, or an empty dict."""
        try:
            data = json.loads((self.run / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def save_run(self, name: str, data: dict) -> None:
        """Write a run file."""
        write_text(self.run / name, json.dumps(data, indent=2, ensure_ascii=False))

    def clear_run(self, *names: str) -> None:
        """Delete run files."""
        for name in names:
            (self.run / name).unlink(missing_ok=True)

    def classify(self) -> str:
        """Return the kind of session the current state calls for."""
        data = self.state()
        if not data["onboarded"]:
            return "onboarding"
        return "planning" if data["steps"][data["active"]] in CLOSED else "implementing"

    def set_session(self, session_id: str, kind: str) -> None:
        """Record what a session is for, and the plan it is bound to."""
        data = dict(list(self.load_run("sessions.json").items())[-30:])
        data.pop(session_id, None)
        data[session_id] = {"kind": kind, "plan": self.active()[0], "since": now()}
        self.save_run("sessions.json", data)

    def session_kind(self, session_id: str | None) -> str:
        """Return ``onboarding``, ``planning`` or ``implementing``.

        A building session becomes a planning session once its step is
        finished or another plan becomes active.
        """
        entry = self.load_run("sessions.json").get(session_id or "")
        if not entry:
            return self.classify()
        kind = entry["kind"]
        plan, status = self.active()
        if kind == "onboarding":
            return "planning" if self.state()["onboarded"] else kind
        if kind == "implementing" and (plan != entry["plan"] or status in CLOSED):
            return "planning"
        return kind

    def start_session(self, session_id: str, source: str) -> str:
        """Record a session when it starts, resumes, forks or is compacted."""
        known = self.load_run("sessions.json").get(session_id)
        if source in ("resume", "compact") and known:
            return self.session_kind(session_id)
        kind = self.classify()
        if source == "fork" and self.active()[1] == "planned":
            kind = "planning"
        if source == "startup":  # tidy up after earlier sessions
            self.clear_run(
                "pending-plan.json", *(p.name for p in self.run.glob("snapshot-*"))
            )
        self.set_session(session_id, kind)
        return kind

    # Code fingerprint

    def fingerprint(self) -> str:
        """Return a hash of the project's code, to detect later changes."""
        not_code = {"plans", "docs", "baseline", ".claude", ".workflow"}
        caches = {
            ".git",
            ".venv",
            "venv",
            "node_modules",
            "__pycache__",
            ".pytest_cache",
            ".ruff_cache",
            ".mypy_cache",
        }
        try:
            out = subprocess.run(
                ["git", "ls-files", "-co", "--exclude-standard", "-z"],
                cwd=self.root,
                capture_output=True,
                timeout=30,
                check=True,
            ).stdout
            names = {os.fsdecode(n) for n in out.split(b"\0") if n}
        except (OSError, subprocess.SubprocessError):
            names = set()
            for folder, subfolders, files in os.walk(self.root):
                subfolders[:] = [s for s in subfolders if s not in caches]
                names |= {
                    os.path.relpath(os.path.join(folder, f), self.root) for f in files
                }
        total = hashlib.sha256()
        for name in sorted(names):
            folders = Path(name).parts[:-1]
            if (folders and folders[0] in not_code) or set(folders) & caches:
                continue
            total.update(
                f"{name}\0{file_hash(self.root / name)}\0".encode("utf-8", "replace")
            )
        return total.hexdigest()


def file_hash(path: Path) -> str:
    """Return a hash of a file's content, or of its size and date if large."""
    try:
        info = path.stat()
        if info.st_size > 5_000_000:
            return f"{info.st_size}:{info.st_mtime_ns}"
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return "missing"
