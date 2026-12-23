"""What a click that closes its own window does: our two clients with a timeline of the protocol, and the two originals."""
import http.server
import sys
import threading
import time

OPENER = b"<!doctype html><button id=o onclick=\"window.open(location.pathname + '?' + this.dataset.w)\">open</button>"
CHILD = b"<!doctype html><button id=c %s=\"window.close()\">close</button>"


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        kind = self.path.partition("?")[2]
        self.wfile.write(CHILD % kind.encode() if kind else OPENER)

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/"
T0 = [time.monotonic()]
ON = [False]


def say(*what):
    print(f"{time.monotonic() - T0[0]:8.3f}", *what, flush=True)


def selenium_side(webdriver, make):
    from selenium_by import By
    for kind in ("onclick", "onmouseup", "onmousedown"):
        driver = make(webdriver)
        try:
            driver.get(URL)
            main = driver.current_window_handle
            driver.execute_script("document.getElementById('o').dataset.w = arguments[0]", kind)
            driver.find_element(By.ID, "o").click()
            deadline = time.monotonic() + 10
            while len(driver.window_handles) < 2 and time.monotonic() < deadline:
                time.sleep(0.05)
            driver.switch_to.window([h for h in driver.window_handles if h != main][0])
            time.sleep(1)
            button = driver.find_element(By.ID, "c")
            T0[0] = time.monotonic()
            say("CASE", kind, "click")
            ON[0] = True
            try:
                button.click()
                say("CASE", kind, "click RETURNED")
            except Exception as error:
                say("CASE", kind, "click RAISED", type(error).__name__, str(error).split("\n")[0])
            time.sleep(1)
            ON[0] = False
            say("CASE", kind, "handles", len(driver.window_handles))
        finally:
            driver.quit()


def playwright_side(context_manager):
    for kind in ("onclick", "onmouseup", "onmousedown"):
        with context_manager() as browser:
            page = browser.new_page()
            page.goto(URL)
            page.evaluate("kind => document.getElementById('o').dataset.w = kind", kind)
            with page.expect_popup() as info:
                page.click("#o")
            child = info.value
            child.wait_for_selector("#c")
            time.sleep(1)
            T0[0] = time.monotonic()
            say("CASE", kind, "click")
            ON[0] = True
            try:
                child.click("#c", timeout=15000)
                say("CASE", kind, "click RETURNED")
            except Exception as error:
                say("CASE", kind, "click RAISED", type(error).__name__, str(error).split("\n")[0])
            time.sleep(1)
            ON[0] = False
            say("CASE", kind, "closed", child.is_closed())


def trace():
    """Every message written and received from the click on, with its instant: where the time between the mouse event and the
    detach goes."""
    import json
    from invisible_core.juggler.connection import Connection
    write, deliver = Connection._write, Connection._deliver

    def traced_write(self, msg):
        if ON[0]:
            say("  W", msg.get("id"), msg["method"], (msg.get("params") or {}).get("type", ""))
        return write(self, msg)

    def traced_deliver(self, raw):
        if ON[0]:
            msg = json.loads(raw)
            say("  R", msg.get("id", ""), msg.get("method", ""), json.dumps(msg.get("error") or "")[:90])
        return deliver(self, raw)

    Connection._write, Connection._deliver = traced_write, traced_deliver


side = sys.argv[1]
print("SIDE", side, flush=True)
if side.startswith("selenium"):
    import types
    if side == "selenium-ours":
        trace()
        from invisible_selenium import webdriver
        from invisible_selenium.webdriver.common.by import By
        make = lambda w: w.Firefox(seed=4245, headless=True)
    else:
        from selenium import webdriver
        from selenium.webdriver.common.by import By

        def make(w):
            options = w.FirefoxOptions()
            options.add_argument("-headless")
            return w.Firefox(options=options)
    sys.modules["selenium_by"] = types.SimpleNamespace(By=By)
    selenium_side(webdriver, make)
else:
    import contextlib
    if side == "playwright-ours":
        trace()
        from invisible_playwright import InvisiblePlaywright
        playwright_side(lambda: InvisiblePlaywright(seed=4245, headless=True))
    else:
        from playwright.sync_api import sync_playwright

        @contextlib.contextmanager
        def stock():
            with sync_playwright() as playwright:
                browser = playwright.firefox.launch()
                yield browser
                browser.close()
        playwright_side(stock)
