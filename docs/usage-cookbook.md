# GAME Framework Usage Cookbook

This cookbook shows practical ways to use the GAME framework in this repository. It assumes you understand the basics from `docs/beginners-guide.md`.

## Quick Reference

Core imports:

```python
from game_framework import (
    Action,
    ActionRegistry,
    AgentFunctionCallingActionLanguage,
    AgentJsonActionLanguage,
    Environment,
    Goal,
    JsonAgentLanguage,
    LanguageAgent,
    Memory,
    Prompt,
    register_tool,
)
```

Important modules:

- `game_framework.actions`: actions and action registries.
- `game_framework.language_agent`: reusable language-driven loop.
- `game_framework.language`: prompt construction and response parsing.
- `game_framework.tool_decorator`: decorator-based tool metadata and tags.
- `game_framework.environment`: action execution and result formatting.

## Pattern 1: Execute One Tool Directly

Use this when you want to test a tool without running an agent loop.

```python
from game_framework import Action, Environment

def add(left: int, right: int) -> int:
    return left + right

action = Action(
    name="add",
    function=add,
    description="Add two integers.",
    parameters={
        "type": "object",
        "properties": {
            "left": {"type": "integer"},
            "right": {"type": "integer"},
        },
        "required": ["left", "right"],
    },
)

result = Environment().execute_action(action, {"left": 2, "right": 3})
print(result["result"])
```

Use this pattern for unit tests and tool debugging.

## Pattern 2: Build an Explicit Action Registry

Use explicit registries when the tool surface is small or manually curated.

```python
from game_framework import Action, ActionRegistry

def finish(message: str) -> str:
    return message

registry = ActionRegistry(
    [
        Action(
            name="finish",
            function=finish,
            description="Return the final message.",
            parameters={
                "type": "object",
                "properties": {"message": {"type": "string"}},
                "required": ["message"],
            },
            terminal=True,
        )
    ]
)
```

Best for examples, tests, and one-off agents.

## Pattern 3: Register Tools with Decorators

Use decorators when you want function signatures and tool schemas to stay synchronized.

```python
from game_framework import register_tool

@register_tool(tags=["text", "transform"])
def uppercase(value: str) -> str:
    """Convert text to uppercase."""

    return value.upper()
```

The framework infers:

- action name: `uppercase`
- description: `Convert text to uppercase.`
- required parameter: `value`
- parameter type: string
- tags: `text`, `transform`

## Pattern 4: Build Tool Sets by Tag

Use tags to create focused agents.

```python
from game_framework import ActionRegistry, register_tool

@register_tool(tags=["read"])
def read_item(name: str) -> str:
    """Read an item."""

    return f"read {name}"

@register_tool(tags=["write"])
def write_item(name: str, value: str) -> str:
    """Write an item."""

    return f"wrote {name}"

read_only_registry = ActionRegistry(tags=["read"])
write_registry = ActionRegistry(tags=["write"])
full_registry = ActionRegistry(tags=["read", "write"])
```

Use this when different agents should have different permissions.

## Pattern 5: Build a Deterministic Agent for Tests

You do not need an LLM to test an agent. Use a response function that returns known tool calls.

```python
import json

from game_framework import Environment, Goal, JsonAgentLanguage, LanguageAgent, Prompt

responses = iter(
    [
        json.dumps({"tool": "uppercase", "args": {"value": "hello"}}),
        json.dumps({"tool": "finish", "args": {"message": "done"}}),
    ]
)

def generate_response(prompt: Prompt) -> str:
    return next(responses)

agent = LanguageAgent(
    goals=[Goal(1, "test", "Run deterministic tool calls")],
    agent_language=JsonAgentLanguage(),
    action_registry=registry,
    generate_response=generate_response,
    environment=Environment(),
)

memory = agent.run("Run the test")
```

This is the recommended testing strategy for agent behavior.

## Pattern 6: Use Plain JSON Responses

`JsonAgentLanguage` expects a JSON object.

```json
{"tool": "read_file", "args": {"file_path": "README.md"}}
```

Use it when your model adapter can reliably return a JSON string.

## Pattern 7: Use Markdown Action Blocks

`AgentJsonActionLanguage` allows explanatory text plus an action block.

