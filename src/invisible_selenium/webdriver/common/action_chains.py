"""`ActionChains`: queued pointer, keyboard and wheel actions, like Selenium's.

⛔ THE POINTER TRAVELS. Selenium's `move_to_element` is a W3C pointerMove,
which geckodriver delivers as a straight line with evenly spaced events over
`duration` ms. Here every move is drawn by the session's path generator and
delivered under the engine's pacing, the same movement invisible_playwright
makes; presses have the session's durations and keys its typing rhythm. The
queue, the methods and their arguments are Selenium's.

Each method queues one action per source and tick, padding the other source
with pauses so that the keyboard and the pointer stay in step.
"""
from __future__ import annotations

from .actions.action_builder import ActionBuilder
from .actions.key_input import KeyInput
from .actions.pointer_input import PointerInput
from .actions.wheel_input import ScrollOrigin, WheelInput


class ActionChains:
    def __init__(self, driver, duration: int = 250, devices=None) -> None:
        self._driver = driver
        mouse = keyboard = wheel = None
        for device in devices or []:
            if isinstance(device, PointerInput):
                mouse = device
            elif isinstance(device, KeyInput):
                keyboard = device
            elif isinstance(device, WheelInput):
                wheel = device
        self.w3c_actions = ActionBuilder(driver, mouse=mouse, keyboard=keyboard,
                                         wheel=wheel, duration=duration)

    def perform(self) -> None:
        """Performs all stored actions, in order."""
        self.w3c_actions.perform()

    def reset_actions(self) -> None:
        """Releases what is still held and clears the stored actions."""
        self.w3c_actions.clear_actions()
        for device in self.w3c_actions.devices:
            device.clear_actions()

    def __enter__(self):
        return self

    def __exit__(self, _type, _value, _traceback) -> None:
        pass

    def _idle(self, ticks: int = 1):
        for _ in range(ticks):
            self.w3c_actions.key_action.pause()

    # ── pointer ─────────────────────────────────────────────────────────────
    def click(self, on_element=None):
        """Clicks an element, or where the pointer is."""
        if on_element:
            self.move_to_element(on_element)
        self.w3c_actions.pointer_action.click()
        self._idle(2)
        return self

    def click_and_hold(self, on_element=None):
        """Holds down the left mouse button on an element or where it is."""
        if on_element:
            self.move_to_element(on_element)
        self.w3c_actions.pointer_action.click_and_hold()
        self._idle()
        return self

    def context_click(self, on_element=None):
        """Right-clicks an element or where the pointer is."""
        if on_element:
            self.move_to_element(on_element)
        self.w3c_actions.pointer_action.context_click()
        self._idle(2)
        return self

    def double_click(self, on_element=None):
        """Double-clicks an element or where the pointer is."""
        if on_element:
            self.move_to_element(on_element)
        self.w3c_actions.pointer_action.double_click()
        self._idle(4)
        return self

    def release(self, on_element=None):
        """Releases a held mouse button on an element or where it is."""
        if on_element:
            self.move_to_element(on_element)
        self.w3c_actions.pointer_action.release()
        self._idle()
        return self

    def drag_and_drop(self, source, target):
        """Holds the button on the source, travels to the target, releases."""
        self.click_and_hold(source)
        self.release(target)
        return self

    def drag_and_drop_by_offset(self, source, xoffset: int, yoffset: int):
        """Holds the button on the source, travels by an offset, releases."""
        self.click_and_hold(source)
        self.move_by_offset(xoffset, yoffset)
        self.release()
        return self

    def move_by_offset(self, xoffset: int, yoffset: int):
        """Moves the pointer by an offset from where it is."""
        self.w3c_actions.pointer_action.move_by(xoffset, yoffset)
        self._idle()
        return self

    def move_to_element(self, to_element):
        """Moves the pointer to the middle of an element."""
        self.w3c_actions.pointer_action.move_to(to_element)
        self._idle()
        return self

    def move_to_element_with_offset(self, to_element, xoffset: int, yoffset: int):
        """Moves the pointer to an offset from the middle of an element, which
        is Selenium 4's origin for this offset."""
        self.w3c_actions.pointer_action.move_to(to_element, int(xoffset), int(yoffset))
        self._idle()
        return self

    # ── keyboard ────────────────────────────────────────────────────────────
    def key_down(self, value: str, element=None):
        """Presses a key without releasing it (for modifiers)."""
        if element:
            self.click(element)
        self.w3c_actions.key_action.key_down(value)
        self.w3c_actions.pointer_action.pause()
        return self

    def key_up(self, value: str, element=None):
        """Releases a key pressed with key_down."""
        if element:
            self.click(element)
        self.w3c_actions.key_action.key_up(value)
        self.w3c_actions.pointer_action.pause()
        return self

    def send_keys(self, *keys_to_send: str):
        """Sends keys to the element that has focus; each key is pressed and
        released on its own, as in Selenium's ActionChains."""
        for key in "".join(str(k) for k in keys_to_send):
            self.key_down(key)
            self.key_up(key)
        return self

    def send_keys_to_element(self, element, *keys_to_send: str):
        """Clicks an element, then sends keys to it."""
        self.click(element)
        return self.send_keys(*keys_to_send)

    # ── time and wheel ──────────────────────────────────────────────────────
    def pause(self, seconds: float | int):
        """Pauses all inputs for the given duration in seconds."""
        self.w3c_actions.pointer_action.pause(seconds)
        self.w3c_actions.key_action.pause(seconds)
        return self

    def scroll_to_element(self, element):
        """Scrolls with the wheel until the element is in view."""
        self.w3c_actions.wheel_action.scroll(origin=element)
        return self

    def scroll_by_amount(self, delta_x: int, delta_y: int):
        """Scrolls by the given amounts, from where the pointer is."""
        self.w3c_actions.wheel_action.scroll(delta_x=delta_x, delta_y=delta_y)
        return self

    def scroll_from_origin(self, scroll_origin: ScrollOrigin, delta_x: int,
                           delta_y: int):
        """Moves the pointer to an origin, then scrolls by the given amounts."""
        if not isinstance(scroll_origin, ScrollOrigin):
            raise TypeError("Expected object of type ScrollOrigin, got: "
                            "%s" % type(scroll_origin))
        self.w3c_actions.wheel_action.scroll(
            origin=scroll_origin.origin, x=scroll_origin.x_offset,
            y=scroll_origin.y_offset, delta_x=delta_x, delta_y=delta_y)
        return self


__all__ = ["ActionChains"]
