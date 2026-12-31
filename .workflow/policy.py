"""Every rule of the workflow: which edits, commands and changes are allowed.

The functions here take plain values and return a :class:`Decision`. They
know nothing about the harness, so another harness can reuse them.
"""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import shell
import store
from shell import Command
from store import Project, StateError

WF = "python3 .workflow/wf.py"
STOP_PLANNING = (
    "This session plans; it does not build. Tell the user to run /clear, "
    "then /next-step."
)


@dataclass
class Decision:
    """``deny``, ``ask``, ``allow`` or ``none`` (no opinion), with a reason."""

    action: str
    reason: str = ""


NONE = Decision("none")


# ----- Protected paths -----

# Never changed by Claude, by any route.
LOCKED = (
    ".claude/hooks",
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".claude/session-state.json",
    ".workflow",
    "plans/state.json",
)
# Changed with the edit tools only, where the plan rules are checked.
NO_SHELL = LOCKED + ("plans",)
FRAGMENT = re.compile(
    r"(?:^|[\s'\"/=(,:])(?:plans/|plans\b(?=['\"])|\.workflow\b|\.claude/hooks\b"
    r"|\.claude/settings|\.claude/session-state)",
    re.IGNORECASE,
)
BASELINE_FRAGMENT = re.compile(
    r"(?:^|[\s'\"/=(,:])baseline(?:/|\b(?=['\"]))", re.IGNORECASE
)
LOCKED_NAMES = {
    "state.json",
    "settings.json",
    "settings.local.json",
    "wf.py",
    "policy.py",
    "store.py",
    "shell.py",
}


def relative(root: Path, raw: str) -> str | None:
    """Return ``raw`` relative to the project, or None if it is outside."""
    path = os.path.realpath(os.path.join(root, os.path.expanduser(raw)))
    base = os.path.realpath(root)
    if path.casefold() == base.casefold():
        return "."
    if not path.casefold().startswith(base.casefold() + os.sep):
        return None
    return PurePosixPath(path[len(base) + 1 :]).as_posix()


def under(rel: str, roots: tuple[str, ...]) -> str | None:
    """Return the root that contains ``rel``, ignoring letter case."""
    low = rel.casefold()
    return next((r for r in roots if low == r or low.startswith(r + "/")), None)


# ----- Edit tools -----

LOCKED_SECTIONS = ("", "Meta", "Status Log", "Reviews")
BUILD_SECTIONS = ("Code Plan", "Session State", "Blockers & Unknowns")


def edited_text(old: str, tool: str, args: dict) -> str | None:
    """Return the file's text after the edit, or None if it cannot be worked out."""
    if tool == "Write":
        return args.get("content", "")
    text = old
    for edit in args.get("edits") or [args]:
        before, after = edit.get("old_string") or "", edit.get("new_string") or ""
        if not before or before not in text:
            return None
        text = text.replace(before, after, -1 if edit.get("replace_all") else 1)
    return text


