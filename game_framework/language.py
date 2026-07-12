"""Agent language abstractions for prompt construction and response parsing."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol

from .actions import Action
from .core import Goal
from .memory import Memory


@dataclass(frozen=True)
class Prompt:
    """Prompt payload passed to an LLM adapter."""

    messages: list[dict[str, Any]]

    def render(self) -> str:
        """Render messages into readable text for simple model adapters."""

        return "\n\n".join(
            f"{message.get('role', 'message')}: {message.get('content', '')}"
            for message in self.messages
        )


class AgentLanguage(Protocol):
    """Formats GAME state for an LLM and parses the LLM's chosen action."""

    def construct_prompt(
        self,
        actions: list[Action],
        environment: Any,
        goals: list[Goal],
        memory: Memory,
    ) -> Prompt:
        """Build a prompt from goals, actions, memory, and environment."""

    def parse_response(self, response: str) -> dict[str, Any]:
        """Parse an LLM response into {"tool": name, "args": {...}}."""


class JsonAgentLanguage:
    """Simple language that expects the model to respond with JSON tool calls."""

    def construct_prompt(
        self,
        actions: list[Action],
        environment: Any,
        goals: list[Goal],
        memory: Memory,
    ) -> Prompt:
        sorted_goals = sorted(goals, key=lambda goal: goal.priority)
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
            "goals": [goal.format() for goal in sorted_goals],
            "actions": action_descriptions,
            "environment": {"type": environment.__class__.__name__},
            "memory": memory.get_memories(),
        }
        return Prompt(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a GAME agent. Choose exactly one action and "
                        "respond only as JSON: {\"tool\": string, \"args\": object}."
                    ),
                },
                {"role": "user", "content": json.dumps(payload, indent=2, default=str)},
            ]
        )

    def parse_response(self, response: str) -> dict[str, Any]:
        try:
            invocation = json.loads(response)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Agent response is not valid JSON: {exc}") from exc

        if not isinstance(invocation, dict):
            raise ValueError("Agent response must be a JSON object")

        tool = invocation.get("tool")
        if not isinstance(tool, str) or not tool:
            raise ValueError("Agent response must include a non-empty 'tool' string")

        args = invocation.get("args", {})
        if not isinstance(args, dict):
            raise ValueError("Agent response 'args' must be an object")

        return {"tool": tool, "args": args}
