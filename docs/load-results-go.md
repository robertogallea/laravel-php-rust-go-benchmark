# Load results, Go and the Rust anchor

This is the second full-protocol load run: the Go variant, plus Rust again as an anchor against the original run in `docs/load-results.md`.
The protocol is the same: 30 s warm-up, 60 s measured window, profiles `cpu1` and `free`, 1, 10 and 50 connections, 3 runs of every cell, a fresh container for every run, the container on CPUs 6 and 8 and oha on CPUs 0, 1 and 3.
The matrix is 2 variants x 4 workloads x 2 profiles x 3 concurrencies x 3 runs, which is 144 runs and 48 cells.
The records are in `results/full-go/raw/` (summaries in `results/full-go/`), apart from the original 288 in `results/raw/`, which stay the reference for PHP and Rust.
The Go image is built from the Go showcase at `a46a903` (`go.laravel.com` v0.1.1); the Rust image is the same pinned build as before.
The run took 3 hours 40 minutes (11:44 to 15:24 on 2026-12-03, `logs/full-go-run.log`) in one unattended pass, with no failed or retried run.
The machine was shared with desktop applications and a few unrelated containers, as in the original run. Each record stores the load average (1-minute value from 0.1 to 4.7, median 1.9) and the containers running at the time.

## Anchor outcome

Verdict: PASS. All 24 Rust cells are within tolerance: the new median req/s is within 10% of the original median, or within 20% for the 5 cells that were flagged for spread in the original run.
The largest deviations are people free c10 (+5.4%), calculate cpu1 c10 (-4.8%), calculate cpu1 c50 (-4.6%).
The per-cell table is `docs/anchor.md` (machine-readable: `results/anchor.json`).
Because the anchor holds, the published tables keep the original Rust and PHP numbers, and the Go numbers below are comparable with them.

## Headline: 1 CPU, 10 connections

Median of 3 runs. `*` marks a cell whose runs spread by more than 20% of the median in throughput or p99 latency.
Memory is anonymous memory, mean over the window.

| workload | variant | p50 ms | p99 ms | req/s | mean anon MiB |
|---|---|---|---|---|---|
| home | go | 1.1 | 56.7 | 3,048.2 | 25 |
| home | rust (anchor re-run) | 2.4 | 3.0 | 4,541.2 | 16 |
| calculate | go | 1.5 | 58.5 | 2,246.3 | 26 |
| calculate | rust (anchor re-run) | 3.5 | 4.2 | 3,123.1 | 16 |
| decode | go | 1.5 | 59.4 | 2,214.8 | 26 |
| decode | rust (anchor re-run) | 2.9 | 3.5 | 3,715.6 | 16 |
| people | go | 1.3 | 55.1 | 2,852.8 | 23 |
| people | rust (anchor re-run) | 2.3 | 12.5 | 4,101.9 | 20 |

## Headline: 0.1 CPU, 10 connections

| workload | variant | p50 ms | p99 ms | req/s | mean anon MiB |
|---|---|---|---|---|---|
| home | go | 2.1 | 402 | 180.5 | 22 |
| home | rust (anchor re-run) | 2.6 | 95.8 | 346.6 | 16 |
| calculate | go | 94.4 | 403 | 128.6* | 22 |
| calculate | rust (anchor re-run) | 4.6 | 97.4 | 236.8 | 16 |
| decode | go | 94.5 | 499 | 128.1 | 22 |
| decode | rust (anchor re-run) | 3.4 | 96.6 | 285.5 | 16 |
| people | go | 19.4 | 301 | 163.3 | 21 |
| people | rust (anchor re-run) | 3.4 | 98.3 | 269.6 | 20 |

## Errors and stalls

The 144 runs recorded 14,154,532 responses.
None was a non-2xx response, none was a connection error and no run stalled.
The `aborted` column counts requests still in flight when the window closed, which is expected.

## Spread and flags

3 of the 24 Go cells are flagged (calculate free c10, calculate free c50, people cpu1 c1) and 4 of the 24 Rust cells (calculate cpu1 c1, decode cpu1 c1, decode free c50, home cpu1 c1).

## All cells

