"""Builder of the pointer's actions."""
from __future__ import annotations

from typing import Optional

from . import interaction
from .interaction import Interaction
from .mouse_button import MouseButton
from .pointer_input import PointerInput


def _is_element(value) -> bool:
    from ...remote.webelement import WebElement
    return isinstance(value, WebElement)


class PointerActions(Interaction):
    def __init__(self, source: Optional[PointerInput] = None, duration: int = 250) -> None:
        if source is None:
            source = PointerInput(interaction.POINTER_MOUSE, "mouse")
        self._duration = duration
        super().__init__(source)

    def pointer_down(self, button=MouseButton.LEFT, width=None, height=None,
                     pressure=None, tangential_pressure=None, tilt_x=None,
                     tilt_y=None, twist=None, altitude_angle=None,
                     azimuth_angle=None):
        self.source.create_pointer_down(
            button=button, width=width, height=height, pressure=pressure,
            tangentialPressure=tangential_pressure, tiltX=tilt_x, tiltY=tilt_y,
            twist=twist, altitudeAngle=altitude_angle,
            azimuthAngle=azimuth_angle)
        return self

    def pointer_up(self, button=MouseButton.LEFT):
        self.source.create_pointer_up(button)
        return self

    def _move(self, origin, x, y, **properties):
        self.source.create_pointer_move(
            origin=origin, duration=self._duration, x=int(x), y=int(y),
            **properties)
        return self

    def move_to(self, element, x=0, y=0, **properties):
        if not _is_element(element):
            raise AttributeError("move_to requires a WebElement")
        return self._move(element, x, y, **_wire(properties))

    def move_by(self, x, y, **properties):
        return self._move(interaction.POINTER, x, y, **_wire(properties))

    def move_to_location(self, x, y, **properties):
        return self._move("viewport", x, y, **_wire(properties))

    def click(self, element=None, button=MouseButton.LEFT):
        if element:
            self.move_to(element)
        self.pointer_down(button)
        self.pointer_up(button)
        return self

    def context_click(self, element=None):
        return self.click(element=element, button=MouseButton.RIGHT)

    def click_and_hold(self, element=None, button=MouseButton.LEFT):
        if element:
            self.move_to(element)
        self.pointer_down(button=button)
        return self

    def release(self, button=MouseButton.LEFT):
        self.pointer_up(button=button)
        return self

    def double_click(self, element=None):
        if element:
            self.move_to(element)
        for _ in range(2):
            self.pointer_down(MouseButton.LEFT)
            self.pointer_up(MouseButton.LEFT)
        return self

    def pause(self, duration: float = 0):
        self.source.create_pause(duration)
        return self


_WIRE = {"width": "width", "height": "height", "pressure": "pressure",
         "tangential_pressure": "tangentialPressure", "tilt_x": "tiltX",
         "tilt_y": "tiltY", "twist": "twist",
         "altitude_angle": "altitudeAngle", "azimuth_angle": "azimuthAngle"}


def _wire(properties: dict) -> dict:
    unknown = set(properties) - set(_WIRE)
    if unknown:
        raise TypeError("unexpected arguments: %s" % ", ".join(sorted(unknown)))
    return {_WIRE[k]: v for k, v in properties.items()}


__all__ = ["PointerActions"]
