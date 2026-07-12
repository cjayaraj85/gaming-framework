from __future__ import annotations

import unittest

from game_framework import (
    Action,
    ActionRegistry,
    ActionResult,
    Agent,
    ConversationMemory,
    Goal,
    Instructions,
)


class RecordingEnvironment:
    def execute(self, action: Action) -> ActionResult:
        return ActionResult(action.name, True, f"ran {action.name}")


class TwoStepPolicy:
    def __init__(self) -> None:
        self.index = 0

    def next_action(self, agent: Agent) -> Action | None:
        if self.index >= 2:
            return None
        self.index += 1
        return Action(f"step_{self.index}", "Run a test step")


class AgentLoopTests(unittest.TestCase):
    def test_agent_runs_policy_actions_and_records_memory(self) -> None:
        agent = Agent(
            name="Test Agent",
            goals=(Goal(1, "loop", "Exercise the loop"),),
            instructions=Instructions(steps=("Run two actions",)),
            actions=(Action("step_1", "First"), Action("step_2", "Second")),
            memory=ConversationMemory(),
            environment=RecordingEnvironment(),
            policy=TwoStepPolicy(),
        )

        steps = agent.run(max_steps=5)

        self.assertEqual(["step_1", "step_2"], [step.action.name for step in steps])
        self.assertIn("step_1 returned", agent.memory.render())
        self.assertIn("step_2 returned", agent.memory.render())

    def test_agent_rejects_invalid_max_steps(self) -> None:
        agent = Agent(
            name="Test Agent",
            goals=(Goal(1, "validation", "Exercise validation"),),
            instructions=Instructions(steps=("Stop",)),
            actions=(),
            memory=ConversationMemory(),
            environment=RecordingEnvironment(),
            policy=TwoStepPolicy(),
        )

        with self.assertRaises(ValueError):
            agent.run(max_steps=0)

    def test_goals_are_sorted_by_priority(self) -> None:
        agent = Agent(
            name="Test Agent",
            goals=(
                Goal(20, "later", "Run later"),
                Goal(10, "first", "Run first"),
            ),
            instructions=Instructions(steps=("Sort goals",)),
            actions=(),
            memory=ConversationMemory(),
            environment=RecordingEnvironment(),
            policy=TwoStepPolicy(),
        )

        self.assertEqual(["first", "later"], [goal.name for goal in agent.sorted_goals()])

    def test_action_registry_executes_registered_actions(self) -> None:
        registry = ActionRegistry()
        registry.register(
            Action(
                name="add",
                function=lambda left, right: left + right,
                description="Add two numbers",
                parameters={
                    "type": "object",
                    "properties": {
                        "left": {"type": "number"},
                        "right": {"type": "number"},
                    },
                    "required": ["left", "right"],
                },
            )
        )

        action = registry.get_action("add")

        self.assertIsNotNone(action)
        self.assertEqual(5, action.execute(left=2, right=3))
        self.assertEqual([action], registry.get_actions())


if __name__ == "__main__":
    unittest.main()
