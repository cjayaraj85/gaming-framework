# GAME Framework: Designing AI Agents

This repository contains a small Python implementation of the GAME framework for designing AI agents before writing task-specific code.

GAME breaks an agent into four explicit parts:

- **Goals / Instructions**: prioritized objectives plus guidance for how to pursue them.
- **Actions**: executable capabilities registered with JSON schemas for their parameters.
- **Memory**: retained observations and interaction history across the agent loop.
- **Environment**: the executor that runs actions, catches errors, and formats results.

The key design boundary is between Actions and Environment. Actions describe and wrap callable capabilities, such as `read_project_file`; the Environment decides when and how to execute them, and a registry lets the loop look actions up by name instead of hardcoding a branch for each tool.

## Project Layout

- `game_framework/actions.py`: executable actions, action registry, and action results.
- `game_framework/core.py`: prioritized goals, instructions, policy protocol, and policy-based agent loop.
- `game_framework/memory.py`: simple memory interface and conversational memory.
- `game_framework/environment.py`: generic environment executor and local project environment.
- `game_framework/language.py`: prompt payloads, agent language protocol, and JSON response parsing.
- `game_framework/language_agent.py`: reusable language-driven GAME loop.
- `game_framework/file_explorer.py`: file explorer agent built with the reusable GAME loop.
- `game_framework/readme_agent.py`: README-writing agent assembled from GAME components.
- `game_framework/proactive_coder.py`: the motivating Proactive Coder example.
- `docs/beginners-guide.md`: beginner-friendly GAME framework guide.
- `docs/usage-cookbook.md`: extensive usage patterns and examples.
- `tests/`: focused unit tests for the framework and example agent.

## Documentation

- [Beginner Guide](docs/beginners-guide.md): start here if you are new to GAME or AI agent architecture.
- [Usage Cookbook](docs/usage-cookbook.md): practical ways to use the framework with focused examples.

## Proactive Coder Example

The Proactive Coder agent demonstrates the GAME design:

Goals:

- `identify_enhancements`: identify useful, relevant enhancements.
- `small_changes`: keep changes small and self-contained.
- `interface_safety`: preserve existing interfaces.
- `user_approval`: only implement a feature after user selection.

Actions:

- `list_project_files`
- `read_project_file`
- `ask_user_to_select_feature`
- `edit_project_file`

Each action is registered with a callable implementation and a JSON-schema-shaped parameter description.

Memory:

- Uses append-only conversational memory.
- Stores observations, including complete file contents read during the scan.

Environment:

- Uses a local filesystem environment today.
- Executes registered actions through `ActionRegistry`.
- Can be swapped for another implementation without changing the agent policy.

## Minimal Framework Example

```python
from game_framework import Action, ActionRegistry, Environment, Goal, Memory

goal = Goal(
    priority=1,
    name="file_management",
    description="List, read, and search files when needed.",
)

def read_file(file_name: str) -> str:
    with open(file_name, "r", encoding="utf-8") as file:
        return file.read()

registry = ActionRegistry()
registry.register(
    Action(
        name="read_file",
        function=read_file,
        description="Read the contents of a specific file",
        parameters={
            "type": "object",
            "properties": {"file_name": {"type": "string"}},
            "required": ["file_name"],
        },
    )
)

environment = Environment()
action = registry.get_action("read_file")
result = environment.execute_action(action, {"file_name": "README.md"})

memory = Memory()
memory.add_memory({"role": "environment", "content": result})
```

## Tool Decorators

Tool decorators keep tool documentation and implementation in sync. The decorated function remains a normal Python function, while the framework derives the action name, description, parameter schema, terminal flag, and tags from the function.

```python
from game_framework import build_action_registry, register_tool

@register_tool(tags=["file_operations"])
def read_file(file_path: str, encoding: str = "utf-8") -> str:
    """Reads and returns the content of a file."""

    with open(file_path, "r", encoding=encoding) as file:
        return file.read()

registry = build_action_registry(tags=["file_operations"])
action = registry.get_action("read_file")
```

The generated schema marks `file_path` as required and `encoding` as optional because `encoding` has a default value. Tags let agents assemble related tool sets without hand-maintaining a separate registry.

## Tool Organization

Tool organization has three layers:

- `@register_tool`: tags and documents individual functions.
- `tools` / `tools_by_tag`: central storage for all decorated tools and tag indexes.
- `ActionRegistry`: curated executable tool sets for specific agents.

```python
from game_framework import ActionRegistry, register_tool

@register_tool(tags=["file_operations", "read"])
def read_file(file_path: str) -> str:
    """Reads and returns the content of a file."""

    with open(file_path, "r") as file:
        return file.read()

@register_tool(tags=["file_operations", "write"])
def write_file(file_path: str, content: str) -> None:
    """Writes content to a file."""

    with open(file_path, "w") as file:
        file.write(content)

file_agent_registry = ActionRegistry(tags=["file_operations"])
read_only_registry = ActionRegistry(tags=["read"])
```

This keeps each agent’s action surface focused. A read-only agent can receive only `read` tools, while a file-processing agent can receive the broader `file_operations` set.

## Reusable Agent Loop

`LanguageAgent` puts the GAME components together into one reusable loop:

1. Store the user's current task in memory.
2. Construct a prompt from goals, actions, memory, and environment.
3. Call a model adapter through `generate_response`.
4. Parse the model response into an action invocation.
5. Execute the action in the environment.
6. Store the agent decision and action result back in memory.
7. Stop when a terminal action is selected or the iteration limit is reached.

