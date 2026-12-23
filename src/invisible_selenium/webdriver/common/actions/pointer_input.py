"""The pointer input source."""
from __future__ import annotations

from typing import Optional

from ....common import exceptions as exc
from . import interaction
from .input_device import InputDevice

_ELEMENT_KEY = "element-6066-11e4-a52e-4f735466cecf"


def _encoded(action: dict) -> dict:
    origin = action.get("origin")
    if origin is not None and not isinstance(origin, str):
        action = dict(action, origin={_ELEMENT_KEY: origin.id})
    return action


class PointerInput(InputDevice):
    DEFAULT_MOVE_DURATION = 250

    def __init__(self, kind: str, name: Optional[str] = None) -> None:
        super().__init__(name)
        if kind not in interaction.POINTER_KINDS:
            raise exc.InvalidArgumentException("Invalid PointerInput kind '%s'" % kind)
        self.type = interaction.POINTER
        self.kind = kind

    def create_pointer_move(self, duration=DEFAULT_MOVE_DURATION, x: float = 0,
                            y: float = 0, origin=None, **properties) -> None:
        action = {"type": "pointerMove", "duration": duration, "x": x, "y": y,
                  "origin": "viewport" if origin is None else origin}
        action.update(_given(properties))
        self.add_action(action)

    def create_pointer_down(self, **properties) -> None:
        action = {"type": "pointerDown", "duration": 0}
        action.update(_given(properties))
        self.add_action(action)

    def create_pointer_up(self, button) -> None:
        self.add_action({"type": "pointerUp", "duration": 0, "button": button})

    def create_pointer_cancel(self) -> None:
        self.add_action({"type": "pointerCancel"})

    def encode(self) -> dict:
        return {"type": self.type, "parameters": {"pointerType": self.kind},
                "id": self.name, "actions": [_encoded(a) for a in self.actions]}


def _given(properties: dict) -> dict:
    return {k: v for k, v in properties.items() if v is not None}


__all__ = ["PointerInput"]
