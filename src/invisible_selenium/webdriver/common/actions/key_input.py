"""The keyboard input source."""
from __future__ import annotations

from typing import Optional

from . import interaction
from .input_device import InputDevice


class KeyInput(InputDevice):
    def __init__(self, name: Optional[str] = None) -> None:
        super().__init__(name)
        self.type = interaction.KEY

    def create_key_down(self, key) -> None:
        self.add_action({"type": "keyDown", "value": key})

    def create_key_up(self, key) -> None:
        self.add_action({"type": "keyUp", "value": key})

    def encode(self) -> dict:
        return {"type": self.type, "id": self.name, "actions": list(self.actions)}


__all__ = ["KeyInput"]