````text
I should inspect the README first.

```action
{"tool": "read_file", "args": {"file_path": "README.md"}}
```
````

Use this when you want model reasoning and a parseable action in the same response.

## Pattern 8: Use Function-Calling Tool Definitions

`AgentFunctionCallingActionLanguage` builds function tool descriptions in `Prompt.tools`.

```python
from game_framework import AgentFunctionCallingActionLanguage

language = AgentFunctionCallingActionLanguage()
prompt = language.construct_prompt(
    actions=registry.get_actions(),
    environment=environment,
    goals=goals,
    memory=memory,
)

messages = prompt.messages
tools = prompt.tools
```

Your model adapter can pass `messages` and `tools` to a provider that supports tool calling. If the adapter returns JSON with `tool` or `tool_name`, this language can parse it.

## Pattern 9: Write a Model Adapter

The framework expects a callable shaped like:

```python
def generate_response(prompt: Prompt) -> str:
    ...
```

It should return a string that the selected `AgentLanguage` can parse.

For function-calling models, the adapter usually:

1. Sends `prompt.messages` and `prompt.tools` to the model.
2. Extracts the selected tool name and arguments.
3. Returns JSON such as `{"tool": "read_file", "args": {...}}`.

Keep provider-specific code in this adapter, not in the agent loop.

## Pattern 10: Create a Custom Environment

The default `Environment` executes Python callables locally. You can subclass it for logging, permissions, retries, remote APIs, or audit trails.

```python
from typing import Any

from game_framework import Action, Environment

class AuditedEnvironment(Environment):
    def execute_action(self, action: Action, args: dict[str, Any]) -> dict[str, Any]:
        print(f"Executing {action.name} with {args}")
        return super().execute_action(action, args)
```

Use custom environments when action execution has infrastructure concerns.

## Pattern 11: Use a Terminal Tool

Terminal tools stop the loop.

```python
from game_framework import register_tool

@register_tool(terminal=True, tags=["system"])
def terminate(message: str) -> str:
    """End the task with a message."""

    return message
```

Agents should usually have exactly one clear terminal tool.

## Pattern 12: Extract the Final Answer from Memory

The README agent stores environment results in memory as JSON. Its helper extracts the terminal README result.

```python
from game_framework.readme_agent import extract_readme_from_memory_items

readme = extract_readme_from_memory_items(memory.get_memories())
```

For your own agents, consider adding a similar helper for final outputs.

## Pattern 13: Build a Read-Only Agent

Use tags to prevent write tools from being available.

```python
read_only_agent = LanguageAgent(
    goals=[Goal(1, "read_only", "Inspect data without modifying it")],
    agent_language=AgentFunctionCallingActionLanguage(),
    action_registry=ActionRegistry(tags=["read"]),
    generate_response=generate_response,
    environment=Environment(),
)
```

This is a simple and useful safety boundary.

## Pattern 14: Build a File Agent

```python
file_agent = LanguageAgent(
    goals=[Goal(1, "files", "Read and summarize project files")],
    agent_language=AgentFunctionCallingActionLanguage(),
    action_registry=ActionRegistry(tags=["file_operations"]),
    generate_response=generate_response,
    environment=Environment(),
)
```

Use this when an agent only needs file-related tools.

## Pattern 15: Build a Documentation Agent

The included README agent is a documentation agent.

Run the deterministic demo:

```bash
python3 examples/readme_agent_decorator_demo.py
```

Use the module in code:

```python
from game_framework.readme_agent import build_readme_agent

agent = build_readme_agent(
    generate_response=generate_response,
    root=".",
)
memory = agent.run("Write a README for this project.")
```

## Pattern 16: Build a Proactive Code Agent

The included proactive coder:

- lists project files
- reads up to five related files
- proposes three small enhancements
- asks for user selection
- edits only after selection

Dry run:

```bash
python3 -m game_framework.proactive_coder --dry-run --seed 7 .
```

Interactive mode:

```bash
python3 -m game_framework.proactive_coder --seed 7 /path/to/project
```

Use this as a reference for agents that require approval before writes.

## Pattern 17: Create a New Agent Step by Step

