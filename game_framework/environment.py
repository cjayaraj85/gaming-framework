"""Environment protocol and local filesystem implementation."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .actions import Action, ActionError, ActionResult


class Environment(Protocol):
    """Concrete executor for abstract agent actions."""

    def execute(self, action: Action) -> ActionResult:
        """Execute an action and return the result."""


class LocalProjectEnvironment:
    """Environment that executes project actions against a local directory."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def execute(self, action: Action) -> ActionResult:
        try:
            if action.name == "list_project_files":
                return ActionResult(action.name, True, self.list_project_files())
            if action.name == "read_project_file":
                path = self._require_path(action)
                return ActionResult(action.name, True, self.read_project_file(path))
            if action.name == "edit_project_file":
                path = self._require_path(action)
                content = action.parameters.get("content")
                if not isinstance(content, str):
                    raise ActionError("edit_project_file requires a string 'content' parameter")
                self.write_project_file(path, content)
                return ActionResult(action.name, True, f"Updated {path}")
            if action.name == "ask_user_to_select_feature":
                choices = action.parameters.get("choices")
                if not isinstance(choices, list) or not choices:
                    raise ActionError("ask_user_to_select_feature requires a non-empty 'choices' list")
                selected = self.ask_user_to_select_feature([str(choice) for choice in choices])
                return ActionResult(action.name, True, selected)
            raise ActionError(f"Unsupported action: {action.name}")
        except Exception as exc:
            return ActionResult(action.name, False, error=str(exc))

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

    def _require_path(self, action: Action) -> str:
        value = action.parameters.get("path")
        if not isinstance(value, str) or not value:
            raise ActionError(f"{action.name} requires a non-empty 'path' parameter")
        return value

    def _safe_path(self, relative_path: str) -> Path:
        path = (self.root / relative_path).resolve()
        if self.root != path and self.root not in path.parents:
            raise ActionError(f"Path escapes project root: {relative_path}")
        return path
