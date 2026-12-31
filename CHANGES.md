# Changes

## Version 25 (2026-12-30) — guards fixed, no global setup, a workflow script, less context

Covers the planned versions 23 (guards), 24 (project-level settings) and 25 (script and
context). To upgrade, see `MIGRATION.md`.

### Sizes

Estimated tokens: characters divided by four.

| Measure | Version 22 | Version 25 |
|---|---|---|
| Instructions loaded in every session | about 5,700 | about 590, including skill descriptions |
| Step plan template | about 3,700 | about 420 |
| Discovery text loaded at once | about 5,100 | about 410 at most per file |
| Built-in tool descriptions at startup (Claude Code 2.1.358) | about 10,500 | about 4,200 |
| Files to copy to `~/.claude/` | 2 | 0 |

### Guards

- Edits are judged by comparing the whole file before and after, for `Edit`, `Write`,
  `MultiEdit` and `replace_all`. Version 22 looked only at the edited text.
- The shell guard reads commands inside wrappers, subshells, groups, loops and substitutions,
  follows `cd`, and ignores `>` inside quotes. Of the 94 commands in `test_guards.py` that must
  be refused, version 22 let 63 through. Of the 53 harmless ones, it refused 22.
- Git is now a list of commands that only read. Anything else, including a git alias, is refused.
- After each shell command, protected files are compared with a snapshot. Changes are reported.
- Resumed and compacted sessions keep their type. A fork of a planned step is a planning session.
  Recording a revision makes the session a planning session.
- Both guards block the action if they fail or cannot read their input.
- `.claude/settings.local.json`, `.workflow/` and `plans/state.json` are protected too.

### Settings

- Permissions moved into `.claude/settings.json`. `settings.global.json` is gone.
- `ToolSearch` is no longer refused. Measured: refusing it roughly doubles the tool descriptions
  loaded at startup, because every tool then loads in full.
- Refused because the workflow does not use them: `Workflow`, `ScheduleWakeup`, `ListAgents`,
  `ReportFindings`, `Monitor`, `RemoteTrigger`, `SendMessage`, the scheduling and worktree tools.
  `Monitor` also runs shell commands.
- No longer refused: the MCP resource tools (needed if a project uses MCP servers, and loaded on
  demand). `TeamCreate` and `TeamDelete` no longer exist.
- Files in the Code Plan are edited without asking. Version 22 asked for every edit. All other
  project files still ask.
- `showClearContextOnPlanAccept` is off, because Claude Code does not pass the approved plan to
  the hooks when it is used. Found in a live test.

### Script

- `.workflow/wf.py` writes every status, date, heading level and review. `plans/state.json`
  replaces `plans/CURRENT_PLAN` and the `Onboarded` flag.
- Approved plans and review reports are saved by hooks, not copied by the model.
- `prompt_time.py` and `check_plan.py` are gone: the script writes what they checked.
- Step 000 is generated from the goal and the approved onboarding plan. Findings and decisions
  stay in `plans/000-discovery.md`.
- One command was added to the plan's list: `status`, which replaces five shell pipelines in
  `/replan`.
- Ruff now also refuses `print()` (`T20`) and requires type hints (`ANN`).

### Where the version 22 instructions went

| Version 22 section | Now |
|---|---|
| Global: When These Rules Apply | Deleted: nothing is global |
| Global: Default Environment | `AGENTS.md` |
| Global: Git Policy | Enforced. One line in `AGENTS.md` about suggesting commits |
| Global: Step-Based Process, statuses, revisions, timestamps | Script, roles |
| Global: Code Standards | `AGENTS.md`, `pyproject.toml` |
| Global: Communication, questions | `AGENTS.md` |
| Global: Shell commands | `CLAUDE.local.example.md` |
| Project: Session Start | `session_context.py`, first line of `AGENTS.md` |
| Project: Overview, Environment, Project-Specific Rules | `AGENTS.md` |
| Project: Structure, What the Hooks Enforce | `README.md` |
| Project: Rollback Procedure | `wf.py rollback` |
| Project: Pre-Clear Checklist | Checks in `wf.py implemented` and `finish` |
| Project: Context Transition | `README.md`, printed by the script |
| Roles: Discoverer, Planner, Implementer, Reviewer | `.workflow/roles/` |
| Roles: Transitions, Workflow Behaviour | Script |
| Roles: Handoff Protocol | Implementer role |

### Tests

The 92 checks of version 22 moved to `.workflow/tests/test_v22_checks.py`. These changed because
they asserted the old behaviour:

- Creating a step plan, setting it active, adding a revision or marking a rollback with the edit
  tools was allowed. It is now refused: the script does it.
