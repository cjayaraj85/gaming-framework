"""Proactive Coder example agent built with the GAME framework."""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .actions import Action
from .core import Agent, Goal, Instructions, Policy
from .environment import LocalProjectEnvironment
from .memory import ConversationMemory

SOURCE_EXTENSIONS = {
    ".py",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".md",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
}


@dataclass(frozen=True)
class FileSnapshot:
    path: str
    content: str


@dataclass(frozen=True)
class FileChange:
    path: str
    description: str
    build_content: Callable[[str | None], str]


@dataclass(frozen=True)
class FeatureIdea:
    title: str
    rationale: str
    changes: tuple[FileChange, ...]

    def summary(self) -> str:
        files = ", ".join(change.path for change in self.changes)
        return f"{self.title} ({files})"

    def describe(self) -> str:
        lines = [self.title, f"Why: {self.rationale}", "Changes:"]
        for change in self.changes:
            lines.append(f"- {change.path}: {change.description}")
        return "\n".join(lines)


class ProactiveCoderPolicy(Policy):
    """State-machine policy for the motivating GAME example."""

    def __init__(self, seed: int | None = None, dry_run: bool = False, max_files: int = 5) -> None:
        self._random = random.Random(seed)
        self._dry_run = dry_run
        self._max_files = max_files
        self._phase = "list"
        self._files: list[str] = []
        self._files_to_read: list[str] = []
        self._snapshots: list[FileSnapshot] = []
        self._ideas: list[FeatureIdea] = []
        self._selected: FeatureIdea | None = None
        self._pending_changes: list[FileChange] = []
        self._change_plan_started = False

    def next_action(self, agent: Agent) -> Action | None:
        self._absorb_last_result(agent)

        if self._phase == "list":
            self._phase = "read"
            return Action("list_project_files", "List files in the target project")

        if self._phase == "read":
            if self._files_to_read:
                path = self._files_to_read.pop(0)
                return Action("read_project_file", "Read a project file", {"path": path})
            self._ideas = propose_feature_ideas(self._files, self._snapshots)
            self._phase = "select"

        if self._phase == "select":
            self._phase = "apply"
            choices = [idea.describe() for idea in self._ideas]
            agent.memory.add("agent", "Proposed features:\n\n" + "\n\n".join(choices))
            if self._dry_run:
                agent.memory.add("agent", "Dry run enabled; stopping before user selection.")
                return None
            return Action(
                "ask_user_to_select_feature",
                "Ask the user which proposed feature to implement",
                {"choices": choices},
            )

        if self._phase == "apply":
            if self._selected is None:
                self._phase = "done"
                return None
            if not self._change_plan_started:
                self._pending_changes = list(self._selected.changes)
                self._change_plan_started = True
                agent.memory.add("agent", self._selected.describe())
            if self._pending_changes:
                change = self._pending_changes[0]
                if change.path in self._files and _snapshot_content(self._snapshots, change.path) is None:
                    return Action(
                        "read_project_file",
                        "Read the existing file before editing it",
                        {"path": change.path},
                    )
                self._pending_changes.pop(0)
                previous = _snapshot_content(self._snapshots, change.path)
                new_content = change.build_content(previous)
                return Action(
                    "edit_project_file",
                    "Edit a project file with the selected feature implementation",
                    {"path": change.path, "content": new_content},
                )
            self._phase = "done"

        return None

    def _absorb_last_result(self, agent: Agent) -> None:
        if not agent.steps:
            return

        step = agent.steps[-1]
        if not step.result.ok:
            self._phase = "done"
            return

        if step.action.name == "list_project_files" and not self._files:
            self._files = list(step.result.output)
            self._files_to_read = choose_files_to_read(self._files, self._random, self._max_files)
            return

        if step.action.name == "read_project_file":
            path = str(step.action.parameters["path"])
            if not any(snapshot.path == path for snapshot in self._snapshots):
                self._snapshots.append(FileSnapshot(path=path, content=str(step.result.output)))
            return

        if step.action.name == "ask_user_to_select_feature":
            selected_description = str(step.result.output)
            self._selected = next(
                (idea for idea in self._ideas if idea.describe() == selected_description),
                None,
            )


