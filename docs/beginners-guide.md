# GAME Framework Beginner Guide

This guide explains the GAME framework in plain language and shows how the code in this repository fits together. It is written for someone who understands basic Python but is new to designing AI agents.

## What Is GAME?

GAME is a way to design an AI agent before writing the implementation.

GAME stands for:

- **G - Goals / Instructions**: what the agent is trying to do, plus rules for how it should do it.
- **A - Actions**: the tools the agent is allowed to choose.
- **M - Memory**: what the agent remembers between loop iterations.
- **E - Environment**: the place where actions actually run and return results.

The framework keeps these parts separate so you can change one part without rewriting the whole agent.

## Why This Matters

Without structure, an agent often becomes one large loop with many conditionals:

```python
if response == "read_file":
    ...
elif response == "write_file":
    ...
elif response == "search":
    ...
```

That works for small demos, but it becomes hard to maintain as tools and agent types grow. GAME separates decisions from execution:

- The agent chooses an action.
- The action registry finds the tool definition.
- The environment executes it.
- Memory records what happened.
- The loop repeats.

## Repository Map

Core framework files:

- `game_framework/core.py`: goals, instructions, and the policy-based `Agent`.
- `game_framework/actions.py`: `Action`, `ActionRegistry`, and `ActionResult`.
- `game_framework/memory.py`: `Memory` and `ConversationMemory`.
- `game_framework/environment.py`: `Environment` and `LocalProjectEnvironment`.
- `game_framework/language.py`: prompt and response parsing strategies.
- `game_framework/language_agent.py`: reusable language-driven agent loop.
- `game_framework/tool_decorator.py`: decorator-based tool registration and tags.

Example agents:

- `game_framework/file_explorer.py`: lists and reads files.
- `game_framework/readme_agent.py`: reads Python files and returns README content.
- `game_framework/proactive_coder.py`: scans a repo, proposes small enhancements, and edits after approval.

Runnable examples:

- `examples/readme_agent_decorator_demo.py`: deterministic README agent demo with no LLM key.
- `examples/readme_agent_sample_project/`: sample Python files for the README demo.

## The Four GAME Components

### Goals

Goals define the agent's purpose. In this framework, a goal has a priority, name, and description.

```python
from game_framework import Goal

goal = Goal(
    priority=1,
    name="Explore Files",
    description="Explore files in the current directory by listing and reading them",
)
```

Use goals for both outcomes and rules. For example:

- "Read each Python file before writing a README."
- "Never modify files unless the user approves."
- "Terminate with a concise summary when the task is complete."

### Actions

Actions describe what the agent can do. A registered action includes:

- a name
- a callable function
- a description
- a JSON-schema-shaped parameter definition
- a terminal flag

```python
from game_framework import Action

def finish(message: str) -> str:
    return message

finish_action = Action(
    name="finish",
    function=finish,
    description="Finish the task with a final message.",
    parameters={
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
    },
    terminal=True,
)
```

Terminal actions end the agent loop. Non-terminal actions let the loop continue.

### Memory

Memory stores the task, the agent's decisions, and environment results.

```python
from game_framework import Memory

memory = Memory()
memory.add_memory({"type": "user", "content": "Write a README for this project."})
memory.add_memory({"type": "assistant", "content": '{"tool": "list_files", "args": {}}'})
```

Memory is passed into the prompt on every iteration, so the agent can make decisions from prior results.

### Environment

The environment executes actions and formats the result.

```python
from game_framework import Environment

environment = Environment()
result = environment.execute_action(finish_action, {"message": "Done"})
```

The result looks like:

```python
{
    "tool_executed": True,
    "result": "Done",
    "timestamp": "..."
}
```

If an action raises an exception, the environment returns an error payload instead of crashing the whole loop.

## The Agent Loop

The language-driven loop in `LanguageAgent` works like this:

1. Store the user's task in memory.
2. Build a prompt from goals, actions, memory, and environment.
3. Ask a model adapter for the next action.
4. Parse the model response into a tool name and arguments.
5. Look up the action in the action registry.
6. Execute the action in the environment.
7. Store the decision and result in memory.
8. Stop when a terminal action is selected or the iteration limit is reached.

