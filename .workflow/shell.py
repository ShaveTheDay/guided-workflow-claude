"""Split a shell command line into the simple commands it would run.

This is a small reader for the parts of shell syntax that matter to the
policy: quoting, separators, groups, substitutions, here-documents,
redirections, ``cd`` and common wrapper commands. It is not a full shell.
It reduces mistakes; it is not a security boundary.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

KEYWORDS = {
    "if",
    "then",
    "elif",
    "else",
    "fi",
    "while",
    "until",
    "do",
    "done",
    "esac",
    "!",
    "{",
    "}",
    "time",
    "function",
    "coproc",
}
LIST_KEYWORDS = {"for", "case", "select"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")

# Options of wrapper commands that take a separate value.
WRAPPER_VALUES = {
    "env": {"-u", "--unset", "-C", "--chdir"},
    "exec": {"-a"},
    "nice": {"-n", "--adjustment"},
    "timeout": {"-k", "--kill-after", "-s", "--signal"},
    "stdbuf": {"-i", "-o", "-e", "--input", "--output", "--error"},
    "xargs": {
        "-n",
        "-I",
        "-P",
        "-L",
        "-s",
        "-d",
        "-a",
        "-E",
        "--max-args",
        "--replace",
        "--max-procs",
        "--max-lines",
        "--delimiter",
        "--arg-file",
    },
    "uv": {
        "--with",
        "--with-editable",
        "--with-requirements",
        "--python",
        "-p",
        "--extra",
        "--group",
        "--env-file",
        "--directory",
        "--project",
        "--package",
        "--index",
        "--index-url",
        "--no-group",
        "--only-group",
    },
}
PLAIN_WRAPPERS = {
    "env",
    "command",
    "builtin",
    "exec",
    "nohup",
    "setsid",
    "nice",
    "timeout",
    "stdbuf",
    "xargs",
    "time",
}


@dataclass
class Command:
    """One simple command, with where it runs and what it redirects to."""

    words: list[str]
    writes: list[str] = field(default_factory=list)  # redirection targets
    text: str = ""  # here-document and here-string bodies
    cwd: Path | None = None  # None when a cd made it unknowable

    @property
    def name(self) -> str:
        """Return the command name without its folder."""
        return self.words[0].rsplit("/", 1)[-1] if self.words else ""


def _closing(text: str, i: int, close: str = ")") -> int:
    """Return the index of the bracket that closes the one before ``i``."""
    opener = {")": "(", "}": "{"}[close]
    depth = 1
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 1
        elif c == "'":
            end = text.find("'", i + 1)
            i = len(text) if end < 0 else end
        elif c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                if text[i] == "\\":
                    i += 1
                elif text.startswith("$(", i):
                    i = _closing(text, i + 2)
                i += 1
        elif c == opener:
            depth += 1
        elif c == close:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return len(text)


class _Reader:
    """Turn text into events: a Command, or the strings ``(`` and ``)``."""

    def __init__(self, text: str) -> None:
        self.text = text.replace("\\\n", "")
        self.events: list[Command | str] = []
        self.words: list[str] = []
        self.writes: list[str] = []
        self.body = ""
        self.word: str | None = None
        self.redirect: str | None = None
        self.heredocs: list[tuple[str, bool, bool, Command]] = []
        self.pending: list[tuple[str, bool, bool]] = []

    def nested(self, script: str) -> None:
        self.events.append("(")
        self.events.extend(_Reader(script).read())
        self.events.append(")")

    def add(self, s: str) -> None:
        self.word = (self.word or "") + s

    def end_word(self) -> None:
        if self.word is None:
            return
        if self.redirect == ">":
            self.writes.append(self.word)
        elif self.redirect == "<<<":
            self.body += self.word + "\n"
        elif self.redirect is None:
            self.words.append(self.word)
        self.word, self.redirect = None, None

    def end_command(self) -> None:
        self.end_word()
        if self.words or self.writes or self.pending:
            cmd = Command(self.words, self.writes, self.body)
            self.events.append(cmd)
            self.heredocs += [(*p, cmd) for p in self.pending]
        self.words, self.writes, self.body, self.pending = [], [], "", []

    def substitution(self, i: int) -> int:
        """Read ``$(...)``, a backtick or ``${...}`` at ``i``; return the next index."""
        t = self.text
        if t.startswith("$((", i):
            end = t.find("))", i)
            self.add("$()")
            return len(t) if end < 0 else end + 2
        if t.startswith("$(", i):
            end = _closing(t, i + 2)
            self.nested(t[i + 2 : end])
            self.add("$()")
            return end + 1
        if t.startswith("${", i):
            end = _closing(t, i + 2, "}")
            for m in re.finditer(r"\$\((?!\()", t[i + 2 : end]):
                start = i + 2 + m.end()
                self.nested(t[start : _closing(t, start)])
            self.add(t[i : end + 1])
            return end + 1
        end = i + 1  # backtick
        while end < len(t) and t[end] != "`":
            end += 2 if t[end] == "\\" else 1
        self.nested(t[i + 1 : end].replace("\\`", "`"))
        self.add("$()")
        return end + 1

    def is_substitution(self, i: int) -> bool:
        return self.text[i] == "`" or self.text.startswith(("$(", "${"), i)

    def double_quoted(self, i: int) -> int:
        t = self.text
        self.add("")
        while i < len(t) and t[i] != '"':
            if t[i] == "\\" and i + 1 < len(t):
                self.add(t[i + 1] if t[i + 1] in '"\\$`' else t[i : i + 2])
                i += 2
            elif self.is_substitution(i):
                i = self.substitution(i)
            else:
                self.add(t[i])
                i += 1
        return i + 1

    def heredoc_bodies(self, i: int) -> int:
        t = self.text
        for delimiter, strip_tabs, quoted, cmd in self.heredocs:
            lines = []
            while i < len(t):
                end = t.find("\n", i)
                end = len(t) if end < 0 else end
                line = t[i:end]
                i = end + 1
                if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                    break
                lines.append(line)
            body = "\n".join(lines)
            cmd.text += body + "\n"
            if not quoted:
                for m in re.finditer(r"\$\((?!\()", body):
                    self.nested(body[m.end() : _closing(body, m.end())])
                for m in re.finditer(r"`([^`]*)`", body):
                    self.nested(m.group(1))
        self.heredocs = []
        return i

    def heredoc_start(self, i: int) -> int:
        t = self.text
        strip_tabs = t.startswith("-", i)
        i += strip_tabs
        m = re.compile(r"[ \t]*((?:'[^']*'|\"[^\"]*\"|\\.|[^\s;&|<>()'\"\\])+)").match(
            t, i
        )
        if not m:
            return i
        raw = m.group(1)
        self.pending.append((
            re.sub(r"['\"\\]", "", raw),
            strip_tabs,
            bool(re.search(r"['\"\\]", raw)),
        ))
        return m.end()

    def read(self) -> list[Command | str]:
        t, i = self.text, 0
        while i < len(t):
            c = t[i]
            in_test = (
                bool(self.words) and self.words[0] == "[[" and self.words[-1] != "]]"
            )
            if c in " \t\r":
                self.end_word()
                i += 1
            elif c == "\n":
                self.end_command()
                i = self.heredoc_bodies(i + 1)
            elif c == "#" and self.word is None:
                end = t.find("\n", i)
                i = len(t) if end < 0 else end
            elif c == "\\":
                self.add(t[i + 1 : i + 2])
                i += 2
            elif c == "'":
                end = t.find("'", i + 1)
                end = len(t) if end < 0 else end
                self.add(t[i + 1 : end])
                i = end + 1
            elif c == '"':
                i = self.double_quoted(i + 1)
            elif self.is_substitution(i):
                i = self.substitution(i)
            elif in_test and c in "<>&|()":
                self.add(c)
                i += 1
            elif t.startswith(("<(", ">("), i):
                end = _closing(t, i + 2)
                self.nested(t[i + 2 : end])
                self.add("/dev/fd/63")
                i = end + 1
            elif t.startswith("<<<", i):
                self.end_word()
                self.redirect = "<<<"
                i += 3
            elif t.startswith("<<", i):
                if self.word and self.word.isdigit():
                    self.word = None
                self.end_word()
                i = self.heredoc_start(i + 2)
            elif c in "<>" or t.startswith("&>", i):
                if self.word and self.word.isdigit():
                    self.word = None  # a file descriptor number
                self.end_word()
                m = re.compile(r"&>>|&>|>>|>\||>&|<>|<&|>|<").match(t, i)
                op = m.group()
                i = m.end()
                dup = re.compile(r"[ \t]*(\d+-?|-)(?=[\s;&|()<>]|$)").match(t, i)
                if op in (">&", "<&") and dup:
                    i = dup.end()
                else:
                    self.redirect = ">" if ">" in op else "<"
            elif c in ";&|":
                self.end_command()
                i += 1
            elif c in "()":
                self.end_command()
                self.events.append(c)
                i += 1
            else:
                self.add(c)
                i += 1
        self.end_command()
        return self.events


def _skip_options(words: list[str], values: set[str]) -> int:
    """Return the index of the first word after the options."""
    i = 1
    while i < len(words):
        w = words[i]
        if w == "--":
            return i + 1
        if w in values:
            i += 2
        elif w.startswith("-") and w != "-":
            i += 1
        else:
            break
    return i


def expand_path(word: str, cwd: Path | None, root: Path) -> Path | None:
    """Return the path a word names, or None if it cannot be known."""
    home = os.path.expanduser("~")
    if word == "~" or word.startswith("~/"):
        word = home + word[1:]
    known = {"HOME": home, "CLAUDE_PROJECT_DIR": str(root)}
    if cwd is not None:
        known["PWD"] = str(cwd)
    for var, value in known.items():
        word = re.sub(rf"\$\{{{var}\}}|\${var}(?![A-Za-z0-9_])", lambda _: value, word)
    if "$" in word:
        return None
    path = Path(word)
    if not path.is_absolute():
        if cwd is None:
            return None
        path = cwd / path
    return Path(os.path.normpath(path))


def _unwrap(cmd: Command, root: Path) -> list[Command]:
    """Return the commands that ``cmd`` runs, looking inside wrappers."""
    words = list(cmd.words)
    while words and (words[0] in KEYWORDS or ASSIGNMENT.match(words[0])):
        words.pop(0)
    if not words or words[0] in LIST_KEYWORDS:
        return [replace(cmd, words=[])] if cmd.writes else []
    cmd = replace(cmd, words=words)
    name = cmd.name

    if name in PLAIN_WRAPPERS:
        if name == "command" and len(words) > 1 and re.match(r"-[pvV]*[vV]", words[1]):
            return [cmd]  # only looks a command up
        if name == "env":
            for i, w in enumerate(words):
                if w in ("-S", "--split-string") or w.startswith("--split-string="):
                    script = w.partition("=")[2] or " ".join(words[i + 1 : i + 2])
                    rest = words[i + 1 if "=" in w else i + 2 :]
                    return _script(" ".join([script, *rest]), cmd, root)
        i = _skip_options(words, WRAPPER_VALUES.get(name, set()))
        if name == "timeout":
            i += 1
        if name == "env":
            for flag in ("-C", "--chdir"):
                if flag in words[:i]:
                    where = words[words.index(flag) + 1]
                    cmd = replace(cmd, cwd=expand_path(where, cmd.cwd, root))
        inner = words[i:]
        if not inner:
            return [cmd]
        return _unwrap(replace(cmd, words=inner), root)

    if name == "uv" and words[1:2] == ["run"]:
        rest = words[1:]
        i = _skip_options(rest, WRAPPER_VALUES["uv"])
        if any(w in ("-m", "--module") for w in rest[:i]):
            return _unwrap(replace(cmd, words=["python", "-m", *rest[i:]]), root)
        inner = rest[i:]
        return _unwrap(replace(cmd, words=inner), root) if inner else [cmd]

    if name in SHELLS:
        for i, w in enumerate(words[1:], 1):
            if re.match(r"^-[a-zA-Z]*c[a-zA-Z]*$", w):
                return [replace(cmd, words=[])] + _script(
                    " ".join(words[i + 1 : i + 2]), cmd, root
                )
        if cmd.text and len(words) == 1:
            return [replace(cmd, words=[])] + _script(cmd.text, cmd, root)
        return [cmd]

    if name == "eval":
        return [replace(cmd, words=[])] + _script(" ".join(words[1:]), cmd, root)

    if name == "find":
        found = [cmd]
        for i, w in enumerate(words):
            if w in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = []
                for x in words[i + 1 :]:
                    if x in (";", "+"):
                        break
                    inner.append(x)
                found += _unwrap(replace(cmd, words=inner, writes=[]), root)
        return found
    return [cmd]


def _script(text: str, cmd: Command, root: Path) -> list[Command]:
    return commands(text, cmd.cwd, root)


def commands(text: str, cwd: Path | None, root: Path) -> list[Command]:
    """Return every simple command in ``text``, following ``cd``."""
    found: list[Command] = []
    stack: list[Path | None] = []
    for event in _Reader(text).read():
        if event == "(":
            stack.append(cwd)
        elif event == ")":
            cwd = stack.pop() if stack else cwd
        else:
            for cmd in _unwrap(replace(event, cwd=cwd), root):
                found.append(cmd)
                if cmd.name in ("cd", "pushd"):
                    args = [w for w in cmd.words[1:] if not re.match(r"^-[LPe@]+$", w)]
                    target = args[0] if args else "~"
                    cwd = None if target == "-" else expand_path(target, cwd, root)
                elif cmd.name == "popd":
                    cwd = None
    return found
