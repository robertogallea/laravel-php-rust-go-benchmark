"""Memory and CPU sampling of one container from its cgroup while a load run is in flight."""

import statistics
import threading
from pathlib import Path


def _stat_value(text: str, key: str) -> int:
    for line in text.splitlines():
        k, _, v = line.partition(" ")
        if k == key:
            return int(v)
    return 0


def parse_cgroup_sample(memory_current: str, memory_stat: str, cpu_stat: str) -> dict:
    return {"current": int(memory_current.strip()), "anon": _stat_value(memory_stat, "anon"),
            "inactive_file": _stat_value(memory_stat, "inactive_file"),
            "cpu_usec": _stat_value(cpu_stat, "usage_usec"), "nr_throttled": _stat_value(cpu_stat, "nr_throttled"),
            "nr_periods": _stat_value(cpu_stat, "nr_periods"), "throttled_usec": _stat_value(cpu_stat, "throttled_usec")}


def cgroup_reader(container_id: str, root: str = "/sys/fs/cgroup/system.slice"):
    """A callable that reads one sample from the container's cgroup (systemd driver, cgroup v2)."""
    base = Path(root) / f"docker-{container_id}.scope"

    def read() -> dict:
        return parse_cgroup_sample((base / "memory.current").read_text(), (base / "memory.stat").read_text(),
                                   (base / "cpu.stat").read_text())

    return read


def summarize_samples(samples: list[dict]) -> dict:
    """Peak and mean of anonymous memory and of what `docker stats` reports (current minus inactive file
    cache), plus the CPU seconds and the CFS counters (periods elapsed, periods throttled, microseconds throttled)
    between the first and last sample, that is over the measured window."""
    anon = [s["anon"] for s in samples]
    usage = [s["current"] - s["inactive_file"] for s in samples]
    return {"samples": len(samples),
            "anon_peak_bytes": max(anon), "anon_mean_bytes": statistics.mean(anon),
            "usage_peak_bytes": max(usage), "usage_mean_bytes": statistics.mean(usage),
            "cpu_seconds": (samples[-1]["cpu_usec"] - samples[0]["cpu_usec"]) / 1e6,
            "throttled_periods": samples[-1]["nr_throttled"] - samples[0]["nr_throttled"],
            "periods": samples[-1]["nr_periods"] - samples[0]["nr_periods"],
            "throttled_usec": samples[-1]["throttled_usec"] - samples[0]["throttled_usec"]}


class MemorySampler:
    def __init__(self, read, interval_s: float = 1.0):
        self.read, self.interval_s = read, interval_s
        self.samples: list[dict] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def _take(self):
        try:
            self.samples.append(self.read())
        except Exception:  # a missed sample is not worth losing the run for
            pass

    def _loop(self):
        while True:
            self._take()
            if self._stop.wait(self.interval_s):
                return

    def start(self):
        self._thread.start()

    def stop(self) -> dict:
        self._stop.set()
        self._thread.join()
        self._take()
        if not self.samples:
            raise RuntimeError("no memory sample could be read")
        return summarize_samples(self.samples)
