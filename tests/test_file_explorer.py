from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from game_framework import Environment, Prompt
from game_framework.file_explorer import build_file_explorer_actions, build_file_explorer_agent
from game_framework.language import AgentFunctionCallingActionLanguage


class FileExplorerTests(unittest.TestCase):
    def test_file_explorer_actions_list_read_and_terminate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("print('hello')\n", encoding="utf-8")
            (root / "notes.md").write_text("# Notes\n", encoding="utf-8")
            registry = build_file_explorer_actions(root)
            environment = Environment()

            list_result = environment.execute_action(registry.get_action("list_files"), {})
            read_result = environment.execute_action(
                registry.get_action("read_file"),
                {"file_name": "main.py"},
            )
            missing_result = environment.execute_action(
                registry.get_action("read_file"),
                {"file_name": "missing.py"},
            )
            terminate_action = registry.get_action("terminate")
            terminate_result = environment.execute_action(
                terminate_action,
                {"message": "Finished exploring files."},
            )

            self.assertEqual(["main.py", "notes.md"], list_result["result"])
            self.assertEqual("print('hello')\n", read_result["result"])
            self.assertEqual("Error: missing.py not found.", missing_result["result"])
            self.assertTrue(terminate_action.terminal)
            self.assertEqual("Finished exploring files.", terminate_result["result"])

    def test_file_explorer_agent_runs_with_tool_name_responses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("def main():\n    return 'ok'\n", encoding="utf-8")
            responses = iter(
                [
                    'I will inspect the directory.\n{"tool_name": "list_files", "args": {}}',
                    json.dumps({"tool_name": "read_file", "args": {"file_name": "main.py"}}),
                    json.dumps(
                        {
                            "tool_name": "terminate",
                            "args": {"message": "main.py defines a main function."},
                        }
                    ),
                ]
            )

            def generate_response(prompt: Prompt) -> str:
                self.assertIn("tool_name", prompt.render())
                return next(responses)

            agent = build_file_explorer_agent(generate_response=generate_response, root=root)

            memory = agent.run("Summarize Python files", max_iterations=5)
            memory_contents = "\n".join(str(item["content"]) for item in memory.get_memories())

            self.assertIn('"tool_name": "list_files"', memory_contents)
            self.assertIn("def main()", memory_contents)
            self.assertIn("main.py defines a main function.", memory_contents)

    def test_function_calling_language_normalizes_tool_name(self) -> None:
        language = AgentFunctionCallingActionLanguage()

        invocation = language.parse_response(
            'Sure.\n{"tool_name": "terminate", "args": {"message": "done"}}'
        )

        self.assertEqual({"tool": "terminate", "args": {"message": "done"}}, invocation)


if __name__ == "__main__":
    unittest.main()