def build_proactive_coder(
    root: str | Path,
    seed: int | None = None,
    dry_run: bool = False,
) -> Agent:
    """Create the Proactive Coder example agent."""

    goals = (
        Goal(1, "identify_enhancements", "Identify potential enhancements"),
        Goal(2, "relevance", "Make sure enhancements are helpful and relevant"),
        Goal(3, "small_changes", "Keep enhancements small and self-contained"),
        Goal(4, "interface_safety", "Avoid breaking existing interfaces"),
        Goal(5, "user_approval", "Only implement features that the user agrees to"),
    )
    instructions = Instructions(
        steps=(
            "Pick a random file in the code base and read through it",
            "Read related files to the original file",
            "Read at most 5 files",
            "Propose three feature ideas implementable in 2-3 functions",
            "Ask the user to select which feature to implement",
            "List the files that will be edited and proposed changes",
            "Go file by file implementing the changes",
        ),
        constraints=("Prefer minimal edits", "Preserve existing public interfaces"),
    )
    actions = (
        Action(
            "list_project_files",
            "List project files",
            {"type": "object", "properties": {}, "required": []},
        ),
        Action(
            "read_project_file",
            "Read a project file",
            {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        ),
        Action(
            "ask_user_to_select_feature",
            "Ask user to select a feature",
            {
                "type": "object",
                "properties": {"choices": {"type": "array", "items": {"type": "string"}}},
                "required": ["choices"],
            },
        ),
        Action(
            "edit_project_file",
            "Edit a project file",
            {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        ),
    )
    return Agent(
        name="Proactive Coder",
        goals=goals,
        instructions=instructions,
        actions=actions,
        memory=ConversationMemory(),
        environment=LocalProjectEnvironment(root),
        policy=ProactiveCoderPolicy(seed=seed, dry_run=dry_run),
    )


def choose_files_to_read(files: list[str], rng: random.Random, max_files: int = 5) -> list[str]:
    candidates = [path for path in files if Path(path).suffix.lower() in SOURCE_EXTENSIONS]
    if not candidates:
        return []

    target = rng.choice(candidates)
    target_path = Path(target)
    related = [target]

    same_dir = [
        path
        for path in candidates
        if path != target and Path(path).parent == target_path.parent
    ]
    same_ext = [
        path
        for path in candidates
        if path != target and Path(path).suffix == target_path.suffix and path not in same_dir
    ]
    project_context = [
        path
        for path in candidates
        if Path(path).name.lower() in {"readme.md", "pyproject.toml", "package.json"}
    ]

    for group in (same_dir, same_ext, project_context):
        for path in group:
            if path not in related:
                related.append(path)
            if len(related) >= max_files:
                return related
    return related[:max_files]


def propose_feature_ideas(files: list[str], snapshots: list[FileSnapshot]) -> list[FeatureIdea]:
    ideas: list[FeatureIdea] = []
    file_set = set(files)

    if "README.md" not in file_set:
        ideas.append(_readme_idea(snapshots))
    else:
        ideas.append(_readme_usage_idea())

    if ".gitignore" not in file_set:
        ideas.append(_gitignore_idea())
    else:
        ideas.append(_gitignore_cache_idea())

    package_name = _infer_python_package(files)
    if package_name:
        ideas.append(_import_smoke_test_idea(package_name))
    else:
        ideas.append(_architecture_note_idea(snapshots))

    return ideas[:3]


def _readme_idea(snapshots: list[FileSnapshot]) -> FeatureIdea:
    sampled = snapshots[0].path if snapshots else "the project"

    def build(_: str | None) -> str:
        return (
            "# Project\n\n"
            "This repository contains a software project that can be explored and "
            "improved with the GAME agent design framework.\n\n"
            "## Getting Started\n\n"
            "1. Review the project files.\n"
            "2. Run the available tests or checks.\n"
            "3. Make small, self-contained changes and verify them locally.\n\n"
            "## Notes\n\n"
            f"The initial proactive scan started from `{sampled}`.\n"
        )

    return FeatureIdea(
        title="Add a concise README quick start",
        rationale="The repository has no README, so new contributors lack an entry point.",
        changes=(FileChange("README.md", "Create a short project overview and quick start.", build),),
    )


def _readme_usage_idea() -> FeatureIdea:
    def build(previous: str | None) -> str:
        content = previous or "# Project\n"
        if "## Usage" in content:
            return content
        return content.rstrip() + (
            "\n\n## Usage\n\n"
            "Run the project's tests or command-line entry points from the repository root. "
            "Keep changes small and verify behavior before committing.\n"
        )

    return FeatureIdea(
        title="Add a README usage section",
        rationale="A short usage section makes the existing repository easier to operate.",
        changes=(FileChange("README.md", "Append a compact Usage section if missing.", build),),
    )


def _gitignore_idea() -> FeatureIdea:
    def build(_: str | None) -> str:
        return (
            "__pycache__/\n"
            "*.py[cod]\n"
            ".pytest_cache/\n"
            ".mypy_cache/\n"
            ".ruff_cache/\n"
            ".venv/\n"
            "dist/\n"
            "build/\n"
            "*.egg-info/\n"
        )

    return FeatureIdea(
        title="Add Python development ignores",
        rationale="Ignoring generated files reduces noisy diffs and accidental commits.",
        changes=(FileChange(".gitignore", "Create a Python-focused .gitignore.", build),),
    )


def _gitignore_cache_idea() -> FeatureIdea:
    def build(previous: str | None) -> str:
        content = previous or ""
        additions = ["__pycache__/", ".pytest_cache/", ".mypy_cache/", ".ruff_cache/"]
        missing = [line for line in additions if line not in content.splitlines()]
        if not missing:
            return content
        separator = "" if content.endswith("\n") or not content else "\n"
        return content + separator + "\n".join(missing) + "\n"

    return FeatureIdea(
        title="Extend ignored Python cache files",
        rationale="Generated cache directories should not appear in repository status.",
        changes=(FileChange(".gitignore", "Add common Python cache directories if missing.", build),),
    )


def _import_smoke_test_idea(package_name: str) -> FeatureIdea:
    test_path = f"tests/test_{package_name}_import.py"

    def build(_: str | None) -> str:
        return (
            f"def test_{package_name}_imports() -> None:\n"
            f"    __import__({package_name!r})\n"
        )

    return FeatureIdea(
        title=f"Add an import smoke test for {package_name}",
        rationale="A tiny import test catches packaging and syntax regressions early.",
        changes=(FileChange(test_path, "Create a focused import smoke test.", build),),
    )


def _architecture_note_idea(snapshots: list[FileSnapshot]) -> FeatureIdea:
    sampled = snapshots[0].path if snapshots else "project files"

    def build(previous: str | None) -> str:
        content = previous or "# Architecture Notes\n"
        if "## Proactive Scan" in content:
            return content
        return content.rstrip() + (
            "\n\n## Proactive Scan\n\n"
            f"The first scan reviewed `{sampled}`. Keep future enhancements small, "
            "localized, and covered by the nearest available verification command.\n"
        )

    return FeatureIdea(
        title="Add lightweight architecture notes",
        rationale="A small design note captures context without changing runtime behavior.",
        changes=(FileChange("ARCHITECTURE.md", "Record scan context and change guidance.", build),),
    )


def _infer_python_package(files: list[str]) -> str | None:
    packages = []
    for path in files:
        parts = Path(path).parts
        if len(parts) == 2 and parts[1] == "__init__.py":
            packages.append(parts[0])
    if not packages:
        return None
    return sorted(packages)[0]


def _snapshot_content(snapshots: list[FileSnapshot], path: str) -> str | None:
    for snapshot in snapshots:
        if snapshot.path == path:
            return snapshot.content
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the GAME Proactive Coder example agent.")
    parser.add_argument("root", nargs="?", default=".", help="Project root to inspect and edit.")
    parser.add_argument("--seed", type=int, default=None, help="Random seed for reproducible file selection.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Read files and propose features without asking for selection or editing files.",
    )
    args = parser.parse_args(argv)

    agent = build_proactive_coder(args.root, seed=args.seed, dry_run=args.dry_run)
    agent.run(max_steps=12)
    print(agent.memory.render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
