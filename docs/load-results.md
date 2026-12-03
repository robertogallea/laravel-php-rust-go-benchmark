# Load results, full protocol

These are the numbers the post uses.
They come from the full protocol: 30 s warm-up, 60 s measured window, a fresh container for every run, 3 runs of every cell.
The matrix is 4 variants x 4 workloads x 2 CPU profiles x 3 concurrencies x 3 runs, which is 288 runs and 96 cells.
The Go variant and the Rust anchor re-run are in `docs/load-results-go.md`.
The quick-protocol numbers it replaces are in `docs/load-results-quick.md`; the two sets of records live apart (`results/raw/` and `results/quick/raw/`).

## Protocol

Each run starts a fresh container from the pinned image, replays the calculate request 50 times, warms up for 30 s at the run's concurrency and then measures for 60 s.
Profile `cpu1` gives the container 1 CPU (`--cpus=1`).
Profile `free` gives it 0.1 CPU and 512 MB (`--cpus=0.1 --memory=512m`).
The container is pinned to CPUs 6 and 8, oha to CPUs 0, 1 and 3, so they never share a core.
Every request sends `Host: localhost` and `Accept-Encoding: identity`.
Memory is read from the container's cgroup once a second during the measured window.
The run was done in two parts: 58 records on the first day and the remaining 230 in one unattended resume of about 6 hours 8 minutes (15:55 to 22:03, `logs/full-run3.log`).
The machine ran unrelated containers throughout; each record stores the load average and the containers running at the time.
`bench summarize` turns the 288 records into `results/load-summary.csv`, `results/load-summary.json` and `results/load-tables.md`.

## Headline: 1 CPU, 10 connections

Median of 3 runs. `*` marks a cell whose runs spread by more than 20% of the median.
Memory is anonymous memory (the closest figure to resident set size), mean over the window.

| workload | variant | p50 ms | p99 ms | req/s | mean anon MiB |
|---|---|---|---|---|---|
| home | rust | 2.4 | 2.9 | 4,531 | 16 |
| home | php-fpm-deployed | 99.3 | 443.8 | 80.1* | 24 |
| home | php-fpm-tuned | 96.6 | 199.5 | 107.5 | 20 |
| home | php-octane-frankenphp | 69.6 | 147.4 | 128.0 | 64 |
| calculate | rust | 3.3 | 4.0 | 3,281 | 16 |
| calculate | php-fpm-deployed | 92.5 | 508.3 | 82.6 | 23 |
| calculate | php-fpm-tuned | 90.3 | 105.9 | 120.9* | 19 |
| calculate | php-octane-frankenphp | 76.0 | 91.2 | 130.6 | 62 |
| decode | rust | 2.8 | 3.4 | 3,848 | 16 |
| decode | php-fpm-deployed | 106.4 | 494.9 | 75.3 | 24 |
| decode | php-fpm-tuned | 102.0 | 201.8 | 96.2 | 20 |
| decode | php-octane-frankenphp | 84.8 | 144.8 | 109.1 | 64 |
| people | rust | 2.2 | 12.2 | 4,234 | 20 |
| people | php-fpm-deployed | 73.0 | 430.3 | 108.2 | 24 |
| people | php-fpm-tuned | 84.3 | 201.7 | 134.3 | 20 |
| people | php-octane-frankenphp | 44.8 | 163.2 | 177.1 | 66 |

## Headline: 0.1 CPU, 10 connections

Median of 3 runs. `*` marks a cell whose runs spread by more than 20% of the median.
Memory is anonymous memory (the closest figure to resident set size), mean over the window.

