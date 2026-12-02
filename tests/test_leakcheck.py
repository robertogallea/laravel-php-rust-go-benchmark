"""The leak checker is tested against tiny in-process apps: one that keeps request state in the
process (a leaking worker) and one that keeps it per session."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from bench.leakcheck import check_leaks


def make_app(leaky: bool):
    state = {"locale": "en"}

    class App(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, body="", status=200, headers=()):
            self.send_response(status)
            for k, v in headers:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self):
            cookie = self.headers.get("Cookie", "")
            if self.path == "/locale/it":
                state["locale"] = "it"
                return self._send("", 302, [("Location", "/"), ("Set-Cookie", "locale=it; Path=/")])
            if self.path == "/people":
                return self._send("RSSMRA85D12F205O BNCGLI90P63F839R VRDLCU78T01L219R")
            if self.path.startswith("/?mode=decode"):
                code = self.path.split("cf=")[1]
                return self._send(f'<html lang="en">decoded {code}')
            lang = state["locale"] if leaky else ("it" if "locale=it" in cookie else "en")
            self._send(f'<html lang="{lang}">home')

    return App


@pytest.fixture
def serve():
    servers = []

    def start(leaky):
        s = HTTPServer(("127.0.0.1", 0), make_app(leaky))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        servers.append(s)
        return f"http://127.0.0.1:{s.server_port}"

    yield start
    for s in servers:
        s.shutdown()


def test_a_clean_app_has_no_findings(serve):
    assert check_leaks(serve(leaky=False), samples=4) == []


def test_a_locale_that_outlives_its_session_is_reported(serve):
    findings = check_leaks(serve(leaky=True), samples=4)
    assert any("locale" in f for f in findings)
