"""`-p plugin_stock`, on the stock side: a WebDriverException prints its message.

An assertion on a list of exceptions shows only their repr, which is empty, and the judge has to tell one failure from another
(STOCK_ERROR_RACE in hand.py).
"""
from selenium.common.exceptions import WebDriverException

WebDriverException.__repr__ = lambda self: f"{type(self).__name__}({self.msg!r})"
