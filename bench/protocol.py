"""The run protocol: durations, CPU profiles, concurrency levels, repeats."""

from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Protocol:
    name: str = "full"
    warmup_s: int = 30
    measured_s: int = 60
    concurrencies: tuple[int, ...] = (1, 10, 50)
    runs: int = 3


PROTOCOL = Protocol()
# The compressed protocol for a first draft: one warm container per (variant, workload, profile) group, one
# 10 s warm-up, 15 s windows. Its records carry protocol "quick" and are never mixed with full ones.
QUICK = Protocol(name="quick", warmup_s=10, measured_s=15, concurrencies=(1, 10, 50), runs=3)


@dataclass(frozen=True)
class CpuProfile:
    name: str
    cpus: str
    memory: str | None = None

    def docker_args(self) -> list[str]:
        args = [f"--cpus={self.cpus}"]
        if self.memory:
            args.append(f"--memory={self.memory}")
        return args


PROFILES = {
    "free": CpuProfile("free", "0.1", "512m"),
    "cpu1": CpuProfile("cpu1", "1"),
}


@dataclass(frozen=True)
class Cell:
    """One point of the matrix; its runs are repeated `Protocol.runs` times."""

    variant: str
    workload: str
    profile: str
    concurrency: int


def matrix(variants=None, workloads=None, profiles=None, concurrencies=None):
    from .variants import VARIANTS
    from .workloads import ready_workloads

    variants = list(variants if variants is not None else VARIANTS)
    workloads = list(workloads if workloads is not None else ready_workloads())
    profiles = list(profiles if profiles is not None else PROFILES)
    concurrencies = list(concurrencies if concurrencies is not None else PROTOCOL.concurrencies)
    for v, w, p, c in product(variants, workloads, profiles, concurrencies):
        yield Cell(v, w, p, c)
