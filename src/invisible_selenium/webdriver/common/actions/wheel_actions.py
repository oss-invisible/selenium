"""Builder of the wheel's actions."""
from __future__ import annotations

from typing import Optional

from . import interaction
from .interaction import Interaction
from .wheel_input import WheelInput


class WheelActions(Interaction):
    def __init__(self, source: Optional[WheelInput] = None) -> None:
        super().__init__(source if source is not None else WheelInput(interaction.WHEEL))

    def pause(self, duration: float = 0):
        self.source.create_pause(duration)
        return self

    def scroll(self, x=0, y=0, delta_x=0, delta_y=0, duration=0, origin="viewport"):
        self.source.create_scroll(x, y, delta_x, delta_y, duration, origin)
        return self


__all__ = ["WheelActions"]
