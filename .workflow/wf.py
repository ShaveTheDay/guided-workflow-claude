#!/usr/bin/env python3
"""Workflow script: records plans, moves steps between statuses, writes dates.

Run ``python3 .workflow/wf.py --help`` for the commands. Claude decides what
to do; this script does the bookkeeping and refuses steps out of order.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import store  # noqa: E402
from store import CAPTURED, COPIED, Project, StateError, now  # noqa: E402

WF = "python3 .workflow/wf.py"
ROLES = {
    "planned": "implementer",
    "in-progress": "implementer",
    "implemented": "reviewer",
    "completed": "planner",
    "rolled-back": "planner",
}
FIRST = "step-000-initial.md"


class Refused(Exception):
    """A command that cannot run now: the reason and the next command."""


def refuse(reason: str, then: str) -> Refused:
    """Return a refusal with one reason and one next action."""
    return Refused(f"Refused: {reason}\nNext: {then}")


def session() -> str | None:
    """Return the harness's session ID, or None in the user's own terminal."""
    return os.environ.get("CLAUDE_CODE_SESSION_ID")


# ----- Reading state -----


def describe(project: Project) -> str:
    """Return the project state in a few lines."""
    data = project.state()
    if not data["onboarded"]:
        return "State: not onboarded. Role: Discoverer."
    name, status = project.active()
    kind = project.session_kind(session())
    role = ROLES[status].capitalize()
    lines = [f"State: plans/{name} is `{status}`. Role: {role}. Session: {kind}."]
    if kind == "planning" and status in store.OPEN:
        lines = [
            f"State: plans/{name} is `{status}`, and this session has planned it.",
            "Finish filling in the step plan, then tell the user to run /clear and "
            "/next-step. Do not build here.",
        ]
    return "\n".join(lines)


def cmd_status(project: Project, _: argparse.Namespace) -> str:
    """Print the state."""
    return describe(project)


def cmd_next(project: Project, _: argparse.Namespace) -> str:
    """Print the state and the current role's instructions."""
    try:
        text = describe(project)
        data = project.state()
        status = project.active()[1]
    except StateError as e:
        return f"Stop: {e}\nDo nothing else until this is repaired."
    if (
        data["onboarded"]
        and status in store.OPEN
        and (project.session_kind(session()) == "planning")
    ):
        return text
    role = ROLES[status] if status else "discoverer"
    body = (HERE / "roles" / f"{role}.md").read_text(encoding="utf-8")
    return f"{text}\n\n{body}"


# ----- Approved text -----


def approved_text(
    project: Project, args: argparse.Namespace, then: str
) -> tuple[str, str]:
    """Return the newly approved plan and where the text came from."""
    pending = project.load_run("pending-plan.json")
    if pending.get("plan"):
        return pending["plan"], f"{CAPTURED} at {pending['captured']}"
    if args.from_file:
        return read_file(project, args.from_file), COPIED
    raise refuse(
        "no newly approved plan was captured.",
        f"Get the plan approved in plan mode, then run {WF} {then}. If it was "
        "approved and not captured, write the exact text to a file and add "
        "--from-file <path>.",
    )


def read_file(project: Project, name: str) -> str:
    """Return the text of a file named on the command line."""
    text = project.read(name)
    if not text or not text.strip():
        raise refuse(
            f"{name} is missing or empty.", "Write the text to the file first."
        )
    return text


def fill(template: str, values: dict[str, str]) -> str:
    """Return a template with its ``{{NAME}}`` markers replaced in one pass."""
    text = (HERE / "templates" / template).read_text(encoding="utf-8")
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: values[m.group(1)], text)


def plan_block(kind: str, text: str, source: str) -> str:
    """Return an approval or revision block for the Approved Plan section."""
    return f"### {kind} — {now()}\n\n_Text {source}._\n\n{store.demote(text)}"


# ----- Commands that change state -----


