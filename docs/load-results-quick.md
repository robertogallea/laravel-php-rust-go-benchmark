# Load results, quick protocol

These are first-draft numbers from a compressed protocol.
The full protocol (30 s warm-up, 60 s measured, a fresh container per run, 3 runs of every cell) is still to run and will replace them in `docs/load-results.md`.
Quick and full records are kept apart: quick records live in `results/quick/raw/` and carry `"protocol": "quick"`, and a run of the full protocol never reuses them.

## How the quick protocol differs from the full one

Every variant and workload gets one container per CPU profile, kept warm for all its measurements.
The container is warmed up once for 10 s at 10 connections, then measured in 15 s windows.
The windows are interleaved (1, 10, 50, 1, 10, 50, 1, 10, 50 connections), which gives 3 runs per concurrency.
Each measured window is therefore shorter, and a window after the 50-connection one starts on a container that just handled 50 connections.
Profile `cpu1` was measured at 1, 10 and 50 connections; profile `free` only at 10.
All four variants and all four workloads were measured (192 windows, 32 containers, about 57 minutes).
The full protocol starts a fresh container for each of its 288 runs.

Everything else is the full protocol: the application container is pinned to CPUs 6 and 8 (two performance cores, quota limits it to 1 CPU in `cpu1` and 0.1 CPU in `free`), oha is pinned to CPUs 0, 1 and 3, every request sends `Host: localhost` and `Accept-Encoding: identity`, calculate is replayed 50 times before any load, and memory is read from the container's cgroup once a second during each window.
The machine was shared with unrelated containers throughout; the load average and the running containers are stored in every record.

## Headline: 1 CPU, 10 connections

Median of 3 windows. `*` marks a cell whose runs spread by more than 20% of the median.
Memory is anonymous memory (the closest figure to resident set size), mean over the window.

| workload | variant | p50 ms | p99 ms | req/s | mean anon MiB |
|---|---|---|---|---|---|
| home | rust | 2.4 | 3.1 | 4,516.4 | 17 |
| home | php-fpm-deployed | 103 | 874 | 67.2* | 23 |
| home | php-fpm-tuned | 94.3 | 227 | 109.6* | 20 |
| home | php-octane-frankenphp | 68.7 | 166 | 124.8* | 65 |
| calculate | rust | 3.4 | 4.1 | 3,197.6 | 17 |
| calculate | php-fpm-deployed | 99.8 | 332 | 86.9* | 21 |
| calculate | php-fpm-tuned | 93.7 | 112 | 115.0* | 19 |
| calculate | php-octane-frankenphp | 76.0 | 91.7 | 131.0 | 63 |
| decode | rust | 3.0 | 3.6 | 3,661.1 | 17 |
| decode | php-fpm-deployed | 118 | 397 | 71.6 | 23 |
| decode | php-fpm-tuned | 105 | 216 | 93.5* | 20 |
| decode | php-octane-frankenphp | 90.7 | 174 | 100.6* | 65 |
| people | rust | 2.3 | 12.3 | 4,069.3 | 23 |
| people | php-fpm-deployed | 79.4 | 730 | 86.8* | 23 |
| people | php-fpm-tuned | 86.1 | 241 | 128.8* | 20 |
| people | php-octane-frankenphp | 45.6 | 194 | 165.6* | 66 |

## Headline: 0.1 CPU, 10 connections

| workload | variant | p50 ms | p99 ms | req/s | mean anon MiB |
|---|---|---|---|---|---|
| home | rust | 2.5 | 96.1 | 349.4 | 16 |
| home | php-fpm-deployed | 2,197 | 4,127 | 4.8 | 24 |
| home | php-fpm-tuned | 1,202 | 2,161 | 8.3 | 11 |
| home | php-octane-frankenphp | 2,904 | 3,402 | 3.9 | 73 |
| calculate | rust | 4.3 | 96.9 | 248.6 | 16 |
| calculate | php-fpm-deployed | 1,996 | 3,385 | 5.3 | 23 |
| calculate | php-fpm-tuned | 1,296 | 2,286 | 8.1 | 11 |
| calculate | php-octane-frankenphp | 2,603 | 5,193 | 3.8 | 75 |
| decode | rust | 3.4 | 96.8 | 277.6 | 16 |
| decode | php-fpm-deployed | 2,802 | 4,700 | 3.8* | 25 |
| decode | php-fpm-tuned | 1,499 | 2,794 | 6.9 | 11 |
| decode | php-octane-frankenphp | 3,399 | 4,102 | 3.5 | 73 |
| people | rust | 3.2 | 98.3 | 281.2 | 20 |
| people | php-fpm-deployed | 1,701 | 3,160 | 6.0* | 24 |
| people | php-fpm-tuned | 1,002 | 1,836 | 9.8 | 11 |
| people | php-octane-frankenphp | 1,299 | 1,900 | 8.2* | 76 |