| workload | variant | p50 ms | p99 ms | req/s | mean anon MiB |
|---|---|---|---|---|---|
| home | rust | 2.6 | 96.5 | 336.3 | 16 |
| home | php-fpm-deployed | 2,194 | 3,473 | 4.7* | 24 |
| home | php-fpm-tuned | 1,202 | 1,796 | 8.3 | 11 |
| home | php-octane-frankenphp | 3,098 | 3,806 | 3.4 | 75 |
| calculate | rust | 4.5 | 97.3 | 242.6 | 16 |
| calculate | php-fpm-deployed | 2,097 | 3,503 | 4.9 | 22 |
| calculate | php-fpm-tuned | 1,204 | 1,959 | 8.1 | 11 |
| calculate | php-octane-frankenphp | 2,797 | 4,766 | 3.6 | 75 |
| decode | rust | 3.3 | 96.4 | 288.9 | 16 |
| decode | php-fpm-deployed | 2,398 | 4,294 | 4.2 | 25 |
| decode | php-fpm-tuned | 1,494 | 2,097 | 6.9 | 11 |
| decode | php-octane-frankenphp | 3,198 | 3,899 | 3.2* | 75 |
| people | rust | 3.6 | 98.9 | 255.9 | 20 |
| people | php-fpm-deployed | 1,799 | 2,859 | 5.5* | 24 |
| people | php-fpm-tuned | 1,092 | 1,405 | 9.5* | 11 |
| people | php-octane-frankenphp | 1,299 | 2,106 | 8.7* | 74 |

## Errors and stalls

The 288 runs recorded 9,318,642 responses.
None was a non-2xx response and none was a connection error.
No run stalled: the one window in the quick protocol that answered nothing (php-fpm-deployed, home, 1 connection) did not repeat on a fresh container.
The `aborted` column counts requests still in flight when the measured window closed, which is one per connection and expected.
The single exception is rust, people, cpu1, 10 connections, where 29 of 30 were in flight at the end.

## Spread and flags

A cell is flagged when the difference between its fastest and slowest run exceeds 20% of the median, in throughput or in p99 latency.
26 of the 96 cells are flagged: 10 for php-octane-frankenphp, 8 for php-fpm-deployed, 5 for rust and 3 for php-fpm-tuned.
14 flagged cells are at 1 CPU and 12 at 0.1 CPU.
Many flags come from p99 latency in cells where the tail is a fraction of a millisecond to a few tens of milliseconds, so a small absolute swing is a large fraction of the median.
Four of the five rust flags are of that kind, with throughput spread of 5% or less.
The fifth is people at 1 CPU and 1 connection, where one run reached only 1,955 req/s against a median of 3,427 and a best of 3,562.
Medians and ranges for every cell are in the tables below, so a reader can judge each flag.

## What the numbers say

Rust serves each workload 23 to 43 times faster than tuned FPM at 1 CPU, and 25 to 42 times faster at 0.1 CPU (throughput, any concurrency).
On the home page at 10 connections that is 42 times at 1 CPU and 41 times at 0.1 CPU.
At 1 CPU Octane delivers 1.07 to 1.32 times the throughput of tuned FPM, depending on the workload, with a lower p50 at 10 and 50 connections.
At 0.1 CPU Octane delivers 0.39 to 0.97 times the throughput of tuned FPM; its worst case is the home page at 1 connection and its best is people at 50.
Tuned FPM delivers 1.2 to 1.5 times the throughput of the deployed configuration at 1 CPU and 10 or 50 connections, and 1.6 to 2.0 times at 1 connection.
At 0.1 CPU the factor is 1.3 to 1.8.
At 0.1 CPU Rust keeps a p50 of 2.6 to 4.5 ms at 10 connections, and p99 sits near 96 to 99 ms, the length of the CPU quota period.
At 50 connections and 0.1 CPU the PHP variants queue: p50 is 5 to 18 seconds and p99 is 8 to 26 seconds, while Rust's p50 is 107 to 201 ms.
Memory under load is 16 to 23 MiB for Rust, 14 to 25 MiB for the deployed FPM variant, 11 to 21 MiB for the tuned one and 61 to 82 MiB for Octane.
The tuned FPM variant uses 11 to 12 MiB at 0.1 CPU and 19 to 21 MiB at 1 CPU.

## Against the quick protocol

