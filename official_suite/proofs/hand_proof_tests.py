"""The proofs of hand.py. run.py copies this file beside the tests of the suite, whose fixtures and pages it uses.

hidden_partially.html appends a box one second after each click. A pause is the time from the end of one click to the next: the
`_with_our_pause_` tests give the client that pause, the `no_click_is_lost` tests measure that this package takes at least as long.
"""
import time

import pytest

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

#: seconds between two clicks on one button, and between clicks on two buttons
SAME_BUTTON_S = 0.6
OTHER_BUTTON_S = 1.1
BOXES = (By.CLASS_NAME, "redbox")


def clicks(driver, pages, second, pause):
    """Clicks "add visible", waits `pause`, clicks `second`: the seconds from the end of the first click to the end of the second."""
    pages.load("hidden_partially.html")
    first = driver.find_element(By.ID, "addVisible")
    other = driver.find_element(By.ID, second)
    first.click()
    start = time.monotonic()
    time.sleep(pause)
    other.click()
    return time.monotonic() - start


def ours(driver) -> bool:
    return type(driver).__module__.startswith("invisible_selenium")


def test_stock_with_our_pause_all_visible(driver, pages):
    clicks(driver, pages, "addVisible", SAME_BUTTON_S)
    elements = WebDriverWait(driver, 5).until(EC.visibility_of_all_elements_located(BOXES))
    assert len(elements) == 1


def test_no_click_is_lost_all_visible(driver, pages):
    gap = clicks(driver, pages, "addVisible", 0)
    elements = WebDriverWait(driver, 5).until(
        lambda d: len(found := d.find_elements(*BOXES)) == 2 and found)
    assert [element.is_displayed() for element in elements] == [True, True]
    if ours(driver):
        assert gap >= SAME_BUTTON_S, f"the pause of the other proof is longer than ours: {gap:.3f} s"


def test_stock_with_our_pause_not_all_visible(driver, pages):
    clicks(driver, pages, "addHidden", OTHER_BUTTON_S)
    assert len(WebDriverWait(driver, 0.01).until(EC.visibility_of_all_elements_located(BOXES))) == 1


def test_no_click_is_lost_not_all_visible(driver, pages):
    gap = clicks(driver, pages, "addHidden", 0)
    elements = WebDriverWait(driver, 5).until(
        lambda d: len(found := d.find_elements(*BOXES)) == 2 and found)
    assert [element.is_displayed() for element in elements] == [True, False]
    with pytest.raises(TimeoutException):
        WebDriverWait(driver, 0.01).until(EC.visibility_of_all_elements_located(BOXES))
    if ours(driver):
        assert gap >= OTHER_BUTTON_S, f"the pause of the other proof is longer than ours: {gap:.3f} s"