```python
import json

from game_framework import (
    Action,
    ActionRegistry,
    Environment,
    Goal,
    JsonAgentLanguage,
    LanguageAgent,
)

registry = ActionRegistry(
    [
        Action(
            name="finish",
            function=lambda answer: answer,
            description="Return the final answer",
            parameters={
                "type": "object",
                "properties": {"answer": {"type": "string"}},
                "required": ["answer"],
            },
            terminal=True,
        )
    ]
)

def generate_response(prompt):
    return json.dumps({"tool": "finish", "args": {"answer": "Task complete"}})

agent = LanguageAgent(
    goals=[Goal(1, "complete_task", "Complete the user's task")],
    agent_language=JsonAgentLanguage(),
    action_registry=registry,
    generate_response=generate_response,
    environment=Environment(),
)

memory = agent.run("Finish this example")
```

## Agent Languages

`AgentLanguage` is the translator between structured GAME components and an LLM adapter. It owns two responsibilities:

- Construct a `Prompt` from goals, actions, memory, and environment context.
- Parse the model response into `{"tool": name, "args": {...}}`.

The framework includes three language strategies:

- `JsonAgentLanguage`: expects a direct JSON response with `tool` and `args`.
- `AgentJsonActionLanguage`: lets the model write text and place the action in a markdown `action` block.
- `AgentFunctionCallingActionLanguage`: exposes actions as function tools in `Prompt.tools` and also accepts JSON fallback responses using `tool` or `tool_name`.

Markdown action-block example:

````python
from game_framework import AgentJsonActionLanguage

language = AgentJsonActionLanguage()
invocation = language.parse_response(
    '''
Let me inspect the file.

```action
{"tool": "read_file", "args": {"file_path": "file.txt"}}
```
'''
)
````

Function-calling prompts include model-ready tool definitions:

```python
from game_framework import AgentFunctionCallingActionLanguage

language = AgentFunctionCallingActionLanguage()
prompt = language.construct_prompt(
    actions=registry.get_actions(),
    environment=environment,
    goals=[goal],
    memory=memory,
)

messages = prompt.messages
tools = prompt.tools
```

## File Explorer Agent

The file explorer agent shows the earlier direct-function-call file agent rebuilt with GAME components:

Goals:

- `Explore Files`: explore files in the current directory by listing and reading them.
- `Terminate`: stop when the task is complete and return a helpful summary.

Actions:

- `list_files`: returns directory entries.
- `read_file`: reads one file by name.
- `terminate`: terminal action that ends the loop with a summary message.

```python
from game_framework.file_explorer import build_file_explorer_agent

responses = iter(
    [
        '{"tool_name": "list_files", "args": {}}',
        '{"tool_name": "terminate", "args": {"message": "Finished exploring files."}}',
    ]
)

agent = build_file_explorer_agent(
    generate_response=lambda prompt: next(responses),
    root=".",
)

memory = agent.run("Explore this directory", max_iterations=10)
```

The included CLI keeps the example dependency-free by asking you to enter the next JSON action manually:

```bash
python3 -m game_framework.file_explorer .
```

## README Agent

The README agent puts the framework components together for a practical documentation task:

Goals:

- `Gather Information`: read each project file to build enough understanding to write a README.
- `Terminate`: stop when done and provide a complete README in the terminal message.

Actions:

- `list_project_files`: lists top-level Python files.
- `read_project_file`: reads one Python file by name.
- `terminate`: terminal action that returns generated README content.

These tools are defined with `@register_tool`, using tags such as `file_operations`, `read`, `list`, and `system`. The agent loads them with a tag-filtered `ActionRegistry`, so the function signatures and docstrings stay in sync with the tool metadata.

```python
import json

from game_framework.readme_agent import build_readme_agent, extract_readme_from_memory_items

responses = iter(
    [
        '{"tool_name": "list_project_files", "args": {}}',
        '{"tool_name": "read_project_file", "args": {"name": "app.py"}}',
        json.dumps(
            {
                "tool_name": "terminate",
                "args": {"message": "# Project\n\nThis project contains app.py."},
            }
        ),
    ]
)

agent = build_readme_agent(
    generate_response=lambda prompt: next(responses),
    root=".",
)

memory = agent.run("Write a README for this project.")
readme = extract_readme_from_memory_items(memory.get_memories())
```

The included CLI asks you to enter the next JSON action manually:

```bash
python3 -m game_framework.readme_agent .
```

To try the decorator-backed README agent without an LLM key, run the bundled demo. It uses `examples/readme_agent_sample_project/`, which already contains Python files for the agent to inspect:

```bash
python3 examples/readme_agent_decorator_demo.py
```

## Usage

Run the tests:

```bash
python3 -m unittest discover -s tests
```

Run the Proactive Coder in dry-run mode:

```bash
python3 -m game_framework.proactive_coder --dry-run --seed 7 .
```

Run the file explorer in manual action-entry mode:

```bash
python3 -m game_framework.file_explorer .
```

Run the README agent in manual action-entry mode:

```bash
python3 -m game_framework.readme_agent .
```

Run the deterministic README agent decorator demo:

```bash
python3 examples/readme_agent_decorator_demo.py
```

Run it interactively against another repository:

```bash
python3 -m game_framework.proactive_coder --seed 7 /path/to/project
```

The interactive run scans up to five related files, proposes three small feature ideas, asks which feature to apply, then edits files through the environment.

## Extending the Framework

To build another GAME agent:

1. Define goals and instructions in `Goal` and `Instructions`.
2. Register executable `Action` values in an `ActionRegistry`.
3. Choose or implement a memory class.
4. Implement an `Environment` that executes those actions and formats results.
5. Choose an `AgentLanguage` that formats prompts and parses responses.
6. Provide a `generate_response` adapter for your LLM provider.
7. Run the reusable loop with `LanguageAgent`.

This keeps decision-making separate from execution details and makes the agent easier to test, adapt, and run in different environments.
