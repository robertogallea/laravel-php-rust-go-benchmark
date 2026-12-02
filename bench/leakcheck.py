"""Does a long-lived worker leak request state? Runs against a started container.

Octane keeps the booted application between requests, so anything a request leaves in a
singleton, a static or the app's locale can reach the next client. Each check below drives the
variant like a browser would (with cookies) and reports findings; an empty list is a pass.
"""

import http.cookiejar
import json
import re
import urllib.error
import urllib.parse
import urllib.request

HEADERS = {"Host": "localhost"}
SEEDED_CODES = ("RSSMRA85D12F205O", "BNCGLI90P63F839R", "VRDLCU78T01L219R")
LANG = re.compile(r'<html[^>]*\blang="([^"]*)"')


class Client:
    """A browser: its own cookie jar, no redirects hidden."""

    def __init__(self, base: str):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def get(self, path: str) -> tuple[int, str]:
        return self._send(urllib.request.Request(self.base + path, headers=HEADERS))

    def post_json(self, path: str, payload: dict, headers: dict) -> tuple[int, str]:
        req = urllib.request.Request(self.base + path, data=json.dumps(payload).encode(),
                                     headers={**HEADERS, "Content-Type": "application/json", **headers})
        return self._send(req)

    def _send(self, req) -> tuple[int, str]:
        try:
            with self.opener.open(req, timeout=10) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def cookie_names(self) -> set:
        return {c.name for c in self.jar}


def lang_of(html: str) -> str | None:
    m = LANG.search(html)
    return m.group(1) if m else None


def decode_path(code: str) -> str:
    return "/?" + urllib.parse.urlencode({"mode": "decode", "cf": code})


def check_leaks(base: str, samples: int = 20) -> list[str]:
    """`samples` fresh-client requests per check, enough to hit every worker."""
    findings = []

    # locale: /locale/it on one client, then fresh clients must still get the default
    default = lang_of(Client(base).get("/")[1])
    switcher = Client(base)
    switcher.get("/locale/it")
    if lang_of(switcher.get("/")[1]) != "it":
        findings.append("locale: the session that switched to it does not get it (check is blind)")
    for i in range(samples):
        got = lang_of(Client(base).get("/")[1])
        if got != default:
            findings.append(f"locale: fresh client {i} got lang={got!r}, default is {default!r}")
            break

    # decode: results of one code must never show up while decoding another
    a, b = SEEDED_CODES[0], SEEDED_CODES[1]
    for i in range(samples):
        code, other = (a, b) if i % 2 == 0 else (b, a)
        status, html = Client(base).get(decode_path(code))
        if status != 200 or code not in html:
            findings.append(f"decode: {code} answered {status} without its code in the page")
            break
        if other in html:
            findings.append(f"decode: the page for {code} contains {other}")
            break

    # /people: the same three rows every time, each listed
    first = None
    for i in range(samples):
        status, html = Client(base).get("/people")
        counts = {c: html.count(c) for c in SEEDED_CODES}
        if status != 200 or min(counts.values()) == 0:
            findings.append(f"people: answered {status} with seeded rows missing ({counts})")
            break
        if first is not None and counts != first:
            findings.append(f"people: listing changed between requests ({counts} vs {first})")
            break
        first = counts

    # session: every fresh client gets its own session cookie value
    values = set()
    for _ in range(min(samples, 6)):
        c = Client(base)
        c.get("/")
        values |= {cookie.value for cookie in c.jar if "session" in cookie.name.lower()}
    if values and len(values) < min(samples, 6):
        findings.append(f"session: {min(samples, 6)} fresh clients produced only {len(values)} distinct session ids")

    return findings


def check_livewire(base: str) -> list[str]:
    """A Livewire update (decode call) works and two sessions do not see each other's component state."""
    findings = []
    for code, place in ((SEEDED_CODES[0], "MILANO"), (SEEDED_CODES[1], "NAPOLI")):
        c = Client(base)
        status, html = c.get("/")
        snap = re.search(r'wire:snapshot="([^"]*)"', html)
        token = re.search(r'data-csrf="([^"]*)"', html)
        if status != 200 or not snap or not token:
            return [f"livewire: home page has no component snapshot / csrf token (status {status})"]
        import html as htmllib

        payload = {"_token": token.group(1), "components": [{
            "snapshot": htmllib.unescape(snap.group(1)),
            "updates": {"mode": "decode", "decodeInput": code},
            "calls": [{"path": "", "method": "decode", "params": []}],
        }]}
        status, body = c.post_json("/livewire/update", payload, {"X-CSRF-TOKEN": token.group(1), "X-Livewire": "1"})
        if status != 200 or code not in body or place not in body.upper():
            findings.append(f"livewire: decode call for {code} answered {status}, expected the code and {place}")
    return findings
