"""Who was waiting on a page that closes itself under the call, and what each of them gets. Also the other hands that
close a window in Selenium."""
import contextlib
import http.server
import sys
import threading
import time

LATER = "setTimeout(() => window.close(), 700)"


ASKED = threading.Event()


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        kind = self.path.partition("?")[2]
        print(f"SERVER got {self.path}", flush=True)
        if self.path.startswith("/slow"):
            ASKED.set()
            time.sleep(14)
        if self.path == "/asked":
            print(f"SERVER asked waited={ASKED.wait(10)}", flush=True)
        if kind == "download":
            self.send_response(200)
            self.send_header("Content-Disposition", "attachment; filename=a.bin")
            self.end_headers()
            self.wfile.write(b"x")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        body = {"": "<button id=o onclick=\"window.w = window.open('?child')\">open</button>",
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



import json

STOCK = "stock" in sys.argv
if STOCK:
    from playwright.sync_api import sync_playwright

    @contextlib.contextmanager
    def opened_browser():
        with sync_playwright() as driver:
            launched = driver.firefox.launch()
            yield launched
            launched.close()
else:
    from invisible_core.juggler import connection

    WATCHED = ("Page.navigationAborted", "Page.navigationStarted", "Browser.detachedFromTarget", "Page.navigationCommitted")
    real = connection.Connection._deliver

    def deliver(self, raw):
        msg = json.loads(raw.decode("utf-8"))
        method = msg.get("method")
        if method in WATCHED:
            params = msg.get("params") or {}
            seen.append((time.monotonic(), method, params.get("errorText") or params.get("url") or ""))
        return real(self, raw)

    connection.Connection._deliver = deliver
    from invisible_playwright import InvisiblePlaywright

    def opened_browser():
        return InvisiblePlaywright(seed=4245, headless=True)

seen = []
FETCH = ("() => { fetch('/asked').then(() => { console.log('fetch resolved'); window.close(); "
         "console.log('after close, closed=' + window.closed); }); }")

with opened_browser() as browser:
    opener = browser.new_page()
    opener.goto(URL)
    for round_ in range(6):
        with opener.expect_popup() as info:
            opener.click("#o")
        child = info.value
        child.wait_for_selector("#c")
        del seen[:]
        ASKED.clear()
        kind = "opener" if round_ % 2 else "timer"
        child.on("console", lambda m: print(f"CASE console {m.text}", flush=True))
        (opener.evaluate("() => { fetch('/asked').then(() => window.w.close()); }") if kind == "opener" else child.evaluate(LATER))
        outcome(f"goto{round_}-{kind}", lambda: child.goto(URL + "slow", timeout=12000))
        print(f"CASE goto{round_}-{kind} closed={child.is_closed()} in_context={child in child.context.pages}", flush=True)
        time.sleep(1)
        first = seen[0][0] if seen else 0
        print(f"CASE goto{round_}-{kind} order " + " | ".join(f"{(t - first) * 1000:.0f}ms {m} {x}" for t, m, x in seen), flush=True)
        if not child.is_closed():
            child.close()
