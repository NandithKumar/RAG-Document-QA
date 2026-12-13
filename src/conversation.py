"""Bounded short-term context for follow-up questions."""

from collections import deque


class ConversationHistory:
    def __init__(self, max_turns: int = 6):
        if not 1 <= max_turns <= 20:
            raise ValueError("Use 1 to 20 turns")
        self.max_turns = max_turns
        self.messages = deque(maxlen=2 * max_turns)

    def add(self, role: str, content: str):
        if role not in {"user", "assistant"}:
            raise ValueError("Unknown role")
        self.messages.append({"role": role, "content": content[:2000]})

    def format(self) -> str:
        return (
            "\n".join(f"{m['role'].title()}: {m['content']}" for m in self.messages)
            or "No previous messages."
        )

    def clear(self):
        self.messages.clear()