def cmd_onboard(project: Project, args: argparse.Namespace) -> str:
    """Record step 000 and mark the project as onboarded."""
    data = project.state()
    if data["onboarded"]:
        raise refuse("this project is already onboarded.", f"{WF} next")
    goal = project.read("plans/000-goal.md") or ""
    goal_text = store.section(goal, "Goal").strip().strip("-").strip()
    if store.is_blank(goal_text):
        raise refuse(
            "plans/000-goal.md does not hold the goal yet.",
            f"Write it, then run {WF} onboard",
        )
    if store.is_blank(
        store.section(project.read("plans/000-discovery.md") or "", "1.")
    ):
        raise refuse(
            "plans/000-discovery.md is not filled in yet.",
            f"Write it, then run {WF} onboard",
        )
    if "_[set during discovery]_" in (project.read("AGENTS.md") or ""):
        raise refuse(
            "AGENTS.md still has empty project fields.",
            f"Fill in the name and goal, then run {WF} onboard",
        )
    plan, source = approved_text(project, args, "onboard")
    text = fill(
        "step-000.md",
        {
            "CREATED": now(),
            "GOAL": store.demote(goal_text),
            "PLAN": plan_block("Approved", plan, source),
        },
    )
    data.update(onboarded=True, active=FIRST, steps={FIRST: "completed"})
    save_plan(project, FIRST, text, data)
    project.clear_run("pending-plan.json")
    return (
        f"Recorded plans/{FIRST}. Onboarding is complete.\nNext: suggest a git commit for "
        "the user to run, then ask them to run /clear and /next-step."
    )


def cmd_record(project: Project, args: argparse.Namespace) -> str:
    """Create the next step plan from the approved text."""
    data = project.state()
    if not data["onboarded"]:
        raise refuse("the project is not onboarded yet.", f"{WF} next")
    name, status = project.active()
    if status in store.OPEN:
        raise refuse(f"{name} is still {status}.", f"Finish that step first. {WF} next")
    title = " ".join(args.title).strip()
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50].strip("-")
    if not slug:
        raise refuse(
            "the title has no letters or digits.", f'{WF} record "<short title>"'
        )
    plan, source = approved_text(project, args, 'record "<title>"')
    number = max(step_number(s) for s in data["steps"]) + 1
    new = f"step-{number:03d}-{slug}.md"
    text = fill(
        "step.md",
        {
            "NUMBER": f"{number:03d}",
            "TITLE": title.replace("|", "/"),
            "PREVIOUS": name or "none",
            "CREATED": now(),
            "PLAN": plan_block("Approved", plan, source),
        },
    )
    data["active"] = new
    data["steps"][new] = "planned"
    save_plan(project, new, text, data)
    lock_to_planning(project)
    project.clear_run("pending-plan.json", "review.json")
    return (
        f"Recorded plans/{new} (text {source}).\nNext: replace every placeholder above "
        "Approved Plan, using the approved plan and the user's answers. List every file to "
        "change in the Code Plan. Then stop: ask the user to run /clear and /next-step."
    )


def cmd_revise(project: Project, args: argparse.Namespace) -> str:
    """Append an approved revision and lock the session to planning."""
    name, status = project.active()
    if status not in ("planned", "in-progress"):
        raise refuse(
            f"the active step is {status or 'not recorded'}, so it cannot be revised.",
            f"{WF} next",
        )
    plan, source = approved_text(project, args, "revise")
    text = (project.read(f"plans/{name}") or "").rstrip()
    text += "\n\n" + plan_block("Plan Revision", plan, source)
    save_plan(project, name, text)
    lock_to_planning(project)
    project.clear_run("pending-plan.json", "review.json")
    return (
        f"Added the revision to plans/{name} (text {source}).\nNext: update the tasks, Code "
        "Plan and Verification Criteria to match it. Then stop: ask the user to run /clear "
        "and /next-step."
    )


def cmd_start(project: Project, _: argparse.Namespace) -> str:
    """Move a planned step to in-progress, or resume one."""
    name, status = project.active()
    if status not in ("planned", "in-progress"):
        raise refuse(f"the active step is {status or 'not recorded'}.", f"{WF} next")
    if project.session_kind(session()) == "planning":
        raise refuse(
            "this session planned the step, and building needs a fresh one.",
            "Ask the user to run /clear, then /next-step.",
        )
    text = project.read(f"plans/{name}") or ""
    files = store.listed_files(text)
    if status == "planned":
        plan = store.section(text, "Code Plan")
        for label, body in (
            ("Objective", store.section(text, "Objective")),
            (
                "Files to Create / Modify table",
                store.subsection(plan, "Files to Create / Modify"),
            ),
            ("Verification Criteria", store.section(text, "Verification Criteria")),
        ):
            if store.is_blank(body):
                raise refuse(
                    f"{label} in plans/{name} is empty.",
                    f"Fill it in from the Approved Plan section, then run {WF} start",
                )
        move(project, "in-progress")
    project.clear_run("pending-plan.json")
    return (
        f"plans/{name} is in-progress.\nFiles that can be edited without asking, with their "
        f"tests: {', '.join(files) or 'none'}\nNext: tell the user that list, then do the "
        f"first open task. When all are done: {WF} implemented"
    )


