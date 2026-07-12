"""README-writing agent assembled from GAME framework components."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Callable

from .actions import Action, ActionRegistry
from .core import Goal
from .environment import Environment
from .language import AgentFunctionCallingActionLanguage, AgentLanguage, Prompt
from .language_agent import LanguageAgent


def build_readme_agent_goals() -> list[Goal]:
    """Define the README agent's goals."""

    return [
        Goal(
            priority=1,
            name="Gather Information",
            description="Read each Python file in the project",
        ),
        Goal(
            priority=1,
            name="Terminate",
            description=(
                "Call terminate when all relevant files have been read and "
                "provide the README content in the terminate message"
            ),
        ),
    ]


def build_readme_agent_actions(root: str | Path = ".") -> ActionRegistry:
    """Create README agent actions bound to a project directory."""

    root_path = Path(root).resolve()

    def list_project_files() -> list[str]:
        """List top-level Python files in the project directory."""

        return sorted(
            path.name
            for path in root_path.iterdir()
            if path.is_file() and path.suffix == ".py"
        )

    def read_project_file(name: str) -> str:
        """Read a project file by name."""

        try:
            path = _safe_child_path(root_path, name)
            if not path.exists():
                return f"Error: {name} not found."
            if not path.is_file():
                return f"Error: {name} is not a file."
            return path.read_text(encoding="utf-8")
        except Exception as exc:
            return f"Error: {exc}"

    def terminate(message: str) -> str:
        """Terminate the agent loop and return the README content."""

        return f"{message}\nTerminating..."

    return ActionRegistry(
        [
            Action(
                name="list_project_files",
                function=list_project_files,
                description="Lists all Python files in the project.",
                parameters={"type": "object", "properties": {}, "required": []},
                terminal=False,
            ),
            Action(
                name="read_project_file",
                function=read_project_file,
                description="Reads a Python file from the project.",
                parameters={
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the Python file to read",
                        }
                    },
                    "required": ["name"],
                },
                terminal=False,
            ),
            Action(
                name="terminate",
                function=terminate,
                description="Terminates the session and returns the README content.",
                parameters={
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "Generated README content",
                        }
                    },
                    "required": ["message"],
                },
                terminal=True,
            ),
        ]
    )


def build_readme_agent(
    generate_response: Callable[[Prompt], str],
    root: str | Path = ".",
    agent_language: AgentLanguage | None = None,
    environment: Environment | None = None,
    verbose: bool = False,
) -> LanguageAgent:
    """Create a README-writing agent from GAME components."""

    return LanguageAgent(
        goals=build_readme_agent_goals(),
        agent_language=agent_language or AgentFunctionCallingActionLanguage(),
        action_registry=build_readme_agent_actions(root),
        generate_response=generate_response,
        environment=environment or Environment(),
        verbose=verbose,
    )


def extract_readme_from_memory_items(items: list[dict]) -> str | None:
    """Return README content from the final terminate action result, if present."""

    for item in reversed(items):
        content = item.get("content")
        if not isinstance(content, str):
            continue
        try:
            payload = json.loads(content)
        except json.JSONDecodeError:
            continue
        result = payload.get("result")
        if isinstance(result, str) and result.endswith("\nTerminating..."):
            return result.removesuffix("\nTerminating...")
    return None


def manual_generate_response(prompt: Prompt) -> str:
    """Prompt a human to provide the next JSON action invocation."""

    print("\nPrompt sent to the agent:\n")
    print(prompt.render())
    print("\nEnter the next action as JSON, for example:")
    print('{"tool_name": "list_project_files", "args": {}}')
    return input("Action JSON: ").strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the GAME README agent.")
    parser.add_argument("root", nargs="?", default=".", help="Project directory to analyze.")
    parser.add_argument("--max-iterations", type=int, default=10, help="Maximum agent loop iterations.")
    parser.add_argument("--verbose", action="store_true", help="Print loop progress.")
    args = parser.parse_args(argv)

    agent = build_readme_agent(
        generate_response=manual_generate_response,
        root=args.root,
        verbose=args.verbose,
    )
    final_memory = agent.run("Write a README for this project.", max_iterations=args.max_iterations)
    readme_content = extract_readme_from_memory_items(final_memory.get_memories())

    if readme_content:
        print("\nREADME CONTENT:\n")
        print(readme_content)
    else:
        print(final_memory.get_memories())
    return 0


def _safe_child_path(root: Path, file_name: str) -> Path:
    path = (root / file_name).resolve()
    if root != path and root not in path.parents:
        raise ValueError(f"{file_name} escapes the project root")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
