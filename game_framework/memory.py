"""Memory implementations for GAME agents."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MemoryEntry:
    """One remembered interaction or observation."""

    role: str
    content: str


class Memory:
    """Simple append-only working memory for agent loops."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    def add_memory(self, memory: dict[str, Any]) -> None:
        """Add memory to working memory."""

        self.items.append(memory)

    def get_memories(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Return memories in prompt-ready list form."""

        if limit is None:
            return list(self.items)
        return list(self.items[:limit])


class ConversationMemory(Memory):
    """Conversation-shaped memory with role/content rendering.

    This intentionally stores complete observations, including full file
    contents in the Proactive Coder example, to mirror the motivating design.
    """

    def __init__(self) -> None:
        super().__init__()
        self._entries: list[MemoryEntry] = []

    def add(self, role: str, content: str) -> None:
        entry = MemoryEntry(role=role, content=content)
        self._entries.append(entry)
        self.add_memory({"role": role, "content": content})

    def add_memory(self, memory: dict[str, Any]) -> None:
        super().add_memory(memory)
        role = str(memory.get("role", "memory"))
        content = str(memory.get("content", memory))
        entry = MemoryEntry(role=role, content=content)
        if not self._entries or self._entries[-1] != entry:
            self._entries.append(entry)

    def extend(self, entries: list[MemoryEntry]) -> None:
        for entry in entries:
            self.add(entry.role, entry.content)

    @property
    def entries(self) -> tuple[MemoryEntry, ...]:
        return tuple(self._entries)

    def render(self) -> str:
        return "\n\n".join(f"{entry.role}: {entry.content}" for entry in self._entries)
