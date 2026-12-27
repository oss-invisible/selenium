"""Runs the ticks of the input sources on the engine.

A tick holds at most one action per source, dispatched in the order of the
sources; a tick lasts as long as its longest pause.

⛔ WHAT A PERSON'S HAND DOES STAYS. A pointer move is drawn by the session's
path generator, not a straight line over `duration` ms; a press lasts the
session's dwell; a run of typed characters keeps the session's typing rhythm;
a wheel scrolls in notches.
"""
from __future__ import annotations

import time
from typing import NamedTuple, Optional

from invisible_core.juggler.connection import Interrupted

from .... import _bridge
from ....common import exceptions as exc
from . import _scroll_end

#: The Windows default mouse settings: the double-click time in ms, and the
#: size of the double-click rectangle and of the movement threshold in px.
_DOUBLE_CLICK_MS = 500
_DOUBLE_CLICK_PX = 4


class _Clicks(NamedTuple):
    """What the click count of the next press is made from."""

    first: Optional[tuple] = None     # (button, at, x, y) a double click can pair with
    pressed: Optional[float] = None   # time of the last press
    released: Optional[tuple] = None  # (button, x, y) of the last release
    count: int = 0


def _near(released, x, y) -> bool:
    return (released is not None and abs(released[1] - x) < _DOUBLE_CLICK_PX
            and abs(released[2] - y) < _DOUBLE_CLICK_PX)


def _pressed(clicks: _Clicks, button: int, at: float, x, y) -> _Clicks:
    """The state after a press; `count` is what a page reads in `detail`.

    The count of Windows, from StealthClickCount.h of the engine (Firefox
    `nsWindow::DispatchMouseEvent` over the double click of win32kfull.sys):
    the second press of a button within 500 ms of the first and inside the
    rectangle -2..+1 px around it is 2, and the next pair starts over; any
    other press counts one up when it comes less than 500 ms after the last
    press, less than 4 px from the last release, with its button; else it is 1.
    Four quick clicks read 1, 2, 3, 2.
    """
    first, half = clicks.first, _DOUBLE_CLICK_PX // 2
    double = (first is not None and first[0] == button
              and (at - first[1]) * 1000 <= _DOUBLE_CLICK_MS
              and -half <= x - first[2] < half and -half <= y - first[3] < half)
    if double:
        count = 2
    elif (clicks.pressed is not None
          and (at - clicks.pressed) * 1000 < _DOUBLE_CLICK_MS
          and _near(clicks.released, x, y) and clicks.released[0] == button):
        count = clicks.count + 1
    else:
        count = 1
    return clicks._replace(first=None if double else (button, at, x, y),
                           pressed=at, count=count)


class _State:
    """What stays between two performs on one page, like WebDriver's input state."""

    def __init__(self) -> None:
        self.keys: list = []        # (value, engine name) held down
        self.buttons: dict = {}     # button -> (pressed at, click count)
        self.clicks = _Clicks()
        self.released_at = None     # time of the last release
        self.held_ms = 0.0          # how long the last released press was held


def _state(actions) -> _State:
    state = getattr(actions, "_webdriver_input", None)
    if state is None:
        state = actions._webdriver_input = _State()
    return state


def perform(driver, sources) -> None:
    """`sources` is [(device, [action, ...])] in dispatch order."""
    driver._check_alert()
    length = max((len(a) for _, a in sources), default=0)
    ticks = [[(d, a[i]) for d, a in sources if i < len(a)] for i in range(length)]
    try:
        _run(driver, ticks)
    except Interrupted:
        # A dialog opened during the chain: the command ends there and the dialog stays for the next one, as Marionette ends a
        # command when one opens (`WebElement._engine`, `WebDriver._watch`).
        return
    except exc.WebDriverException:
        raise
    except Exception as e:
        raise _bridge.translate(e) from None


def _run(driver, ticks) -> None:
    index = 0
    while index < len(ticks):
        # A dialog that opened while no command was waiting (during a pause): what the next tick writes would get no reply.
        if driver._pending_dialog(driver._page) is not None:
            return
        taken, text = _typed_run(ticks, index)
        if taken:
            _bridge.type_keys(driver._current_page().actions, text, sticky=False)
            index += taken
            continue
        start = time.monotonic()
        wait = 0.0
        for device, action in ticks[index]:
            if action["type"] == "pause":
                wait = max(wait, action.get("duration", 0) / 1000.0)
            else:
                _dispatch(driver, device, action)
        left = wait - (time.monotonic() - start)
        if left > 0:
            time.sleep(left)
        index += 1


