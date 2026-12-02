"""Drives Docker and oha for one cell of the matrix."""

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .protocol import PROFILES, Cell, Protocol
from .records import build_record, write_record
from .sources import BUILD_ROOT, ROOT, SECRET_PATHS, SOURCES, Lock
from .variants import get_variant
from .workloads import get_workload


# TrustHosts in the Rust app answers 400 to any Host but its APP_URL's, so every request names localhost.
HOST_HEADER = "Host: localhost"


@dataclass
class Result:
    returncode: int
    stdout: str = ""
    stderr: str = ""


def subprocess_runner(argv, timeout=None) -> Result:
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    return Result(p.returncode, p.stdout, p.stderr)


def http_probe(url: str) -> int:
    import urllib.request

    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status
    except Exception as e:  # HTTPError carries a code, a refused connection is 0
        return getattr(e, "code", 0)


@dataclass
class Harness:
    runner: Callable = subprocess_runner
    probe: Callable = http_probe
    sleep: Callable = None
    oha: str = "oha"
    host_port: int = 18000
    name_prefix: str = "bench-"
    provenance: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.sleep is None:
            import time

            self.sleep = time.sleep


def build_argv(variant_name: str, lock: Lock, build_root: Path = BUILD_ROOT) -> list[str]:
    v = get_variant(variant_name)
    argv = ["docker", "build"]
    for secret_id, source in v.build_secrets.items():
        argv += ["--secret", f"id={secret_id},src={SECRET_PATHS[source]}"]
    if v.overlay:
        overlay_dir = ROOT / "overlays" / v.overlay
        base = lock.image_tag(v.base_variant)
        return argv + ["-f", str(overlay_dir / "Dockerfile"), "--build-arg", f"BASE={base}",
                       "-t", lock.image_tag(variant_name), str(overlay_dir)]
    return argv + ["-t", lock.image_tag(variant_name), str(build_root / v.source)]


def container_name(variant: str, prefix: str = "bench-") -> str:
    return f"{prefix}{variant}"


def _docker_run_argv(cell: Cell, lock: Lock, host_port: int, prefix: str = "bench-") -> list[str]:
    v = get_variant(cell.variant)
    argv = ["docker", "run", "-d", "--name", container_name(cell.variant, prefix), *PROFILES[cell.profile].docker_args()]
    argv += ["-p", f"{host_port}:{v.port}", *v.docker_args]
    for k, val in v.env.items():
        argv += ["-e", f"{k}={val}"]
    for k, val in v.profile_env.get(cell.profile, {}).items():
        argv += ["-e", f"{k}={val}"]
    return argv + [lock.image_tag(cell.variant)]


def _oha_argv(h: Harness, url: str, seconds: int, concurrency: int, *, json_out: bool) -> list[str]:
    argv = [h.oha, "-z", f"{seconds}s", "-c", str(concurrency), "--no-tui", "-H", HOST_HEADER]
    argv += ["--output-format", "json"] if json_out else ["--output-format", "quiet"]
    return argv + [url]


def wait_healthy(h: Harness, url: str, timeout_s: int) -> None:
    waited = 0
    while h.probe(url) != 200:
        if waited >= timeout_s:
            raise TimeoutError(f"{url} did not return 200 within {timeout_s}s")
        h.sleep(1)
        waited += 1


def run_cell(cell: Cell, run: int, protocol: Protocol, h: Harness, lock: Lock, *, out_dir: Path,
             health_timeout_s: int = 120) -> Path:
    """Start the variant's container, warm up, measure once, save the raw record, remove the container."""
    import json

    variant = get_variant(cell.variant)
    base = f"http://127.0.0.1:{h.host_port}"
    path = get_workload(cell.workload).path_for(cell.variant)
    name = container_name(cell.variant, h.name_prefix)
    h.runner(["docker", "rm", "-f", name])  # a leftover from an interrupted run
    started = h.runner(_docker_run_argv(cell, lock, h.host_port, h.name_prefix))
    if started.returncode:
        raise RuntimeError(f"docker run failed: {started.stderr}")
    try:
        wait_healthy(h, base + variant.health_path, health_timeout_s)
        url = base + path
        warm = h.runner(_oha_argv(h, url, protocol.warmup_s, cell.concurrency, json_out=False))
        if warm.returncode:
            raise RuntimeError(f"oha warm-up failed: {warm.stderr}")
        res = h.runner(_oha_argv(h, url, protocol.measured_s, cell.concurrency, json_out=True))
        if res.returncode:
            raise RuntimeError(f"oha run failed: {res.stderr}")
        provenance = {"sources": lock.sources_meta(), "image": lock.image_tag(cell.variant), **h.provenance}
        record = build_record(cell, run, json.loads(res.stdout), provenance,
                              measured_s=protocol.measured_s, warmup_s=protocol.warmup_s)
        return write_record(out_dir, record)
    finally:
        h.runner(["docker", "rm", "-f", name])