- Setting `in-progress` with the edit tools was allowed in a building session. It is now refused.
- Editing code while the step is still `planned` was allowed. It now needs `wf.py start` first.
- The `check_plan.py` and `prompt_time.py` checks, and those for the skills' shell pipelines, are
  replaced by checks of what the script writes and prints.

### Not done

- Phases 5 and 6 of the plan (OpenCode, less capable models). The rules in `policy.py` do not
  depend on Claude Code. The port table under version 18 is out of date: OpenCode's permission
  and plugin system has changed since.
- A full step with a real model. The live tests used the real Claude Code program with scripted
  model replies.

## Version 22 (2026-11-21) — `/replan` and the "simplest thing that works" rule

| Area | Change | Found by |
|------|--------|----------|
| `/replan` (new) | `.claude/skills/replan/SKILL.md`. Refocuses a project when work drifts, either step by step from the goal or towards speculative design (abstractions, interfaces, factories, configurability for needs nobody stated). Runs in plan mode at any status. Makes no code changes. Spawns the `replan-auditor` subagent and passes it only the plan path, the user's reason and unrecorded user decisions, never the main session's reasoning. Then asks the user about each cut or defer item. Outcome by status: `planned`/`in-progress` → normal Plan Revision, then stop for `/clear` and `/next-step` (found in the dry run: the hooks treat recording the revision as planning); `implemented` → issues alongside the review; `completed`/`rolled-back` → feeds the next step's objective and Changes from Previous Plan. Deferred items are recorded as accepted risks. A rollback is only pointed to, never started. One record: no separate replan file. | user request |
| `replan-auditor` (new) | `.claude/agents/replan-auditor.md`. Read-only and fresh context, modelled on `reviewer`. Anchors on the goal, "done" test and Out of Scope list. Traces each step plan (Objective, Changes, Deviations, Model Reasoning, P2) and says whose decision widened scope. Scans code for single-implementation abstractions, unused config and unrequested generality. Marks current tasks keep/cut/defer and defers when unsure. A user decision is never cut silently. Verdict ON COURSE / DRIFTING / OFF COURSE. May only remove or simplify, never add scope. | user request |
| Prevention | `.claude/AGENTS.md` Planner: new "Simplest thing that works" bullet. Every task traces to the goal or the step objective, nothing is added for hypothetical needs, and Claude offers `/replan` when scope widens. Implementer: a matching bullet, so Claude offers `/replan` when the work drifts mid-step. `.claude/agents/reviewer.md`: new step 8, which flags speculative additions as `minor`/`major` issues, and a matching Boundaries note. Global Code Standards unchanged. | user decision |
| Docs | Skills README table, README (version line, template table, troubleshooting entry, hook-test count corrected from 90 to 92), `.claude/CLAUDE.md` project structure. | review |
| Hooks | Unchanged. The existing guards already allow everything `/replan` writes. | — |

## Version 21 (2026-11-21) — heading demotion in the Approved Plan paste

| Area | Change | Found by |
|------|--------|----------|
| Approved Plan paste | Every heading in a pasted plan (approval, revision, and the onboarding plan in step-000) is demoted two levels: `#`→`###`, `##`→`####`, capped at `######`; `#` lines inside code fences are left alone. Nothing else in the text changes. The pasted plan's sections now nest under `### Approved — <timestamp>`, and a pasted `## Objective` no longer matches `check_plan.py`'s stray-template-section check. The hook is unchanged and as strict as before. The rule applies at paste time because the append-only section cannot be corrected afterwards. Updated: `.claude/AGENTS.md` (Planner step 3), `CLAUDE.global.md` (loop step 3, Revisions), `/start` §6, `PLAN_TEMPLATE.md` and `step-000-initial.md` (header, revision process, an appended note in the Approved Plan comments), README. Prose only; nothing enforces the demotion. | test: false alarm from `check_plan.py` on a pasted `## Objective` |
| Hooks | `check_plan.py`: the stray-template-section warning now adds that a heading inside the pasted plan is harmless and cannot be edited (the section is append-only), so Claude tells the user instead of attempting an edit that `guard_edits.py` would deny. The check itself is unchanged. `hooktest.py`: two cases added (92 total) — demoted `#### Objective` / `#### Tasks — Prioritised` in the Approved Plan pass silently; an undemoted `## Objective` is flagged with the new hint. Docstring updated to v21. | review: a missed demotion could not be corrected |
| Hooks (note) | `guard_bash.py` refuses any `python3` command naming `.claude/hooks/`, so Claude cannot run the test suite. The user runs it: `! python3 .claude/hooks/hooktest.py .` | test |

## Version 20 (2026-10-08) — findings from the second live test (a Go project)

