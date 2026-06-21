from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from game_framework.actions import Action
from game_framework.environment import LocalProjectEnvironment


class LocalProjectEnvironmentTests(unittest.TestCase):
    def test_lists_and_reads_files_under_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("VALUE = 1\n", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "config").write_text("ignored\n", encoding="utf-8")
            environment = LocalProjectEnvironment(root)

            files = environment.list_project_files()
            content = environment.read_project_file("pkg/__init__.py")

            self.assertEqual(["pkg/__init__.py"], files)
            self.assertEqual("VALUE = 1\n", content)

    def test_rejects_paths_that_escape_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            environment = LocalProjectEnvironment(tmp)

            result = environment.execute(
                Action("read_project_file", "Read outside root", {"path": "../outside.txt"})
            )

            self.assertFalse(result.ok)
            self.assertIn("escapes project root", result.error or "")


if __name__ == "__main__":
    unittest.main()
