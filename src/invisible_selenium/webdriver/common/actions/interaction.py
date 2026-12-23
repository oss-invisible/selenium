"""Input source types and the base of the per-source action builders."""
from __future__ import annotations

from typing import Union

KEY = "key"
POINTER = "pointer"
NONE = "none"
WHEEL = "wheel"
SOURCE_TYPES = {KEY, POINTER, NONE}

POINTER_MOUSE = "mouse"
POINTER_TOUCH = "touch"
POINTER_PEN = "pen"
POINTER_KINDS = {POINTER_MOUSE, POINTER_TOUCH, POINTER_PEN}


class Interaction:
    PAUSE = "pause"

    def __init__(self, source) -> None:
        self.source = source


class Pause(Interaction):
    def __init__(self, source, duration: float = 0) -> None:
        super().__init__(source)
        self.duration = duration

    def encode(self):
        return {"type": self.PAUSE, "duration": int(self.duration * 1000)}


__all__ = ["KEY", "POINTER", "NONE", "WHEEL", "SOURCE_TYPES", "POINTER_MOUSE",
           "POINTER_TOUCH", "POINTER_PEN", "POINTER_KINDS", "Interaction",
           "Pause"]
