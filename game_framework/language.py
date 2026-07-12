"""Agent language abstractions for prompt construction and response parsing."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .actions import Action
from .core import Goal
from .memory import Memory


@dataclass(frozen=True)
class Prompt:
    """Prompt payload passed to an LLM adapter."""

    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] | None = None

    def render(self) -> str:
        """Render messages into readable text for simple model adapters."""

        sections = [
            f"{message.get('role', 'message')}: {message.get('content', '')}"
            for message in self.messages
        ]
        if self.tools:
            sections.append(f"tools: {json.dumps(self.tools, indent=2, default=str)}")
        return "\n\n".join(sections)


class AgentLanguage:
    """Formats GAME state for an LLM and parses the LLM's chosen action."""

    def format_goals(self, goals: list[Goal]) -> list[dict[str, Any]]:
        """Convert goals into prompt messages."""

        sorted_goals = sorted(goals, key=lambda goal: goal.priority)
        return [
            {
                "role": "system",
                "content": "Goals:\n" + "\n".join(goal.format() for goal in sorted_goals),
            }
        ]

    def format_memory(self, memory: Memory) -> list[dict[str, Any]]:
        """Convert memory items into prompt messages."""

        messages: list[dict[str, Any]] = []
        valid_roles = {"system", "user", "assistant", "tool"}
        for item in memory.get_memories():
            role = str(item.get("role") or item.get("type") or "user")
            if role not in valid_roles:
                role = "user"
            messages.append({"role": role, "content": str(item.get("content", item))})
        return messages

    def format_environment(self, environment: Any) -> list[dict[str, Any]]:
        """Convert environment context into prompt messages."""

        return [
            {
                "role": "system",
                "content": f"Environment: {environment.__class__.__name__}",
            }
        ]

    def construct_prompt(
        self,
        actions: list[Action],
        environment: Any,
        goals: list[Goal],
        memory: Memory,
    ) -> Prompt:
        """Build a prompt from goals, actions, memory, and environment."""
        raise NotImplementedError("Subclasses must implement this method")

    def parse_response(self, response: str) -> dict[str, Any]:
        """Parse an LLM response into {"tool": name, "args": {...}}."""
        raise NotImplementedError("Subclasses must implement this method")


class JsonAgentLanguage(AgentLanguage):
    """Simple language that expects the model to respond with JSON tool calls."""

    def construct_prompt(
        self,
        actions: list[Action],
        environment: Any,
        goals: list[Goal],
        memory: Memory,
    ) -> Prompt:
        action_descriptions = [
            {
                "name": action.name,
                "description": action.description,
                "parameters": action.parameters,
                "terminal": action.terminal,
            }
            for action in actions
        ]
        payload = {
            "actions": action_descriptions,
        }
        return Prompt(
            messages=[
                *self.format_goals(goals),
                *self.format_environment(environment),
                {"role": "user", "content": json.dumps(payload, indent=2, default=str)},
                *self.format_memory(memory),
                {
                    "role": "system",
                    "content": (
                        "Choose exactly one action and respond only as JSON: "
                        "{\"tool\": string, \"args\": object}."
                    ),
                },
            ]
        )

    def parse_response(self, response: str) -> dict[str, Any]:
        invocation = _parse_json_object(response)
        return _normalize_invocation(invocation)


class AgentJsonActionLanguage(AgentLanguage):
    """Language that asks for JSON inside markdown ```action blocks."""

    action_format = """
<Stop and think step by step. Insert your thoughts here.>

```action
{
    "tool": "tool_name",
    "args": {}
}
```"""

    def format_actions(self, actions: list[Action]) -> list[dict[str, Any]]:
        """Convert actions to text descriptions the LLM can understand."""

        action_descriptions = [
            {
                "name": action.name,
                "description": action.description,
                "args": action.parameters,
                "terminal": action.terminal,
            }
            for action in actions
        ]
        return [
            {
                "role": "system",
                "content": (
                    "Available Tools:\n"
                    f"{json.dumps(action_descriptions, indent=4, default=str)}\n\n"
                    f"{self.action_format}"
                ),
            }
        ]

    def construct_prompt(
        self,
        actions: list[Action],
        environment: Any,
        goals: list[Goal],
        memory: Memory,
    ) -> Prompt:
        messages = [
            *self.format_goals(goals),
            *self.format_environment(environment),
            *self.format_memory(memory),
            *self.format_actions(actions),
        ]
        return Prompt(messages=messages)

    def parse_response(self, response: str) -> dict[str, Any]:
        start_marker = "```action"
        end_marker = "```"
        stripped_response = response.strip()
        start_index = stripped_response.find(start_marker)
        if start_index == -1:
            raise ValueError("Agent response does not contain an action block")

        content_start = start_index + len(start_marker)
        end_index = stripped_response.find(end_marker, content_start)
        if end_index == -1:
            raise ValueError("Agent response action block is not closed")

        json_str = stripped_response[content_start:end_index].strip()
        return _normalize_invocation(json.loads(json_str))


class AgentFunctionCallingActionLanguage(AgentLanguage):
    """Function-calling-style language for JSON action invocations.

    Native tool-capable adapters can use ``Prompt.tools`` directly. Simpler
    adapters can still return JSON with either ``tool`` or ``tool_name``.
    """

    def format_actions(self, actions: list[Action]) -> list[dict[str, Any]]:
        """Convert actions to OpenAI-compatible function tool descriptions."""

        return [
            {
                "type": "function",
                "function": {
                    "name": action.name,
                    "description": action.description[:1024],
                    "parameters": action.parameters or {
                        "type": "object",
                        "properties": {},
                        "required": [],
                    },
                },
            }
            for action in actions
        ]

    def construct_prompt(
        self,
        actions: list[Action],
        environment: Any,
        goals: list[Goal],
        memory: Memory,
    ) -> Prompt:
        messages = [
            *self.format_goals(goals),
            *self.format_environment(environment),
            *self.format_memory(memory),
            {
                "role": "system",
                "content": (
                    "Choose exactly one provided tool. If native tool calling is "
                    "not available, respond as JSON using "
                    "{\"tool_name\": string, \"args\": object}. Use terminal "
                    "actions when the task is complete."
                ),
            },
        ]
        return Prompt(messages=messages, tools=self.format_actions(actions))

    def parse_response(self, response: str) -> dict[str, Any]:
        try:
            return _normalize_invocation(_parse_json_object(response))
        except ValueError:
            return {"tool": "terminate", "args": {"message": response}}


def _parse_json_object(response: str) -> Any:
    """Parse a JSON object, allowing short explanatory text before it."""

    decoder = json.JSONDecoder()
    stripped = response.strip()

    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    for index, character in enumerate(stripped):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(stripped[index:])
            return value
        except json.JSONDecodeError as exc:
            last_error = exc

    message = "Agent response is not valid JSON"
    if "last_error" in locals():
        message = f"{message}: {last_error}"
    raise ValueError(message)


def _normalize_invocation(invocation: Any) -> dict[str, Any]:
    if not isinstance(invocation, dict):
        raise ValueError("Agent response must be a JSON object")

    tool = invocation.get("tool") or invocation.get("tool_name")
    if not isinstance(tool, str) or not tool:
        raise ValueError("Agent response must include a non-empty 'tool' string")

    args = invocation.get("args", {})
    if not isinstance(args, dict):
        raise ValueError("Agent response 'args' must be an object")

    return {"tool": tool, "args": args}
