"""Core GAME abstractions and a minimal agent loop."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .actions import Action, ActionResult
from .environment import Environment
from .memory import ConversationMemory


@dataclass(frozen=True)
class Goal:
    """A prioritized desired outcome for an agent."""

    priority: int
    name: str
    description: str

    def format(self) -> str:
        return f"{self.priority}. {self.name}: {self.description}"


@dataclass(frozen=True)
class Instructions:
    """Operational guidance that constrains how goals should be pursued."""

    steps: tuple[str, ...]
    constraints: tuple[str, ...] = ()


@dataclass(frozen=True)
class AgentStep:
    """One action request and its resulting observation."""

    action: Action
    result: ActionResult


class Policy(Protocol):
    """Decision logic for selecting actions from state and memory."""

    def next_action(self, agent: "Agent") -> Action | None:
        """Return the next action, or None when the agent should stop."""


@dataclass
class Agent:
    """Small GAME agent loop.

    The agent owns goals, instructions, actions, memory, and an environment.
    A policy decides which abstract action to request next; the environment
    executes that action and returns feedback that is stored in memory.
    """

    name: str
    goals: tuple[Goal, ...]
    instructions: Instructions
    actions: tuple[Action, ...]
    memory: ConversationMemory
    environment: Environment
    policy: Policy
    steps: list[AgentStep] = field(default_factory=list)

    def run(self, max_steps: int = 10) -> list[AgentStep]:
        if max_steps < 1:
            raise ValueError("max_steps must be at least 1")

        for _ in range(max_steps):
            action = self.policy.next_action(self)
            if action is None:
                break

            self.memory.add("agent", f"Requested action: {action.name} {dict(action.parameters)}")
            result = self.environment.execute(action)
            self.steps.append(AgentStep(action=action, result=result))

            if result.ok:
                self.memory.add("environment", f"{action.name} returned: {result.output}")
            else:
                self.memory.add("environment", f"{action.name} failed: {result.error}")
                break

        return self.steps

    def sorted_goals(self) -> tuple[Goal, ...]:
        """Return goals ordered by priority for prompt construction."""

        return tuple(sorted(self.goals, key=lambda goal: goal.priority))
