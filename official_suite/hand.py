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
