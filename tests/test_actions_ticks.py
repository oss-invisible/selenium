"""The ticks of `ActionBuilder` and `ActionChains` on a fake engine page."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from invisible_core.juggler._behaviour import PointerPersona, plan_click
from invisible_core.juggler.connection import Interrupted
from invisible_selenium.common import exceptions as exc
from invisible_selenium.webdriver.common.action_chains import ActionChains
from invisible_selenium.webdriver.common.actions import _perform
from invisible_selenium.webdriver.common.actions.action_builder import ActionBuilder
from invisible_selenium.webdriver.common.actions.pointer_input import PointerInput
from invisible_selenium.webdriver.common.keys import Keys
from invisible_selenium.webdriver.support.events import (AbstractEventListener,
                                                         EventFiringWebDriver)


class Keyboard:
    def __init__(self, log):
        self.log, self.modifiers = log, set()

    def down(self, name):
        self.log.append(("down", name))
        if name == "Shift":
            self.modifiers.add(name)

    def up(self, name):
        self.log.append(("up", name))
        self.modifiers.discard(name)

    def press(self, name):
        self.log.append(("press", name))


class Actions:
    motion_budget_s = 2.5

    def __init__(self):
        self.log = []
        self.keyboard = Keyboard(self.log)
        self.position = (0, 0)

    def _viewport(self):
        return 800, 600

    def _click_plan(self, clicks, delay_ms=None, held_ms=None):
        return [(1.0, 1.0)] * clicks

    def glide_to(self, x, y):
        self.position = (x, y)
        self.log.append(("move", x, y))

    def mouse_down(self, *, button, clicks):
        self.log.append(("mousedown", button, clicks))

    def mouse_up(self, *, button, clicks):
        self.log.append(("mouseup", button, clicks))

    def hand_plan(self):
        return "the hand"

    def wheel(self, dx, dy, *, plan=None, budget_s=0.0):
        self.log.append(("wheel", dx, dy, plan, budget_s))

    def _type(self, text):
        self.log.append(("type", text))


class Driver:
    def __init__(self):
        self.page = type("Page", (), {"actions": Actions()})()
        self.page.context = SimpleNamespace(pages=[self.page])  # the tab is open
        self.page.lifecycle = SimpleNamespace(main_frame=None)  # no document: a scroll has nothing to hear
        self._timeouts = SimpleNamespace(page_load=300)
        self._page = self.page
        self.dialog = None

    def _check_alert(self):
        pass

    def _pending_dialog(self, page):
        return self.dialog

    def _current_page(self):
        return self.page

    @property
    def log(self):
        return self.page.actions.log


class Clock:
    """The time the ticks read and sleep on, so a test chooses no instant."""

    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


# 122 and 3635: hands whose held press and wait, drawn apart, passed 500 ms.
@pytest.mark.parametrize("seed", [122, 3635])
def test_a_double_click_of_a_long_hand_stays_a_double_click(monkeypatch, seed):
    persona, drawn = PointerPersona.from_seed(seed), []

    def plan(clicks, delay_ms=None, held_ms=None):
        drawn.append(clicks)
        return plan_click(persona, clicks, nonce=len(drawn), held_ms=held_ms)

    d = Driver()
    monkeypatch.setattr(d.page.actions, "_click_plan", plan)
    monkeypatch.setattr(_perform, "time", Clock())
    ActionChains(d).double_click().perform()
    assert [entry[2] for entry in d.log if entry[0] == "mousedown"] == [1, 2]


def test_a_double_click_counts_one_then_two():
    d = Driver()
    ActionChains(d).move_by_offset(10, 10).double_click().perform()
    assert d.log == [("move", 10, 10), ("mousedown", 0, 1), ("mouseup", 0, 1),
                     ("mousedown", 0, 2), ("mouseup", 0, 2)]


def _counts(d):
    return [e[2] for e in d.log if e[0] == "mousedown"]


def test_four_quick_clicks_count_as_on_windows():
    d = Driver()
    ActionChains(d).click().click().click().click().perform()
    assert _counts(d) == [1, 2, 3, 2]


def test_a_click_five_px_away_starts_over():
    d = Driver()
    ActionChains(d).click().move_by_offset(5, 0).click().perform()
    assert _counts(d) == [1, 1]


def test_a_late_click_starts_over():
    d = Driver()
    ActionChains(d).click().pause(0.55).click().perform()
    assert _counts(d) == [1, 1]


def test_send_keys_keeps_the_typing_rhythm():
    d = Driver()
    ActionChains(d).send_keys("foo").perform()
    assert d.log == [("type", "foo")]


def test_keys_under_shift_are_pressed_one_by_one():
    d = Driver()
    ActionChains(d).key_down(Keys.SHIFT).send_keys("ab").key_up(Keys.SHIFT).perform()
    assert [e[0] for e in d.log] == ["down", "press", "press", "up"]


def test_a_button_held_by_one_perform_is_released_by_the_next():
    d = Driver()
    ActionChains(d).click_and_hold().perform()
    ActionChains(d).release().perform()
    assert d.log == [("mousedown", 0, 1), ("mouseup", 0, 1)]


def test_clear_actions_releases_what_is_held():
    d = Driver()
    chain = ActionChains(d).key_down(Keys.SHIFT).click_and_hold()
    chain.perform()
    del d.log[:]
    chain.reset_actions()
    assert d.log == [("mouseup", 0, 1), ("up", "Shift")]
    assert all(not device.actions for device in chain.w3c_actions.devices)


def test_a_move_outside_the_viewport_is_refused():
    with pytest.raises(exc.MoveTargetOutOfBoundsException):
        ActionChains(Driver()).move_by_offset(-1, -1).perform()


def test_a_touch_pointer_is_refused_by_name():
    builder = ActionBuilder(Driver(), mouse=PointerInput("touch", "finger"))
    builder.pointer_action.pointer_down()
    with pytest.raises(exc.InvalidArgumentException, match="touch pointer"):
        builder.perform()


def test_pen_properties_on_a_mouse_are_refused_by_name():
    builder = ActionBuilder(Driver())
    builder.pointer_action.pointer_down(pressure=0.3)
    with pytest.raises(exc.InvalidArgumentException, match="pressure"):
        builder.perform()


def test_a_scroll_is_one_series_of_the_core():
    """The notches of a scroll are the core's: `Actions.wheel` sends max(1, int(distance / notch + 0.5)) of them, a notch
    being what the page says one is worth (`_notches`, juggler/actions.py of invisible_core). A second series here sent a
    third notch for 200 px, so the amount goes down whole, with the session's hand and time budget."""
    d = Driver()
    ActionChains(d).scroll_by_amount(0, 200).perform()
    assert d.log == [("wheel", 0, 200, "the hand", 2.5)]