def decide_edit(
    project: Project,
    tool: str,
    args: dict,
    session_id: str | None = None,
    plan_mode: bool = False,
) -> Decision:
    """Decide whether an edit tool call may go ahead."""
    raw = args.get("file_path") or args.get("notebook_path")
    if not raw:
        return Decision("deny", "The file path is missing. Name the file to edit.")
    rel = relative(project.root, raw)
    if rel is None:
        return NONE  # outside the project: the harness's own rules apply

    if under(rel, LOCKED):
        hint = (
            f"Use `{WF}` to change state."
            if rel.casefold() == "plans/state.json"
            else "Suggest the change to the user instead."
        )
        return Decision(
            "deny",
            f"{rel} belongs to the workflow and is maintained by the user. {hint}",
        )
    try:
        kind = project.session_kind(session_id)
        plan, status = project.active()
        steps = project.state()["steps"]
    except StateError as e:
        return Decision("deny", f"The project state cannot be read. {e}")
    onboarded = kind != "onboarding"

    if (
        under(rel, ("baseline",))
        and not rel.casefold().endswith("readme.md")
        and onboarded
    ):
        return Decision(
            "deny",
            f"{rel}: baseline/ is a read-only snapshot. Change a copy in src/ instead.",
        )

    name = rel.partition("/")[2] if under(rel, ("plans",)) else ""
    if re.fullmatch(r"step-.*\.md", name, re.IGNORECASE):
        if name not in steps:
            return Decision(
                "deny",
                f"Step plans are created by the script. Get the plan "
                f'approved in plan mode, then run: {WF} record "<title>"',
            )
        decision = decide_plan_edit(
            project, tool, args, name, steps[name], kind, is_active=name == plan
        )
    elif under(rel, ("plans",)):
        decision = Decision("ask", f"{rel} is a project record.")
        if tool == "Write" and onboarded and project.read(rel) is not None:
            decision = Decision(
                "deny",
                f"{rel} is a record and is never overwritten. Use "
                "Edit to change one part.",
            )
    elif kind == "planning":
        if rel != "AGENTS.md":
            return Decision("deny", f"{rel} was not changed. {STOP_PLANNING}")
        decision = Decision("ask", "AGENTS.md holds instructions for every session.")
    elif kind == "onboarding":
        decision = Decision("ask", f"{rel} is written during onboarding.")
    elif status == "planned":
        return Decision("deny", f"The step has not been started. Run: {WF} start")
    elif status == "implemented":
        decision = Decision(
            "ask",
            f"{rel} would change after the step was marked "
            "implemented. The review must then be run again.",
        )
    else:
        files = store.listed_files(project.read(f"plans/{plan}") or "")
        if in_code_plan(rel, files):
            decision = Decision("allow", "Listed in the approved Code Plan.")
        else:
            decision = Decision("ask", f"{rel} is not in the Code Plan of {plan}.")
    if plan_mode and decision.action != "deny":
        return NONE  # plan mode has its own rules
    return decision


def decide_plan_edit(
    project: Project,
    tool: str,
    args: dict,
    name: str,
    status: str,
    kind: str,
    is_active: bool,
) -> Decision:
    """Decide an edit to a step plan by comparing its text before and after."""
    if status in store.CLOSED:
        return Decision(
            "deny",
            f"{name} is {status} and cannot change. Record new work in a new step.",
        )
    if not is_active:
        return Decision("deny", f"{name} is not the active plan.")
    old = project.read(f"plans/{name}") or ""
    if tool == "Write":
        return Decision(
            "deny",
            f"{name} is a record and is never overwritten. Use Edit to "
            "change one section.",
        )
    new = edited_text(old, tool, args)
    if new is None:
        return Decision(
            "deny",
            f"The text to replace was not found in {name}. Read the "
            "file again and copy the text exactly.",
        )

    old_sections, old_tail = store.split_plan(old)
    new_sections, new_tail = store.split_plan(new)
    if new_tail != old_tail:
        return Decision(
            "deny",
            "The Approved Plan section only changes through the script. "
            f"Get the change approved in plan mode, then run: {WF} revise",
        )

    def pick(
        sections: list[tuple[str, str]], names: tuple[str, ...]
    ) -> list[tuple[str, str]]:
        return [
            (h, b)
            for h, b in sections
            if any(h == n or (n and h.startswith(n + " (")) for n in names)
        ]

    if pick(old_sections, LOCKED_SECTIONS) != pick(new_sections, LOCKED_SECTIONS):
        return Decision(
            "deny",
            "The script writes the status, dates and reviews. Run "
            f"`{WF} status` to see the next command.",
        )
    if kind == "implementing":
        if status != "planned":
            kept = [
                s for s in old_sections if s not in pick(old_sections, BUILD_SECTIONS)
            ]
            after = [
                s for s in new_sections if s not in pick(new_sections, BUILD_SECTIONS)
            ]
            if [h for h, _ in old_sections] != [
                h for h, _ in new_sections
            ] or kept != after:
                return Decision(
                    "deny",
                    "While building, only Code Plan, Session State and "
                    "Blockers & Unknowns can change. To change the plan itself, "
                    f"return to plan mode, then run: {WF} revise",
                )
        added = set(store.listed_files(new)) - set(store.listed_files(old))
        if added:
            return Decision(
                "ask",
                "This adds files to the Code Plan, which are then edited "
                f"without asking: {', '.join(sorted(added))}",
            )
    return Decision("allow", "Record keeping in the active step plan.")


