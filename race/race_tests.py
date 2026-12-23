"""What the window of the suite's test holds when the client is switched to it."""
import http.server
import threading
import time

import pytest

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


@pytest.fixture(autouse=True)
def close_windows(driver):
    main = driver.current_window_handle
    yield
    for handle in driver.window_handles:
        if handle != main:
            driver.switch_to.window(handle)
            driver.close()
    driver.switch_to.window(main)


def test_what_the_new_window_holds(driver, pages):
    pages.load("xhtmlTest.html")
    current = driver.current_window_handle
    handles = driver.window_handles
    driver.find_element(By.NAME, "windowThree").click()
    WebDriverWait(driver, 3).until(EC.new_window_is_opened(handles))
    handles = driver.window_handles
    handles.remove(current)
    driver.switch_to.window(handles[0])
    state = driver.execute_script("return [document.URL, document.readyState, !!document.getElementById('close')]")
    print("AT SWITCH", state)
    assert state[2], state


def test_the_test_of_the_suite_when_the_new_window_loads_late(driver, pages):
    """The body of the suite's test, with the page of the new window answering one second late."""
    class Late(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            time.sleep(1)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<input id='close' type='button' value='close' onclick='window.close()'>")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Late)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    pages.load("xhtmlTest.html")
    current = driver.current_window_handle
    handles = driver.window_handles
    link = driver.find_element(By.NAME, "windowThree")
    driver.execute_script("arguments[0].href = arguments[1]", link, f"http://127.0.0.1:{server.server_port}/")
    link.click()
    WebDriverWait(driver, 3).until(EC.new_window_is_opened(handles))
    handles = driver.window_handles
    handles.remove(current)
    driver.switch_to.window(handles[0])
    print("AT SWITCH", driver.execute_script("return [document.URL, document.readyState]"))
    try:
        driver.find_element(By.ID, "close").click()
    finally:
        server.shutdown()
