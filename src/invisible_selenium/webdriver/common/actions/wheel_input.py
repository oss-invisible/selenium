"""The wheel input source, and `ScrollOrigin`: where a scroll starts."""
from __future__ import annotations

from typing import Optional, Union

from ....common import exceptions as exc
from . import interaction
from .input_device import InputDevice

_ELEMENT_KEY = "element-6066-11e4-a52e-4f735466cecf"


class ScrollOrigin:
    def __init__(self, origin, x_offset: int, y_offset: int) -> None:
        self._origin = origin
        self._x_offset = x_offset
        self._y_offset = y_offset

    @classmethod
    def from_element(cls, element, x_offset: int = 0, y_offset: int = 0):
        return cls(element, x_offset, y_offset)

    @classmethod
    def from_viewport(cls, x_offset: int = 0, y_offset: int = 0):
        return cls("viewport", x_offset, y_offset)

    @property
    def origin(self) -> Union[str, object]:
        return self._origin

    @property
    def x_offset(self) -> int:
        return self._x_offset

    @property
    def y_offset(self) -> int:
        return self._y_offset


class WheelInput(InputDevice):
    def __init__(self, name: Optional[str] = None) -> None:
        super().__init__(name)
        self.type = interaction.WHEEL

    def create_scroll(self, x: int, y: int, delta_x: int, delta_y: int,
                      duration: int, origin) -> None:
        for value in (x, y, delta_x, delta_y):
            if not isinstance(value, int):
                raise exc.InvalidArgumentException(
                    "Expected an integer, got %r" % (value,))
        self.add_action({"type": "scroll", "x": x, "y": y, "deltaX": delta_x,
                         "deltaY": delta_y, "duration": duration,
                         "origin": origin})

    def encode(self) -> dict:
        actions = []
        for action in self.actions:
            origin = action.get("origin")
            if origin is not None and not isinstance(origin, str):
                action = dict(action, origin={_ELEMENT_KEY: origin.id})
            actions.append(action)
        return {"type": self.type, "id": self.name, "actions": actions}


__all__ = ["ScrollOrigin", "WheelInput"]
