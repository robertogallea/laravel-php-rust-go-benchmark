# Alt text (quick dataset, median of 3 runs, 15 s measured window)

## headline

Grouped bar chart on a log scale of throughput in req/s per workload at one CPU and 10 connections. home: Rust 4,516 req/s, PHP-FPM (as deployed) 67.2 req/s, PHP-FPM (tuned) 110 req/s, Octane (FrankenPHP) 125 req/s; calculate: Rust 3,198 req/s, PHP-FPM (as deployed) 86.9 req/s, PHP-FPM (tuned) 115 req/s, Octane (FrankenPHP) 131 req/s; decode: Rust 3,661 req/s, PHP-FPM (as deployed) 71.6 req/s, PHP-FPM (tuned) 93.5 req/s, Octane (FrankenPHP) 101 req/s; people: Rust 4,069 req/s, PHP-FPM (as deployed) 86.8 req/s, PHP-FPM (tuned) 129 req/s, Octane (FrankenPHP) 166 req/s.

## latency

Two bar panels on a log scale of latency in milliseconds per workload at one CPU and 10 connections. Median (p50): home: Rust 2.4 ms, PHP-FPM (as deployed) 103 ms, PHP-FPM (tuned) 94.3 ms, Octane (FrankenPHP) 68.7 ms; calculate: Rust 3.4 ms, PHP-FPM (as deployed) 99.8 ms, PHP-FPM (tuned) 93.7 ms, Octane (FrankenPHP) 76.0 ms; decode: Rust 3.0 ms, PHP-FPM (as deployed) 118 ms, PHP-FPM (tuned) 105 ms, Octane (FrankenPHP) 90.7 ms; people: Rust 2.3 ms, PHP-FPM (as deployed) 79.4 ms, PHP-FPM (tuned) 86.1 ms, Octane (FrankenPHP) 45.6 ms. 99th percentile (p99): home: Rust 3.1 ms, PHP-FPM (as deployed) 874 ms, PHP-FPM (tuned) 227 ms, Octane (FrankenPHP) 166 ms; calculate: Rust 4.1 ms, PHP-FPM (as deployed) 332 ms, PHP-FPM (tuned) 112 ms, Octane (FrankenPHP) 91.7 ms; decode: Rust 3.6 ms, PHP-FPM (as deployed) 397 ms, PHP-FPM (tuned) 216 ms, Octane (FrankenPHP) 174 ms; people: Rust 12.3 ms, PHP-FPM (as deployed) 730 ms, PHP-FPM (tuned) 241 ms, Octane (FrankenPHP) 194 ms.

## scaling

Line chart on a log scale of home throughput in req/s against concurrency (connections), one CPU. Rust 3,842 at 1, 4,516 at 10, 4,508 at 50; PHP-FPM (as deployed) 47.6 at 1, 67.2 at 10, 86.1 at 50; PHP-FPM (tuned) 110 at 1, 110 at 10, 110 at 50; Octane (FrankenPHP) 131 at 1, 125 at 10, 122 at 50. Line chart on a log scale of calculate throughput in req/s against concurrency (connections), one CPU. Rust 2,773 at 1, 3,198 at 10, 3,199 at 50; PHP-FPM (as deployed) 58.1 at 1, 86.9 at 10, 69.4 at 50; PHP-FPM (tuned) 108 at 1, 115 at 10, 116 at 50; Octane (FrankenPHP) 128 at 1, 131 at 10, 132 at 50. Line chart on a log scale of decode throughput in req/s against concurrency (connections), one CPU. Rust 3,169 at 1, 3,661 at 10, 3,653 at 50; PHP-FPM (as deployed) 55.3 at 1, 71.6 at 10, 71.4 at 50; PHP-FPM (tuned) 90.3 at 1, 93.5 at 10, 92.1 at 50; Octane (FrankenPHP) 98.0 at 1, 101 at 10, 100 at 50. Line chart on a log scale of people throughput in req/s against concurrency (connections), one CPU. Rust 3,363 at 1, 4,069 at 10, 3,808 at 50; PHP-FPM (as deployed) 74.5 at 1, 86.8 at 10, 110 at 50; PHP-FPM (tuned) 124 at 1, 129 at 10, 124 at 50; Octane (FrankenPHP) 161 at 1, 166 at 10, 164 at 50.

