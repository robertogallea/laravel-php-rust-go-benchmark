"""What machine the numbers came from, and what else was running while they were taken."""

import re
from pathlib import Path


def parse_lscpu(text: str) -> dict:
    fields = dict(line.split(":", 1) for line in text.splitlines() if ":" in line)
    fields = {k.strip(): v.strip() for k, v in fields.items()}
    return {"model": fields["Model name"], "cores": int(fields["Core(s) per socket"]) * int(fields["Socket(s)"]),
            "sockets": int(fields["Socket(s)"])}


def parse_meminfo(text: str) -> int:
    return int(re.search(r"^MemTotal:\s+(\d+) kB", text, re.M)[1]) * 1024


def _out(runner, argv) -> str:
    res = runner(argv)
    return res.stdout.strip() if not res.returncode else "unknown"


def _read_file(path: str) -> str:
    return Path(path).read_text()


def collect_machine(runner, read=_read_file, logical_cpus: int | None = None) -> dict:
    import os

    cpu = parse_lscpu(_out(runner, ["env", "LC_ALL=C", "lscpu"]))
    cpu["threads"] = logical_cpus or os.cpu_count()
    os_name = re.search(r'^PRETTY_NAME="?(.*?)"?$', read("/etc/os-release"), re.M)[1]
    return {"cpu": cpu, "memory_bytes": parse_meminfo(read("/proc/meminfo")), "os": os_name,
            "kernel": _out(runner, ["uname", "-r"]),
            "docker": _out(runner, ["docker", "version", "--format", "{{.Server.Version}}"]),
            "buildx": _out(runner, ["docker", "buildx", "version"]),
            "oha": _out(runner, ["oha", "--version"]),
            "storage_driver": _out(runner, ["docker", "info", "--format", "{{.Driver}}"])}


def conditions(runner, read=_read_file, logical_cpus: int | None = None) -> dict:
    """Snapshot taken at the time of a measurement: logical CPUs, load average, containers then running."""
    import os

    load = [float(x) for x in read("/proc/loadavg").split()[:3]]
    ps = _out(runner, ["docker", "ps", "--format", "{{.Names}}\t{{.Image}}"])
    containers = sorted(line.replace("\t", " ") for line in ps.splitlines() if line) if ps != "unknown" else None
    return {"nproc": logical_cpus or os.cpu_count(), "loadavg": load, "containers": containers}
