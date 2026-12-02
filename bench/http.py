"""The HTTP boundary: a small client with a cookie jar, used for preparing and checking requests."""

import urllib.error
import urllib.request
from dataclasses import dataclass, field
from http.cookies import SimpleCookie


@dataclass
class Response:
    status: int
    body: str
    cookies: dict = field(default_factory=dict)  # Set-Cookie name -> value

    @property
    def size(self) -> int:
        return len(self.body.encode())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Client:
    """`get` remembers the session cookies it is given; `send` replays a fixed request untouched."""

    def __init__(self, base_url: str, host: str = "localhost"):
        # The Rust app's TrustHosts answers 400 to any Host but its APP_URL's.
        self.base_url, self.host = base_url.rstrip("/"), host
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _do(self, method, path, headers, body) -> Response:
        req = urllib.request.Request(self.base_url + path, method=method,
                                     data=body.encode() if body is not None else None)
        req.add_header("Host", self.host)
        for k, v in headers:
            req.add_header(k, v)
        try:
            r = self._opener.open(req, timeout=30)
        except urllib.error.HTTPError as e:
            r = e
        jar = SimpleCookie()
        for line in r.headers.get_all("Set-Cookie") or []:
            jar.load(line)
        return Response(r.status if hasattr(r, "status") else r.code, r.read().decode("utf-8", "replace"),
                        {k: m.value for k, m in jar.items()})

    def get(self, path: str) -> Response:
        return self._do("GET", path, (), None)

    def send(self, request) -> Response:
        return self._do(request.method, request.path, request.headers, request.body)
