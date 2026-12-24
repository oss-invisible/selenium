"""`PrintOptions` is refused by name: the browser offers no PDF print to the client."""
from __future__ import annotations

from ...common.exceptions import UnknownMethodException

#: what both refusals of the print say: `PrintOptions()` and `driver.print_page()`
NO_PRINT = ("is not supported: the browser offers no PDF print to the client; for an image of the whole page use "
            "save_full_page_screenshot or get_full_page_screenshot_as_png")


class PrintOptions:
    def __init__(self) -> None:
        raise UnknownMethodException("PrintOptions " + NO_PRINT)
