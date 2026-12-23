"""The proofs of hand.py. run.py copies this file beside the tests of the suite, whose fixtures and pages it uses.

hidden_partially.html appends a box one second after each click. A pause is the time from the end of one click to the next: the
`_with_our_pause_` tests give the client that pause, the `no_click_is_lost` tests measure that this package takes at least as long.
"""
import time
import warnings

import pytest

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

#: seconds: the pause the stock client is given, and the least this package has to take between what the page sees
SAME_BUTTON_S = 0.2
OTHER_BUTTON_S = 1.1
#: what this package takes from the first click to the check of not_all_visible: past it the first box is there
FIRST_BOX_S = 1.0
BOXES = (By.CLASS_NAME, "redbox")
#: the page's own clock at each click: a `click()` returns some time after the page has seen it
_RECORD = "window.clicked = []; addEventListener('click', () => clicked.push(performance.now()), true);"


def clicks(driver, pages, second, pause):
    """Clicks "add visible", waits `pause`, clicks `second`."""
    pages.load("hidden_partially.html")
    first = driver.find_element(By.ID, "addVisible")
    other = driver.find_element(By.ID, second)
    driver.execute_script(_RECORD)
    first.click()
    time.sleep(pause)
    other.click()


def seconds(driver):
    """(between the two clicks, from the first click to now), as the page saw them."""
    first, second, now = driver.execute_script("return [clicked[0], clicked[1], performance.now()];")
    return (second - first) / 1000, (now - first) / 1000


def measured(driver, name, value, least):
    """What this package takes has to be at least what the stock client was given."""
    warnings.warn(f"{name}: {type(driver).__module__} took {value:.3f} s")
    if type(driver).__module__.startswith("invisible_selenium"):
        assert value >= least, f"{name}: the other proof gives more time than we take: {value:.3f} s"


def test_stock_with_our_pause_all_visible(driver, pages):
    clicks(driver, pages, "addVisible", SAME_BUTTON_S)
    # The wait of the suite's test, polling often: it sees the first box in the time it is there alone.
    elements = WebDriverWait(driver, 5, poll_frequency=0.05).until(EC.visibility_of_all_elements_located(BOXES))
    assert len(elements) == 1


def test_no_click_is_lost_all_visible(driver, pages):
    clicks(driver, pages, "addVisible", 0)
    between, _ = seconds(driver)
    elements = WebDriverWait(driver, 5).until(
        lambda d: len(found := d.find_elements(*BOXES)) == 2 and found)
    assert [element.is_displayed() for element in elements] == [True, True]
    measured(driver, "between the two clicks", between, SAME_BUTTON_S)


def test_stock_with_our_pause_not_all_visible(driver, pages):
    clicks(driver, pages, "addHidden", OTHER_BUTTON_S)
    assert len(WebDriverWait(driver, 0.01).until(EC.visibility_of_all_elements_located(BOXES))) == 1


def test_no_click_is_lost_not_all_visible(driver, pages):
    clicks(driver, pages, "addHidden", 0)
    between, since_first = seconds(driver)
    elements = WebDriverWait(driver, 5).until(
        lambda d: len(found := d.find_elements(*BOXES)) == 2 and found)
    assert [element.is_displayed() for element in elements] == [True, False]
    with pytest.raises(TimeoutException):
        WebDriverWait(driver, 0.01).until(EC.visibility_of_all_elements_located(BOXES))
    warnings.warn(f"between the two clicks of not_all_visible: {between:.3f} s")
    measured(driver, "from the first click to the check", since_first, FIRST_BOX_S)
