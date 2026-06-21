"""Action interfaces for GAME agents.

Actions describe what an agent can do. They deliberately do not contain the
side-effecting implementation; environments execute actions in concrete ways.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class Action:
    """An abstract capability the agent can request from its environment."""

    name: str
    description: str
    parameters: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ActionResult:
    """The environment's response after executing an action."""

    action_name: str
    ok: bool
    output: Any = None
    error: str | None = None


class ActionError(RuntimeError):
    """Raised when an environment cannot execute an action."""