## What the numbers say

None of the 192 windows had a non-2xx response or a connection error.
The only window with no completed response is php-fpm-deployed, home, 1 connection, run 2: during its 15 s the container used 0.01 CPU seconds and answered nothing.
The summary reports it as stalled, leaves it out of the latency medians and keeps it in the throughput range, which is why that cell shows a very large spread.
The cause is not established; the full protocol starts fresh containers and will show whether it repeats.
Rust answers the home page about 40 times faster than the tuned FPM variant at 1 CPU, and about 40 times faster at 0.1 CPU.
At 1 CPU Octane is 8% to 29% faster than tuned FPM in throughput, with a lower p50, and at 0.1 CPU it is slower than tuned FPM.
The tuned FPM variant delivers 1.3 to 1.6 times the throughput of the deployed one at 1 CPU.
At 0.1 CPU the Rust app keeps a p50 of a few milliseconds, but p99 sits near 100 ms, which is the length of the CPU quota period.

## All cells

### calculate, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 58.1* | 15.7 | 17.6 | 19.9 | 19 / 22 | 0 | 0 | 3 | 56.3-60.5 | 19.8-64.0 |
| 1 | php-fpm-tuned | 107.8 | 8.9 | 10.5 | 11.3 | 19 / 19 | 0 | 0 | 3 | 107.4-111.7 | 11.2-12.0 |
| 1 | php-octane-frankenphp | 127.8 | 7.5 | 9.1 | 11.4 | 63 / 65 | 0 | 0 | 3 | 125.6-128.8 | 10.1-12.1 |
| 1 | rust | 2,772.9* | 0.3 | 0.4 | 0.6 | 17 / 17 | 0 | 0 | 3 | 2,760.4-2,825.9 | 0.5-0.6 |
| 10 | php-fpm-deployed | 86.9* | 99.8 | 215 | 332 | 21 / 22 | 0 | 0 | 30 | 80.3-87.5 | 330-530 |
| 10 | php-fpm-tuned | 115.0* | 93.7 | 104 | 112 | 19 / 19 | 0 | 0 | 30 | 114.4-118.8 | 108-151 |
| 10 | php-octane-frankenphp | 131.0 | 76.0 | 83.5 | 91.7 | 63 / 63 | 0 | 0 | 30 | 130.6-133.2 | 89.6-97.6 |
| 10 | rust | 3,197.6 | 3.4 | 3.8 | 4.1 | 17 / 17 | 0 | 0 | 30 | 3,178.5-3,231.9 | 4.0-4.1 |
| 50 | php-fpm-deployed | 69.4* | 573 | 1,828 | 2,731 | 22 / 23 | 0 | 0 | 150 | 50.7-70.1 | 1,035-2,740 |
| 50 | php-fpm-tuned | 115.6 | 423 | 491 | 510 | 20 / 20 | 0 | 0 | 150 | 115.1-117.6 | 504-516 |
| 50 | php-octane-frankenphp | 132.5 | 381 | 436 | 460 | 64 / 65 | 0 | 0 | 150 | 130.0-132.6 | 453-475 |
| 50 | rust | 3,198.9 | 12.2 | 28.0 | 29.0 | 17 / 17 | 0 | 0 | 150 | 3,166.2-3,221.9 | 28.9-29.0 |

### calculate, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | php-fpm-deployed | 5.3 | 1,996 | 3,006 | 3,385 | 23 / 23 | 0 | 0 | 30 | 5.3-5.3 | 3,320-3,856 |
| 10 | php-fpm-tuned | 8.1 | 1,296 | 1,787 | 2,286 | 11 / 11 | 0 | 0 | 30 | 7.9-8.2 | 2,057-2,330 |
| 10 | php-octane-frankenphp | 3.8 | 2,603 | 4,697 | 5,193 | 75 / 76 | 0 | 0 | 30 | 3.7-3.9 | 4,962-5,929 |
| 10 | rust | 248.6 | 4.3 | 96.4 | 96.9 | 16 / 16 | 0 | 0 | 30 | 246.2-250.1 | 96.8-96.9 |

