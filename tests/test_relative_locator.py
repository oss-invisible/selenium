"""`locate_with`: what is sent to the engine and what comes back."""
import pytest

from invisible_selenium import _bridge
from invisible_selenium.common.exceptions import NoSuchElementException, WebDriverException
from invisible_selenium.webdriver.common.by import By
from invisible_selenium.webdriver.remote.webdriver import WebDriver
from invisible_selenium.webdriver.support.relative_locator import locate_with, with_tag_name


def test_the_filters_are_kept_in_order():
    locator = locate_with(By.TAG_NAME, "td").above({By.ID: "a"}).straight_right_of({By.ID: "b"}).near({By.ID: "c"}, 100)
    assert locator.to_dict() == {"relative": {"root": {"tag name": "td"}, "filters": [
        {"kind": "above", "args": [{"id": "a"}]},
        {"kind": "straightRight", "args": [{"id": "b"}]},
        {"kind": "near", "args": [{"id": "c"}, 100]}]}}
    assert with_tag_name("p").root == {By.CSS_SELECTOR: "p"}


@pytest.mark.parametrize("wrong", [lambda r: r.above(None), lambda r: r.near({By.ID: "a"}, 0)])
def test_a_filter_without_an_anchor_or_a_distance_is_refused(wrong):
    with pytest.raises(WebDriverException):
        wrong(locate_with(By.ID, "x"))


class _Injected:
    def __init__(self, kept):
        self.kept, self.sent, self.released = kept, None, []

    def in_current_world(self, attempt, *, timeout):
        return attempt(None)

    def context_id(self, frame_id):
        return "ctx"

    def call_raw(self, context_id, declaration, args, *, by_value=False, timeout=30.0):
        self.sent = args
        return {"value": self.kept}

    def release(self, context_id, object_id):
        self.released.append(object_id)


class _Driver(WebDriver):
    def __init__(self, injected):
        page = type("Page", (), {"injected": injected})()
        self._current_page = lambda: page
        self._frame_id = lambda: "frame"
        self._check_alert = lambda: None
        self._web_element_cls = lambda driver, page, frame, oid: oid


class _Anchor:
    _oid = "anchor"

    def _check_alive(self):
        pass


@pytest.fixture
def three(monkeypatch):
    monkeypatch.setattr(_bridge, "query", lambda *a: ["one", "two", "three"])


def test_the_matches_come_back_in_the_order_the_filter_gave(three):
    injected = _Injected([2, 0])
    locator = locate_with(By.ID, "x").above(_Anchor())
    assert _Driver(injected).find_elements(locator) == ["three", "one"]
    assert injected.sent == [{"value": [{"kind": "above", "distance": 0}]}] + [
        {"objectId": o} for o in ("anchor", "one", "two", "three")]
    assert injected.released == ["two"]


def test_no_match_is_no_such_element(three):
    with pytest.raises(NoSuchElementException, match="Cannot locate relative element with: {'id': 'x'}"):
        _Driver(_Injected([])).find_element(locate_with(By.ID, "x").below(_Anchor()))