def _only_key(tick, kind):
    """The key action of a tick whose other sources only idle, else None."""
    found = None
    for _, action in tick:
        if action["type"] == kind:
            if found is not None:
                return None
            found = action
        elif action["type"] != "pause" or action.get("duration", 0):
            return None
    return found


def _typed_run(ticks, index):
    """The text of consecutive keyDown/keyUp pairs of the same character, and
    the number of ticks they take. They are typed as one run."""
    text, at = [], index
    while at + 1 < len(ticks):
        down = _only_key(ticks[at], "keyDown")
        up = _only_key(ticks[at + 1], "keyUp")
        if down is None or up is None or down["value"] != up["value"]:
            break
        text.append(down["value"])
        at += 2
    return at - index, "".join(text)


def _dispatch(driver, device, action) -> None:
    kind = action["type"]
    actions = driver._current_page().actions
    if kind in ("keyDown", "keyUp"):
        _key(actions, action)
        return
    if kind == "scroll":
        _scroll(driver, action)
        return
    if getattr(device, "kind", "mouse") != "mouse":
        raise exc.InvalidArgumentException(
            "%s pointer input is not supported: this browser declares a mouse"
            % device.kind)
    extra = set(action) - {"type", "duration", "x", "y", "origin", "button"}
    if extra:
        raise exc.InvalidArgumentException(
            "pointer properties are not supported for a mouse: %s"
            % ", ".join(sorted(extra)))
    if kind == "pointerMove":
        _move(driver, action)
    elif kind == "pointerDown":
        _down(actions, action.get("button", 0))
    elif kind == "pointerUp":
        _up(actions, action.get("button", 0))
    elif kind == "pointerCancel":
        for button in list(_state(actions).buttons):
            _up(actions, button)


# ── keys ────────────────────────────────────────────────────────────────────
def _key(actions, action) -> None:
    value = str(action["value"])
    keyboard = actions.keyboard
    state = _state(actions)
    if value == _bridge.NULL_KEY:
        if action["type"] == "keyDown":
            _release_keys(actions)
        return
    if action["type"] == "keyDown":
        if _bridge.is_special(value):
            name = _bridge.key_name(value)
        elif getattr(keyboard, "modifiers", None):
            # Shift + "a" is "A": press the physical key and let the layout
            # resolve it against what is held.
            name = _bridge._code_of(keyboard, value)
        else:
            name = value
        keyboard.down(name)
        state.keys.append((value, name))
        return
    for i in range(len(state.keys) - 1, -1, -1):
        if state.keys[i][0] == value:
            keyboard.up(state.keys.pop(i)[1])
            return
    keyboard.up(_bridge.key_name(value) if _bridge.is_special(value) else value)


def _release_keys(actions) -> None:
    state = _state(actions)
    while state.keys:
        try:
            actions.keyboard.up(state.keys.pop()[1])
        except Exception:
            pass


# ── the pointer ─────────────────────────────────────────────────────────────
def centre(element, dx: float = 0, dy: float = 0):
    """The element's centre in viewport pixels, scrolled into view first.

    ⛔ W3C refuses a move to an element outside the viewport; a person scrolls
    to it first, and so does this, with the native scroll of the utility
    world."""
    element = getattr(element, "wrapped_element", element)
    element._check_alive()
    page = element._page
    page.injected.scroll_into_view(element._frame_id, element._oid)
    point = page.actions._center_point(element._frame_id, element._oid)
    if point is None:
        raise exc.MoveTargetOutOfBoundsException("the element has no box to move to")
    return point[0] + dx, point[1] + dy


def move_to(actions, x: float, y: float) -> None:
    w, h = actions._viewport()
    if w is not None and h is not None and not (0 <= x <= w and 0 <= y <= h):
        raise exc.MoveTargetOutOfBoundsException(
            "(%s, %s) is out of bounds of viewport width (%s) and height (%s)"
            % (x, y, w, h))
    actions.glide_to(x, y)