def cmd_implemented(project: Project, _: argparse.Namespace) -> str:
    """Move the step to implemented."""
    name = need(project, "in-progress")
    text = project.read(f"plans/{name}") or ""
    plan = store.section(text, "Code Plan")
    for label, body in (
        (
            "Deviations from Approved Plan",
            store.subsection(plan, "Deviations from Approved Plan"),
        ),
        ("Session State", store.section(text, "Session State")),
    ):
        if store.is_blank(body):
            raise refuse(
                f"{label} in plans/{name} is empty.",
                f'Fill it in ("None" is an answer), then run {WF} implemented',
            )
    move(project, "implemented")
    project.clear_run("review.json", "pending-plan.json")
    return (
        f"plans/{name} is implemented.\nNext: run the `reviewer` subagent with the path "
        f"plans/{name} and nothing else. Wait until it has "
        f"finished; it may run in the background. Show the user its report. PASS: {WF} finish. "
        f"FAIL: {WF} reopen"
    )


def cmd_finish(project: Project, args: argparse.Namespace) -> str:
    """Record a passing review and complete the step."""
    name = need(project, "implemented")
    review = find_review(project, args, name)
    if not review:
        raise refuse(
            "no review of this step was captured.",
            f"Run the `reviewer` subagent on plans/{name}, or wait if it is still "
            f"running. Then {WF} finish",
        )
    if review["verdict"] != "PASS":
        raise refuse(
            f"the latest review's verdict is {review['verdict']}.", f"{WF} reopen"
        )
    if review["fingerprint"] != project.fingerprint():
        raise refuse(
            "the code changed after the review.",
            f"Run the `reviewer` subagent again, then {WF} finish",
        )
    move(project, "completed", "review passed", review)
    project.clear_run("review.json", "pending-plan.json")
    return (
        f"plans/{name} is completed, with the review recorded.\nNext: suggest a git commit "
        "with a message for the user to run, then ask them to run /clear and /next-step."
    )


def cmd_reopen(project: Project, args: argparse.Namespace) -> str:
    """Return a step whose review failed to in-progress."""
    name = need(project, "implemented")
    review = find_review(project, args, name)
    if (
        review
        and review["verdict"] == "PASS"
        and (review["fingerprint"] == project.fingerprint())
    ):
        raise refuse("the latest review passed.", f"{WF} finish")
    note = f"review: {review['verdict']}" if review else "reopened without a review"
    move(project, "in-progress", note, review)
    project.clear_run("review.json", "pending-plan.json")
    return (
        f"plans/{name} is in-progress again.\nNext: tell the user what must change, fix it, "
        f"then run {WF} implemented"
    )


def cmd_rollback(project: Project, args: argparse.Namespace) -> str:
    """Mark later steps as rolled back and activate an earlier one."""
    data = project.state()
    wanted = re.match(r"^(?:step-)?(\d+)", args.step)
    target = next(
        (s for s in data["steps"] if wanted and step_number(s) == int(wanted[1])), None
    )
    if not target or data["steps"][target] != "completed":
        done = ", ".join(s[5:8] for s, v in data["steps"].items() if v == "completed")
        raise refuse(
            f"{args.step} is not a completed step.",
            f"{WF} rollback <step>, with one of: {done or 'none'}",
        )
    later = [
        s
        for s in data["steps"]
        if step_number(s) > step_number(target) and data["steps"][s] != "rolled-back"
    ]
    if not later:
        raise refuse(f"no later steps follow {target}.", f"{WF} next")
    if not args.yes:
        raise refuse(
            f"the user has not confirmed. This would mark as rolled back: "
            f"{', '.join(later)}; and make {target} the active step. Code is not "
            "changed.",
            f"Ask the user. If they agree: {WF} rollback {args.step} --yes",
        )
    for name in later:
        text = store.set_status(
            project.read(f"plans/{name}") or "", "rolled-back", f"back to {target}"
        )
        data["steps"][name] = "rolled-back"
        store.write_text(project.plans / name, text)
    data["active"] = target
    project.save_state(data)
    project.clear_run("review.json", "pending-plan.json")
    return (
        f"plans/{target} is the active step. Rolled back: {', '.join(later)}.\nNext: use git "
        "log and git diff to list the code to revert, and suggest the commands for the user "
        "to run. Then plan a new step that says what was rolled back and why."
    )


