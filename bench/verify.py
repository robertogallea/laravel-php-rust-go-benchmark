"""Checks what a running php-fpm-tuned container actually uses (opcache, JIT, caches, autoloader).

The container serves /__bench/status to loopback only; see overlays/php-fpm-tuned/status.php.
"""

import json


def fetch_status(runner, container: str, port: int = 10000) -> dict:
    res = runner(["docker", "exec", container, "wget", "-qO-", f"http://127.0.0.1:{port}/__bench/status"])
    if res.returncode:
        raise RuntimeError(f"cannot read status from {container}: {res.stderr}")
    return json.loads(res.stdout)


def problems(status: dict) -> list[str]:
    found = []
    if not status.get("opcache_enabled"):
        found.append("opcache is not enabled")
    if status.get("validate_timestamps"):
        found.append("opcache.validate_timestamps is on")
    if not (status.get("jit_enabled") and status.get("jit_on")):
        found.append("jit is not active")
    if status.get("jit_setting") != "tracing":
        found.append(f"opcache.jit is {status.get('jit_setting')!r}, expected 'tracing'")
    if status.get("zend_assertions") != "-1":
        found.append("zend.assertions is not -1")
    if not status.get("classmap_authoritative"):
        found.append("composer classmap is not authoritative")
    caches = status.get("cache_files", {})
    for name in ("config", "routes", "events"):
        if not caches.get(name):
            found.append(f"{name} cache is missing")
    if not caches.get("views"):
        found.append("no compiled views (view cache is missing)")
    if status.get("session_driver") != "file" or status.get("cache_store") != "file":
        found.append("session/cache driver is not file")
    return found