#### calculate, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 2,174.1 | 0.4 | 0.8 | 1.6 | 18 / 20 | 0 | 0 | 3 | 1,950.7-2,236.7 | 1.5-1.8 |
| 1 | rust | 2,753.7* | 0.4 | 0.4 | 0.6 | 16 / 16 | 0 | 0 | 3 | 2,588.6-2,826.9 | 0.5-0.6 |
| 10 | go | 2,246.3 | 1.5 | 14.2 | 58.5 | 26 / 28 | 0 | 0 | 30 | 2,091.5-2,350.3 | 57.3-59.2 |
| 10 | rust | 3,123.1 | 3.5 | 3.9 | 4.2 | 16 / 16 | 0 | 0 | 30 | 2,989.2-3,216.7 | 4.1-4.5 |
| 50 | go | 2,217.2 | 5.9 | 102 | 201 | 30 / 34 | 0 | 0 | 149 | 2,023.2-2,313.0 | 198-213 |
| 50 | rust | 3,145.3 | 12.3 | 28.2 | 30.1 | 17 / 17 | 0 | 0 | 150 | 2,954.8-3,213.1 | 30.0-32.3 |

#### calculate, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 130.1 | 0.6 | 90.8 | 93.9 | 18 / 20 | 0 | 0 | 3 | 128.4-144.7 | 93.9-94.2 |
| 1 | rust | 226.0 | 0.4 | 1.8 | 89.0 | 16 / 16 | 0 | 0 | 3 | 224.4-232.7 | 88.7-90.0 |
| 10 | go | 128.6* | 94.4 | 298 | 403 | 22 / 28 | 0 | 0 | 30 | 125.3-136.3 | 403-496 |
| 10 | rust | 236.8 | 4.6 | 96.8 | 97.4 | 16 / 16 | 0 | 0 | 30 | 236.1-244.4 | 97.2-97.6 |
| 50 | go | 123.2* | 199 | 1,700 | 2,702 | 27 / 33 | 0 | 0 | 150 | 123.1-131.9 | 2,601-3,899 |
| 50 | rust | 240.5 | 197 | 399 | 400 | 17 / 17 | 0 | 0 | 150 | 238.8-243.7 | 400-402 |

#### decode, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 2,125.4 | 0.4 | 0.8 | 1.8 | 18 / 19 | 0 | 0 | 3 | 1,911.1-2,168.9 | 1.7-2.0 |
| 1 | rust | 3,231.6* | 0.3 | 0.3 | 0.5 | 16 / 16 | 0 | 0 | 3 | 2,881.7-3,290.2 | 0.4-0.6 |
| 10 | go | 2,214.8 | 1.5 | 15.6 | 59.4 | 26 / 28 | 0 | 0 | 30 | 2,062.7-2,309.0 | 58.7-60.3 |
| 10 | rust | 3,715.6 | 2.9 | 3.3 | 3.5 | 16 / 16 | 0 | 0 | 30 | 3,541.7-3,805.9 | 3.5-3.8 |
| 50 | go | 2,143.9 | 5.4 | 110 | 223 | 31 / 37 | 0 | 0 | 150 | 2,018.6-2,257.8 | 210-233 |
| 50 | rust | 3,681.6 | 13.8 | 15.6 | 17.0 | 17 / 17 | 0 | 0 | 150 | 3,501.8-3,807.2 | 15.7-17.1 |

#### decode, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 126.5 | 0.6 | 90.6 | 93.7 | 18 / 21 | 0 | 0 | 3 | 126.4-128.2 | 93.7-94.1 |
| 1 | rust | 269.8 | 0.3 | 1.4 | 88.7 | 16 / 16 | 0 | 0 | 3 | 269.3-272.0 | 88.7-88.9 |
| 10 | go | 128.1 | 94.5 | 300 | 499 | 22 / 28 | 0 | 0 | 29 | 123.6-138.7 | 498-502 |
| 10 | rust | 285.5 | 3.4 | 96.0 | 96.6 | 16 / 16 | 0 | 0 | 30 | 274.8-293.6 | 96.6-96.9 |
| 50 | go | 127.9 | 196 | 1,897 | 3,003 | 30 / 37 | 0 | 0 | 150 | 116.8-138.6 | 2,798-3,300 |
| 50 | rust | 282.1* | 198 | 201 | 206 | 17 / 17 | 0 | 0 | 150 | 278.5-292.8 | 201-292 |

