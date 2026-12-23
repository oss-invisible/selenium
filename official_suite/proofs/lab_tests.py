"""Tests of ours for a property that the suite only reads on a real site (rules.py, the laboratory). run.py copies this file beside
the tests of the suite, whose fixtures it uses.
"""
import http.server
import ssl
import subprocess
import threading

import pytest

from selenium.webdriver.common.by import By


class _Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<!doctype html><h1>self signed</h1>")

    def log_message(self, *args):
        pass


@pytest.fixture
def self_signed(tmp_path):
    """The URL of an HTTPS server on this machine whose certificate no one signed but itself."""
    key, cert = tmp_path / "key.pem", tmp_path / "cert.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=localhost",
                    "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Page)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"https://localhost:{server.server_port}/"
    server.shutdown()


def test_accept_insecure_certs_reaches_a_self_signed_server(clean_driver, clean_options, clean_service, self_signed):
    clean_options.accept_insecure_certs = True
    driver = clean_driver(options=clean_options, service=clean_service)
    try:
        driver.get(self_signed)
        assert driver.find_element(By.TAG_NAME, "h1").text == "self signed"
    finally:
        driver.quit()