| Area | Change | Found by |
|------|--------|----------|
| Questions | Confirmation questions must show what is being confirmed. Global rule added under Communication → Questions; discovery 1.2 (goal restatement) and 1.3 (proposed "done" test) now say to write the proposal in full before the form. Prose only; nothing enforces it. | test: Claude asked whether a "done" test was right without showing it |
| Toolchains | Python stays the default but is no longer enforced by the deny list. `go`, `cargo`, `rustc`, `node`, `npm`, `npx`, `yarn`, `pnpm`, `ruby`, `gem`, `php`, `composer`, `dotnet`, `java`, `mvn`, `gradle` moved from `deny` to `ask` in `settings.global.json`. `pip`, `sudo`, `curl`, `wget`, `rm -rf`, `chmod`, `chown` stay denied. | test: `go version` denied during discovery |
| Toolchains | `.claude/CLAUDE.md` environment table gains **Test command** and **Lint command** rows (same rows in `000-discovery.md`, `PLAN_TEMPLATE.md`, `step-000-initial.md`). Discovery 2.3 is now "Language and version" and, for a non-Python project, gathers the replacement rows and tells the user about the "ask" permissions. The reviewer agent runs the two command rows, falling back to `uv run pytest` / `uv run ruff check`. Global Code Standards say the Python defaults yield to the project's rows. README gains a Non-Python Projects section. | user decision |
| Hooks | `guard_edits.py`: a planning session may now edit any file under `plans/`, including `plans/CURRENT_PLAN`. Previously only `plans/*.md` was allowed, which blocked step 4 of the Planner's recording procedure in every planning session. Three test cases added (90 total). | test: `Update(plans/CURRENT_PLAN)` denied |


## Version 19 (2026-10-07) — fixes and enforcement from first live test

Version 18 was tested on a real project. Every finding below came from that
test. Hooks pass an 87-case regression suite, `.claude/hooks/hooktest.py`, covering
every scenario in this list. Run it from the project root:
`python3 .claude/hooks/hooktest.py .`

| Area | Change | Found by |
|------|--------|----------|
| `/start`, `/next-step` | The injected `Onboarded` check broke the skill (backticks inside the `` !`…` `` command), then matched the wrong line, then returned two values because the flag line's comment contains "true". Final form: `grep -m1 '\*\*Onboarded:\*\*' … \| sed 's/<!--.*-->//' \| grep -oE 'true\|false'`. Goal-file check now reports a placeholder line count. `git status` output no longer aborts the injection in a non-git folder. `Bash(sed *)` added to allowed tools. | test |
| `check_plan.py` | No longer reports `## Approved Plan` as not last when the pasted plan has its own `##` headings (checks only that no template section follows it). Only inspects timestamp fields; dates in prose or filenames are ignored. | test |
| Hook scope | Deny message and `.claude/CLAUDE.md` state that only `.claude/hooks/` and `.claude/settings.json` are protected; skills, agents and instruction files are editable. The model had over-generalised one denial to all of `.claude/`. | test |
| Workflow | Planning and building are separated by a context clear. After recording a step plan the Planner stops and tells the user to run `/clear` then `/next-step`. Global rules loop is now 7 steps; AGENTS.md, `/next-step` and README updated. | user request |
| Session kinds (new) | `session_context.py` classifies each session at start — `onboarding`, `planning` (active plan `completed`/`rolled-back`), `implementing` — and records it with the active plan in `.claude/session-state.json` (git-ignored). In a planning session `guard_edits.py` allows only `plans/` and `.claude/CLAUDE.md`, refuses a status change to `in-progress`; `guard_bash.py` refuses any shell write except `uv run`. An implementing session that records a new step plan becomes a planning session. | user request |
| `guard_bash.py` | Blocks shell-side writes to `plans/`, `baseline/`, `.claude/hooks/`, `.claude/settings.json` (redirection, `sed -i`, `tee`, `cp`/`mv`/`rm` into them, interpreters naming them). The model had tried to rewrite a plan with a Python heredoc, which bypassed `guard_edits.py`. | test |
| `baseline/` during onboarding | Both guards allow populating `baseline/` while `Onboarded` is `false`, so the Discoverer can take the snapshot. | review |

## Version 18 (2026-10-06)

Version 17 relied on instruction text for everything: git policy, append-only
plans, timestamps from the clock, role boundaries. That holds with a strong
model and degrades with weaker ones. Version 18 keeps the workflow a user
experiences — `/start`, `/next-step`, plan mode, four roles, one step plan per
step — and moves each rule that must always hold into something the harness
enforces. The always-loaded instruction text (global rules, project rules, roles)
drops from about 650 lines to about 450, and the full set including skills
and the plan template from about 1,900 to about 1,500.

Each change below names the risk it addresses from the Opencode portability
assessment, so the mapping is explicit when the template is ported.

### 1. Hooks enforce the rules (risks: rule volume, no harness-level enforcement, role drift)

Five Python 3 hooks in `.claude/hooks/`, registered in `.claude/settings.json`.
Standard library only; they run with the system `python3`.

