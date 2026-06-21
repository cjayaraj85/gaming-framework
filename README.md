# GAME Framework: Designing AI Agents

This repository contains a small Python implementation of the GAME framework for designing AI agents before writing task-specific code.

GAME breaks an agent into four explicit parts:

- **Goals / Instructions**: what the agent should accomplish and how it should pursue the work.
- **Actions**: abstract capabilities available to the agent.
- **Memory**: retained observations and interaction history across the agent loop.
- **Environment**: concrete implementations that execute actions and return feedback.

The key design boundary is between Actions and Environment. Actions describe what the agent can request, such as `read_project_file`; the Environment decides how that request is executed, such as reading from a local filesystem or a future GitHub Actions runner.

## Project Layout

- `game_framework/actions.py`: action and result data structures.
- `game_framework/core.py`: goals, instructions, policy protocol, and agent loop.
- `game_framework/memory.py`: simple conversational memory.
- `game_framework/environment.py`: environment protocol and local project environment.
- `game_framework/proactive_coder.py`: the motivating Proactive Coder example.
- `tests/`: focused unit tests for the framework and example agent.

## Proactive Coder Example

The Proactive Coder agent demonstrates the GAME design:

Goals:

- Identify useful, relevant enhancements.
- Keep changes small and self-contained.
- Preserve existing interfaces.
- Only implement a feature after user selection.

Actions:

- List project files.
- Read project files.
- Ask the user to select a feature.
- Edit project files.

Memory:

- Uses append-only conversational memory.
- Stores observations, including complete file contents read during the scan.

Environment:

- Uses a local filesystem environment today.
- Can be swapped for another implementation without changing the agent policy.

## Usage

Run the tests:

```bash
python3 -m unittest discover -s tests
```

Run the Proactive Coder in dry-run mode:

```bash
python3 -m game_framework.proactive_coder --dry-run --seed 7 .
```

Run it interactively against another repository:

```bash
python3 -m game_framework.proactive_coder --seed 7 /path/to/project
```

The interactive run scans up to five related files, proposes three small feature ideas, asks which feature to apply, then edits files through the environment.

## Extending the Framework

To build another GAME agent:

1. Define goals and instructions in `Goal` and `Instructions`.
2. Define the available abstract `Action` values.
3. Choose or implement a memory class.
4. Implement an `Environment` that executes those actions.
5. Add a `Policy` that chooses the next action from goals, memory, and prior results.

This keeps decision-making separate from execution details and makes the agent easier to test, adapt, and run in different environments.
