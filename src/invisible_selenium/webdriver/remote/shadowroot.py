"""`ShadowRoot`: an element's open shadow root, searchable like Selenium's."""
from __future__ import annotations

from typing import List

from ..._bridge import UTILITY_WORLD, translating
from ...common import exceptions as exc
from ...webdriver.common.by import By


class ShadowRoot:
    def __init__(self, session, page, frame_id: str, oid: str) -> None:
        self.session = session
        self._page = page
        self._frame_id = frame_id
        self._oid = oid
        import uuid
        self._id = str(uuid.uuid4())

    @property
    def id(self) -> str:
        return self._id

    def __repr__(self) -> str:
        return '<%s.%s (session="%s", element="%s")>' % (
            type(self).__module__, type(self).__name__,
            self.session.session_id, self._id)

    @translating()
    def __eq__(self, other) -> bool:
        """Same node, not same reference, as `WebElement.__eq__`."""
        if not isinstance(other, ShadowRoot):
            return False
        if other is self:
            return True
        if other._page is not self._page or other._frame_id != self._frame_id:
            return False
        return bool(self._page.injected.call_raw(
            self._page.injected.contexts.get((self._frame_id, UTILITY_WORLD)),
            "(a, b) => a === b",
            [{"objectId": self._oid}, {"objectId": other._oid}]).get("value"))

    def __hash__(self) -> int:
        return hash((self._page.target_id, self._frame_id))

    def _check_alive(self) -> None:
        self.session._check_alert()

    def _by(self, by: str) -> str:
        # Selenium's shadow roots accept CSS only; the other strategies are
        # rewritten to CSS by the client, and XPath is refused by the driver.
        if by == By.XPATH:
            raise exc.InvalidArgumentException(
                "XPath is not supported inside a shadow root")
        return by

    def find_element(self, by: str = By.ID, value: str = None):
        return self.session._find(self._page, self._frame_id, self,
                                  self._by(by), value, single=True)

    def find_elements(self, by: str = By.ID, value: str = None) -> List:
        return self.session._find(self._page, self._frame_id, self,
                                  self._by(by), value, single=False)


__all__ = ["ShadowRoot"]