| Hook | Event | What it does |
|------|-------|--------------|
| `guard_bash.py` | PreToolUse (Bash) | Blocks git write subcommands anywhere in a command chain, including `git -C`, `git --no-pager`, `$(...)` and `FOO=bar git ...` forms. Blocks pip, sudo, `rm -rf`, curl, wget, chmod, chown. |
| `guard_edits.py` | PreToolUse (Edit, Write, MultiEdit, NotebookEdit) | `baseline/` read-only. Hooks and `.claude/settings.json` not editable by Claude. A populated plan file is never overwritten whole. `completed`/`rolled-back` plans are frozen except for a rollback status change. The `## Approved Plan` section is append-only. |
| `session_context.py` | SessionStart | Injects time, `Onboarded`, active plan, status, the role that status implies, git state, and a Route line (`/start` or `/next-step`). |
| `prompt_time.py` | UserPromptSubmit | Injects the system time every turn. |
| `check_plan.py` | PostToolUse (plan files) | Reports bad status values, missing or empty Approved Plan section, placeholder or malformed timestamps, `Last updated` older than 15 minutes, and a `CURRENT_PLAN` that names a missing file. |

Tested cases are in the hook docstrings. Blocked calls return a reason that
Claude sees, so it takes the permitted route instead of retrying.

### 2. One plan record instead of two (risk: native-plan dependency)

Version 17 kept Claude Code's own plan-mode file as a second record and copied
it into an appendix with `cat ~/.claude/plans/<name>.md`. That path is a
Claude Code internal, the file is periodically deleted, and the copy step was
the most fragile instruction in the template.

Version 18 has one record. After approval the Planner pastes the approved plan
into the step plan's final `## Approved Plan` section under
`### Approved — <timestamp>`. Revisions append `### Plan Revision — <timestamp>`.
The hook makes the section append-only. The `Source plan` Meta row, the
appendix, and all `~/.claude/plans` references are gone.

Trade-off: the record is what Claude pastes, not an independent file copy.
The append-only hook and plan-mode's own approval step cover the gap for
practical purposes.

### 3. Timestamps come from the harness (risk: skipped `date` calls)

The system time is injected on session start and on every prompt. The rule
"run `date` before every timestamp" becomes "use the injected time; run `date`
only if the turn has run more than 10 minutes". `check_plan.py` catches
placeholders and stale values after the fact. The `/start` and `/next-step`
skills also inject the time, the active plan and the status line with
`` !`command` `` so the model reads them instead of fetching them.

### 4. Reviewer is a subagent (risks: role drift, work grading itself)

`.claude/agents/reviewer.md` runs the review in a fresh context with
`Read, Grep, Glob, Bash` only. It cannot edit and returns a fixed-format
report (verdict, criterion-by-criterion results, deviations, issues, tests,
lint) that the main session records in the step plan. Its `model:` field can
point the review at a different model.

Discoverer, Planner and Implementer stay in the main session because they
must talk to the user; subagents cannot use AskUserQuestion.

### 5. Instructions trimmed (risk: rule volume)

- `CLAUDE.global.md`: 300 → about 150 lines. Auditability detail now lives in
  `plans/PLAN_TEMPLATE.md`'s header and the Planner role, where it is read when
  needed.
- `.claude/AGENTS.md` and `.claude/CLAUDE.md` shortened; repeated rules replaced
  by a pointer and a table of what the hooks enforce.
- The Pre-Clear Checklist now ends with setting status `completed`, because a
  completed plan is frozen.

### 6. Permissions

`settings.global.json`: removed `Bash(cat ~/.claude/plans/*)`; added read-only
`cat plans/*`, `grep`, `head`, `ls`, `wc` so the skills' injected commands and
routine reads do not prompt. Deny list unchanged; the bash hook now backs it up.

### Unchanged

The discovery questionnaire, `/grill-me`, folder layout, `pyproject.toml`,
code standards, communication rules, AskUserQuestion conventions, and the
user-facing commands.

### For a later Opencode port

| Version 18 mechanism | Opencode equivalent |
|----------------------|---------------------|
| PreToolUse hooks | plugin `tool.execute.before` (throw to deny) |
| SessionStart / UserPromptSubmit injection | command files with `` !`cmd` `` injection; `instructions` key |
| `!`cmd`` in SKILL.md | same syntax in `.opencode/commands/*.md` |
| `reviewer` subagent with `tools` and `model` | `.opencode/agents/reviewer.md` with `permission` and `model` |
| `defaultMode: plan` | `default_agent: plan` with `edit: deny` |
| `settings.global.json` permissions | `opencode.json` `permission` block (last match wins — order the rules) |

The policy decisions (what is blocked, what is append-only, what the reviewer
may touch) carry across unchanged; only the file syntax changes.