These conclusions held:

- Rust is about 40 times faster than tuned FPM on the home page at 10 connections, at both CPU profiles.
- Octane beats tuned FPM at 1 CPU and loses to it at 0.1 CPU. The 1 CPU gain is 7% to 32% here (all workloads and concurrencies) and was 8% to 29% in the quick run (10 connections).
- Tuned FPM beats deployed FPM by roughly 1.2 to 1.5 times at 1 CPU and 10 connections (1.3 to 1.6 in the quick run).
- Memory by variant: Rust 16 to 23 MiB, Octane around 65 MiB at 1 CPU, tuned FPM 11 MiB at 0.1 CPU.
- No errors and no non-2xx responses anywhere.
- At 0.1 CPU Rust p99 sits near the 100 ms quota period.

These moved:

- The stalled window did not reappear on fresh containers.
- The 10-connection, 1 CPU PHP cells shifted between the two protocols. The deployed FPM home page went from 67 to 80 req/s and its p99 from 874 ms to 444 ms, while the tuned FPM and Octane home pages stayed within 3% of their quick medians.
- The quick run flagged most PHP cells at 1 CPU. The full run flags 26 of 96 cells across all variants, and most of them are tail-latency flags.
- The quick run measured 0.1 CPU only at 10 connections. The full run adds 1 and 50 connections and shows the PHP variants queueing for many seconds at 50.
- The throughput gap between tuned and deployed FPM at 1 connection and 1 CPU is 1.6 to 2.0 times, which the 10-connection comparison does not show.

## All cells

### calculate, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 60.3* | 15.1 | 19.8 | 65.7 | 14 / 14 | 0 | 0 | 3 | 57.2-67.9 | 17.9-66.8 |
| 1 | php-fpm-tuned | 122.9* | 8.0 | 9.6 | 10.9 | 19 / 19 | 0 | 0 | 3 | 111.3-124.2 | 10.6-12.9 |
| 1 | php-octane-frankenphp | 133.2* | 7.4 | 8.7 | 10.8 | 61 / 61 | 0 | 0 | 3 | 119.7-133.5 | 10.5-13.2 |
| 1 | rust | 2,859.0* | 0.3 | 0.4 | 0.5 | 16 / 16 | 0 | 0 | 3 | 2,722.5-2,877.4 | 0.5-0.7 |
| 10 | php-fpm-deployed | 82.6 | 92.5 | 259 | 508 | 23 / 23 | 0 | 0 | 30 | 75.7-88.6 | 478-571 |
| 10 | php-fpm-tuned | 120.9* | 90.3 | 100 | 106 | 19 / 19 | 0 | 0 | 30 | 108.1-121.5 | 105-160 |
| 10 | php-octane-frankenphp | 130.6 | 76.0 | 85.2 | 91.2 | 62 / 62 | 0 | 0 | 30 | 119.7-131.5 | 91.1-108 |
| 10 | rust | 3,280.6 | 3.3 | 3.7 | 4.0 | 16 / 16 | 0 | 0 | 30 | 3,076.1-3,281.4 | 3.9-4.5 |
| 50 | php-fpm-deployed | 88.3 | 513 | 765 | 1,796 | 23 / 23 | 0 | 0 | 150 | 78.5-88.8 | 1,564-1,828 |
| 50 | php-fpm-tuned | 120.7 | 406 | 474 | 494 | 20 / 20 | 0 | 0 | 150 | 110.7-121.3 | 491-564 |
| 50 | php-octane-frankenphp | 129.2 | 383 | 430 | 472 | 65 / 66 | 0 | 0 | 150 | 118.7-131.8 | 447-540 |
| 50 | rust | 3,297.6 | 11.9 | 27.1 | 28.3 | 17 / 17 | 0 | 0 | 150 | 3,087.0-3,311.8 | 28.1-31.7 |