### decode, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 55.3* | 17.2 | 19.6 | 21.8 | 20 / 24 | 0 | 0 | 3 | 43.4-57.3 | 20.7-34.6 |
| 1 | php-fpm-tuned | 90.3* | 10.6 | 12.7 | 34.0 | 20 / 20 | 0 | 0 | 3 | 81.1-90.8 | 16.8-54.2 |
| 1 | php-octane-frankenphp | 98.0* | 8.9 | 11.0 | 41.1 | 66 / 68 | 0 | 0 | 3 | 94.3-107.9 | 26.8-68.7 |
| 1 | rust | 3,168.6* | 0.3 | 0.4 | 0.5 | 17 / 17 | 0 | 0 | 3 | 3,030.7-3,198.0 | 0.4-0.6 |
| 10 | php-fpm-deployed | 71.6 | 118 | 233 | 397 | 23 / 24 | 0 | 0 | 30 | 71.3-73.0 | 322-400 |
| 10 | php-fpm-tuned | 93.5* | 105 | 165 | 216 | 20 / 20 | 0 | 0 | 30 | 86.9-93.6 | 178-298 |
| 10 | php-octane-frankenphp | 100.6* | 90.7 | 138 | 174 | 65 / 65 | 0 | 0 | 30 | 94.7-108.0 | 120-231 |
| 10 | rust | 3,661.1 | 3.0 | 3.3 | 3.6 | 17 / 17 | 0 | 0 | 30 | 3,556.2-3,676.6 | 3.5-3.7 |
| 50 | php-fpm-deployed | 71.4* | 698 | 837 | 981 | 24 / 24 | 0 | 0 | 150 | 58.2-72.3 | 917-2,659 |
| 50 | php-fpm-tuned | 92.1 | 533 | 683 | 729 | 20 / 20 | 0 | 0 | 150 | 90.7-93.2 | 669-792 |
| 50 | php-octane-frankenphp | 100.1* | 510 | 648 | 676 | 67 / 68 | 0 | 0 | 150 | 97.9-110.8 | 565-710 |
| 50 | rust | 3,652.7 | 14.0 | 15.0 | 15.8 | 17 / 17 | 0 | 0 | 150 | 3,652.1-3,712.7 | 15.5-16.1 |

### decode, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | php-fpm-deployed | 3.8* | 2,802 | 4,261 | 4,700 | 25 / 25 | 0 | 0 | 30 | 3.7-3.9 | 4,465-5,531 |
| 10 | php-fpm-tuned | 6.9 | 1,499 | 2,171 | 2,794 | 11 / 11 | 0 | 0 | 30 | 6.8-6.9 | 2,771-3,029 |
| 10 | php-octane-frankenphp | 3.5 | 3,399 | 3,908 | 4,102 | 73 / 74 | 0 | 0 | 30 | 3.4-3.6 | 3,598-4,304 |
| 10 | rust | 277.6 | 3.4 | 96.1 | 96.8 | 16 / 16 | 0 | 0 | 30 | 273.2-283.0 | 96.5-96.9 |

### home, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 47.6* | 15.3 | 40.8 | 48.3 | 19 / 23 | 0 | 0 | 3 | 0.1-65.7 | 19.6-77.0 |
| 1 | php-fpm-tuned | 110.1* | 8.0 | 10.2 | 41.0 | 19 / 20 | 0 | 0 | 3 | 102.3-117.6 | 18.0-58.3 |
| 1 | php-octane-frankenphp | 131.0* | 6.6 | 9.1 | 50.9 | 65 / 69 | 0 | 0 | 3 | 113.4-133.3 | 20.9-85.2 |
| 1 | rust | 3,841.9 | 0.3 | 0.3 | 0.4 | 17 / 17 | 0 | 0 | 3 | 3,840.4-3,856.4 | 0.4-0.5 |
| 10 | php-fpm-deployed | 67.2* | 103 | 232 | 874 | 23 / 23 | 0 | 0 | 30 | 45.1-85.1 | 489-7,081 |
| 10 | php-fpm-tuned | 109.6* | 94.3 | 113 | 227 | 20 / 20 | 0 | 0 | 30 | 105.8-115.5 | 162-317 |
| 10 | php-octane-frankenphp | 124.8* | 68.7 | 128 | 166 | 65 / 66 | 0 | 0 | 30 | 107.4-137.2 | 106-254 |
| 10 | rust | 4,516.4 | 2.4 | 2.7 | 3.1 | 17 / 17 | 0 | 0 | 30 | 4,502.1-4,614.0 | 2.9-3.2 |
| 50 | php-fpm-deployed | 86.1* | 576 | 692 | 792 | 24 / 24 | 0 | 0 | 150 | 39.7-88.4 | 778-815 |
| 50 | php-fpm-tuned | 109.5* | 462 | 586 | 654 | 20 / 20 | 0 | 0 | 150 | 108.0-115.7 | 578-744 |
| 50 | php-octane-frankenphp | 122.3* | 407 | 547 | 617 | 68 / 69 | 0 | 0 | 150 | 113.9-137.4 | 479-785 |
| 50 | rust | 4,507.9 | 11.4 | 12.4 | 13.5 | 17 / 17 | 0 | 0 | 150 | 4,458.3-4,601.2 | 13.2-13.8 |

