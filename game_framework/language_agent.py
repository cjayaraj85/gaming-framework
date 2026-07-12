"""Reusable language-driven GAME agent loop."""

from __future__ import annotations

import json
from typing import Callable

from .actions import Action, ActionError, ActionRegistry
from .core import Goal
from .environment import Environment
from .language import AgentLanguage, Prompt
from .memory import Memory


class LanguageAgent:
    """Agent loop that delegates prompting and parsing to AgentLanguage.

    This class wires the GAME components together:

    - Goals guide the prompt.
    - Actions are looked up through an ActionRegistry.
    - Memory stores the user task, model decisions, and environment results.
    - Environment executes the selected action.
    """

    def __init__(
        self,
        goals: list[Goal],
        agent_language: AgentLanguage,
        action_registry: ActionRegistry,
        generate_response: Callable[[Prompt], str],
        environment: Environment,
        verbose: bool = False,
    ) -> None:
        self.goals = goals
        self.generate_response = generate_response
        self.agent_language = agent_language
        self.actions = action_registry
        self.environment = environment
        self.verbose = verbose

    def construct_prompt(
        self,
        goals: list[Goal],
        memory: Memory,
        actions: ActionRegistry,
    ) -> Prompt:
        """Build a prompt with goals, actions, memory, and environment."""

        return self.agent_language.construct_prompt(
            actions=actions.get_actions(),
            environment=self.environment,
            goals=goals,
            memory=memory,
        )

    def get_action(self, response: str) -> tuple[Action, dict]:
        """Parse a response and look up its registered action."""

        invocation = self.agent_language.parse_response(response)
        action = self.actions.get_action(invocation["tool"])
        if action is None:
            raise ActionError(f"Unknown action requested: {invocation['tool']}")
        return action, invocation

    def should_terminate(self, response: str) -> bool:
        """Return True when the selected action is terminal."""

        action_def, _ = self.get_action(response)
        return action_def.terminal

    def set_current_task(self, memory: Memory, task: str) -> None:
        """Store the user's current task in memory."""

        memory.add_memory({"type": "user", "content": task})

    def update_memory(self, memory: Memory, response: str, result: dict) -> None:
        """Store the agent decision and environment result."""

        new_memories = [
            {"type": "assistant", "content": response},
            {"type": "user", "content": json.dumps(result, default=str)},
        ]
        for memory_item in new_memories:
            memory.add_memory(memory_item)

    def prompt_llm_for_action(self, full_prompt: Prompt) -> str:
        """Call the configured model adapter."""

        return self.generate_response(full_prompt)

    def run(
        self,
        user_input: str,
        memory: Memory | None = None,
        max_iterations: int = 50,
    ) -> Memory:
        """Execute the GAME loop for a task."""

        if max_iterations < 1:
            raise ValueError("max_iterations must be at least 1")

        memory = memory or Memory()
        self.set_current_task(memory, user_input)

        for _ in range(max_iterations):
            prompt = self.construct_prompt(self.goals, memory, self.actions)

            if self.verbose:
                print("Agent thinking...")
            response = self.prompt_llm_for_action(prompt)
            if self.verbose:
                print(f"Agent Decision: {response}")

            action, invocation = self.get_action(response)
            result = self.environment.execute_action(action, invocation["args"])
            if self.verbose:
                print(f"Action Result: {result}")

            self.update_memory(memory, response, result)

            if action.terminal:
                break

        return memory