The important idea: the loop does not need to know what each tool does. It only knows how to look up and execute actions.

## Agent Languages

`AgentLanguage` controls how the agent talks to a model.

This repository includes:

- `JsonAgentLanguage`: expects plain JSON such as `{"tool": "finish", "args": {...}}`.
- `AgentJsonActionLanguage`: extracts JSON from markdown `action` blocks.
- `AgentFunctionCallingActionLanguage`: prepares model-ready function tool definitions in `Prompt.tools`.

This separation lets you change communication style without changing the agent loop.

## Tool Decorators

Tool decorators keep Python function signatures and tool metadata in sync.

```python
from game_framework import register_tool

@register_tool(tags=["file_operations", "read"])
def read_file(file_path: str, encoding: str = "utf-8") -> str:
    """Reads and returns the content of a file."""

    with open(file_path, "r", encoding=encoding) as file:
        return file.read()
```

The decorator automatically infers:

- tool name: `read_file`
- description: from the docstring
- parameters: `file_path` required, `encoding` optional
- tags: `file_operations`, `read`

Then an agent can load tools by tag:

```python
from game_framework import ActionRegistry

registry = ActionRegistry(tags=["file_operations"])
```

## A Minimal Runnable Agent

This example uses a deterministic response function instead of a real LLM. It shows the framework loop clearly.

```python
import json

from game_framework import (
    Action,
    ActionRegistry,
    Environment,
    Goal,
    JsonAgentLanguage,
    LanguageAgent,
    Prompt,
)

def finish(message: str) -> str:
    return message

registry = ActionRegistry(
    [
        Action(
            name="finish",
            function=finish,
            description="Finish the task.",
            parameters={
                "type": "object",
                "properties": {"message": {"type": "string"}},
                "required": ["message"],
            },
            terminal=True,
        )
    ]
)

def generate_response(prompt: Prompt) -> str:
    return json.dumps({"tool": "finish", "args": {"message": "Hello from GAME"}})

agent = LanguageAgent(
    goals=[Goal(1, "demo", "Demonstrate one terminal action")],
    agent_language=JsonAgentLanguage(),
    action_registry=registry,
    generate_response=generate_response,
    environment=Environment(),
)

memory = agent.run("Say hello", max_iterations=3)
print(memory.get_memories())
```

## Try the Included README Agent Demo

The easiest way to see the framework working is:

```bash
python3 examples/readme_agent_decorator_demo.py
```

This demo:

1. Loads sample Python files from `examples/readme_agent_sample_project/`.
2. Uses the decorator-backed README agent.
3. Simulates model responses deterministically.
4. Prints generated README content.

No API key or external model is required.

## Common Beginner Mistakes

### Mixing Actions and Environment

Avoid putting all execution logic in the agent loop. Put callable behavior in actions and let the environment execute it.

### Forgetting Terminal Actions

If no action is terminal, the loop stops only when it reaches `max_iterations`.

### Giving an Agent Too Many Tools

Start with a small action set. Use tags such as `read`, `write`, `file_operations`, or `system` to create focused registries.

### Treating Memory as a Log Only

Memory is not just for debugging. It is the context the agent uses for its next decision.

### Hand-Maintaining Schemas

Prefer `@register_tool` when possible. The decorator keeps function signatures and tool schemas aligned.

## Learning Path

1. Read `game_framework/actions.py`, `memory.py`, and `environment.py`.
2. Run `python3 examples/readme_agent_decorator_demo.py`.
3. Read `game_framework/readme_agent.py`.
4. Modify the sample project by adding another `.py` file.
5. Rerun the demo and inspect the generated README.
6. Create a new decorated tool and load it with `ActionRegistry(tags=[...])`.

## Glossary

- **Action**: a callable capability the agent can choose.
- **ActionRegistry**: the lookup table for available actions.
- **AgentLanguage**: the prompt and response translator.
- **Environment**: the action executor.
- **Goal**: an objective or rule that guides the agent.
- **LanguageAgent**: the reusable loop that ties GAME components together.
- **Memory**: stored task context, decisions, and results.
- **Terminal action**: an action that ends the loop.
- **Tool decorator**: a Python decorator that turns a function into agent-ready action metadata.
