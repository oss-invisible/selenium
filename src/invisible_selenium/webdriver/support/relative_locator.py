"""`locate_with`: find elements by where they are drawn relative to others.

    driver.find_elements(locate_with(By.TAG_NAME, "p").above({By.ID: "below"}))

The geometry runs in the client's isolated world over the boxes of
`getBoundingClientRect`; the page sees no script of it. Matches come closest
first, measured from the centre of the last anchor; the search does not wait
the implicit wait for a match.
"""
from __future__ import annotations

from ...common.exceptions import WebDriverException
from ..common.by import By

#: (filters, anchors and then candidates) -> indices of the candidates kept.
FILTER_JS = """(filters, ...nodes) => {
  const anchors = nodes.slice(0, filters.length);
  const found = nodes.slice(filters.length);
  const box = (e) => e.getBoundingClientRect();
  const across = (a, b) => b.left < a.right && b.right > a.left;
  const level = (a, b) => b.top < a.bottom && b.bottom > a.top;
  const tests = {
    above: (a, b) => b.bottom <= a.top,
    below: (a, b) => b.top >= a.bottom,
    left: (a, b) => b.right <= a.left,
    right: (a, b) => b.left >= a.right,
    straightAbove: (a, b) => across(a, b) && b.bottom <= a.top,
    straightBelow: (a, b) => across(a, b) && b.top >= a.bottom,
    straightLeft: (a, b) => level(a, b) && b.right <= a.left,
    straightRight: (a, b) => level(a, b) && b.left >= a.right,
    near: (a, b, d) => b.left - d < a.right && b.right + d > a.left &&
                       b.top - d < a.bottom && b.bottom + d > a.top,
  };
  const kept = [];
  found.forEach((e, i) => {
    if (filters.every((f, n) => e !== anchors[n] &&
                      tests[f.kind](box(anchors[n]), box(e), f.distance)))
      kept.push(i);
  });
  if (filters.length) {
    const from = box(anchors[filters.length - 1]);
    const far = (i) => {
      const r = box(found[i]);
      return Math.hypot(r.left + r.width / 2 - from.left - from.width / 2,
                        r.top + r.height / 2 - from.top - from.height / 2);
    };
    kept.sort((i, j) => far(i) - far(j));
  }
  return kept;
}"""


def with_tag_name(tag_name: str) -> "RelativeBy":
    """`locate_with(By.CSS_SELECTOR, tag_name)`, under its old name."""
    if not tag_name:
        raise WebDriverException("tag_name can not be null")
    return RelativeBy({By.CSS_SELECTOR: tag_name})


def locate_with(by: str, using: str) -> "RelativeBy":
    """Start a relative search for the elements `by`/`using` matches."""
    assert by is not None, "Please pass in a by argument"
    assert using is not None, "Please pass in a using argument"
    return RelativeBy({by: using})


class RelativeBy:
    """A locator and the filters its matches have to pass."""

    def __init__(self, root: dict | None = None, filters: list | None = None):
        self.root = root
        self.filters = filters or []

    def _add(self, kind: str, anchor, *more) -> "RelativeBy":
        if not anchor:
            raise WebDriverException(
                "Element or locator must be given when calling %s method" % kind)
        self.filters.append({"kind": kind, "args": [anchor, *more]})
        return self

    def above(self, element_or_locator=None) -> "RelativeBy":
        return self._add("above", element_or_locator)

    def below(self, element_or_locator=None) -> "RelativeBy":
        return self._add("below", element_or_locator)

    def to_left_of(self, element_or_locator=None) -> "RelativeBy":
        return self._add("left", element_or_locator)

    def to_right_of(self, element_or_locator=None) -> "RelativeBy":
        return self._add("right", element_or_locator)

    def straight_above(self, element_or_locator=None) -> "RelativeBy":
        return self._add("straightAbove", element_or_locator)

    def straight_below(self, element_or_locator=None) -> "RelativeBy":
        return self._add("straightBelow", element_or_locator)

    def straight_left_of(self, element_or_locator=None) -> "RelativeBy":
        return self._add("straightLeft", element_or_locator)

    def straight_right_of(self, element_or_locator=None) -> "RelativeBy":
        return self._add("straightRight", element_or_locator)

    def near(self, element_or_locator=None, distance: int = 50) -> "RelativeBy":
        """At most `distance` CSS px away (50 when not said)."""
        if distance <= 0:
            raise WebDriverException("Distance must be positive")
        return self._add("near", element_or_locator, distance)

    def to_dict(self) -> dict:
        return {"relative": {"root": self.root, "filters": self.filters}}


__all__ = ["RelativeBy", "locate_with", "with_tag_name"]
