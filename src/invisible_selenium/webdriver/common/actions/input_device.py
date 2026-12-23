"""An input source: a name and the queue of its actions, one per tick."""
from __future__ import annotations

import uuid
from typing import Optional


class InputDevice:
    def __init__(self, name: Optional[str] = None) -> None:
        self.name = name or str(uuid.uuid4())
        self.actions: list = []

    def add_action(self, action) -> None:
        self.actions.append(action)

    def clear_actions(self) -> None:
        self.actions = []

    def create_pause(self, duration: float = 0) -> None:
        self.add_action({"type": "pause", "duration": int(duration * 1000)})


__all__ = ["InputDevice"]