def cmd_migrate(project: Project, _: argparse.Namespace) -> str:
    """Build the state file from a version 22 project."""
    if project.state_file.exists():
        raise refuse("plans/state.json already exists.", f"{WF} next")
    current = (project.read("plans/CURRENT_PLAN") or "").strip().splitlines()
    old = project.read(".claude/CLAUDE.md") or ""
    flag = re.search(r"\*\*Onboarded:\*\*\s*`?(true|false)", old)
    if not current or not flag:
        raise refuse(
            "plans/CURRENT_PLAN or the Onboarded line in .claude/CLAUDE.md is missing.",
            "Ask the user to restore both files from git.",
        )
    data = {"version": 1, "onboarded": flag[1] == "true", "active": None, "steps": {}}
    if data["onboarded"]:
        for path in sorted(project.plans.glob("step-*.md")):
            status = store.plan_status(path.read_text(encoding="utf-8"))
            if status not in store.STATUSES or not re.match(r"step-\d+", path.name):
                raise refuse(
                    f"plans/{path.name} has no valid status (found: {status}).",
                    f"Ask the user to correct its Status row, then run {WF} migrate",
                )
            data["steps"][path.name] = status
        data["active"] = current[0].strip()
        if data["active"] not in data["steps"]:
            raise refuse(
                f"CURRENT_PLAN names {data['active']}, which does not exist.",
                "Ask the user to correct it.",
            )
    project.save_state(data)
    count = len(data["steps"])
    return (
        f"Wrote plans/state.json: {count} step(s), active: {data['active'] or 'none'}.\nNext: "
        "tell the user to continue with the steps after `migrate` in MIGRATION.md."
    )


# ----- Helpers -----


def step_number(name: str) -> int:
    """Return the number in a step plan's filename."""
    m = re.match(r"step-(\d+)", name)
    return int(m.group(1)) if m else -1


def need(project: Project, status: str) -> str:
    """Return the active plan's name, or refuse if its status differs."""
    name, actual = project.active()
    if actual != status:
        raise refuse(
            f"the active step is {actual or 'not recorded'}, not {status}.",
            f"{WF} next",
        )
    return name or ""


def save_plan(project: Project, name: str, text: str, data: dict | None = None) -> None:
    """Write a plan file, then the state that refers to it."""
    store.write_text(project.plans / name, text.rstrip() + "\n")
    if data:
        project.save_state(data)


def move(
    project: Project, status: str, note: str = "", review: dict | None = None
) -> None:
    """Change the active step's status in its file and in the state."""
    data = project.state()
    name = data["active"]
    text = project.read(f"plans/{name}") or ""
    if review:
        text = store.add_to_section(
            text,
            "Reviews",
            f"\n### Review — {review['captured']}\n\n_Text {review['source']}._"
            f"\n\n{store.demote(review['report'])}",
        )
    data["steps"][name] = status
    save_plan(project, name, store.set_status(text, status, note), data)


def find_review(project: Project, args: argparse.Namespace, name: str) -> dict | None:
    """Return the captured review of this step, or one copied by the model."""
    review = project.load_run("review.json")
    if review.get("step") == name:
        return review
    if args.from_file:
        return make_review(project, name, read_file(project, args.from_file), COPIED)
    return None


def make_review(project: Project, step: str | None, report: str, source: str) -> dict:
    """Return a review record. Any FAIL line makes the verdict FAIL."""
    found = re.findall(r"^\W*Verdict\W*\s*(PASS|FAIL)\W*$", report, re.MULTILINE)
    verdict = "FAIL" if "FAIL" in found else "PASS" if found else "UNREADABLE"
    return {
        "step": step,
        "verdict": verdict,
        "report": report,
        "source": source,
        "captured": now(),
        "fingerprint": project.fingerprint(),
    }


def lock_to_planning(project: Project) -> None:
    """Mark the calling session as a planning session."""
    if session():
        project.set_session(session(), "planning")


def main(argv: list[str] | None = None) -> int:
    """Run one command. Return 0, or 1 if it was refused."""
    parser = argparse.ArgumentParser(
        prog="wf", description="Step workflow bookkeeping."
    )
    subs = parser.add_subparsers(dest="command", required=True)
    names = (
        "next",
        "status",
        "onboard",
        "record",
        "revise",
        "start",
        "implemented",
        "finish",
        "reopen",
        "rollback",
        "migrate",
    )
    for name in names:
        func = globals()[f"cmd_{name}"]
        sub = subs.add_parser(name, help=func.__doc__, allow_abbrev=False)
        sub.set_defaults(func=func)
        if name == "record":
            sub.add_argument("title", nargs="+")
        if name in ("onboard", "record", "revise", "finish", "reopen"):
            sub.add_argument("--from-file", help="fallback: text copied by the model")
        if name == "rollback":
            sub.add_argument("step")
            sub.add_argument(
                "--yes", action="store_true", help="the user has confirmed"
            )
    args = parser.parse_args(argv)
    try:
        print(args.func(Project(HERE.parent), args))
    except Refused as e:
        print(e)
        return 1
    except StateError as e:
        print(f"Refused: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
