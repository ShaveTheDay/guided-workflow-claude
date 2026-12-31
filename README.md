# Step-Based Project Template

A folder structure and guided workflow for building software with Claude Code. Version 25.

1. **Small steps.** Each step is planned in one session and built in another, so the model
   stays focused.
2. **A full record.** Every approved plan and review is kept in `plans/`, committed with the
   code.

The model decides what to do. A script does the bookkeeping, and hooks (small programs that
Claude Code runs before and after each action) refuse steps out of order. See `CHANGES.md` for
what changed, and `MIGRATION.md` to upgrade a version 22 project.

## Setup

You need Claude Code 2.1.295 or later, `python3` 3.9 or later, git, and
[uv](https://docs.astral.sh/uv/) for Python projects. Nothing is installed outside this folder.

1. Copy this folder and give it your project's name. Run `git init` if it is not a repository.
2. Open a terminal **in the project's root folder**. Claude Code reads project settings from the
   folder it starts in.
3. Run `claude "/start"`.
4. Accept the question about trusting the folder. Rules that *refuse* or *ask* always apply.
   Rules that *allow* apply only after you trust the folder, and the workflow script needs one.

Optional: copy `CLAUDE.local.example.md` to `CLAUDE.local.md` for your own preferences, such as
how much Claude explains commands. Git ignores the copy.

In VS Code, use the integrated terminal. The extension panel does not read the project's
starting mode, so there you switch to plan mode yourself.

## Everyday use

| Command | When |
|---|---|
| `claude "/start"` | The first session of a project |
| `claude "/next-step"` | Every later session, and after `/clear` |
| `/replan` | The work is drifting from the goal, or is becoming too complex |
| `/grill-me` | You want a plan questioned in depth |

Each step goes through the same stages:

| Stage | What happens | Status afterwards |
|---|---|---|
| Plan | You discuss the step in plan mode (read-only) and approve it | |
| Record | The script saves the approved text. Claude stops, and you run `/clear` | `planned` |
| Build | In a new session, Claude carries out the plan | `in-progress` |
| Hand over | Claude notes what was done and what differed | `implemented` |
| Review | A separate reviewer checks the step. A failed review goes back to Build | `completed` |

`/next-step` always picks up at the right stage. `/clear` does not return to plan mode by
itself. Press Shift+Tab until the status bar shows it, or start again with
`claude "/next-step"`.

**When you are asked about edits.** Files listed in the approved Code Plan, and their tests, are
edited without asking. Claude shows you that list when it starts building. Any other file needs
your approval.

## What is enforced

| Rule | How |
|---|---|
| Statuses, dates, plan text and reviews are written by the script only | `.workflow/wf.py` |
| The recorded plan is the text you approved, and the review is the reviewer's own text | Saved by hooks. If that fails, Claude may supply the text with your approval, and the record says "copied by the model" |
| A session that planned a step cannot build it | Hooks |
| A step completes only after a passing review of the current code | `wf.py finish` |
| Completed plans and approved text never change | Hooks |
| `baseline/` is read-only after onboarding | Hooks |
| No git commands that write; no pip, sudo, `rm -rf`, curl, wget, chmod or chown | `.claude/settings.json` and hooks |
| Claude cannot change the hooks, settings, script or state | Hooks |

**Limit.** A command filter reduces mistakes. It is not a security boundary: a program that
Claude runs can still write files. After each shell command, a second check compares the
protected files with a copy taken before it, and tells you and Claude about any change. It does
not cover commands left running in the background. For real isolation, use a container.

## The script

Claude runs these. You can run them too, with `python3 .workflow/wf.py <command>`.

| Command | What it does |
|---|---|
| `next` | Prints the state and the current role's instructions |
| `status` | Prints only the state |
| `onboard` | Records step 000 |
| `record "<title>"` | Creates the next step plan from the approved text |
| `revise` | Adds an approved change to the current plan |
| `start` | Starts or resumes building |
| `implemented` | Hands the step over for review |
| `finish` | Records a passing review and completes the step |
| `reopen` | Sends a step back to building |
| `rollback <step>` | Shows the effect. With `--yes`, marks later steps as rolled back. Never changes code |
| `migrate` | Builds the state file from a version 22 project |

## Folders

| Path | Purpose |
|---|---|
| `AGENTS.md` | Instructions Claude reads in every session. Keep it short |
| `CLAUDE.md` | Loads `AGENTS.md` |
| `.claude/` | Settings, hooks, skills and the two subagents |
| `.workflow/` | The script, its rules (`policy.py`), roles, templates and tests |
| `plans/` | Goal, discovery notes, state and one file per step |
| `src/`, `tests/`, `scripts/` | Your code |
| `docs/` | Reference material and outputs |
| `baseline/` | Optional: the original code, for comparison |
| `samples/` | Optional: examples of the style you want |

## Adjusting it

- **Another language:** discovery records the language and the test and lint commands in
  `AGENTS.md`. Those tools ask each time. Move the ones you use daily from `ask` to `allow` in
  `.claude/settings.json`.
- **Tools:** tools the workflow does not use are refused in `.claude/settings.json`, which also
  keeps their descriptions out of Claude's context. To use one, delete its line. Do not refuse
  `ToolSearch`: it loads other tools only when needed, so refusing it loads them all at the
  start.
- **Reviewer's model:** set `model:` in `.claude/agents/reviewer.md`. A different model may catch
  what the first one missed.
- **"Clear context" when approving a plan:** the project turns this option off, because Claude
  Code then does not hand the approved plan to the hooks.

## Maintaining the template

Claude cannot edit the hooks, settings or `.workflow/` in a normal session. To let it, start one
session with the hooks off:

```bash
claude --settings '{"disableAllHooks": true}'
```

Do not run `/start` in that session: it would onboard the template itself. Run the tests after
any change (about a minute):

```bash
python3 -m unittest discover -s .workflow/tests
```

They also fail if the instruction files grow past their size limits.

## If something goes wrong

- **An action was refused.** The message says why and what to run next. If the rule is wrong for
  your project, change `.workflow/policy.py` yourself.
- **"plans/state.json is damaged" or "missing".** Restore it with
  `git checkout -- plans/state.json`.
- **The state and a plan file disagree.** One was edited by hand. Correct the wrong one.
- **"No review was captured."** The reviewer may still be running. Wait for it, or run it again.
- **Hooks do not seem to run.** Check that `python3` works in the same terminal and that you
  started in the root folder. `claude --debug` shows what the hooks return.