def in_code_plan(rel: str, files: list[str]) -> bool:
    """Return True if a file is listed, or is a test for a listed file."""
    stem = PurePosixPath(rel).name.split(".")[0]
    for item in files:
        if rel == item or (item.endswith("/") and rel.startswith(item)):
            return True
        if any(c in item for c in "*?") and fnmatch.fnmatchcase(rel, item):
            return True
        target = PurePosixPath(item).name.split(".")[0]
        if target and (
            stem in (f"test_{target}", f"{target}_test")
            or re.fullmatch(
                rf"{re.escape(target)}\.(test|spec)\.\w+", PurePosixPath(rel).name
            )
        ):
            return True
    return False


# ----- Shell commands -----

GIT_READ = {
    "status",
    "log",
    "diff",
    "show",
    "blame",
    "annotate",
    "grep",
    "ls-files",
    "ls-tree",
    "ls-remote",
    "rev-parse",
    "rev-list",
    "describe",
    "shortlog",
    "cat-file",
    "merge-base",
    "name-rev",
    "for-each-ref",
    "show-ref",
    "show-branch",
    "var",
    "version",
    "help",
    "check-ignore",
    "check-attr",
    "count-objects",
    "diff-tree",
    "diff-index",
    "diff-files",
    "whatchanged",
    "range-diff",
    "cherry",
    "verify-commit",
    "verify-tag",
}
GIT_VALUES = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--exec-path",
    "--config-env",
    "--super-prefix",
}
# Subcommands that both read and write: which first argument makes them a read.
GIT_READ_FORMS = {
    "stash": {"list", "show"},
    "reflog": {None, "show", "exists", "list"},
    "worktree": {"list"},
    "remote": {None, "-v", "--verbose", "show", "get-url"},
    "config": {
        "--get",
        "--get-all",
        "--get-regexp",
        "--get-urlmatch",
        "--list",
        "-l",
        "get",
        "list",
    },
    "tag": {
        None,
        "-l",
        "--list",
        "-n",
        "--contains",
        "--points-at",
        "--merged",
        "--no-merged",
        "--sort",
        "--column",
    },
    "branch": {
        None,
        "-l",
        "--list",
        "-a",
        "--all",
        "-r",
        "--remotes",
        "-v",
        "-vv",
        "--verbose",
        "--show-current",
        "--contains",
        "--no-contains",
        "--merged",
        "--no-merged",
        "--points-at",
        "--sort",
        "--format",
        "--column",
    },
    "submodule": {None, "status", "summary"},
    "notes": {None, "list", "show"},
    "bisect": {"log", "view"},
}
GIT_WRITE_FLAGS = {
    "branch": {
        "-d",
        "-D",
        "-m",
        "-M",
        "-c",
        "-C",
        "-f",
        "-u",
        "--delete",
        "--move",
        "--copy",
        "--force",
        "--set-upstream-to",
        "--unset-upstream",
        "--edit-description",
    },
    "tag": {
        "-a",
        "-s",
        "-u",
        "-f",
        "-d",
        "-m",
        "-F",
        "--annotate",
        "--sign",
        "--force",
        "--delete",
        "--message",
        "--file",
    },
    "config": {
        "--unset",
        "--unset-all",
        "--add",
        "--replace-all",
        "-e",
        "--edit",
        "--rename-section",
        "--remove-section",
    },
}
PYTHON = re.compile(r"^python[\d.]*$")
INTERPRETER = re.compile(
    r"^(python[\d.]*|perl|ruby|node|deno|bun|php|bash|sh|zsh|dash|ksh)$"
)
COPIERS = {"cp", "install", "rsync", "ln", "mv"}
CHANGERS = {"rm", "rmdir", "unlink", "shred", "truncate", "touch", "mkdir", "tee"}
HARMLESS_TARGETS = re.compile(r"^/dev/(null|stdout|stderr|tty|fd/\d+)$")


