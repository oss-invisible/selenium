"""The class "closer than a hand": a test of the suite that needs two actions closer together than a person makes them.

The page of such a test changes a fixed time after a click, and the test passes only when its next action comes before that. This
package moves a pointer to each element it clicks, so the outcome depends on the time between the two actions and on nothing else.
The verdict does not compare such a test with stock. A test is admitted only with two tests of ours beside it, named here and run in
the same round (proofs/hand_proof_tests.py): the stock client with a longer pause than ours between the clicks ends as we do, and this
package, waiting for both effects of its clicks, gets both (no click is lost). Both proofs pass or the verdict is red.
"""
_SUITE = "test.selenium.webdriver.common.webdriverwait_tests::"
_PROOF = "test.selenium.webdriver.common.hand_proof_tests::"


def _pair(name):
    return (f"{_PROOF}test_stock_with_longer_pause_{name}[firefox]", f"{_PROOF}test_no_click_is_lost_{name}[firefox]")


HAND = {
    _SUITE + "test_should_wait_until_all_visible_elements_are_found_when_searching_for_many[firefox]": _pair("all_visible"),
    _SUITE + "test_should_fail_if_not_all_elements_are_visible[firefox]": _pair("not_all_visible"),
}

#: Tests of the suite that race against themselves on the stock client: they look for a button in a window that has just appeared,
#: without waiting for its page. Stock passes when the page wins and fails when it does not, so the fresh outcome of stock is not
#: compared with stock.tsv; this package is compared as on any test. The proof named here, run in the same round
#: (proofs/race_proof_tests.py), is the body of the test with the page of the new window one second late: stock does not find it.
#: It is a fact about stock only, so its outcome here is not compared: this package waits for that page before it hands over
#: the window, and finds the button.
_WINDOW = "test.selenium.webdriver.common.window_switching_tests::"
_LATE = "test.selenium.webdriver.common.race_proof_tests::test_a_new_window_is_switched_to_before_its_page_has_loaded[firefox]"
STOCK_RACE = {
    _WINDOW + "test_clicking_on_abutton_that_closes_an_open_window_does_not_cause_the_browser_to_hang[firefox]": _LATE,
    _WINDOW + "test_can_call_get_window_handles_after_closing_awindow[firefox]": _LATE,
}

#: Races of the stock client that are excused for one error only: the fresh outcome of stock may differ from stock.tsv when its message
#: holds that error, and for no other. The proof named here (proofs/bidi_race_proof_tests.py) has to pass on stock in the same round, and
#: this package is compared as on any test.
#: test_continue_request: Firefox does not intercept a resource it takes from its cache (button.png of formPage.html), the event says
#: isBlocked false, the callback continues it all the same and the browser answers "no such request", on a thread that the assertion
#: of the test may or may not see.
STOCK_ERROR_RACE = {
    "test.selenium.webdriver.common.bidi.network_tests::test_continue_request[firefox]": (
        "test.selenium.webdriver.common.bidi.bidi_race_proof_tests::test_a_cached_resource_is_not_blocked_and_cannot_be_continued[firefox]",
        "no such request"),
}
