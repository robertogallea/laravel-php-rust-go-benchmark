# Go with GOMAXPROCS=1, a diagnostic

This is a diagnostic that explains a measurement. It proposes no tuning and sits outside the matrix. The post's tables keep the default Go row.

It explains Go's tail latency under `--cpus=1`: at 10 connections default Go had a p99 near 56 ms on every workload, while its p50 was the lowest of all variants. The diagnostic variant `go-gomaxprocs1` is the same pinned Go image (`bench/go:a46a903`, no build of its own) started with `GOMAXPROCS=1`. It is declared in `bench/variants.py` under `DIAGNOSTIC_VARIANTS`, so the default matrix, the quick groups and the figures never include it, and it is labelled "Go (diagnostic, GOMAXPROCS=1)".

## Run

`bench run --variants go-gomaxprocs1 --concurrencies 10 --cpuset 6,8 --oha-cpuset 0,1,3 --out results/diag-gomaxprocs1/raw`: 4 workloads, both profiles, c10, 3 runs, the full protocol (30 s warm-up, 60 s window), same pinning as ticket 06. That is 24 records in `results/diag-gomaxprocs1/raw/`.

In the same session, `bench run --variants go rust --concurrencies 10 --runs 1 ...` took one run of default Go and of Rust at the same 8 cells, into `results/diag-gomaxprocs1/counters/`. Those 16 records are counter captures only. They are single runs and do not replace the ticket 06 medians, which are the ones in the table below. The whole session took 1 h 1 min (15:59 to 17:00 on 2026-12-03, `logs/diag-gomaxprocs1-run.log`), with no failed or retried run and no non-2xx response. The machine had only desktop apps running besides the benchmark.

## Throttling counters

Every record now carries the cgroup's CFS counters as a delta over the measured window, in its `memory` block: `periods` (`nr_periods`), `throttled_periods` (`nr_throttled`) and `throttled_usec`. The sampler reads the container's `cpu.stat` when the window opens and when it closes, so warm-up is excluded. `throttled_usec` sums the time of all threads of the cgroup, so it can exceed the 60 s of the window. Records from ticket 06 and before carry only `throttled_periods` (the other two keys are absent).

## GOMAXPROCS the runtime picks

Measured. The app exposes no such value and sets no `GOMAXPROCS`, and neither does the image's environment. So a 10-line Go program (`runtime.Version()`, `runtime.NumCPU()`, `runtime.GOMAXPROCS(0)`) was built with the host's Go 1.27.1, the same release as the showcase's builder (`golang:1.27.1-bookworm`), with `CGO_ENABLED=0`. It ran in `debian:bookworm-slim`, the image's runtime base, with the harness's exact cgroup settings:

| Container settings | NumCPU | GOMAXPROCS |
|---|---|---|
| `--cpus=1 --cpuset-cpus=6,8` (cpu1) | 2 | 2 |
| `--cpus=0.1 --memory=512m --cpuset-cpus=6,8` (free) | 2 | 2 |
| `--cpuset-cpus=6,8` only | 2 | 2 |
| `--cpus=1 --cpuset-cpus=6,8 -e GOMAXPROCS=1` | 2 | 1 |

The source agrees (`src/runtime/cgroup_linux.go` in Go 1.27.1): the default is lowered to the cgroup CPU limit (quota over period, fraction rounded up), and "a limit less than 2 is rounded up to 2". The cpuset sets NumCPU to 2. So on cpu1 the quota is 1 CPU (`cpu.max` is `100000 100000`) and the Go runtime still runs two Ps, one per pinned core. On free the 0.1 CPU limit also leaves GOMAXPROCS at 2.

## Results at 10 connections

p50 and p99 in ms, req/s, medians of 3 runs (default Go and Rust from the ticket 06 records in `results/full-go/raw/`, GOMAXPROCS=1 from `results/diag-gomaxprocs1/raw/`). The throttled columns read "throttled periods / periods (throttled ms)": the GOMAXPROCS=1 column is the median of its 3 runs, the Go and Rust columns come from the single-run counter captures.

