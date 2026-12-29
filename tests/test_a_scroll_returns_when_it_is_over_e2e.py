"""A scroll returns when what it scrolled has stopped (F411).

The wheel returns once the page has the event, and the page scrolls after that. Until now the scrolls of
`ActionChains` returned mid way: a page that ends 119 px down read 30 to 118 right after the call. Each case reads the
position at once, then once it has held still, and the two must be the same.

A scroll a script makes is on the screen only after the next paint. A wheel that leaves before it lands where the
box or the frame was before that scroll, in stock Firefox too, so a case that scrolls by script waits for the paint.
"""
from __future__ import annotations

import http.server
import threading
import time

import pytest

from invisible_selenium.webdriver.common.action_chains import ActionChains
from invisible_selenium.webdriver.common.actions.wheel_input import ScrollOrigin
from invisible_selenium.webdriver.common.by import By

pytestmark = pytest.mark.e2e

#: How long a position must hold to be the last one.
STILL_S = 0.5
#: Each case is read this many times over: one scroll that had already stopped would pass by luck.
TIMES = 5

TALL = "<div style='height:4000px'></div>"
BOX = "<div id=box style='overflow:auto;height:200px;width:300px'><div style='height:2000px'></div></div>"
PAGES = {
    "/tall": TALL,
    "/far": "<div style='height:3000px'></div><p id=far>far</p><div style='height:3000px'></div>",
    "/box": BOX + TALL,
    "/framed": "<iframe id=f width=400 height=300 src='http://localhost:{port}/tall'></iframe>" + TALL,
    "/framed-contained": "<iframe id=f width=400 height=300 src='http://localhost:{port}/contained'></iframe>" + TALL,
    "/contained": "<style>html{overscroll-behavior:contain}</style>" + TALL,
    "/closed": "<div id=host style='width:300px'><div style='height:2000px'></div></div><script>"
               "const root = host.attachShadow({mode: 'closed'});"
               "root.innerHTML = \"<div style='overflow:auto;height:200px;width:300px'><slot></slot></div>\";"
               "window.box = root.firstChild</script>" + TALL,
    "/short": "<p>nothing to scroll</p>",
    "/held": TALL + "<script>addEventListener('wheel', e => e.preventDefault(), {passive: false})</script>",
    "/leaves": TALL + "<script>addEventListener('scroll', () => { location = '/short' }, {once: true})</script>",
    "/drops": BOX + "<script>box.addEventListener('scroll', () => box.remove(), {once: true})</script>",
    "/rolls": TALL + "<script>(function roll() { scrollBy(0, 1); requestAnimationFrame(roll) })()</script>",
    "/alerts": TALL + "<script>addEventListener('scroll', () => alert('scrolled'), {once: true})</script>",
    "/hides": BOX + "<script>box.addEventListener('scroll', () => box.style.display = 'none', {once: true})</script>",
    "/shrinks": BOX + "<script>box.addEventListener('scroll', () => box.firstChild.style.height = '10px',"
                " {once: true})</script>",
    "/veils": "<iframe id=f width=400 height=300 src='/tall'></iframe><script>f.onload = () =>"
              " f.contentWindow.addEventListener('scroll', () => f.style.display = 'none', {once: true})</script>",
    "/chases": TALL + "<script>(function chase() { scrollBy({top: 1, behavior: 'smooth'});"
               " requestAnimationFrame(chase) })()</script>",
    "/watched": TALL + (
        "<script>window.seen = [];"
        "for (const [on, name] of [[EventTarget.prototype, 'addEventListener'],"
        " [EventTarget.prototype, 'removeEventListener'], [window, 'requestAnimationFrame'],"
        " [Document.prototype, 'elementFromPoint']]) {"
        " const real = on[name]; on[name] = function (...args) { seen.push(name); return real.apply(this, args) } }"
        "</script>"),
}


