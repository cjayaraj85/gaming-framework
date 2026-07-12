"""Action interfaces for GAME agents.

Actions describe what an agent can do. A registered action includes the
callable implementation and a JSON schema for arguments; an action request can
reuse the same object shape with runtime arguments in ``parameters``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping, Sequence


class Action:
    """A capability available to an agent.

    The constructor supports two common forms:

    - ``Action(name, function, description, parameters_schema)``
    - ``Action(name, description, runtime_arguments)``

    The first form is used for registered executable actions. The second form
    keeps the policy-facing request syntax compact.
    """

    def __init__(
        self,
        name: str,
        function: Callable[..., Any] | str | None = None,
        description: str | Mapping[str, Any] | None = None,
        parameters: Mapping[str, Any] | None = None,
        terminal: bool = False,
    ) -> None:
        self.name = name
        self.terminal = terminal

        if callable(function) or function is None:
            self.function = function
            self.description = str(description or "")
            self.parameters = dict(parameters or {})
            return

        self.function = None
        self.description = function
        if isinstance(description, Mapping) and parameters is None:
            self.parameters = dict(description)
        else:
            self.parameters = dict(parameters or {})

    def execute(self, **args: Any) -> Any:
        """Execute the action's registered function."""

        if self.function is None:
            raise ActionError(f"Action '{self.name}' does not have an executable function")
        return self.function(**args)


class ActionRegistry:
    """Lookup table for executable actions by name."""

    def __init__(
        self,
        actions: Iterable[Action] | None = None,
        tags: Sequence[str] | None = None,
    ) -> None:
        self.actions: dict[str, Action] = {}
        for action in actions or ():
            self.register(action)
        if tags is not None:
            self._register_tagged_tools(tags)

    def register(self, action: Action) -> None:
        self.actions[action.name] = action

    def get_action(self, name: str) -> Action | None:
        return self.actions.get(name)

    def get_actions(self) -> list[Action]:
        return list(self.actions.values())

    def _register_tagged_tools(self, tags: Sequence[str]) -> None:
        from .tool_decorator import action_from_metadata, tools, tools_by_tag

        for tag in tags:
            for tool_name in tools_by_tag.get(tag, []):
                metadata = tools.get(tool_name)
                if metadata is not None:
                    self.register(action_from_metadata(metadata))


@dataclass(frozen=True)
class ActionResult:
    """The environment's response after executing an action."""

    action_name: str
    ok: bool
    output: Any = None
    error: str | None = None


class ActionError(RuntimeError):
    """Raised when an environment cannot execute an action."""
