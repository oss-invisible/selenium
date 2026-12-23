"""`FirefoxProfile` is refused by name: the profile is the one the seed declares."""
from __future__ import annotations

from ...common.exceptions import UnknownMethodException


class FirefoxProfile:
    def __init__(self, profile_directory=None) -> None:
        raise UnknownMethodException(
            "FirefoxProfile is not supported: the profile is the one the seed declares")