@pytest.fixture(scope="module")
def site():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = PAGES.get(self.path, "").replace("{port}", str(self.server.server_address[1]))
            body = ("<!doctype html><title>%s</title>%s" % (self.path[1:], body)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d/" % srv.server_address[1]
    srv.shutdown()


@pytest.fixture(scope="module")
def driver(firefox_binary):
    from invisible_selenium import webdriver
    d = webdriver.Firefox(seed=4271, binary_path=firefox_binary, headless=True)
    yield d
    d.quit()


def at_once_and_still(read):
    """What `read` answers right away, and once it has stopped changing."""
    first = last = read()
    while True:
        time.sleep(STILL_S)
        now = read()
        if now == last:
            return first, now
        last = now


def page_y(driver):
    return driver.execute_script("return window.scrollY")


def box_top(driver):
    return driver.execute_script("return document.getElementById('box').scrollTop")


def painted(driver):
    """Return once the current document has painted what a script just did to it: two animation frames.

    A scroll set by a script reaches the compositor with a later frame, and the wheel asks the compositor: one that
    comes first goes to the scroller that is in fact at its end, and nothing scrolls. Stock Firefox 162 does the same
    when its wheel takes the widget's road, as a real one does. Page not scrolled, of 400 tries, Linux and Windows: a
    box set to its end 266 and 311 (probe run 52145851326), a frame of another site 167 and 111 (probe run
    52147610032), none of them after two frames."""
    driver.execute_async_script("const done = arguments[arguments.length - 1];"
                                "requestAnimationFrame(() => requestAnimationFrame(() => done()))")


def listen_for_the_wheel(driver):
    """Mark the current document when a wheel reaches it. The mark is in the DOM, which every script sees."""
    driver.execute_script("addEventListener('wheel', () => { document.documentElement.dataset.wheel = 'heard' },"
                          " {passive: true})")


def wheel_heard(driver):
    return driver.execute_script("return document.documentElement.dataset.wheel") == "heard"


def test_a_scroll_by_amount_returns_at_its_end(driver, site):
    for _ in range(TIMES):
        driver.get(site + "tall")
        ActionChains(driver).scroll_by_amount(0, 200).perform()
        first, still = at_once_and_still(lambda: page_y(driver))
        assert first == still and still > 0


@pytest.mark.parametrize("amount", [100, 200, 500])
def test_a_scroll_by_amount_turns_the_nearest_whole_number_of_notches(driver, site, amount):
    """What a notch is worth is the page's, so the page says it (`deltaY`), and the count follows from it."""
    driver.get(site + "tall")
    driver.execute_script("window.deltas = []; addEventListener('wheel', e => deltas.push(e.deltaY), {passive: true})")
    ActionChains(driver).scroll_by_amount(0, amount).perform()
    _, still = at_once_and_still(lambda: page_y(driver))
    deltas = driver.execute_script("return window.deltas")
    assert deltas and len(set(deltas)) == 1 and deltas[0] > 0
    assert len(deltas) == max(1, int(amount / deltas[0] + 0.5))
    assert still == pytest.approx(sum(deltas), abs=len(deltas))


def test_a_scroll_to_an_element_returns_at_its_end(driver, site):
    for _ in range(TIMES):
        driver.get(site + "far")
        ActionChains(driver).scroll_to_element(driver.find_element(By.ID, "far")).perform()
        first, still = at_once_and_still(lambda: page_y(driver))
        assert first == still and still > 1000


def test_a_scroll_inside_a_box_returns_at_its_end(driver, site):
    for _ in range(TIMES):
        driver.get(site + "box")
        origin = ScrollOrigin.from_element(driver.find_element(By.ID, "box"))
        ActionChains(driver).scroll_from_origin(origin, 0, 200).perform()
        first, still = at_once_and_still(lambda: box_top(driver))
        assert first == still and still > 0
        assert page_y(driver) == 0


def test_a_scroll_in_a_closed_component_returns_at_its_end(driver, site):
    """The scroller is inside a closed shadow root, around what the page put in the host."""
    for _ in range(TIMES):
        driver.get(site + "closed")
        origin = ScrollOrigin.from_element(driver.find_element(By.ID, "host"))
        ActionChains(driver).scroll_from_origin(origin, 0, 200).perform()
        first, still = at_once_and_still(lambda: driver.execute_script("return window.box.scrollTop"))
        assert first == still and still > 0
        assert page_y(driver) == 0


def test_a_box_at_its_end_returns_when_the_page_has_stopped(driver, site):
    for _ in range(TIMES):
        driver.get(site + "box")
        box = driver.find_element(By.ID, "box")
        driver.execute_script("arguments[0].scrollTop = 99999", box)
        painted(driver)
        ActionChains(driver).scroll_from_origin(ScrollOrigin.from_element(box), 0, 200).perform()
        first, still = at_once_and_still(lambda: page_y(driver))
        assert first == still and still > 0


@pytest.mark.parametrize("frame_at_its_end", [False, True])
def test_a_scroll_in_a_frame_of_another_site_returns_at_its_end(driver, site, frame_at_its_end):
    for _ in range(TIMES):
        driver.get(site + "framed")
        frame = driver.find_element(By.ID, "f")
        if frame_at_its_end:
            driver.switch_to.frame(frame)
            driver.execute_script("window.scrollTo(0, 99999)")
            painted(driver)
            driver.switch_to.default_content()
        ActionChains(driver).scroll_from_origin(ScrollOrigin.from_element(frame), 0, 200).perform()
        if not frame_at_its_end:
            driver.switch_to.frame(frame)
        first, still = at_once_and_still(lambda: page_y(driver))
        assert first == still and still > 0
        driver.switch_to.default_content()


@pytest.mark.parametrize("where", ["box", "frame"])
def test_a_box_that_keeps_its_scroll_leaves_the_page_where_it_is(driver, site, where):
    """The counter case of the two above: the same steps over a box or a frame that keeps what it does not use
    (``overscroll-behavior: contain``), and the page under it does not move. A wheel that never came leaves the page
    there too, so the document under the pointer must have had it."""
    driver.get(site + ("box" if where == "box" else "framed-contained"))
    target = driver.find_element(By.ID, "box" if where == "box" else "f")
    if where == "box":
        driver.execute_script("arguments[0].style.overscrollBehavior = 'contain';"
                              "arguments[0].scrollTop = 99999", target)
        listen_for_the_wheel(driver)
        painted(driver)
    else:
        driver.switch_to.frame(target)
        driver.execute_script("window.scrollTo(0, 99999)")
        listen_for_the_wheel(driver)
        painted(driver)
        driver.switch_to.default_content()
    ActionChains(driver).scroll_from_origin(ScrollOrigin.from_element(target), 0, 200).perform()
    assert at_once_and_still(lambda: page_y(driver)) == (0, 0)
    if where == "frame":
        driver.switch_to.frame(target)
    assert wheel_heard(driver)
    driver.switch_to.default_content()


def test_a_scroll_that_moves_nothing_returns(driver, site):
    driver.get(site + "short")
    ActionChains(driver).scroll_by_amount(0, 200).perform()
    assert page_y(driver) == 0


def test_a_scroll_the_page_prevents_returns(firefox_binary, site):
    """In a browser of its own: Gecko's wheel block of an earlier scroll goes on in the next page of the same window,
    and there `preventDefault` holds nothing (probe 51799380651: 306 px after a wheel on a tall page, 0 in a fresh
    browser). What is asked here is that the command returns when nothing scrolls."""
    from invisible_selenium import webdriver
    d = webdriver.Firefox(seed=4271, binary_path=firefox_binary, headless=True)
    try:
        d.get(site + "held")
        ActionChains(d).scroll_by_amount(0, 200).perform()
        assert page_y(d) == 0
    finally:
        d.quit()


def test_a_scroll_that_leaves_the_page_returns(driver, site):
    driver.get(site + "leaves")
    ActionChains(driver).scroll_by_amount(0, 200).perform()
    deadline = time.monotonic() + 10
    while driver.title != "short":
        assert time.monotonic() < deadline
        time.sleep(0.1)


def test_a_scroller_that_goes_away_does_not_hold_the_scroll(driver, site):
    driver.get(site + "drops")
    origin = ScrollOrigin.from_element(driver.find_element(By.ID, "box"))
    ActionChains(driver).scroll_from_origin(origin, 0, 200).perform()
    assert at_once_and_still(lambda: driver.execute_script("return !!document.getElementById('box')"))[1] is False


def test_a_page_that_scrolls_itself_does_not_hold_the_scroll(driver, site):
    driver.get(site + "rolls")
    ActionChains(driver).scroll_by_amount(0, 200).perform()
    assert page_y(driver) > 0


@pytest.mark.timeout(90)
@pytest.mark.parametrize("path", ["hides", "shrinks"])
def test_a_scroller_that_gets_no_scrollend_does_not_hold_the_scroll(driver, site, path):
    """The box is hidden, or loses its content, on its first scroll: it stays in the page."""
    for _ in range(TIMES):
        driver.get(site + path)
        origin = ScrollOrigin.from_element(driver.find_element(By.ID, "box"))
        ActionChains(driver).scroll_from_origin(origin, 0, 600).perform()
        assert driver.execute_script("return document.getElementById('box').isConnected")


@pytest.mark.timeout(90)
def test_a_frame_hidden_while_it_scrolls_does_not_hold_the_scroll(driver, site):
    for _ in range(TIMES):
        driver.get(site + "veils")
        frame = driver.find_element(By.ID, "f")
        ActionChains(driver).scroll_from_origin(ScrollOrigin.from_element(frame), 0, 600).perform()
        assert at_once_and_still(lambda: driver.execute_script("return f.style.display"))[1] == "none"


@pytest.mark.timeout(90)
def test_a_page_that_never_ends_its_own_scroll_does_not_hold_the_scroll(driver, site):
    driver.get(site + "chases")
    ActionChains(driver).scroll_by_amount(0, 200).perform()
    assert page_y(driver) > 0


def test_a_dialog_the_scroll_opens_ends_it(driver, site):
    driver.get(site + "alerts")
    ActionChains(driver).scroll_by_amount(0, 90).perform()
    alert = driver.switch_to.alert
    assert alert.text == "scrolled"
    alert.accept()


def test_the_page_hears_nothing_of_the_wait(driver, site):
    driver.get(site + "watched")
    ActionChains(driver).scroll_by_amount(0, 200).perform()
    assert driver.execute_script("return window.seen") == []
    assert page_y(driver) > 0