def git_problem(words: list[str]) -> str | None:
    """Return why a git command is refused, or None if it only reads."""
    i = 1
    while i < len(words) and words[i].startswith("-"):
        if (
            words[i] == "-c"
            and words[i + 1 : i + 2]
            and words[i + 1].lower().startswith("alias.")
        ):
            return "defines a git alias, which can hide a write"
        i += 2 if words[i] in GIT_VALUES else 1
    if i >= len(words):
        return None
    sub, rest = words[i], words[i + 1 :]
    if sub in GIT_READ:
        return None
    if sub in GIT_READ_FORMS:
        if sub == "config":
            rest = [
                w
                for w in rest
                if w
                not in (
                    "--global",
                    "--local",
                    "--system",
                    "--show-origin",
                    "--show-scope",
                )
            ]
        first = rest[0].partition("=")[0] if rest else None
        if sub == "tag" and first and re.fullmatch(r"-n\d+", first):
            first = "-n"
        flags = {w.partition("=")[0] for w in rest}
        if first in GIT_READ_FORMS[sub] and not flags & GIT_WRITE_FLAGS.get(sub, set()):
            # `git branch -v name` creates a branch; `--list name` only filters.
            if (
                sub == "branch"
                and first in ("-v", "-vv", "--verbose", "-a", "-r")
                and any(not w.startswith("-") for w in rest)
                and not flags & {"-l", "--list"}
            ):
                return "can create a branch"
            return None
        return f"`git {' '.join([sub, *rest[:1]])}` changes the repository"
    return f"`git {sub}` is not on the list of read-only git commands"


def write_targets(cmd: Command) -> list[tuple[str, bool]]:
    """Return the paths a command writes to, and whether it removes them."""
    found = [(w, False) for w in cmd.writes]
    name, args = cmd.name, cmd.words[1:]
    plain = [w for w in args if not w.startswith("-")]
    if name in COPIERS and plain:
        dest = plain[-1]
        for i, w in enumerate(args):
            if w in ("-t", "--target-directory"):
                dest = args[i + 1] if i + 1 < len(args) else dest
            elif w.startswith("--target-directory="):
                dest = w.partition("=")[2]
        found.append((dest, False))
        sources = [w for w in plain if w != dest]
        found += [
            (f"{dest.rstrip('/')}/{os.path.basename(s.rstrip('/'))}", False)
            for s in sources
        ]
        if name == "mv":
            found += [(s, True) for s in sources]
    elif name in CHANGERS:
        found += [(w, name not in ("tee", "touch", "mkdir")) for w in plain]
    elif name == "sed" and any(
        re.match(r"^(-[nEersuz]*i|--in-place)", w) for w in args
    ):
        found += [(w, False) for w in plain]
    elif name == "dd":
        found += [(w[3:], False) for w in args if w.startswith("of=")]
    elif name == "find" and "-delete" in args:
        found += [(w, True) for w in args[:1]]
    elif name == "tar" and args and re.match(r"^(-[a-zA-Z]*x|x|--extract)", args[0]):
        found.append((args[args.index("-C") + 1] if "-C" in args[:-1] else ".", False))
    elif name == "unzip":
        found.append((args[args.index("-d") + 1] if "-d" in args[:-1] else ".", False))
    elif name in ("git", "sort"):
        for i, w in enumerate(args):
            if w.startswith("--output="):
                found.append((w.partition("=")[2], False))
            elif (
                w in ("--output", "-o")
                and i + 1 < len(args)
                and (name == "sort" or w != "-o")
            ):
                found.append((args[i + 1], False))
    return found


