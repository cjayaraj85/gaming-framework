from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path

from game_framework.proactive_coder import (
    build_proactive_coder,
    choose_files_to_read,
    propose_feature_ideas,
)
from game_framework.environment import LocalProjectEnvironment


class AutoSelectEnvironment(LocalProjectEnvironment):
    def ask_user_to_select_feature(self, choices: list[str]) -> str:
        return choices[0]


class ProactiveCoderTests(unittest.TestCase):
    def test_choose_files_to_read_respects_max_files(self) -> None:
        files = [
            "pkg/__init__.py",
            "pkg/core.py",
            "pkg/actions.py",
            "README.md",
            "pyproject.toml",
            "notes.txt",
        ]

        selected = choose_files_to_read(files, random.Random(1), max_files=3)

        self.assertLessEqual(len(selected), 3)
        self.assertTrue(all(path in files for path in selected))

    def test_proposes_three_small_feature_ideas(self) -> None:
        ideas = propose_feature_ideas(["pkg/__init__.py"], [])

        self.assertEqual(3, len(ideas))
        self.assertTrue(all(1 <= len(idea.changes) <= 2 for idea in ideas))

    def test_agent_can_apply_selected_feature_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            agent = build_proactive_coder(root, seed=0)
            agent.environment = AutoSelectEnvironment(root)

            steps = agent.run(max_steps=12)

            edit_steps = [step for step in steps if step.action.name == "edit_project_file"]
            self.assertEqual(1, len(edit_steps))
            self.assertTrue((root / "README.md").is_file())
            self.assertIn("Proposed features", agent.memory.render())

    def test_dry_run_stops_before_editing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            agent = build_proactive_coder(root, seed=0, dry_run=True)

            steps = agent.run(max_steps=12)

            self.assertFalse(any(step.action.name == "edit_project_file" for step in steps))
            self.assertFalse((root / "README.md").exists())
            self.assertIn("Dry run enabled", agent.memory.render())


if __name__ == "__main__":
    unittest.main()