### calculate, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 6.1 | 194 | 201 | 202 | 16 / 17 | 0 | 0 | 3 | 5.8-6.3 | 202-204 |
| 1 | php-fpm-tuned | 8.1 | 102 | 194 | 196 | 11 / 11 | 0 | 0 | 3 | 7.6-8.7 | 195-198 |
| 1 | php-octane-frankenphp | 3.7* | 296 | 301 | 396 | 75 / 76 | 0 | 0 | 3 | 3.3-3.9 | 390-694 |
| 1 | rust | 232.2 | 0.4 | 1.5 | 89.1 | 16 / 16 | 0 | 0 | 3 | 223.8-236.3 | 88.9-89.9 |
| 10 | php-fpm-deployed | 4.9 | 2,097 | 2,858 | 3,503 | 22 / 23 | 0 | 0 | 30 | 4.5-5.1 | 3,350-3,699 |
| 10 | php-fpm-tuned | 8.1 | 1,204 | 1,300 | 1,959 | 11 / 11 | 0 | 0 | 30 | 7.9-8.3 | 1,854-2,060 |
| 10 | php-octane-frankenphp | 3.6 | 2,797 | 3,492 | 4,766 | 75 / 79 | 0 | 0 | 30 | 3.3-3.9 | 4,463-5,261 |
| 10 | rust | 242.6 | 4.5 | 96.6 | 97.3 | 16 / 16 | 0 | 0 | 30 | 234.7-251.1 | 96.6-97.7 |
| 50 | php-fpm-deployed | 5.0 | 10,199 | 17,151 | 19,355 | 23 / 23 | 0 | 0 | 150 | 4.5-5.1 | 19,254-20,847 |
| 50 | php-fpm-tuned | 8.5 | 5,996 | 8,957 | 11,152 | 12 / 12 | 0 | 0 | 150 | 8.0-8.6 | 10,957-11,862 |
| 50 | php-octane-frankenphp | 3.8* | 13,603 | 23,673 | 25,569 | 77 / 80 | 0 | 0 | 150 | 3.2-3.9 | 24,861-30,457 |
| 50 | rust | 246.4 | 197 | 397 | 399 | 17 / 17 | 0 | 0 | 150 | 236.3-252.8 | 398-401 |

### decode, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 59.3* | 16.5 | 18.6 | 25.9 | 15 / 15 | 0 | 0 | 3 | 53.1-60.1 | 19.7-70.0 |
| 1 | php-fpm-tuned | 97.1 | 9.6 | 11.5 | 33.9 | 19 / 19 | 0 | 0 | 3 | 89.7-98.4 | 30.7-34.7 |
| 1 | php-octane-frankenphp | 108.9 | 8.3 | 10.3 | 41.6 | 64 / 67 | 0 | 0 | 3 | 101.9-110.0 | 41.2-42.2 |
| 1 | rust | 3,314.1* | 0.3 | 0.3 | 0.4 | 16 / 16 | 0 | 0 | 3 | 3,148.2-3,328.2 | 0.4-0.6 |
| 10 | php-fpm-deployed | 75.3 | 106 | 254 | 495 | 24 / 25 | 0 | 0 | 30 | 64.7-76.2 | 491-546 |
| 10 | php-fpm-tuned | 96.2 | 102 | 161 | 202 | 20 / 20 | 0 | 0 | 30 | 88.4-96.3 | 199-202 |
| 10 | php-octane-frankenphp | 109.1 | 84.8 | 127 | 145 | 64 / 67 | 0 | 0 | 30 | 101.3-110.4 | 142-159 |
| 10 | rust | 3,848.3 | 2.8 | 3.2 | 3.4 | 16 / 16 | 0 | 0 | 30 | 3,742.5-3,887.2 | 3.3-3.6 |
| 50 | php-fpm-deployed | 70.3 | 688 | 822 | 2,128 | 25 / 25 | 0 | 0 | 150 | 68.1-77.6 | 1,899-2,202 |
| 50 | php-fpm-tuned | 88.6 | 573 | 670 | 704 | 20 / 20 | 0 | 0 | 150 | 85.4-96.4 | 673-764 |
| 50 | php-octane-frankenphp | 99.9 | 494 | 596 | 638 | 67 / 71 | 0 | 0 | 150 | 97.8-112.7 | 558-651 |
| 50 | rust | 3,783.4 | 13.4 | 14.9 | 15.9 | 17 / 17 | 0 | 0 | 150 | 3,671.0-3,845.8 | 14.9-16.1 |

