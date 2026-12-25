import functools, http.server, json, os, sys, threading, time, traceback

from invisible_selenium import webdriver
from invisible_selenium.webdriver.common.actions.action_chains import ActionChains
from invisible_selenium.webdriver.common.actions.wheel_input import ScrollOrigin
from invisible_selenium.webdriver.common.by import By

IN_VIEWPORT = (
    "for(var e=arguments[0],f=e.offsetTop,t=e.offsetLeft,o=e.offsetWidth,n=e.offsetHeight;\n"
    "e.offsetParent;)f+=(e=e.offsetParent).offsetTop,t+=e.offsetLeft;\n"
    "return f<window.pageYOffset+window.innerHeight&&t<window.pageXOffset+window.innerWidth&&f+n>\n"
    "window.pageYOffset&&t+o>window.pageXOffset"
)
STATE = (
    "var d=document.documentElement,b=arguments[0];var r=b?b.getBoundingClientRect():null;"
    "return {iw:innerWidth,ih:innerHeight,sy:Math.round(scrollY*100)/100,maxY:d.scrollHeight-d.clientHeight,"
    "boxTop:r&&Math.round(r.top*100)/100,boxH:r&&r.height,offTop:b&&b.offsetTop,events:window.__ev||null}"
)
LISTEN = (
    "window.__ev=[];for(const t of ['wheel','scroll'])addEventListener(t,e=>window.__ev.push("
    "[t,Math.round(performance.now()),e.deltaY===undefined?Math.round(scrollY):Math.round(e.deltaY)]),{capture:true,passive:true})"
)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=sys.argv[1]))
threading.Thread(target=server.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d/scrolling_tests/frame_with_nested_scrolling_frame.html" % server.server_address[1]

totals = {}
for kind, seed in [("fixed", 20261225)] * 10 + [("drawn", None)] * 10:
    row = {"engine": os.environ["PROBE_ENGINE"], "os": sys.platform, "kind": kind}
    try:
        kw = {"binary_path": os.environ["INVPW_BINARY_PATH"], "pin": {"screen.dpr": 1.0}}
        if seed is not None:
            kw["seed"] = seed
        driver = webdriver.Firefox(**kw)
        try:
            row["seed"] = getattr(driver._current_page().actions, "session_seed", seed)
            row["version"] = driver.capabilities.get("browserVersion")
            driver.get(url)
            iframe = driver.find_element(By.TAG_NAME, "iframe")
            driver.switch_to.frame(iframe)
            driver.execute_script(LISTEN)
            driver.switch_to.default_content()
            ActionChains(driver).scroll_from_origin(ScrollOrigin.from_viewport(10, 10), 0, 200).pause(0.2).perform()
            row["outer"] = driver.execute_script(STATE, None)
            driver.switch_to.frame(iframe)
            box = driver.find_element(By.NAME, "scroll_checkbox")
            row["passed"] = bool(driver.execute_script(IN_VIEWPORT, box))
            row["inner"] = driver.execute_script(STATE, box)
            time.sleep(2)
            row["passed_2s"] = bool(driver.execute_script(IN_VIEWPORT, box))
            row["inner_2s"] = driver.execute_script(STATE, box)
        finally:
            driver.quit()
    except Exception:
        row["error"] = traceback.format_exc()[-600:]
    t = totals.setdefault(kind, {"n": 0, "passed": 0, "passed_2s": 0, "errors": 0, "sy": [], "sy_2s": []})
    t["n"] += 1
    t["passed"] += bool(row.get("passed"))
    t["passed_2s"] += bool(row.get("passed_2s"))
    t["errors"] += "error" in row
    if "inner" in row:
        t["sy"].append(row["inner"]["sy"])
        t["sy_2s"].append(row.get("inner_2s", {}).get("sy"))
    print("LAUNCH " + json.dumps(row), flush=True)

print("TOTAL " + json.dumps({"engine": os.environ["PROBE_ENGINE"], "os": sys.platform, **totals}), flush=True)
