"""Limits on the text Claude loads. Tokens are estimated as characters / 4."""

import re
import unittest

from helpers import ROOT


def tokens(*paths):
    return sum(len((ROOT / p).read_text(encoding="utf-8")) for p in paths) // 4


class Budget(unittest.TestCase):
    def test_every_session(self):
        found = [p.relative_to(ROOT) for p in ROOT.glob(".claude/skills/*/SKILL.md")]
        found += [p.relative_to(ROOT) for p in ROOT.glob(".claude/agents/*.md")]
        described = sum(
            len(m.group())
            for p in found
            for m in [
                re.search(
                    r"^description: .*$", (ROOT / p).read_text(encoding="utf-8"), re.M
                )
            ]
        )
        self.assertLessEqual(tokens("AGENTS.md", "CLAUDE.md") + described // 4, 1500)

    def test_step_template(self):
        self.assertLessEqual(tokens(".workflow/templates/step.md"), 1200)

    def test_roles(self):
        roles = list((ROOT / ".workflow/roles").glob("*.md"))
        self.assertEqual(len(roles), 4)
        for path in roles:
            self.assertLess(tokens(path.relative_to(ROOT)), 600, path.name)

    def test_discovery(self):
        base = ".claude/skills/discovery"
        phases = sorted((ROOT / base / "references").glob("*.md"))
        self.assertEqual(len(phases), 8)
        for path in [ROOT / base / "SKILL.md", *phases]:
            self.assertLessEqual(tokens(path.relative_to(ROOT)), 1000, path.name)