#### home, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 2,920.4 | 0.3 | 0.5 | 1.5 | 18 / 19 | 0 | 0 | 3 | 2,625.6-3,056.6 | 1.5-1.7 |
| 1 | rust | 3,873.5* | 0.2 | 0.3 | 0.5 | 16 / 16 | 0 | 0 | 3 | 3,575.2-3,989.4 | 0.3-0.5 |
| 10 | go | 3,048.2 | 1.1 | 9.1 | 56.7 | 25 / 27 | 0 | 0 | 30 | 2,815.9-3,174.8 | 55.3-57.4 |
| 10 | rust | 4,541.2 | 2.4 | 2.7 | 3.0 | 16 / 16 | 0 | 0 | 30 | 4,262.5-4,625.0 | 2.9-3.5 |
| 50 | go | 3,070.7 | 3.7 | 78.3 | 225 | 30 / 34 | 0 | 0 | 150 | 2,729.4-3,119.7 | 211-252 |
| 50 | rust | 4,499.4 | 11.3 | 12.6 | 13.5 | 17 / 17 | 0 | 0 | 150 | 4,301.0-4,636.4 | 13.0-14.4 |

#### home, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 173.8 | 0.5 | 88.8 | 92.9 | 18 / 19 | 0 | 0 | 3 | 171.1-182.0 | 92.8-93.1 |
| 1 | rust | 316.2 | 0.3 | 1.1 | 88.4 | 16 / 16 | 0 | 0 | 3 | 315.0-329.1 | 87.8-88.8 |
| 10 | go | 180.5 | 2.1 | 200 | 402 | 22 / 29 | 0 | 0 | 29 | 170.4-187.3 | 401-405 |
| 10 | rust | 346.6 | 2.6 | 95.0 | 95.8 | 16 / 16 | 0 | 0 | 30 | 343.7-348.5 | 95.4-96.2 |
| 50 | go | 172.3 | 103 | 1,301 | 2,603 | 27 / 35 | 0 | 0 | 150 | 158.4-175.7 | 2,398-2,798 |
| 50 | rust | 343.0 | 107 | 197 | 198 | 17 / 17 | 0 | 0 | 149 | 342.6-353.5 | 198-199 |

#### people, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 2,730.3* | 0.3 | 0.5 | 1.2 | 19 / 19 | 0 | 0 | 3 | 2,434.7-2,778.7 | 1.1-1.5 |
| 1 | rust | 3,496.7 | 0.3 | 0.3 | 0.5 | 17 / 17 | 0 | 0 | 3 | 3,115.7-3,558.5 | 0.4-0.5 |
| 10 | go | 2,852.8 | 1.3 | 7.4 | 55.1 | 23 / 25 | 0 | 0 | 30 | 2,625.3-2,950.6 | 54.1-55.6 |
| 10 | rust | 4,101.9 | 2.3 | 3.1 | 12.5 | 20 / 20 | 0 | 0 | 30 | 3,888.1-4,276.6 | 12.1-12.9 |
| 50 | go | 2,840.3 | 8.7 | 65.8 | 73.6 | 27 / 29 | 0 | 0 | 150 | 2,528.1-2,907.5 | 72.2-78.5 |
| 50 | rust | 3,955.3 | 11.6 | 21.3 | 23.6 | 23 / 23 | 0 | 0 | 150 | 3,599.4-4,002.1 | 23.1-25.6 |

#### people, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | go | 167.8 | 0.5 | 89.5 | 92.6 | 18 / 20 | 0 | 0 | 2 | 158.7-171.0 | 92.5-92.6 |
| 1 | rust | 253.9 | 0.3 | 1.8 | 89.3 | 17 / 17 | 0 | 0 | 3 | 253.3-256.5 | 89.3-89.4 |
| 10 | go | 163.3 | 19.4 | 199 | 301 | 21 / 24 | 0 | 0 | 30 | 162.6-173.1 | 299-302 |
| 10 | rust | 269.6 | 3.4 | 97.1 | 98.3 | 20 / 20 | 0 | 0 | 30 | 264.0-270.5 | 98.3-98.6 |
| 50 | go | 153.9 | 202 | 800 | 2,094 | 26 / 31 | 0 | 0 | 150 | 151.2-164.1 | 1,800-2,095 |
| 50 | rust | 248.9 | 200 | 296 | 298 | 23 / 23 | 0 | 0 | 150 | 245.1-252.6 | 298-299 |

`*` marks a cell whose three runs spread by more than 20% of the median in throughput or p99 latency (max minus min, divided by the median).
