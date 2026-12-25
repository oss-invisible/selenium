"""The proofs of hand.py. run.py copies this file beside the tests of the suite, whose fixtures and pages it uses.

hidden_partially.html appends a box one second after each click. The `_with_longer_pause_` tests give the stock client a pause
between the two clicks and then the wait of the suite's test; the `no_click_is_lost` tests wait for both effects of the two clicks
on whatever client runs them, with no bound on the time.
"""
import time

import pytest

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

#: seconds between the two clicks of the `_with_longer_pause_` tests: longer than the second the page takes to append the first box
PAUSE_S = 1.1
BOXES = (By.CLASS_NAME, "redbox")


def clicks(driver, pages, second, pause=0):
    """Clicks "add visible", waits `pause`, clicks `second`."""
    pages.load("hidden_partially.html")
    first = driver.find_element(By.ID, "addVisible")
    other = driver.find_element(By.ID, second)
    first.click()
    time.sleep(pause)
    other.click()


def both_boxes(driver):
    return WebDriverWait(driver, 5).until(lambda d: len(found := d.find_elements(*BOXES)) == 2 and found)


def test_stock_with_longer_pause_all_visible(driver, pages):
    clicks(driver, pages, "addVisible", PAUSE_S)
    assert len(WebDriverWait(driver, 5).until(EC.visibility_of_all_elements_located(BOXES))) == 1


def test_no_click_is_lost_all_visible(driver, pages):
    clicks(driver, pages, "addVisible")
    assert [element.is_displayed() for element in both_boxes(driver)] == [True, True]


def test_stock_with_longer_pause_not_all_visible(driver, pages):
    clicks(driver, pages, "addHidden", PAUSE_S)
    assert len(WebDriverWait(driver, 0.01).until(EC.visibility_of_all_elements_located(BOXES))) == 1


def test_no_click_is_lost_not_all_visible(driver, pages):
    clicks(driver, pages, "addHidden")
    assert [element.is_displayed() for element in both_boxes(driver)] == [True, False]
    with pytest.raises(TimeoutException):
        WebDriverWait(driver, 0.01).until(EC.visibility_of_all_elements_located(BOXES))
