"""Environment protocol and local filesystem implementation."""

from __future__ import annotations

from pathlib import Path
import time
import traceback
from typing import Any

from .actions import Action, ActionError, ActionRegistry, ActionResult


class Environment:
    """Concrete executor for abstract agent actions."""

    def execute_action(self, action: Action, args: dict[str, Any]) -> dict[str, Any]:
        """Execute an action and return a metadata-rich result."""

        try:
            result = action.execute(**args)
            return self.format_result(result)
        except Exception as exc:
            return {
                "tool_executed": False,
                "error": str(exc),
                "traceback": traceback.format_exc(),
                "timestamp": self._timestamp(),
            }

    def execute(self, action: Action) -> ActionResult:
        """Compatibility adapter for the existing agent loop."""

        result = self.execute_action(action, dict(action.parameters))
        if result["tool_executed"]:
            return ActionResult(action.name, True, result["result"])
        return ActionResult(action.name, False, error=result["error"])

    def format_result(self, result: Any) -> dict[str, Any]:
        """Format an action result with execution metadata."""

        return {
            "tool_executed": True,
            "result": result,
            "timestamp": self._timestamp(),
        }

    def _timestamp(self) -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%S%z")


class LocalProjectEnvironment(Environment):
    """Environment that executes project actions against a local directory."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.registry = ActionRegistry()
        self._register_project_actions()

    def execute(self, action: Action) -> ActionResult:
        registered_action = self.registry.get_action(action.name)
        if registered_action is None:
            return ActionResult(action.name, False, error=f"Unsupported action: {action.name}")

        result = self.execute_action(registered_action, dict(action.parameters))
        if result["tool_executed"]:
            return ActionResult(action.name, True, result["result"])
        return ActionResult(action.name, False, error=result["error"])

    def list_project_files(self) -> list[str]:
        ignored_dirs = {".git", ".venv", "__pycache__", ".pytest_cache", "dist", "build"}
        files: list[str] = []
        for path in sorted(self.root.rglob("*")):
            if any(part in ignored_dirs for part in path.parts):
                continue
            if path.is_file():
                files.append(path.relative_to(self.root).as_posix())
        return files

    def read_project_file(self, relative_path: str) -> str:
        path = self._safe_path(relative_path)
        if not path.is_file():
            raise ActionError(f"Not a file: {relative_path}")
        return path.read_text(encoding="utf-8")

    def write_project_file(self, relative_path: str, content: str) -> None:
        path = self._safe_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def ask_user_to_select_feature(self, choices: list[str]) -> str:
        print("Select a feature to implement:")
        for index, choice in enumerate(choices, start=1):
            print(f"{index}. {choice}")

        while True:
            raw = input("Enter a number: ").strip()
            try:
                index = int(raw)
            except ValueError:
                print("Please enter a number.")
                continue
            if 1 <= index <= len(choices):
                return choices[index - 1]
            print(f"Please enter a number from 1 to {len(choices)}.")

    def _read_project_file_action(self, path: str) -> str:
        return self.read_project_file(path)

    def _edit_project_file_action(self, path: str, content: str) -> str:
        self.write_project_file(path, content)
        return f"Updated {path}"

    def _safe_path(self, relative_path: str) -> Path:
        path = (self.root / relative_path).resolve()
        if self.root != path and self.root not in path.parents:
            raise ActionError(f"Path escapes project root: {relative_path}")
        return path

    def _register_project_actions(self) -> None:
        self.registry.register(
            Action(
                name="list_project_files",
                function=self.list_project_files,
                description="List files in the project directory",
                parameters={"type": "object", "properties": {}, "required": []},
            )
        )
        self.registry.register(
            Action(
                name="read_project_file",
                function=self._read_project_file_action,
                description="Read the contents of a project file",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Project-relative file path to read",
                        }
                    },
                    "required": ["path"],
                },
            )
        )
        self.registry.register(
            Action(
                name="edit_project_file",
                function=self._edit_project_file_action,
                description="Replace the contents of a project file",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "Project-relative file path to edit",
                        },
                        "content": {
                            "type": "string",
                            "description": "Full replacement file contents",
                        },
                    },
                    "required": ["path", "content"],
                },
            )
        )
        self.registry.register(
            Action(
                name="ask_user_to_select_feature",
                function=self.ask_user_to_select_feature,
                description="Ask the user to choose one feature proposal",
                parameters={
                    "type": "object",
                    "properties": {
                        "choices": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Feature proposals to choose from",
                        }
                    },
                    "required": ["choices"],
                },
            )
        )