| Workload | Profile | Go p50 | Go p99 | Go req/s | GOMAXPROCS=1 p50 | GOMAXPROCS=1 p99 | GOMAXPROCS=1 req/s | Rust p50 | Rust p99 | Rust req/s | Go throttled | GOMAXPROCS=1 throttled | Rust throttled |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home | cpu1 | 1.1 | 56.7 | 3,048.2 | 2.3 | 6.3 | 3,379.3 | 2.4 | 3.0 | 4,541.2 | 601 / 601 (48,145 ms) | 81 / 601 (66 ms) | 5 / 601 (5 ms) |
| calculate | cpu1 | 1.5 | 58.5 | 2,246.3 | 3.2 | 8.5 | 2,442.4 | 3.5 | 4.2 | 3,123.1 | 600 / 600 (51,513 ms) | 92 / 601 (63 ms) | 4 / 601 (2 ms) |
| decode | cpu1 | 1.5 | 59.4 | 2,214.8 | 3.4 | 7.4 | 2,428.8 | 2.9 | 3.5 | 3,715.6 | 601 / 601 (51,735 ms) | 97 / 601 (62 ms) | 1 / 600 (1 ms) |
| people | cpu1 | 1.3 | 55.1 | 2,852.8 | 2.8 | 7.7 | 3,087.7 | 2.3 | 12.5 | 4,101.9 | 600 / 600 (54,927 ms) | 115 / 600 (55 ms) | 598 / 601 (6,176 ms) |
| home | free | 2.1 | 402.4 | 180.5 | 1.8 | 697.1 | 251.7 | 2.6 | 95.8 | 346.6 | 601 / 601 (104,817 ms) | 601 / 601 (56,344 ms) | 601 / 601 (54,045 ms) |
| calculate | free | 94.4 | 403.3 | 128.6 | 2.5 | 798.8 | 190.1 | 4.6 | 97.4 | 236.8 | 600 / 600 (103,844 ms) | 600 / 600 (56,505 ms) | 600 / 600 (53,971 ms) |
| decode | free | 94.5 | 499.1 | 128.1 | 2.5 | 896.4 | 182.4 | 3.4 | 96.6 | 285.5 | 601 / 601 (103,688 ms) | 601 / 601 (56,284 ms) | 601 / 601 (54,065 ms) |
| people | free | 19.4 | 301.0 | 163.3 | 3.2 | 298.3 | 232.7 | 3.4 | 98.3 | 269.6 | 601 / 601 (109,702 ms) | 601 / 601 (56,158 ms) | 600 / 600 (60,015 ms) |

## Cause

On cpu1 the container has a quota of 100 ms of CPU per 100 ms period and the Go runtime runs on both pinned cores. Under 10 connections its two Ps burn the quota in roughly the first half of each period, and the cgroup freezes the whole container for the rest: default Go was throttled in every one of the 600 periods of the window, about 80 ms per period. A request that lands in the frozen part waits for the next period, which gives the p99 of 55 to 59 ms, while the requests served in the live part are fast, which gives the best p50 of the three. With `GOMAXPROCS=1` the runtime cannot use more than one core, stays near the quota and was throttled in 81 to 115 of 600 periods for under 1 ms each: p99 falls to 6 to 9 ms (about 7 to 9 times lower), req/s rises 8 to 11 percent, and p50 rises to 2.3 to 3.4 ms, near Rust's. Rust was throttled in 1 to 5 periods on three workloads and keeps a p99 of 3 to 4 ms. On `people` Rust was throttled in 598 of 601 periods, but with 6 s in total (10 ms per period), so its p99 is 12.5 ms.

On the free profile (0.1 CPU, a 10 ms quota per period) every variant is throttled in every period by design, and `GOMAXPROCS=1` does not fix the tail: p99 is higher than default Go on three of four workloads (697 to 896 ms against 402 to 499 ms) while p50 drops to 1.8 to 3.2 ms and req/s rises 39 to 48 percent. This was not investigated further, so the post should not claim a cause for the free-profile tail beyond the quota.

## Reproduce

```
.venv/bin/pytest -q
bench run --variants go-gomaxprocs1 --concurrencies 10 --cpuset 6,8 --oha-cpuset 0,1,3 --out results/diag-gomaxprocs1/raw
bench run --variants go rust --concurrencies 10 --runs 1 --cpuset 6,8 --oha-cpuset 0,1,3 --out results/diag-gomaxprocs1/counters
```
