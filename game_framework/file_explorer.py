"""File explorer agent built with the reusable GAME framework."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable

from .actions import Action, ActionRegistry
from .core import Goal
from .environment import Environment
from .language import AgentFunctionCallingActionLanguage, AgentLanguage, Prompt
from .language_agent import LanguageAgent


def build_file_explorer_goals() -> list[Goal]:
    """Define the file explorer's GAME goals."""

    return [
        Goal(
            priority=1,
            name="Explore Files",
            description="Explore files in the current directory by listing and reading them",
        ),
        Goal(
            priority=2,
            name="Terminate",
            description="Terminate the session when tasks are complete with a helpful summary",
        ),
    ]


def build_file_explorer_actions(root: str | Path = ".") -> ActionRegistry:
    """Create file explorer actions bound to a directory."""

    root_path = Path(root).resolve()

    def list_files() -> list[str]:
        """List entries in the current directory."""

        return sorted(path.name for path in root_path.iterdir())

    def read_file(file_name: str) -> str:
        """Read a file's contents."""

        try:
            path = _safe_child_path(root_path, file_name)
            if not path.exists():
                return f"Error: {file_name} not found."
            if not path.is_file():
                return f"Error: {file_name} is not a file."
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return f"Error: {file_name} not found."
        except Exception as exc:
            return f"Error: {exc}"

    def terminate(message: str) -> str:
        """Terminate the agent loop and provide a summary message."""

        return message

    return ActionRegistry(
        [
            Action(
                name="list_files",
                function=list_files,
                description="Returns a list of files in the directory.",
                parameters={"type": "object", "properties": {}, "required": []},
                terminal=False,
            ),
            Action(
                name="read_file",
                function=read_file,
                description="Reads the content of a specified file in the directory.",
                parameters={
                    "type": "object",
                    "properties": {
                        "file_name": {
                            "type": "string",
                            "description": "Name of the file to read",
                        }
                    },
                    "required": ["file_name"],
                },
                terminal=False,
            ),
            Action(
                name="terminate",
                function=terminate,
                description="Terminates the conversation with a summary message.",
                parameters={
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "Summary to return before stopping",
                        }
                    },
                    "required": ["message"],
                },
                terminal=True,
            ),
        ]
    )


def build_file_explorer_agent(
    generate_response: Callable[[Prompt], str],
    root: str | Path = ".",
    agent_language: AgentLanguage | None = None,
    environment: Environment | None = None,
    verbose: bool = False,
) -> LanguageAgent:
    """Create a file explorer agent from GAME components."""

    return LanguageAgent(
        goals=build_file_explorer_goals(),
        agent_language=agent_language or AgentFunctionCallingActionLanguage(),
        action_registry=build_file_explorer_actions(root),
        generate_response=generate_response,
        environment=environment or Environment(),
        verbose=verbose,
    )


def manual_generate_response(prompt: Prompt) -> str:
    """Prompt a human to provide the next JSON action invocation."""

    print("\nPrompt sent to the agent:\n")
    print(prompt.render())
    print("\nEnter the next action as JSON, for example:")
    print('{"tool_name": "list_files", "args": {}}')
    return input("Action JSON: ").strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the GAME file explorer agent.")
    parser.add_argument("root", nargs="?", default=".", help="Directory to explore.")
    parser.add_argument("--max-iterations", type=int, default=10, help="Maximum agent loop iterations.")
    parser.add_argument("--verbose", action="store_true", help="Print loop progress.")
    args = parser.parse_args(argv)

    agent = build_file_explorer_agent(
        generate_response=manual_generate_response,
        root=args.root,
        verbose=args.verbose,
    )
    user_input = input("What would you like me to do? ")
    final_memory = agent.run(user_input, max_iterations=args.max_iterations)

    for item in final_memory.get_memories():
        print(f"\n{item.get('type', 'memory').upper()}: {item.get('content')}")
    return 0


def _safe_child_path(root: Path, file_name: str) -> Path:
    path = (root / file_name).resolve()
    if root != path and root not in path.parents:
        raise ValueError(f"{file_name} escapes the explorer root")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
