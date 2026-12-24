"""`Options.accept_insecure_certs` reaches the browser.

Until 77.12.0 it was accepted and dropped: the session refused a self-signed
server while the caller had asked to accept it, and the capabilities said False.
"""
from __future__ import annotations

import http.server
import ssl
import subprocess
import threading

import pytest

from invisible_selenium import webdriver
from invisible_selenium.common.exceptions import InvalidArgumentException, WebDriverException
from invisible_selenium.webdriver import FirefoxOptions
from invisible_selenium.webdriver.common.by import By


class _Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<!doctype html><h1>self signed</h1>")

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def self_signed(tmp_path_factory):
    """An HTTPS server of this machine whose certificate nobody signed but itself."""
    where = tmp_path_factory.mktemp("cert")
    key, cert = where / "key.pem", where / "cert.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Page)
    server.daemon_threads = True
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield "https://localhost:%d/" % server.server_address[1]
    server.shutdown()


@pytest.mark.e2e
@pytest.mark.parametrize("persistent", [False, True], ids=["new_context", "profile_dir"])
@pytest.mark.parametrize("accept", [False, True], ids=["default", "accept"])
def test_a_self_signed_server_is_reached_only_when_asked_for(firefox_binary, self_signed, tmp_path,
                                                           accept, persistent):
    options = FirefoxOptions()
    if accept:
        options.accept_insecure_certs = True
    driver = webdriver.Firefox(options=options, seed=4245, binary_path=firefox_binary, headless=True,
                               profile_dir=tmp_path / "profile" if persistent else None)
    try:
        assert driver.capabilities["acceptInsecureCerts"] is accept
        if accept:
            driver.get(self_signed)
            assert driver.find_element(By.TAG_NAME, "h1").text == "self signed"
        else:
            with pytest.raises(WebDriverException):
                driver.get(self_signed)
    finally:
        driver.quit()


def test_anything_but_a_boolean_is_refused():
    options = FirefoxOptions()
    options.accept_insecure_certs = "false"
    with pytest.raises(InvalidArgumentException, match="acceptInsecureCerts"):
        webdriver.Firefox(options=options)