def _move(driver, action) -> None:
    origin, x, y = action["origin"], action["x"], action["y"]
    actions = driver._current_page().actions
    if origin == "pointer":
        px, py = actions.position
        move_to(actions, px + x, py + y)
    elif origin == "viewport":
        move_to(actions, x, y)
    else:
        move_to(actions, *centre(origin, x, y))
    state = _state(actions)
    if not _near(state.clicks.released, *actions.position):
        state.clicks = state.clicks._replace(count=0)


def _down(actions, button: int) -> None:
    from invisible_core.juggler.keyboard import BUTTON_MASK
    if button not in BUTTON_MASK:
        raise exc.InvalidArgumentException("mouse button %s is not supported" % button)
    state = _state(actions)
    if button in state.buttons:
        return
    last = state.clicks.released
    if last is not None and last[0] == button and _near(last, *actions.position):
        # A second click of a run: a hand does not press again at once.
        since = (time.monotonic() - state.released_at) * 1000
        if since <= _DOUBLE_CLICK_MS:
            # The wait is chosen beside how long the press was really held, so
            # the pair stays inside the double-click time.
            gap = actions._click_plan(2, held_ms=state.held_ms)[0][1]
            if gap > since:
                time.sleep((gap - since) / 1000.0)
    at = time.monotonic()
    state.clicks = _pressed(state.clicks, button, at, *actions.position)
    count = state.clicks.count
    actions.mouse_down(button=button, clicks=count)
    state.buttons[button] = (at, count)


def _up(actions, button: int) -> None:
    state = _state(actions)
    if button not in state.buttons:
        return
    at, count = state.buttons.pop(button)
    dwell = actions._click_plan(1)[0][0]
    held = (time.monotonic() - at) * 1000
    if dwell > held:
        time.sleep((dwell - held) / 1000.0)
    actions.mouse_up(button=button, clicks=count)
    state.clicks = state.clicks._replace(released=(button, *actions.position))
    state.released_at = time.monotonic()
    state.held_ms = (state.released_at - at) * 1000


# ── the wheel ───────────────────────────────────────────────────────────────
def _scroll(driver, action) -> None:
    origin, x, y = action["origin"], action["x"], action["y"]
    dx, dy = action["deltaX"], action["deltaY"]
    if not isinstance(origin, str):
        if not (x or y or dx or dy):
            _scroll_into_view(origin)
            return
        point = centre(origin, x, y)
        move_to(driver._current_page().actions, *point)
    elif x or y:
        move_to(driver._current_page().actions, x, y)
    page = driver._current_page()
    with _scroll_end.until_over(page, dx, dy):
        _wheel(page.actions, dx, dy)


def _scroll_into_view(element) -> None:
    """Scrolls with the wheel until the element is in view."""
    element = getattr(element, "wrapped_element", element)
    element._check_alive()
    page = element._page
    box = page.injected.bounding_box(element._frame_id, element._oid)
    w, h = page.actions._viewport()
    if box is None or w is None:
        return
    dx = dy = 0.0
    if box["y"] < 0 or box["y"] + box["height"] > h:
        dy = box["y"] + box["height"] / 2.0 - h / 2.0
    if box["x"] < 0 or box["x"] + box["width"] > w:
        dx = box["x"] + box["width"] / 2.0 - w / 2.0
    if dx or dy:
        with _scroll_end.until_over(page, dx, dy):
            _wheel(page.actions, dx, dy)


def _wheel(actions, dx: float, dy: float) -> None:
    """A scroll by an amount, as the notches of a mouse wheel.

    ⛔ THE SERIES IS THE CORE'S. `Actions.wheel` sends the nearest whole number of notches, at least one, of what the page
    says a notch is worth, with the session's hand on the mouse and inside its time budget. A split here before the call
    gave each part at least one notch: 200 px were three."""
    actions.wheel(dx, dy, plan=actions.hand_plan(), budget_s=actions.motion_budget_s or 0.0)


def release(driver) -> None:
    """Releases every button and key still held, last pressed first."""
    actions = driver._current_page().actions
    state = _state(actions)
    for button in reversed(list(state.buttons)):
        try:
            _up(actions, button)
        except Exception:
            pass
    state.buttons.clear()
    _release_keys(actions)
    state.clicks = _Clicks()
