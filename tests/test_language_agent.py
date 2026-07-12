from __future__ import annotations

import json
import unittest

from game_framework import (
    Action,
    ActionError,
    ActionRegistry,
    AgentFunctionCallingActionLanguage,
    AgentJsonActionLanguage,
    Environment,
    Goal,
    JsonAgentLanguage,
    LanguageAgent,
    Memory,
    Prompt,
)


class LanguageAgentTests(unittest.TestCase):
    def test_language_agent_runs_until_terminal_action(self) -> None:
        prompts: list[Prompt] = []
        responses = iter(
            [
                json.dumps({"tool": "echo", "args": {"message": "hello"}}),
                json.dumps({"tool": "finish", "args": {}}),
            ]
        )
        registry = ActionRegistry(
            [
                Action(
                    name="echo",
                    function=lambda message: {"echo": message},
                    description="Echo a message",
                    parameters={
                        "type": "object",
                        "properties": {"message": {"type": "string"}},
                        "required": ["message"],
                    },
                ),
                Action(
                    name="finish",
                    function=lambda: "done",
                    description="Finish the task",
                    parameters={"type": "object", "properties": {}, "required": []},
                    terminal=True,
                ),
            ]
        )

        def generate_response(prompt: Prompt) -> str:
            prompts.append(prompt)
            return next(responses)

        agent = LanguageAgent(
            goals=[Goal(1, "respond", "Respond with an echo and then finish")],
            agent_language=JsonAgentLanguage(),
            action_registry=registry,
            generate_response=generate_response,
            environment=Environment(),
        )

        memory = agent.run("Say hello", max_iterations=5)
        memories = memory.get_memories()

        self.assertEqual(2, len(prompts))
        self.assertEqual({"type": "user", "content": "Say hello"}, memories[0])
        self.assertIn('"tool": "echo"', memories[1]["content"])
        self.assertIn('"result": {"echo": "hello"}', memories[2]["content"])
        self.assertIn('"tool": "finish"', memories[3]["content"])
        self.assertIn('"result": "done"', memories[4]["content"])

    def test_prompt_includes_goals_actions_environment_and_memory(self) -> None:
        language = JsonAgentLanguage()
        registry = ActionRegistry(
            [
                Action(
                    name="finish",
                    function=lambda: "done",
                    description="Finish the task",
                    parameters={"type": "object", "properties": {}, "required": []},
                    terminal=True,
                )
            ]
        )
        memory = Memory()
        memory.add_memory({"type": "user", "content": "Do the task"})

        prompt = language.construct_prompt(
            actions=registry.get_actions(),
            environment=Environment(),
            goals=[Goal(2, "second", "Later"), Goal(1, "first", "First")],
            memory=memory,
        )
        rendered = prompt.render()

        self.assertIn("1. first: First", rendered)
        self.assertIn('"name": "finish"', rendered)
        self.assertIn("Environment: Environment", rendered)
        self.assertIn("Do the task", rendered)

    def test_invalid_response_is_rejected(self) -> None:
        language = JsonAgentLanguage()

        with self.assertRaises(ValueError):
            language.parse_response("not json")

    def test_unknown_action_is_rejected(self) -> None:
        agent = LanguageAgent(
            goals=[Goal(1, "test", "Test unknown actions")],
            agent_language=JsonAgentLanguage(),
            action_registry=ActionRegistry(),
            generate_response=lambda prompt: json.dumps({"tool": "missing", "args": {}}),
            environment=Environment(),
        )

        with self.assertRaises(ActionError):
            agent.run("Use a missing tool", max_iterations=1)

    def test_json_action_language_parses_markdown_action_block(self) -> None:
        language = AgentJsonActionLanguage()
        response = """Let me inspect the file.

```action
{
  "tool": "read_file",
  "args": {"file_path": "file.txt"}
}
```"""

        invocation = language.parse_response(response)

        self.assertEqual(
            {"tool": "read_file", "args": {"file_path": "file.txt"}},
            invocation,
        )

    def test_json_action_language_prompt_lists_available_tools(self) -> None:
        language = AgentJsonActionLanguage()
        action = Action(
            name="read_file",
            function=lambda file_path: file_path,
            description="Read a file",
            parameters={
                "type": "object",
                "properties": {"file_path": {"type": "string"}},
                "required": ["file_path"],
            },
        )

        prompt = language.construct_prompt(
            actions=[action],
            environment=Environment(),
            goals=[Goal(1, "read", "Read files")],
            memory=Memory(),
        )
        rendered = prompt.render()

        self.assertIn("Available Tools", rendered)
        self.assertIn("```action", rendered)
        self.assertIn('"name": "read_file"', rendered)

    def test_function_calling_language_builds_tool_descriptions(self) -> None:
        language = AgentFunctionCallingActionLanguage()
        action = Action(
            name="terminate",
            function=lambda message: message,
            description="Terminate the task",
            parameters={
                "type": "object",
                "properties": {"message": {"type": "string"}},
                "required": ["message"],
            },
            terminal=True,
        )

        prompt = language.construct_prompt(
            actions=[action],
            environment=Environment(),
            goals=[Goal(1, "finish", "Finish cleanly")],
            memory=Memory(),
        )

        self.assertEqual("function", prompt.tools[0]["type"])
        self.assertEqual("terminate", prompt.tools[0]["function"]["name"])
        self.assertIn("Finish cleanly", prompt.render())

    def test_function_calling_language_falls_back_to_terminate(self) -> None:
        language = AgentFunctionCallingActionLanguage()

        invocation = language.parse_response("I am done with the task.")

        self.assertEqual(
            {"tool": "terminate", "args": {"message": "I am done with the task."}},
            invocation,
        )


if __name__ == "__main__":
    unittest.main()