def test_a_scroll_without_a_hand_has_no_plan_and_no_budget():
    d = Driver()
    d.page.actions.motion_budget_s = None
    d.page.actions.hand_plan = lambda: None
    ActionChains(d).scroll_by_amount(-30, 0).perform()
    assert d.log == [("wheel", -30, 0, None, 0.0)]


class Heard:
    """The utility world of one document, as a scroll asks it: what was asked goes into the log of the page."""

    session, c = "s", None

    def __init__(self, log, over):
        self.log, self.over, self.c = log, over, self

    def context_id(self, frame):
        return "c"

    def evaluate_raw(self, context, expression):
        self.log.append(("listen",))
        return {"objectId": "L"}

    def call_raw(self, context, declaration, args, **kwargs):
        if "look" not in declaration:
            return {}  # no frame under the pointer, and the count of frames started
        self.log.append(("wait",))
        self.over()
        return {"value": {"over": True, "frames": 1}}

    def send_async(self, method, params, *, session):
        self.log.append((method,))


@pytest.mark.parametrize("dialog", [False, True])
def test_a_scroll_hears_the_page_before_its_first_notch_and_waits_after_its_last(dialog):
    def over():
        if dialog:
            raise Interrupted("Page.dialogOpened", {})

    d = Driver()
    d.page.lifecycle.main_frame = "m"
    d.page.actions._hit_point = lambda frame, point: point
    d.page.injected = Heard(d.log, over)
    ActionChains(d).scroll_by_amount(0, 250).perform()
    assert [e[0] for e in d.log] == ["listen", "wheel", "wait", "Runtime.callFunction", "Runtime.disposeObject"]


def test_a_dialog_that_opens_during_a_chain_ends_it_as_marionette_does():
    """The core raises `Interrupted` for a gesture a dialog cut (`_stroke.Stroke.finish`, invisible_core): the chain ends
    there, without an error, and the dialog stays for the next command."""
    d, asked = Driver(), []

    def wheel(dx, dy, **kwargs):
        asked.append(dy)
        raise Interrupted("Page.dialogOpened", {})

    d.page.actions.wheel = wheel
    ActionChains(d).scroll_by_amount(0, 90).scroll_by_amount(0, 60).perform()
    assert asked == [90]


def test_a_dialog_that_opens_between_two_ticks_ends_the_chain_there():
    """A dialog that opens while no command is waiting (during a pause): the next tick would be written after the event and
    no reply would come back, so the chain ends before it writes, as Marionette's does."""
    d, asked = Driver(), []

    def wheel(dx, dy, **kwargs):
        asked.append(dy)
        d.dialog = {"dialogId": "1", "type": "alert"}

    d.page.actions.wheel = wheel
    ActionChains(d).scroll_by_amount(0, 90).scroll_by_amount(0, 60).perform()
    assert asked == [90]

def test_the_event_firing_driver_wants_a_driver():
    with pytest.raises(exc.WebDriverException):
        EventFiringWebDriver(Driver(), AbstractEventListener())