def protected_target(
    project: Project, cmd: Command, word: str, removes: bool, roots: tuple[str, ...]
) -> str | None:
    """Return the protected path that writing to ``word`` would touch."""
    path = shell.expand_path(word, cmd.cwd, project.root)
    if path is None:
        text = f" {word}"
        hit = (
            FRAGMENT.search(text)
            or word.rsplit("/", 1)[-1] in LOCKED_NAMES
            or ("baseline" in roots and BASELINE_FRAGMENT.search(text))
        )
        return word if hit else None
    if re.search(r"[*?\[{]", word):
        pattern = str(path).replace("{", "*").replace("}", "*")
        for root in roots:
            full = str(project.root / root)
            if fnmatch.fnmatch(full, pattern) or fnmatch.fnmatch(
                pattern.split("*")[0].split("?")[0], full + "/*"
            ):
                return root
        return None
    rel = relative(project.root, str(path))
    if rel is None:
        inside = str(project.root).startswith(str(path).rstrip("/") + "/")
        return "the project" if removes and inside else None
    hit = under(rel, roots)
    if hit:
        return rel
    if removes:
        for root in roots:
            if rel == "." or root.startswith(rel.casefold() + "/"):
                return root
    return None


def is_wf(project: Project, cmd: Command) -> bool:
    """Return True if a command runs the workflow script."""
    script = cmd.words[1:2] if PYTHON.match(cmd.name) else cmd.words[:1]
    if not script or not script[0].endswith("wf.py"):
        return False
    path = shell.expand_path(script[0], cmd.cwd, project.root)
    return path is not None and relative(project.root, str(path)) == ".workflow/wf.py"


def is_wf_tests(cmd: Command) -> bool:
    """Return True for the command that runs the workflow's own tests."""
    return cmd.words[1:] == ["-m", "unittest", "discover", "-s", ".workflow/tests"]


def decide_wf(cmd: Command, all_commands: list[Command], subagent: bool) -> Decision:
    """Decide a call to the workflow script."""
    others = [c for c in all_commands if c is not cmd and c.name != "cd"]
    if others or any(not HARMLESS_TARGETS.match(w) for w in cmd.writes) or cmd.text:
        return Decision(
            "deny", "Run the workflow script on its own, not with other commands."
        )
    args = cmd.words[2:] if PYTHON.match(cmd.name) else cmd.words[1:]
    if subagent and args[:1] not in ([], ["next"], ["status"]):
        return Decision(
            "deny",
            "Only the main session changes the step's state. Return your "
            "report instead.",
        )
    if any(a.startswith("--from") for a in args):
        return Decision(
            "ask",
            "The record would use text copied by Claude, not the text "
            "captured from your approval or from the reviewer.",
        )
    if args[:1] == ["rollback"] and any(a.startswith("--y") for a in args):
        return Decision("ask", "This marks later steps as rolled back.")
    return NONE


def decide_bash(
    project: Project,
    command: str,
    session_id: str | None = None,
    cwd: str | None = None,
    subagent: bool = False,
) -> Decision:
    """Decide whether a shell command may run."""
    start = Path(cwd) if cwd else project.root
    found = [
        c for c in shell.commands(command, start, project.root) if c.words or c.writes
    ]
    for cmd in found:
        if is_wf(project, cmd):
            return decide_wf(cmd, found, subagent)
    try:
        kind = project.session_kind(session_id)
    except StateError:
        kind = "unknown"
    roots = NO_SHELL if kind == "onboarding" else NO_SHELL + ("baseline",)

    ask = NONE
    for cmd in found:
        problem = banned(cmd) or shell_write(project, cmd, roots)
        if not problem and kind == "planning":
            problem = planning_write(cmd)
        if problem:
            return Decision("deny", problem)
        if PYTHON.match(cmd.name) and not is_version(cmd):
            ask = Decision("ask", "This runs Python code.")
    return ask


def is_version(cmd: Command) -> bool:
    """Return True if a command only prints its version or help."""
    return cmd.words[1:] in (["--version"], ["-V"], ["-v"], ["--help"])


