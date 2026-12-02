import json
from pathlib import Path
from urllib.parse import parse_qs

import pytest

from bench.http import Response
from bench.workloads import PERSON, Request, get_workload, replay_check

FIX = Path(__file__).parent / "fixtures"
RUST_HOME = ('<meta name="csrf-token" content="TOK123"><form method="post" action="/calculate"></form>')
PHP_HOME = ('<div wire:snapshot="{&quot;data&quot;:{&quot;mode&quot;:&quot;calculate&quot;},&quot;checksum&quot;:&quot;abc&quot;}" '
            'wire:id="x"></div><script data-csrf="TOK456" data-update-uri="/livewire/update"></script>')


class FakeClient:
    """Stands in for the HTTP boundary: serves a home page that sets a session cookie."""

    def __init__(self, home, replies=()):
        self.home, self.replies, self.sent = home, list(replies), []

    def get(self, path):
        assert path == "/"
        return Response(200, self.home, {"app_session": "S1", "XSRF-TOKEN": "X1"})

    def send(self, request):
        self.sent.append(request)
        return self.replies.pop(0) if self.replies else Response(200, "", {})


def test_calculate_on_rust_is_a_form_post_with_session_cookie_and_csrf_token():
    req = get_workload("calculate").request("rust", FakeClient(RUST_HOME))
    assert (req.method, req.path) == ("POST", "/calculate")
    headers = dict(req.headers)
    assert headers["X-CSRF-TOKEN"] == "TOK123"
    assert headers["HX-Request"] == "true"
    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert "app_session=S1" in headers["Cookie"]
    assert {k: v[0] for k, v in parse_qs(req.body).items()} == PERSON


def test_calculate_on_php_is_a_livewire_generate_call_with_the_page_snapshot():
    req = get_workload("calculate").request("php-fpm-deployed", FakeClient(PHP_HOME))
    assert (req.method, req.path) == ("POST", "/livewire/update")
    headers = dict(req.headers)
    assert headers["X-CSRF-TOKEN"] == "TOK456"
    assert headers["Content-Type"] == "application/json"
    assert "app_session=S1" in headers["Cookie"]
    payload = json.loads(req.body)
    comp = payload["components"][0]
    assert json.loads(comp["snapshot"])["checksum"] == "abc"
    assert comp["calls"] == [{"path": "", "method": "generate", "params": []}]
    assert comp["updates"] == {"firstName": "Mario", "lastName": "Rossi", "birthDate": "1985-04-12",
                               "gender": "M", "birthPlaceCode": "F205"}


def test_every_php_source_variant_gets_the_livewire_request_whatever_its_name():
    # tickets 04 and 05 add PHP variants (tuned FPM, Octane) built from the same source
    from bench.variants import VARIANTS, Variant
    VARIANTS["php-test-extra"] = Variant("php-test-extra", "php-showcase", 10000)
    try:
        req = get_workload("calculate").request("php-test-extra", FakeClient(PHP_HOME))
        assert req.path == "/livewire/update"
    finally:
        del VARIANTS["php-test-extra"]


def test_static_workloads_need_no_preparation():
    req = get_workload("people").request("rust", client=None)
    assert req == Request("GET", "/people")


def test_replay_check_sends_the_same_request_many_times_and_expects_the_code_each_time():
    ok = Response(200, (FIX / "rust_calculate.html").read_text(), {})
    client = FakeClient("", [ok] * 5)
    req = Request("POST", "/calculate")
    assert replay_check(client, req, times=5) == 5
    assert client.sent == [req] * 5


def test_replay_check_fails_on_the_first_non_2xx_or_wrong_code_and_says_which_repetition():
    ok = Response(200, (FIX / "rust_calculate.html").read_text(), {})
    expired = Response(419, "CSRF token mismatch", {})
    with pytest.raises(AssertionError, match=r"repetition 3.*419"):
        replay_check(FakeClient("", [ok, ok, expired]), Request("POST", "/calculate"), times=5)
    wrong = Response(200, "<p>validation error</p>", {})
    with pytest.raises(AssertionError, match=r"repetition 2.*RSSMRA85D12F205O"):
        replay_check(FakeClient("", [ok, wrong]), Request("POST", "/calculate"), times=5)
