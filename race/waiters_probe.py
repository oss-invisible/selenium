"""Who was waiting on a page that closes itself under the call, and what each of them gets. Also the other hands that
close a window in Selenium."""
import contextlib
import http.server
import sys
import threading
import time

LATER = "setTimeout(() => window.close(), 700)"


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        kind = self.path.partition("?")[2]
        if self.path.startswith("/slow"):
            time.sleep(8)
        if kind == "download":
            self.send_response(200)
            self.send_header("Content-Disposition", "attachment; filename=a.bin")
            self.end_headers()
            self.wfile.write(b"x")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        body = {"": "<button id=o onclick=\"window.open('?child')\">open</button>",
                "child": "<button id=c onclick='window.close()'>close</button><button id=d disabled>d</button>"
                         "<form><input id=f onkeydown='window.close()'></form>"}.get(kind, "")
        self.wfile.write(("<!doctype html>" + body).encode())

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/"


def outcome(name, call):
    began = time.monotonic()
    try:
        result = f"RETURNED {call()!r}"
    except Exception as error:
        result = f"RAISED {type(error).__name__}: {str(error).split(chr(10))[0][:150]}"
    print(f"CASE {name}: {time.monotonic() - began:6.2f} s {result}", flush=True)


def event(page, name):
    def wait():
        with page.expect_event(name, timeout=12000) as got:
            page.evaluate(LATER)
        return got.value and name
    return wait


def closing(page, call):
    def run():
        page.evaluate(LATER)
        return call(page)
    return run


def playwright_cases(browser):
    opener = browser.new_page()
    opener.goto(URL)
    cases = {
        "evaluate": lambda p: closing(p, lambda p: p.evaluate("new Promise(() => {})")),
        "wait_for_selector": lambda p: closing(p, lambda p: p.wait_for_selector("#never", timeout=12000)),
        "wait_for_function": lambda p: closing(p, lambda p: p.wait_for_function("false", timeout=12000)),
        "click_waiting": lambda p: closing(p, lambda p: p.click("#d", timeout=12000)),
        "goto": lambda p: closing(p, lambda p: p.goto(URL + "slow", timeout=12000) and "response"),
        "expect_dialog": lambda p: event(p, "dialog"),
        "expect_download": lambda p: event(p, "download"),
        "expect_popup": lambda p: event(p, "popup"),
        "after_close": lambda p: closing(p, lambda p: (time.sleep(1.5), p.evaluate("1"))),
    }
    for name, case in cases.items():
        with opener.expect_popup() as info:
            opener.click("#o")
        child = info.value
        child.wait_for_selector("#c")
        outcome(name, case(child))


def selenium_cases(webdriver, By, Keys, make):
    hands = {
        "actions_click": lambda d: webdriver.ActionChains(d).click(d.find_element(By.ID, "c")).perform(),
        "send_keys": lambda d: d.find_element(By.ID, "f").send_keys("a"),
        "script_close": lambda d: d.execute_script("window.close()"),
    }
    for name, hand in hands.items():
        driver = make(webdriver)
        try:
            driver.get(URL)
            main = driver.current_window_handle
            driver.find_element(By.ID, "o").click()
            deadline = time.monotonic() + 10
            while len(driver.window_handles) < 2 and time.monotonic() < deadline:
                time.sleep(0.05)
            driver.switch_to.window([h for h in driver.window_handles if h != main][0])
            driver.find_element(By.ID, "c")
            outcome(name, lambda: hand(driver))
            time.sleep(1)
            outcome(name + " next command", lambda: driver.title)
            print(f"CASE {name} handles {len(driver.window_handles)}", flush=True)
        finally:
            driver.quit()


side = sys.argv[1]
print("SIDE", side, flush=True)
if side == "selenium-ours":
    from invisible_selenium import webdriver
    from invisible_selenium.webdriver.common.by import By
    from invisible_selenium.webdriver.common.keys import Keys
    selenium_cases(webdriver, By, Keys, lambda w: w.Firefox(seed=4245, headless=True))
elif side == "selenium-stock":
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys

    def make(w):
        options = w.FirefoxOptions()
        options.add_argument("-headless")
        return w.Firefox(options=options)
    selenium_cases(webdriver, By, Keys, make)
elif side == "playwright-ours":
    from invisible_playwright import InvisiblePlaywright
    with InvisiblePlaywright(seed=4245, headless=True) as browser:
        playwright_cases(browser)
else:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser = playwright.firefox.launch()
        playwright_cases(browser)
        browser.close()
