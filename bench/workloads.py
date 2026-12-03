"""Workloads, defined once with fixed inputs, shared by the parity check and load runs.

A workload maps each variant to the request it sends. `/`, decode and `/people` are the same plain
GET in every app. Calculate has no GET: the Rust app takes a form POST (`/calculate`, CSRF, htmx) and the PHP
app a Livewire component call (`/livewire/update`). Each is prepared once per container (fetch a session
cookie, a CSRF token and, for Livewire, the component snapshot from `/`) into one fixed request that oha
replays. The preparation is chosen by the variant's source, so every PHP variant shares it.
"""

import json
import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import urlencode

from .observe import calculated_code, decoded_fields, people_rows

# Fixed inputs. The person is the first row the demo seeders create.
PERSON = {
    "first_name": "Mario",
    "last_name": "Rossi",
    "birth_date": "1985-04-12",
    "gender": "M",
    "birth_place_code": "F205",
}
DECODE_CODE = "RSSMRA85D12F205O"
# What a visitor must read back, from the codice fiscale rules and the seeded rows (see docs/setup-notes.md).
EXPECTED_DECODED = {"Gender": "Male", "Birth date": "1985-04-12", "Birth place": "MILANO", "Omocodia variant": "No"}
EXPECTED_PEOPLE = [("Giulia Bianchi", "BNCGLI90P63F839R"), ("Mario Rossi", "RSSMRA85D12F205O"),
                   ("Luca Verdi", "VRDLCU78T01L219R")]


EXPECTED_CODE = "RSSMRA85D12F205O"  # what calculating PERSON must give, from the codice fiscale rules


@dataclass(frozen=True)
class Request:
    """A fixed request oha replays; the Host header is added by the runner."""

    method: str
    path: str
    headers: tuple = ()  # ((name, value), ...)
    body: str | None = None


def _cookie_header(cookies: dict) -> tuple:
    return ("Cookie", "; ".join(f"{k}={v}" for k, v in cookies.items()))


def _find(pattern: str, text: str, what: str) -> str:
    m = re.search(pattern, text)
    if not m:
        raise RuntimeError(f"could not find {what} on /")
    return m.group(1)


def prepare_rust_calculate(client) -> Request:
    home = client.get("/")
    token = _find(r'name="csrf-token" content="([^"]+)"', home.body, "the CSRF token")
    return Request("POST", "/calculate", (
        _cookie_header(home.cookies), ("X-CSRF-TOKEN", token), ("HX-Request", "true"),
        ("Content-Type", "application/x-www-form-urlencoded")), urlencode(PERSON))


def prepare_php_calculate(client) -> Request:
    home = client.get("/")
    token = _find(r'data-csrf="([^"]+)"', home.body, "the CSRF token")
    snapshot = unescape(_find(r'wire:snapshot="([^"]+)"', home.body, "the Livewire snapshot"))
    updates = {"firstName": PERSON["first_name"], "lastName": PERSON["last_name"], "birthDate": PERSON["birth_date"],
               "gender": PERSON["gender"], "birthPlaceCode": PERSON["birth_place_code"]}
    body = json.dumps({"_token": token, "components": [{
        "snapshot": snapshot, "updates": updates, "calls": [{"path": "", "method": "generate", "params": []}]}]})
    return Request("POST", "/livewire/update", (
        _cookie_header(home.cookies), ("X-CSRF-TOKEN", token), ("X-Livewire", "true"),
        ("Content-Type", "application/json")), body)


# source name (see sources.SOURCES) -> how to prepare the calculate request
CALCULATE_PREPARE = {"rust-showcase": prepare_rust_calculate, "php-showcase": prepare_php_calculate,
                     "go-showcase": prepare_rust_calculate}  # the Go app answers the same form POST as Rust


def replay_check(client, request: Request, times: int) -> int:
    """Send the fixed request `times` times; each answer must be 2xx and carry the expected code."""
    for i in range(1, times + 1):
        r = client.send(request)
        code = calculated_code(r.body)
        if not 200 <= r.status < 300 or code != EXPECTED_CODE:
            raise AssertionError(f"repetition {i}: status {r.status}, code {code!r}, expected {EXPECTED_CODE}")
    return times


@dataclass(frozen=True)
class Workload:
    name: str
    path: str | None = None  # a plain GET shared by every variant when set
    per_variant: dict | None = None  # variant -> path, for workloads that differ
    prepare: dict | None = None  # source -> callable(client) -> Request, for workloads that need a session
    observe: object = None  # response body -> the value parity compares (None: only status and size)
    expected: object = None  # what `observe` must return in every variant

    @property
    def ready(self) -> bool:
        return self.path is not None or bool(self.per_variant) or bool(self.prepare)

    def request(self, variant: str, client) -> Request:
        """The fixed request this variant replays; `client` is only used when preparation needs a session."""
        if self.prepare:
            from .variants import get_variant

            return self.prepare[get_variant(variant).source](client)
        return Request("GET", self.path_for(variant))

    def path_for(self, variant: str) -> str:
        if self.per_variant and variant in self.per_variant:
            return self.per_variant[variant]
        if self.path is not None:
            return self.path
        raise NotImplementedError(f"workload {self.name!r} has no request for variant {variant!r} yet")


WORKLOADS = {
    "home": Workload("home", path="/"),
    "decode": Workload("decode", path="/?" + urlencode({"mode": "decode", "cf": DECODE_CODE}),
                       observe=decoded_fields, expected=EXPECTED_DECODED),
    "people": Workload("people", path="/people", observe=people_rows, expected=EXPECTED_PEOPLE),
    "calculate": Workload("calculate", prepare=CALCULATE_PREPARE, observe=calculated_code, expected=EXPECTED_CODE),
}


def get_workload(name: str) -> Workload:
    try:
        return WORKLOADS[name]
    except KeyError:
        raise KeyError(f"unknown workload {name!r}; choose from {sorted(WORKLOADS)}") from None


def ready_workloads() -> list[str]:
    return [n for n, w in WORKLOADS.items() if w.ready]
