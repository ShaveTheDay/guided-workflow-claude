# Upgrading from version 22

Version 25 keeps everything in the project. Do part 1 in each project. Do part 2 once per
computer, after the last project is upgraded.

## 1. Each project

Finish or save your work first. Commands run in the project's root folder. `T` is the folder
where you unpacked version 25.

1. Commit everything, so that you can go back: `git add -A`, then
   `git commit -m "Before workflow v25"`.
2. If you added your own skills, agents, hooks or settings, note them. The next step replaces
   those folders.
3. Replace the workflow files. The first command after `T=` deletes the old version's folders.
   The others copy the new files in.

   ```bash
   T=~/Downloads/guided-workflow-claude
   rm -r .claude/hooks .claude/agents .claude/skills
   cp -r "$T/.claude/hooks" "$T/.claude/agents" "$T/.claude/skills" "$T/.claude/settings.json" .claude/
   cp -r "$T/.workflow" "$T/AGENTS.md" "$T/CLAUDE.md" "$T/CLAUDE.local.example.md" .
   ```

   Do **not** copy the template's `plans/` folder. It would replace your records. If your project
   already has its own `AGENTS.md` or `CLAUDE.md` in the root, merge them by hand.
4. Build the state file from your existing plans: `python3 .workflow/wf.py migrate`.
5. Move your project's details from `.claude/CLAUDE.md` to `AGENTS.md`: name, goal, changed
   environment rows, and project rules.
6. Add your own skills, agents and settings back.
7. Add these lines to `.gitignore`: `CLAUDE.local.md`, `.workflow/run/` and `!.claude/rules/`
   (the last one below the other `!.claude/` lines). Without the second line, session data is
   committed.
8. Copy the `[tool.ruff...]` sections from the template's `pyproject.toml` if you want the new
   checks for `print()` and type hints.
9. Delete the files that version 25 does not use:

   ```bash
   rm .claude/CLAUDE.md .claude/AGENTS.md plans/CURRENT_PLAN plans/PLAN_TEMPLATE.md
   rm -f .claude/session-state.json CLAUDE.global.md settings.global.json
   ```
10. Run `python3 .workflow/wf.py status`, check the result, and commit.

Existing step plans are not rewritten. A step that is in progress continues in its old format.

## 2. Your global setup

Version 22 asked you to copy two files to `~/.claude/`. They affect every project on the
computer. They may also hold your own settings, so nothing removes them for you.

1. Back up `~/.claude/CLAUDE.md` and `~/.claude/settings.json`.
2. Compare each with the version 22 original (`CLAUDE.global.md` and `settings.global.json`, in
   the template's git history).
3. If a file is identical, delete it. If not, remove only the template's entries.
4. Open Claude Code in another project. Run `/status` and `/context all`, and check that the
   template's rules are gone.

If you skip this part, the old global rules still apply. In particular, they refuse
`git stash list`, and they refuse `ToolSearch`, which makes every session load more.