### home, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | php-fpm-deployed | 4.8 | 2,197 | 3,294 | 4,127 | 24 / 24 | 0 | 0 | 30 | 4.7-4.9 | 4,098-4,256 |
| 10 | php-fpm-tuned | 8.3 | 1,202 | 1,661 | 2,161 | 11 / 11 | 0 | 0 | 30 | 8.3-8.3 | 2,027-2,194 |
| 10 | php-octane-frankenphp | 3.9 | 2,904 | 3,298 | 3,402 | 73 / 74 | 0 | 0 | 30 | 3.9-4.1 | 3,193-3,793 |
| 10 | rust | 349.4 | 2.5 | 95.3 | 96.1 | 16 / 16 | 0 | 0 | 30 | 333.2-352.3 | 96.0-96.4 |

### people, cpu1

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | php-fpm-deployed | 74.5* | 12.7 | 15.9 | 18.8 | 20 / 23 | 0 | 0 | 3 | 61.8-75.4 | 18.4-67.0 |
| 1 | php-fpm-tuned | 124.1* | 7.1 | 9.9 | 42.9 | 20 / 20 | 0 | 0 | 3 | 112.9-129.6 | 17.5-67.3 |
| 1 | php-octane-frankenphp | 160.5* | 4.4 | 6.8 | 71.0 | 66 / 68 | 0 | 0 | 3 | 147.1-199.9 | 23.9-111 |
| 1 | rust | 3,363.0 | 0.3 | 0.3 | 0.5 | 23 / 23 | 0 | 0 | 3 | 3,290.2-3,370.6 | 0.4-0.5 |
| 10 | php-fpm-deployed | 86.8* | 79.4 | 190 | 730 | 23 / 23 | 0 | 0 | 30 | 63.0-106.1 | 344-6,341 |
| 10 | php-fpm-tuned | 128.8* | 86.1 | 103 | 241 | 20 / 21 | 0 | 0 | 30 | 110.3-132.9 | 152-378 |
| 10 | php-octane-frankenphp | 165.6* | 45.6 | 134 | 194 | 66 / 67 | 0 | 0 | 30 | 148.4-185.0 | 105-289 |
| 10 | rust | 4,069.3 | 2.3 | 3.0 | 12.3 | 23 / 23 | 0 | 0 | 30 | 4,068.6-4,235.6 | 12.3-12.6 |
| 50 | php-fpm-deployed | 110.0 | 449 | 561 | 676 | 23 / 24 | 0 | 0 | 150 | 109.7-116.1 | 652-723 |
| 50 | php-fpm-tuned | 124.0* | 402 | 496 | 599 | 21 / 21 | 0 | 0 | 150 | 123.4-134.5 | 490-664 |
| 50 | php-octane-frankenphp | 164.0* | 314 | 526 | 645 | 69 / 70 | 0 | 0 | 150 | 150.2-177.6 | 507-715 |
| 50 | rust | 3,807.7 | 12.1 | 22.2 | 24.3 | 23 / 23 | 0 | 0 | 149 | 3,802.5-3,826.9 | 23.9-24.4 |

### people, free

| c | variant | req/s | p50 ms | p95 ms | p99 ms | anon mean/peak MiB | non-2xx | errors | aborted | req/s min-max | p99 min-max ms |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 | php-fpm-deployed | 6.0* | 1,701 | 2,564 | 3,160 | 24 / 25 | 0 | 0 | 30 | 6.0-6.0 | 2,835-3,499 |
| 10 | php-fpm-tuned | 9.8 | 1,002 | 1,333 | 1,836 | 11 / 11 | 0 | 0 | 30 | 9.8-9.9 | 1,702-1,968 |
| 10 | php-octane-frankenphp | 8.2* | 1,299 | 1,896 | 1,900 | 76 / 76 | 0 | 0 | 30 | 7.9-8.4 | 1,401-1,995 |
| 10 | rust | 281.2 | 3.2 | 96.9 | 98.3 | 20 / 20 | 0 | 0 | 30 | 263.7-298.5 | 97.8-99.1 |

`*` marks a cell whose three runs spread by more than 20% of the median in throughput or p99 latency (max minus min, divided by the median).