### decode, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 5.2 | 199 | 204 | 290 | 17 / 17 | 0 | 0 | 3 | 5.1-5.2 | 287-294 |
| 1 | php-fpm-tuned | 6.8 | 106 | 197 | 198 | 11 / 11 | 0 | 0 | 3 | 6.7-7.2 | 197-199 |
| 1 | php-octane-frankenphp | 3.1* | 303 | 396 | 602 | 75 / 77 | 0 | 0 | 3 | 2.7-3.2 | 601-795 |
| 1 | rust | 271.8 | 0.3 | 1.2 | 88.8 | 16 / 16 | 0 | 0 | 3 | 261.6-274.3 | 88.4-89.6 |
| 10 | php-fpm-deployed | 4.2 | 2,398 | 3,200 | 4,294 | 25 / 25 | 0 | 0 | 30 | 3.8-4.5 | 3,765-4,465 |
| 10 | php-fpm-tuned | 6.9 | 1,494 | 1,598 | 2,097 | 11 / 11 | 0 | 0 | 30 | 6.7-7.0 | 1,901-2,301 |
| 10 | php-octane-frankenphp | 3.2* | 3,198 | 3,600 | 3,899 | 75 / 79 | 0 | 0 | 30 | 2.8-3.3 | 3,802-4,604 |
| 10 | rust | 288.9 | 3.3 | 95.9 | 96.4 | 16 / 16 | 0 | 0 | 30 | 276.0-289.5 | 96.3-97.2 |
| 50 | php-fpm-deployed | 4.2 | 11,994 | 20,662 | 22,560 | 25 / 26 | 0 | 0 | 150 | 3.9-4.4 | 22,467-25,161 |
| 50 | php-fpm-tuned | 7.0 | 7,191 | 11,499 | 13,699 | 11 / 11 | 0 | 0 | 150 | 6.8-7.3 | 12,997-13,900 |
| 50 | php-octane-frankenphp | 3.6 | 17,903 | 18,603 | 18,798 | 77 / 81 | 0 | 0 | 150 | 3.6-4.0 | 16,191-19,098 |
| 50 | rust | 282.2* | 198 | 201 | 291 | 17 / 17 | 0 | 0 | 150 | 280.0-293.2 | 201-291 |

### home, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 64.4* | 15.3 | 17.2 | 62.1 | 17 / 17 | 0 | 0 | 3 | 60.0-68.3 | 19.4-65.0 |
| 1 | php-fpm-tuned | 111.1 | 8.0 | 10.6 | 38.6 | 19 / 19 | 0 | 0 | 3 | 103.6-119.7 | 37.5-39.5 |
| 1 | php-octane-frankenphp | 128.7 | 6.8 | 9.0 | 47.6 | 64 / 68 | 0 | 0 | 3 | 121.6-135.9 | 44.1-47.6 |
| 1 | rust | 3,830.6* | 0.3 | 0.3 | 0.5 | 16 / 16 | 0 | 0 | 3 | 3,828.6-3,999.5 | 0.3-0.5 |
| 10 | php-fpm-deployed | 80.1* | 99.3 | 246 | 444 | 24 / 24 | 0 | 0 | 30 | 77.0-93.3 | 426-605 |
| 10 | php-fpm-tuned | 107.5 | 96.6 | 115 | 200 | 20 / 20 | 0 | 0 | 30 | 102.1-118.9 | 197-209 |
| 10 | php-octane-frankenphp | 128.0 | 69.6 | 125 | 147 | 64 / 65 | 0 | 0 | 30 | 123.8-135.3 | 146-153 |
| 10 | rust | 4,530.6 | 2.4 | 2.7 | 2.9 | 16 / 16 | 0 | 0 | 30 | 4,477.4-4,712.7 | 2.8-3.0 |
| 50 | php-fpm-deployed | 82.8* | 561 | 791 | 1,830 | 24 / 24 | 0 | 0 | 150 | 79.1-93.2 | 1,807-2,853 |
| 50 | php-fpm-tuned | 108.3 | 468 | 571 | 616 | 20 / 20 | 0 | 0 | 150 | 102.4-118.3 | 592-684 |
| 50 | php-octane-frankenphp | 128.4* | 378 | 495 | 556 | 68 / 71 | 0 | 0 | 150 | 117.8-136.8 | 504-822 |
| 50 | rust | 4,506.7 | 11.3 | 12.5 | 13.5 | 17 / 17 | 0 | 0 | 150 | 4,445.1-4,700.6 | 13.0-14.2 |

