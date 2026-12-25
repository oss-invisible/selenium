"""The proofs of hand.py. run.py copies this file beside the tests of the suite, whose fixtures and pages it uses.

hidden_partially.html appends a box one second after each click. The `_with_longer_pause_` tests give the stock client a pause
between the two clicks and then the wait of the suite's test; the `no_click_is_lost` tests wait for both effects of the two clicks
on whatever client runs them, with no bound on the time.

The two scroll proofs are for test_can_scroll_from_viewport_with_offset_by_amount: the same page and the same gesture, then a wait
for the end of the scroll (the position, not a time), and the same page without the gesture, where the box is out of view.
"""
import time

import pytest

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.actions.wheel_input import ScrollOrigin
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

#: seconds between the two clicks of the `_with_longer_pause_` tests: longer than the second the page takes to append the first box
PAUSE_S = 1.1
BOXES = (By.CLASS_NAME, "redbox")
SCROLL_PAGE = "scrolling_tests/frame_with_nested_scrolling_frame.html"
AT_THE_END = ("const page = document.documentElement;"
              "return page.scrollHeight > page.clientHeight && Math.abs(window.scrollY - (page.scrollHeight - page.clientHeight)) < 1;")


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


def in_viewport(driver, element):
    """The check of the suite's interactions_tests."""
    script = (
        "for(var e=arguments[0],f=e.offsetTop,t=e.offsetLeft,o=e.offsetWidth,n=e.offsetHeight;\n"
        "e.offsetParent;)f+=(e=e.offsetParent).offsetTop,t+=e.offsetLeft;\n"
        "return f<window.pageYOffset+window.innerHeight&&t<window.pageXOffset+window.innerWidth&&f+n>\n"
        "window.pageYOffset&&t+o>window.pageXOffset"
    )
    return driver.execute_script(script, element)


def scroll_box(driver):
    driver.switch_to.frame(driver.find_element(By.TAG_NAME, "iframe"))
    return driver.find_element(By.NAME, "scroll_checkbox")


def test_the_scroll_from_the_viewport_arrives_at_its_end(driver, pages):
    pages.load(SCROLL_PAGE)
    ActionChains(driver).scroll_from_origin(ScrollOrigin.from_viewport(10, 10), 0, 200).pause(0.2).perform()
    box = scroll_box(driver)
    WebDriverWait(driver, 10).until(lambda d: d.execute_script(AT_THE_END))
    assert in_viewport(driver, box)


def test_the_box_of_the_scroll_page_is_out_of_view_before_the_gesture(driver, pages):
    pages.load(SCROLL_PAGE)
    box = scroll_box(driver)
    assert not driver.execute_script(AT_THE_END)
    assert not in_viewport(driver, box)
