from __future__ import annotations

import unittest
from typing import Literal, Optional

from game_framework import Action, ActionRegistry, Environment
from game_framework.tool_decorator import (
    action_from_function,
    build_action_registry,
    clear_registered_tools,
    get_json_type,
    get_tool_metadata,
    register_tool,
    tools,
    tools_by_tag,
)


class ToolDecoratorTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_registered_tools()

    def tearDown(self) -> None:
        clear_registered_tools()

    def test_register_tool_extracts_metadata_from_signature_and_docstring(self) -> None:
        @register_tool(tags=["file_operations"])
        def read_file(file_path: str, encoding: str = "utf-8") -> str:
            """Reads and returns the content of a file."""

            return f"{file_path}:{encoding}"

        metadata = tools["read_file"]

        self.assertIs(read_file, metadata["function"])
        self.assertEqual("Reads and returns the content of a file.", metadata["description"])
        self.assertEqual(["file_operations"], metadata["tags"])
        self.assertFalse(metadata["terminal"])
        self.assertEqual(["file_path"], metadata["parameters"]["required"])
        self.assertEqual("string", metadata["parameters"]["properties"]["file_path"]["type"])
        self.assertEqual("utf-8", metadata["parameters"]["properties"]["encoding"]["default"])
        self.assertEqual(["read_file"], tools_by_tag["file_operations"])

    def test_register_tool_supports_overrides_and_terminal_actions(self) -> None:
        override = {
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
        }

        @register_tool(
            tool_name="finish",
            description="Finish the task",
            parameters_override=override,
            terminal=True,
            tags=["control"],
        )
        def terminate(message: str) -> str:
            return message

        action = action_from_function(terminate)

        self.assertEqual("finish", action.name)
        self.assertEqual("Finish the task", action.description)
        self.assertEqual(override, action.parameters)
        self.assertTrue(action.terminal)

    def test_build_action_registry_filters_by_tag(self) -> None:
        @register_tool(tags=["math"])
        def add(left: int, right: int) -> int:
            """Add two integers."""

            return left + right

        @register_tool(tags=["text"])
        def echo(message: str) -> str:
            """Echo text."""

            return message

        registry = build_action_registry(tags=["math"])
        action = registry.get_action("add")

        self.assertIsNotNone(action)
        self.assertIsNone(registry.get_action("echo"))
        self.assertEqual(5, Environment().execute_action(action, {"left": 2, "right": 3})["result"])

    def test_action_registry_can_be_created_from_tags(self) -> None:
        @register_tool(tags=["file_operations", "read"])
        def read_file(file_path: str) -> str:
            """Read a file."""

            return file_path

        @register_tool(tags=["file_operations", "write"])
        def write_file(file_path: str, content: str) -> str:
            """Write a file."""

            return f"{file_path}:{content}"

        @register_tool(tags=["database", "read"])
        def query_database(query: str) -> list[dict]:
            """Query a database."""

            return [{"query": query}]

        file_registry = ActionRegistry(tags=["file_operations"])
        read_registry = ActionRegistry(tags=["read"])

        self.assertEqual(["read_file", "write_file"], [action.name for action in file_registry.get_actions()])
        self.assertEqual(["read_file", "query_database"], [action.name for action in read_registry.get_actions()])
        self.assertIsNone(file_registry.get_action("query_database"))

    def test_action_registry_combines_explicit_and_tagged_actions(self) -> None:
        @register_tool(tags=["text"])
        def echo(message: str) -> str:
            """Echo text."""

            return message

        registry = ActionRegistry(
            actions=[
                Action(
                    name="finish",
                    function=lambda: "done",
                    description="Finish",
                    parameters={"type": "object", "properties": {}, "required": []},
                    terminal=True,
                )
            ],
            tags=["text", "missing"],
        )

        self.assertIsNotNone(registry.get_action("finish"))
        self.assertIsNotNone(registry.get_action("echo"))
        self.assertEqual(["finish", "echo"], [action.name for action in registry.get_actions()])

    def test_get_tool_metadata_skips_special_context_parameters(self) -> None:
        def lookup(query: str, action_context: object, action_agent: Optional[object] = None) -> str:
            """Look up a query."""

            return query

        metadata = get_tool_metadata(lookup)

        self.assertEqual(["query"], metadata["parameters"]["required"])
        self.assertEqual(["query"], list(metadata["parameters"]["properties"]))

    def test_get_json_type_maps_common_annotations(self) -> None:
        self.assertEqual("string", get_json_type(str))
        self.assertEqual("integer", get_json_type(int))
        self.assertEqual("number", get_json_type(float))
        self.assertEqual("boolean", get_json_type(bool))
        self.assertEqual("array", get_json_type(list[str]))
        self.assertEqual("object", get_json_type(dict[str, str]))
        self.assertEqual("string", get_json_type(Optional[str]))

    def test_literal_annotations_include_enum_values(self) -> None:
        def set_mode(mode: Literal["fast", "safe"]) -> str:
            """Set the mode."""

            return mode

        metadata = get_tool_metadata(set_mode)

        self.assertEqual(
            ["fast", "safe"],
            metadata["parameters"]["properties"]["mode"]["enum"],
        )


if __name__ == "__main__":
    unittest.main()
