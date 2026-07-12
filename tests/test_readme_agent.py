from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game_framework import Environment, Prompt
from game_framework.readme_agent import (
    build_readme_agent,
    build_readme_agent_actions,
    build_readme_agent_goals,
    extract_readme_from_memory_items,
)


class ReadmeAgentTests(unittest.TestCase):
    def test_readme_agent_goals_match_task(self) -> None:
        goals = build_readme_agent_goals()

        self.assertEqual(["Gather Information", "Terminate"], [goal.name for goal in goals])
        self.assertTrue(all(goal.priority == 1 for goal in goals))

    def test_readme_agent_actions_list_python_files_and_read_contents(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("def run():\n    return 'ok'\n", encoding="utf-8")
            (root / "README.md").write_text("# Existing\n", encoding="utf-8")
            registry = build_readme_agent_actions(root)
            environment = Environment()

            list_result = environment.execute_action(registry.get_action("list_project_files"), {})
            read_result = environment.execute_action(
                registry.get_action("read_project_file"),
                {"name": "app.py"},
            )
            missing_result = environment.execute_action(
                registry.get_action("read_project_file"),
                {"name": "missing.py"},
            )
            terminate_action = registry.get_action("terminate")
            terminate_result = environment.execute_action(
                terminate_action,
                {"message": "# Project\n\nGenerated README."},
            )

            self.assertEqual(["app.py"], list_result["result"])
            self.assertIn("def run()", read_result["result"])
            self.assertEqual("Error: missing.py not found.", missing_result["result"])
            self.assertTrue(terminate_action.terminal)
            self.assertEqual("# Project\n\nGenerated README.\nTerminating...", terminate_result["result"])

    def test_readme_agent_runs_until_readme_termination(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("def run():\n    return 'ok'\n", encoding="utf-8")
            responses = iter(
                [
                    json.dumps({"tool_name": "list_project_files", "args": {}}),
                    json.dumps({"tool_name": "read_project_file", "args": {"name": "app.py"}}),
                    json.dumps(
                        {
                            "tool_name": "terminate",
                            "args": {
                                "message": (
                                    "# Project\n\n"
                                    "This project contains app.py with a run function."
                                )
                            },
                        }
                    ),
                ]
            )

            def generate_response(prompt: Prompt) -> str:
                self.assertIn("list_project_files", prompt.render())
                self.assertIsNotNone(prompt.tools)
                return next(responses)

            agent = build_readme_agent(generate_response=generate_response, root=root)
            final_memory = agent.run("Write a README for this project.", max_iterations=5)
            readme = extract_readme_from_memory_items(final_memory.get_memories())

            self.assertEqual(
                "# Project\n\nThis project contains app.py with a run function.",
                readme,
            )

    def test_extract_readme_returns_none_when_no_termination_result_exists(self) -> None:
        self.assertIsNone(extract_readme_from_memory_items([{"content": "not json"}]))


if __name__ == "__main__":
    unittest.main()