def banned(cmd: Command) -> str | None:
    """Return why a command is never allowed, or None."""
    name, args = cmd.name, cmd.words[1:]
    if name == "git":
        problem = git_problem(cmd.words)
        return problem and (
            f"Git: {problem}. Suggest the command and a message for the user to run."
        )
    if (
        re.fullmatch(r"pip[\d.]*", name)
        or (name == "uv" and args[:1] == ["pip"])
        or (
            PYTHON.match(name)
            and args[:1] == ["-m"]
            and args[1:2]
            and args[1].startswith("pip")
        )
    ):
        return "pip is not used here. Use `uv add <package>` or `uv sync`."
    if name in ("sudo", "doas", "su"):
        return f"`{name}` is not permitted. Ask the user to run the command."
    if name == "rm":
        short = "".join(w[1:] for w in args if re.match(r"^-[a-zA-Z]+$", w)).lower()
        recursive = "r" in short or "--recursive" in args
        if recursive and ("f" in short or "--force" in args):
            return (
                "`rm -rf` is not permitted. Delete specific files, and explain first."
            )
    if name in ("curl", "wget", "chmod", "chown"):
        return (
            f"`{name}` is not permitted here. Suggest the command for the user to run."
        )
    return None


def shell_write(project: Project, cmd: Command, roots: tuple[str, ...]) -> str | None:
    """Return why a command may not write to a protected path, or None."""
    route = (
        "Use the Edit tool for step plans; the user maintains the workflow's own files."
    )
    for word, removes in write_targets(cmd):
        hit = protected_target(project, cmd, word, removes, roots)
        if hit:
            return f"{hit} cannot be changed from the shell. {route}"
    if INTERPRETER.match(cmd.name) and not is_wf_tests(cmd):
        text = " " + " ".join(cmd.words[1:]) + "\n" + cmd.text
        inside = (
            cmd.cwd
            and (rel := relative(project.root, str(cmd.cwd)))
            and under(rel, roots)
        )
        if (
            inside
            or FRAGMENT.search(text)
            or ("baseline" in roots and BASELINE_FRAGMENT.search(text))
        ):
            return (
                f"`{cmd.name}` may not run on the plans, the baseline or the workflow's "
                f"files. Read them with cat or grep. {route}"
            )
    return None


def planning_write(cmd: Command) -> str | None:
    """Return why a command may not run in a planning session, or None."""
    name, args = cmd.name, cmd.words[1:]
    writes = any(not HARMLESS_TARGETS.match(w) for w in cmd.writes)
    if (
        name in COPIERS | CHANGERS | {"dd", "patch", "unzip", "tar"}
        or write_targets(cmd)[len(cmd.writes) :]
    ):
        writes = True
    elif INTERPRETER.match(name) and not is_version(cmd) and not is_wf_tests(cmd):
        writes = True
    elif name == "uv" and args[:1] not in (
        [],
        ["tree"],
        ["version"],
        ["--version"],
        ["help"],
    ):
        writes = True
    elif name == "ruff" and (
        "--fix" in args
        or (args[:1] == ["format"] and not {"--check", "--diff"} & set(args))
    ):
        writes = True
    return f"`{name or '>'}` can change files. {STOP_PLANNING}" if writes else None


# ----- Check after a shell command -----


def snapshot(project: Project) -> dict[str, str]:
    """Return a hash for every protected file."""
    found = {}
    for root in NO_SHELL + ("baseline",):
        top = project.root / root
        if top.is_file():
            files = [top]
        else:
            files = [Path(d) / f for d, _, names in os.walk(top) for f in names]
        for path in files:
            rel = path.relative_to(project.root).as_posix()
            if rel.startswith(".workflow/run/") or "__pycache__" in rel:
                continue
            if root == "baseline":
                info = path.lstat()
                found[rel] = f"{info.st_size}:{info.st_mtime_ns}"
            else:
                found[rel] = store.file_hash(path)
    return found


def changed_files(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Return the files that were added, removed or changed."""
    return sorted(
        f for f in before.keys() | after.keys() if before.get(f) != after.get(f)
    )