### home, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 6.2 | 193 | 201 | 205 | 16 / 17 | 0 | 0 | 3 | 6.0-6.4 | 202-205 |
| 1 | php-fpm-tuned | 8.3 | 102 | 195 | 197 | 11 / 11 | 0 | 0 | 3 | 8.2-8.6 | 195-197 |
| 1 | php-octane-frankenphp | 3.3* | 300 | 396 | 699 | 74 / 79 | 0 | 0 | 3 | 3.2-3.8 | 399-798 |
| 1 | rust | 314.1 | 0.3 | 1.3 | 87.5 | 16 / 16 | 0 | 0 | 3 | 313.4-326.7 | 87.5-88.5 |
| 10 | php-fpm-deployed | 4.7* | 2,194 | 2,996 | 3,473 | 24 / 25 | 0 | 0 | 30 | 4.6-5.0 | 3,399-4,164 |
| 10 | php-fpm-tuned | 8.3 | 1,202 | 1,300 | 1,796 | 11 / 11 | 0 | 0 | 30 | 8.3-8.4 | 1,794-1,800 |
| 10 | php-octane-frankenphp | 3.4 | 3,098 | 3,699 | 3,806 | 75 / 78 | 0 | 0 | 30 | 3.3-3.9 | 3,299-3,898 |
| 10 | rust | 336.3 | 2.6 | 95.7 | 96.5 | 16 / 16 | 0 | 0 | 30 | 332.3-358.5 | 95.6-96.6 |
| 50 | php-fpm-deployed | 4.7 | 10,900 | 18,669 | 20,865 | 25 / 25 | 0 | 0 | 150 | 4.6-5.0 | 19,460-20,964 |
| 50 | php-fpm-tuned | 8.3 | 6,003 | 9,103 | 11,203 | 11 / 11 | 0 | 0 | 150 | 8.2-8.9 | 9,991-11,303 |
| 50 | php-octane-frankenphp | 4.1 | 15,093 | 15,804 | 15,900 | 77 / 82 | 0 | 0 | 150 | 4.1-4.7 | 13,597-16,099 |
| 50 | rust | 342.3 | 107 | 198 | 199 | 17 / 17 | 0 | 0 | 150 | 335.2-348.7 | 198-199 |

