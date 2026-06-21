from __future__ import annotations

import unittest

from game_framework import Action, ActionResult, Agent, ConversationMemory, Goal, Instructions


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
            goals=(Goal("Exercise the loop"),),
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
            goals=(Goal("Exercise validation"),),
            instructions=Instructions(steps=("Stop",)),
            actions=(),
            memory=ConversationMemory(),
            environment=RecordingEnvironment(),
            policy=TwoStepPolicy(),
        )

        with self.assertRaises(ValueError):
            agent.run(max_steps=0)


if __name__ == "__main__":
    unittest.main()
