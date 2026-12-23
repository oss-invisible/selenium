"""Where the submit control of the upstream formPage.html is, inside the frameset, on the original and on ours."""
import functools
import http.server
import os
import sys
import threading
import time

ours = len(sys.argv) < 2
overlay = sys.argv[1:] == ["overlay"]
if ours:
    from invisible_selenium import webdriver
    from invisible_selenium.webdriver.common.by import By
else:
    from selenium import webdriver
    from selenium.webdriver.common.by import By


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=os.environ["WEB"]))
server.daemon_threads = True
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/frameset.html"

LOOK = """
const c = document.getElementById('checky'), s = c.form.querySelector('input[type=submit], button');
const look = (e) => { const r = e.getClientRects()[0]; const x = Math.floor(r.x + r.width / 2), y = Math.floor(r.y + r.height / 2);
  return {rect: [r.x, r.y, r.width, r.height], tree: document.elementsFromPoint(x, y).map((n) => n.localName).join(','),
          point: (document.elementFromPoint(x, y) || {}).localName}; };
return {body: [document.body.clientWidth, document.body.clientHeight], wide: document.documentElement.scrollWidth, overlay: matchMedia('(-moz-overlay-scrollbars)').matches, inner: [innerWidth, innerHeight], outer: [outerWidth, outerHeight], scroll: [scrollX, scrollY],
        doc: [document.documentElement.clientWidth, document.documentElement.clientHeight, document.documentElement.scrollHeight],
        ready: document.readyState, check: look(c), submit: look(s), sent: s.outerHTML};
"""

if ours:
    driver = webdriver.Firefox()
else:
    options = webdriver.FirefoxOptions()
    if overlay:
        options.set_preference("ui.useOverlayScrollbars", 1)
    driver = webdriver.Firefox(options=options)
print("WEB", os.environ["WEB"], os.path.exists(os.path.join(os.environ["WEB"], "frameset.html")), flush=True)
try:
    driver.set_window_size(1550, 830)
    driver.get(URL)
    driver.switch_to.frame(driver.find_element(By.NAME, "third"))
    driver.execute_script("document.getElementById('checky').form.querySelector('input[type=submit], button').scrollIntoView({block: 'end', inline: 'nearest'})")
    for wait in (0, 0.3, 1.5):
        time.sleep(wait)
        print(f"SCROLLED +{wait} {driver.execute_script(LOOK)}", flush=True)
    for attempt in range(3):
        driver.get(URL)
        print(f"CASE {attempt} page {driver.title!r} {driver.page_source[:200]!r}", flush=True)
        driver.switch_to.frame(driver.find_element(By.NAME, "third"))
        box = driver.find_element(By.ID, "checky")
        print(f"CASE {attempt} before {driver.execute_script(LOOK)}", flush=True)
        box.click()
        print(f"CASE {attempt} clicked {driver.execute_script(LOOK)}", flush=True)
        try:
            box.submit()
            print(f"CASE {attempt} submit RETURNED", flush=True)
        except Exception as error:
            print(f"CASE {attempt} submit RAISED {type(error).__name__}: {str(error).splitlines()[0][:200]}", flush=True)
            print(f"CASE {attempt} after {driver.execute_script(LOOK)}", flush=True)
            time.sleep(1)
            print(f"CASE {attempt} later {driver.execute_script(LOOK)}", flush=True)
        driver.get(URL)
        driver.switch_to.frame(driver.find_element(By.NAME, "third"))
        button = driver.find_element(By.ID, "checky").find_element(By.XPATH, "./ancestor::form//input[@type='submit']")
        try:
            button.click()
            print(f"CASE {attempt} buttonclick RETURNED", flush=True)
        except Exception as error:
            print(f"CASE {attempt} buttonclick RAISED {type(error).__name__}: {str(error).splitlines()[0][:200]}", flush=True)
        driver.switch_to.default_content()
finally:
    driver.quit()