### people, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 77.1* | 12.0 | 16.0 | 54.4 | 17 / 17 | 0 | 0 | 3 | 74.9-79.2 | 35.7-60.8 |
| 1 | php-fpm-tuned | 129.3 | 6.8 | 9.3 | 39.9 | 19 / 19 | 0 | 0 | 3 | 120.7-140.2 | 38.1-43.7 |
| 1 | php-octane-frankenphp | 170.4 | 4.4 | 6.8 | 65.8 | 65 / 68 | 0 | 0 | 3 | 166.7-175.4 | 64.9-68.0 |
| 1 | rust | 3,427.2* | 0.3 | 0.4 | 0.5 | 17 / 17 | 0 | 0 | 3 | 1,955.1-3,562.3 | 0.4-4.9 |
| 10 | php-fpm-deployed | 108.2 | 73.0 | 193 | 430 | 24 / 24 | 0 | 0 | 30 | 98.1-109.2 | 420-445 |
| 10 | php-fpm-tuned | 134.3 | 84.3 | 99.5 | 202 | 20 / 21 | 0 | 0 | 30 | 127.4-137.3 | 199-205 |
| 10 | php-octane-frankenphp | 177.1 | 44.8 | 130 | 163 | 66 / 69 | 0 | 0 | 30 | 162.5-178.8 | 154-172 |
| 10 | rust | 4,234.5 | 2.2 | 2.9 | 12.2 | 20 / 20 | 0 | 0 | 29 | 4,022.3-4,325.0 | 12.1-12.4 |
| 50 | php-fpm-deployed | 108.0 | 418 | 605 | 1,679 | 24 / 24 | 0 | 0 | 150 | 93.5-110.9 | 1,644-1,720 |
| 50 | php-fpm-tuned | 134.1 | 377 | 477 | 521 | 21 / 21 | 0 | 0 | 150 | 127.0-138.9 | 510-590 |
| 50 | php-octane-frankenphp | 176.5 | 280 | 410 | 470 | 69 / 72 | 0 | 0 | 150 | 174.8-178.4 | 469-512 |
| 50 | rust | 4,050.7 | 11.4 | 21.4 | 23.2 | 23 / 23 | 0 | 0 | 150 | 4,005.7-4,054.7 | 22.9-23.7 |

### people, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 7.2 | 107 | 200 | 202 | 15 / 17 | 0 | 0 | 3 | 7.1-7.7 | 200-202 |
| 1 | php-fpm-tuned | 9.4 | 100 | 192 | 194 | 11 / 11 | 0 | 0 | 3 | 9.4-9.5 | 193-197 |
| 1 | php-octane-frankenphp | 7.9* | 103 | 198 | 293 | 74 / 80 | 0 | 0 | 3 | 7.9-9.3 | 205-298 |
| 1 | rust | 247.3 | 0.3 | 1.9 | 89.0 | 17 / 17 | 0 | 0 | 3 | 244.3-269.0 | 88.7-89.6 |
| 10 | php-fpm-deployed | 5.5* | 1,799 | 2,500 | 2,859 | 24 / 25 | 0 | 0 | 30 | 5.5-6.1 | 2,796-3,400 |
| 10 | php-fpm-tuned | 9.5* | 1,092 | 1,193 | 1,405 | 11 / 11 | 0 | 0 | 30 | 9.4-10.5 | 1,202-1,498 |
| 10 | php-octane-frankenphp | 8.7* | 1,299 | 1,593 | 2,106 | 74 / 80 | 0 | 0 | 30 | 8.4-10.4 | 1,595-2,202 |
| 10 | rust | 255.9 | 3.6 | 97.7 | 98.9 | 20 / 20 | 0 | 0 | 30 | 247.5-275.5 | 98.2-99.2 |
| 50 | php-fpm-deployed | 5.5 | 9,003 | 14,964 | 17,165 | 25 / 25 | 0 | 0 | 150 | 5.5-6.2 | 15,666-17,958 |
| 50 | php-fpm-tuned | 9.6 | 5,205 | 7,294 | 9,502 | 11 / 12 | 0 | 0 | 150 | 9.6-10.1 | 8,201-9,590 |
| 50 | php-octane-frankenphp | 9.3* | 6,704 | 7,599 | 7,900 | 76 / 82 | 0 | 0 | 150 | 9.0-11.4 | 6,798-8,198 |
| 50 | rust | 239.3 | 201 | 298 | 300 | 23 / 23 | 0 | 0 | 150 | 235.2-261.0 | 298-300 |

`*` marks a cell whose three runs spread by more than 20% of the median in throughput or p99 latency (max minus min, divided by the median).
