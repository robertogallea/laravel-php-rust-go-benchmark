"""Workloads, defined once with fixed inputs, shared by the parity check and load runs.

A workload maps each variant to the request it sends. Today both apps share a
request for `/`, decode and `/people`. Calculate is a POST in the Rust app
(`/calculate`, CSRF) and a Livewire call in the PHP app, so it has no plain GET
yet; ticket 03 decides its shape.
"""

from dataclasses import dataclass
from urllib.parse import urlencode

# Fixed inputs. The person is the first row the demo seeders create.
PERSON = {
    "first_name": "Mario",
    "last_name": "Rossi",
    "birth_date": "1985-04-12",
    "gender": "M",
    "birth_place_code": "F205",
}
DECODE_CODE = "RSSMRA85D12F205Z"


@dataclass(frozen=True)
class Workload:
    name: str
    path: str | None = None  # shared by every variant when set
    per_variant: dict | None = None  # variant -> path, for workloads that differ

    @property
    def ready(self) -> bool:
        return self.path is not None or bool(self.per_variant)

    def path_for(self, variant: str) -> str:
        if self.per_variant and variant in self.per_variant:
            return self.per_variant[variant]
        if self.path is not None:
            return self.path
        raise NotImplementedError(f"workload {self.name!r} has no request for variant {variant!r} yet")


WORKLOADS = {
    "home": Workload("home", path="/"),
    "decode": Workload("decode", path="/?" + urlencode({"mode": "decode", "cf": DECODE_CODE})),
    "people": Workload("people", path="/people"),
    "calculate": Workload("calculate"),
}


def get_workload(name: str) -> Workload:
    try:
        return WORKLOADS[name]
    except KeyError:
        raise KeyError(f"unknown workload {name!r}; choose from {sorted(WORKLOADS)}") from None


def ready_workloads() -> list[str]:
    return [n for n, w in WORKLOADS.items() if w.ready]