## free

Two bar panels on a log scale for the free-tier profile (0.1 CPU, 512 MB) at 10 connections. Throughput: home: Rust 349 req/s, PHP-FPM (as deployed) 4.8 req/s, PHP-FPM (tuned) 8.3 req/s, Octane (FrankenPHP) 3.9 req/s; calculate: Rust 249 req/s, PHP-FPM (as deployed) 5.3 req/s, PHP-FPM (tuned) 8.1 req/s, Octane (FrankenPHP) 3.8 req/s; decode: Rust 278 req/s, PHP-FPM (as deployed) 3.8 req/s, PHP-FPM (tuned) 6.9 req/s, Octane (FrankenPHP) 3.5 req/s; people: Rust 281 req/s, PHP-FPM (as deployed) 6.0 req/s, PHP-FPM (tuned) 9.8 req/s, Octane (FrankenPHP) 8.2 req/s. 99th percentile latency: home: Rust 96.1 ms, PHP-FPM (as deployed) 4,127 ms, PHP-FPM (tuned) 2,161 ms, Octane (FrankenPHP) 3,402 ms; calculate: Rust 96.9 ms, PHP-FPM (as deployed) 3,385 ms, PHP-FPM (tuned) 2,286 ms, Octane (FrankenPHP) 5,193 ms; decode: Rust 96.8 ms, PHP-FPM (as deployed) 4,700 ms, PHP-FPM (tuned) 2,794 ms, Octane (FrankenPHP) 4,102 ms; people: Rust 98.3 ms, PHP-FPM (as deployed) 3,160 ms, PHP-FPM (tuned) 1,836 ms, Octane (FrankenPHP) 1,900 ms.

## memory

Grouped bar chart of anonymous memory in MiB per variant at one CPU: idle after start, then mean and peak under 10-connection load (the highest of the workloads). Rust idle 20 MiB, mean under load 23 MiB, peak 23 MiB; PHP-FPM (as deployed) idle 21 MiB, mean under load 23 MiB, peak 24 MiB; PHP-FPM (tuned) idle 23 MiB, mean under load 20 MiB, peak 21 MiB; Octane (FrankenPHP) idle 73 MiB, mean under load 66 MiB, peak 67 MiB.

## costs

Three horizontal bar panels per variant. Image size: Rust 130.2 MB, PHP-FPM (as deployed) 167.1 MB, PHP-FPM (tuned) 174.1 MB, Octane (FrankenPHP) 255.5 MB. Clean build time: Rust 122 s, PHP-FPM (as deployed) 59 s, PHP-FPM (tuned) 62 s, Octane (FrankenPHP) 25 s (the tuned image includes the deployed build it sits on). Local cold start to the first page at one CPU: Rust 0.27 s, PHP-FPM (as deployed) 0.44 s, PHP-FPM (tuned) 0.65 s, Octane (FrankenPHP) 1.53 s.

## cover

Title card reading "Laravel for Rust, first look", subtitle "the same app, measured against PHP", above the headline chart. Grouped bar chart on a log scale of throughput in req/s per workload at one CPU and 10 connections. home: Rust 4,516 req/s, PHP-FPM (as deployed) 67.2 req/s, PHP-FPM (tuned) 110 req/s, Octane (FrankenPHP) 125 req/s; calculate: Rust 3,198 req/s, PHP-FPM (as deployed) 86.9 req/s, PHP-FPM (tuned) 115 req/s, Octane (FrankenPHP) 131 req/s; decode: Rust 3,661 req/s, PHP-FPM (as deployed) 71.6 req/s, PHP-FPM (tuned) 93.5 req/s, Octane (FrankenPHP) 101 req/s; people: Rust 4,069 req/s, PHP-FPM (as deployed) 86.8 req/s, PHP-FPM (tuned) 129 req/s, Octane (FrankenPHP) 166 req/s.
