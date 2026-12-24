"""`ActionBuilder`: the input sources, and performing what they queued."""
from __future__ import annotations

from typing import Optional

from .... import _bridge
from . import _perform, interaction
from .key_actions import KeyActions
from .key_input import KeyInput
from .pointer_actions import PointerActions
from .pointer_input import PointerInput
from .wheel_actions import WheelActions
from .wheel_input import WheelInput


class ActionBuilder:
    def __init__(self, driver, mouse: Optional[PointerInput] = None,
                 wheel: Optional[WheelInput] = None,
                 keyboard: Optional[KeyInput] = None,
                 duration: int = 250) -> None:
        mouse = mouse or PointerInput(interaction.POINTER_MOUSE, "mouse")
        keyboard = keyboard or KeyInput(interaction.KEY)
        wheel = wheel or WheelInput(interaction.WHEEL)
        self.devices = [mouse, keyboard, wheel]
        self._key_action = KeyActions(keyboard)
        self._pointer_action = PointerActions(mouse, duration=duration)
        self._wheel_action = WheelActions(wheel)
        self.driver = driver

    def get_device_with(self, name: str):
        return next((d for d in self.devices if d.name == name), None)

    @property
    def pointer_inputs(self) -> list:
        return [d for d in self.devices if isinstance(d, PointerInput)]

    @property
    def key_inputs(self) -> list:
        return [d for d in self.devices if isinstance(d, KeyInput)]

    @property
    def key_action(self) -> KeyActions:
        return self._key_action

    @property
    def pointer_action(self) -> PointerActions:
        return self._pointer_action

    @property
    def wheel_action(self) -> WheelActions:
        return self._wheel_action

    def add_key_input(self, name: str) -> KeyInput:
        return self._add(KeyInput(name))

    def add_pointer_input(self, kind: str, name: str) -> PointerInput:
        return self._add(PointerInput(kind, name))

    def add_wheel_input(self, name: str) -> WheelInput:
        return self._add(WheelInput(name))

    def _add(self, device):
        self.devices.append(device)
        return device

    def perform(self) -> None:
        """Performs what every source holds, tick by tick, and empties them."""
        queued = [d for d in self.devices if d.actions]
        ticks = [(d, d.actions) for d in queued]
        for device in queued:
            device.actions = []
        with _bridge.closing_own_window(self.driver._current_page(),
                                        self.driver._timeouts.page_load):
            _perform.perform(self.driver, ticks)

    def clear_actions(self) -> None:
        """Releases every key and button still held."""
        _perform.release(self.driver)


__all__ = ["ActionBuilder"]