1. Write the goals.
2. Define tools with `@register_tool`.
3. Choose tags for the tools.
4. Build an `ActionRegistry(tags=[...])`.
5. Choose an `AgentLanguage`.
6. Write or plug in `generate_response`.
7. Choose an `Environment`.
8. Run with a strict `max_iterations`.
9. Add deterministic tests.
10. Add a helper for final output extraction if needed.

Skeleton:

```python
from game_framework import (
    ActionRegistry,
    AgentFunctionCallingActionLanguage,
    Environment,
    Goal,
    LanguageAgent,
    Prompt,
    register_tool,
)

@register_tool(tags=["system"], terminal=True)
def terminate(message: str) -> str:
    """Finish the task."""

    return message

def build_agent(generate_response):
    return LanguageAgent(
        goals=[Goal(1, "goal_name", "Describe the objective")],
        agent_language=AgentFunctionCallingActionLanguage(),
        action_registry=ActionRegistry(tags=["system"]),
        generate_response=generate_response,
        environment=Environment(),
    )
```

## Pattern 18: Test Tools Separately from Agents

Test tools first:

```python
result = Environment().execute_action(action, {"name": "app.py"})
assert result["tool_executed"] is True
```

Then test the agent loop with deterministic responses.

## Pattern 19: Handle Errors Through the Environment

If a tool raises, `Environment.execute_action` returns:

```python
{
    "tool_executed": False,
    "error": "...",
    "traceback": "...",
    "timestamp": "..."
}
```

This lets the agent observe failures and choose another action if your loop continues.

## Pattern 20: Keep Agent Tool Surfaces Small

Prefer several focused agents over one agent with every tool.

Good examples:

- read-only agent: `ActionRegistry(tags=["read"])`
- file agent: `ActionRegistry(tags=["file_operations"])`
- documentation agent: `ActionRegistry(tags=["file_operations", "system"])`
- database agent: `ActionRegistry(tags=["database"])`

Small tool surfaces make prompts clearer and reduce accidental tool use.

## Choosing the Right Agent Language

Use `JsonAgentLanguage` when:

- you control the response adapter
- tests need simple deterministic JSON
- you do not need provider-native tool calling

Use `AgentJsonActionLanguage` when:

- you want natural language reasoning plus parseable action blocks
- the model is better at markdown than strict JSON-only responses

Use `AgentFunctionCallingActionLanguage` when:

- your model provider supports function or tool calling
- you want tool schemas separated from messages
- you want to pass `Prompt.tools` to an adapter

## Choosing the Right Registration Style

Use explicit `Action(...)` registration when:

- examples are tiny
- you want full control over schemas
- functions are not simple Python callables

Use `@register_tool` when:

- tool functions have type hints
- you want schemas to update automatically
- tools are shared across agents
- tags are useful for permissions or organization

## Recommended Project Structure for New Agents

```text
my_agent/
  __init__.py
  goals.py
  tools.py
  agent.py
  environment.py
  tests/
```

For small projects, a single module like `game_framework/readme_agent.py` is enough.

## Safety Practices

- Use read-only tags for inspection agents.
- Keep write tools separate from read tools.
- Require a terminal tool for final responses.
- Set `max_iterations`.
- Make destructive tools explicit and well named.
- Test with deterministic responses before connecting a real model.
- Prefer environment-level checks for filesystem and network boundaries.

## Debugging Checklist

If an agent does not behave as expected:

1. Print `prompt.render()`.
2. Check `prompt.tools`.
3. Check `registry.get_actions()`.
4. Confirm the model response parses into `{"tool": ..., "args": ...}`.
5. Execute the action directly through `Environment`.
6. Inspect `memory.get_memories()`.
7. Reduce the tool set with tags.
8. Replace the model with deterministic responses.

## Existing Examples to Study

- `game_framework/readme_agent.py`: decorated tools and tag-based registry.
- `examples/readme_agent_decorator_demo.py`: deterministic model stand-in.
- `game_framework/file_explorer.py`: simple file exploration agent.
- `game_framework/proactive_coder.py`: approval-gated code enhancement agent.
- `tests/test_tool_decorator.py`: tool metadata and registry tests.
- `tests/test_language_agent.py`: agent language and loop tests.
