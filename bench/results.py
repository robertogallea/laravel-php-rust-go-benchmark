"""Turning oha JSON into the numbers the charts and tables use."""

import statistics
from dataclasses import dataclass, fields

# oha reports this when the measured window ends with requests in flight.
END_OF_RUN = "aborted due to deadline"


@dataclass(frozen=True)
class Stats:
    p50_ms: float
    p95_ms: float
    p99_ms: float
    rps: float
    bytes_per_response: float
    responses: int
    non_2xx: int
    errors: int
    aborted: int = 0  # requests still in flight when the measured window ended; expected, not a failure

    @property
    def error_rate(self) -> float:
        total = self.responses + self.errors
        return (self.non_2xx + self.errors) / total if total else 0.0


def _ms(seconds):
    """oha reports null percentiles for a window in which no request completed."""
    return None if seconds is None else seconds * 1000


def parse_oha(doc: dict) -> Stats:
    pct = doc["latencyPercentiles"]
    status = doc.get("statusCodeDistribution", {})
    non_2xx = sum(n for code, n in status.items() if not code.startswith("2"))
    errors = sum(n for msg, n in doc.get("errorDistribution", {}).items() if msg != END_OF_RUN)
    return Stats(
        p50_ms=_ms(pct["p50"]),
        p95_ms=_ms(pct["p95"]),
        p99_ms=_ms(pct["p99"]),
        rps=doc["summary"]["requestsPerSec"],
        bytes_per_response=doc["summary"]["sizePerRequest"],
        responses=sum(status.values()),
        non_2xx=non_2xx,
        errors=errors,
        aborted=doc.get("errorDistribution", {}).get(END_OF_RUN, 0),
    )


def median_stats(runs: list[Stats]) -> Stats:
    if not runs:
        raise ValueError("no runs to take a median of")
    values = {}
    for f in fields(Stats):
        med = statistics.median(getattr(r, f.name) for r in runs)
        values[f.name] = int(med) if f.type is int else med
    return Stats(**values)
