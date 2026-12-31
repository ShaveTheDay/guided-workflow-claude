---
name: discovery
description: Clarify a new project's goal, environment, risks and plan. Run by /start; not a first command.
---

# Discovery

This is a conversation in plan mode. Write no files. Keep every answer for the onboarding plan.

Work through the phases in order. **Read a phase's file only when that phase starts.** Skip a
question if its answer is already clear, and skip a phase where the table says so.

| # | Phase | File in `references/` | Skip when |
|---|---|---|---|
| 1 | Goal and "done" test | `1-goal.md` | never |
| 2 | Environment | `2-environment.md` | never |
| 3 | Existing code | `3-baseline.md` | there is no existing code |
| 4 | Architecture | `4-architecture.md` | never |
| 5 | Edge cases and risks | `5-risks.md` | never |
| 6 | Code style | `6-style.md` | the defaults in `AGENTS.md` suit the user |
| 7 | Deep dive | `7-deep-dive.md` | the project is small and clear |
| 8 | High-level plan | `8-plan.md` | never |

**Asking:** use AskUserQuestion for questions with distinct answers, up to four related
questions per form and four options per question, with your best guess first. Ask open questions
in plain text. When you ask for confirmation, show the full text first.

## Before you return to step 5 of `/start`

- [ ] The goal, restated and confirmed
- [ ] A "done" test the user has seen in full
- [ ] Changes to the environment table, with reasons
- [ ] Existing code: files, source and version, or "none"
- [ ] Architecture, edge cases and risks
- [ ] Scope: in, out and assumptions
- [ ] 3 to 7 steps, and the scope of step 001, confirmed
- [ ] Every decision the user made
