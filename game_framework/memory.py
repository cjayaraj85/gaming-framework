"""Memory implementations for GAME agents."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MemoryEntry:
    """One remembered interaction or observation."""

    role: str
    content: str


class ConversationMemory:
    """Simple append-only conversational memory.

    This intentionally stores complete observations, including full file
    contents in the Proactive Coder example, to mirror the motivating design.
    """

    def __init__(self) -> None:
        self._entries: list[MemoryEntry] = []

    def add(self, role: str, content: str) -> None:
        self._entries.append(MemoryEntry(role=role, content=content))

    def extend(self, entries: list[MemoryEntry]) -> None:
        self._entries.extend(entries)

    @property
    def entries(self) -> tuple[MemoryEntry, ...]:
        return tuple(self._entries)

    def render(self) -> str:
        return "\n\n".join(f"{entry.role}: {entry.content}" for entry in self._entries)
