# Alt text (full dataset, median of 3 runs, 60 s measured window)

## headline

Grouped bar chart on a log scale of throughput in req/s per workload at one CPU and 10 connections. home: Rust 4,531 req/s, PHP-FPM (as deployed) 80.1 req/s, PHP-FPM (tuned) 108 req/s, Octane (FrankenPHP) 128 req/s; calculate: Rust 3,281 req/s, PHP-FPM (as deployed) 82.6 req/s, PHP-FPM (tuned) 121 req/s, Octane (FrankenPHP) 131 req/s; decode: Rust 3,848 req/s, PHP-FPM (as deployed) 75.3 req/s, PHP-FPM (tuned) 96.2 req/s, Octane (FrankenPHP) 109 req/s; people: Rust 4,234 req/s, PHP-FPM (as deployed) 108 req/s, PHP-FPM (tuned) 134 req/s, Octane (FrankenPHP) 177 req/s.

## latency

Two bar panels on a log scale of latency in milliseconds per workload at one CPU and 10 connections. Median (p50): home: Rust 2.4 ms, PHP-FPM (as deployed) 99.3 ms, PHP-FPM (tuned) 96.6 ms, Octane (FrankenPHP) 69.6 ms; calculate: Rust 3.3 ms, PHP-FPM (as deployed) 92.5 ms, PHP-FPM (tuned) 90.3 ms, Octane (FrankenPHP) 76.0 ms; decode: Rust 2.8 ms, PHP-FPM (as deployed) 106 ms, PHP-FPM (tuned) 102 ms, Octane (FrankenPHP) 84.8 ms; people: Rust 2.2 ms, PHP-FPM (as deployed) 73.0 ms, PHP-FPM (tuned) 84.3 ms, Octane (FrankenPHP) 44.8 ms. 99th percentile (p99): home: Rust 2.9 ms, PHP-FPM (as deployed) 444 ms, PHP-FPM (tuned) 200 ms, Octane (FrankenPHP) 147 ms; calculate: Rust 4.0 ms, PHP-FPM (as deployed) 508 ms, PHP-FPM (tuned) 106 ms, Octane (FrankenPHP) 91.2 ms; decode: Rust 3.4 ms, PHP-FPM (as deployed) 495 ms, PHP-FPM (tuned) 202 ms, Octane (FrankenPHP) 145 ms; people: Rust 12.2 ms, PHP-FPM (as deployed) 430 ms, PHP-FPM (tuned) 202 ms, Octane (FrankenPHP) 163 ms.

## scaling

Line chart on a log scale of home throughput in req/s against concurrency (connections), one CPU. Rust 3,831 at 1, 4,531 at 10, 4,507 at 50; PHP-FPM (as deployed) 64.4 at 1, 80.1 at 10, 82.8 at 50; PHP-FPM (tuned) 111 at 1, 108 at 10, 108 at 50; Octane (FrankenPHP) 129 at 1, 128 at 10, 128 at 50. Line chart on a log scale of calculate throughput in req/s against concurrency (connections), one CPU. Rust 2,859 at 1, 3,281 at 10, 3,298 at 50; PHP-FPM (as deployed) 60.3 at 1, 82.6 at 10, 88.3 at 50; PHP-FPM (tuned) 123 at 1, 121 at 10, 121 at 50; Octane (FrankenPHP) 133 at 1, 131 at 10, 129 at 50. Line chart on a log scale of decode throughput in req/s against concurrency (connections), one CPU. Rust 3,314 at 1, 3,848 at 10, 3,783 at 50; PHP-FPM (as deployed) 59.3 at 1, 75.3 at 10, 70.3 at 50; PHP-FPM (tuned) 97.1 at 1, 96.2 at 10, 88.6 at 50; Octane (FrankenPHP) 109 at 1, 109 at 10, 99.9 at 50. Line chart on a log scale of people throughput in req/s against concurrency (connections), one CPU. Rust 3,427 at 1, 4,234 at 10, 4,051 at 50; PHP-FPM (as deployed) 77.1 at 1, 108 at 10, 108 at 50; PHP-FPM (tuned) 129 at 1, 134 at 10, 134 at 50; Octane (FrankenPHP) 170 at 1, 177 at 10, 177 at 50.

## free

Two bar panels on a log scale for the free-tier profile (0.1 CPU, 512 MB) at 10 connections. Throughput: home: Rust 336 req/s, PHP-FPM (as deployed) 4.7 req/s, PHP-FPM (tuned) 8.3 req/s, Octane (FrankenPHP) 3.4 req/s; calculate: Rust 243 req/s, PHP-FPM (as deployed) 4.9 req/s, PHP-FPM (tuned) 8.1 req/s, Octane (FrankenPHP) 3.6 req/s; decode: Rust 289 req/s, PHP-FPM (as deployed) 4.2 req/s, PHP-FPM (tuned) 6.9 req/s, Octane (FrankenPHP) 3.2 req/s; people: Rust 256 req/s, PHP-FPM (as deployed) 5.5 req/s, PHP-FPM (tuned) 9.5 req/s, Octane (FrankenPHP) 8.7 req/s. 99th percentile latency: home: Rust 96.5 ms, PHP-FPM (as deployed) 3,473 ms, PHP-FPM (tuned) 1,796 ms, Octane (FrankenPHP) 3,806 ms; calculate: Rust 97.3 ms, PHP-FPM (as deployed) 3,503 ms, PHP-FPM (tuned) 1,959 ms, Octane (FrankenPHP) 4,766 ms; decode: Rust 96.4 ms, PHP-FPM (as deployed) 4,294 ms, PHP-FPM (tuned) 2,097 ms, Octane (FrankenPHP) 3,899 ms; people: Rust 98.9 ms, PHP-FPM (as deployed) 2,859 ms, PHP-FPM (tuned) 1,405 ms, Octane (FrankenPHP) 2,106 ms.

## memory

Grouped bar chart of anonymous memory in MiB per variant at one CPU: idle after start, then mean and peak under 10-connection load (the highest of the workloads). Rust idle 20 MiB, mean under load 20 MiB, peak 20 MiB; PHP-FPM (as deployed) idle 21 MiB, mean under load 24 MiB, peak 25 MiB; PHP-FPM (tuned) idle 23 MiB, mean under load 20 MiB, peak 21 MiB; Octane (FrankenPHP) idle 73 MiB, mean under load 66 MiB, peak 69 MiB.

## costs

Three horizontal bar panels per variant. Image size: Rust 130.2 MB, PHP-FPM (as deployed) 167.1 MB, PHP-FPM (tuned) 174.1 MB, Octane (FrankenPHP) 255.5 MB. Clean build time: Rust 122 s, PHP-FPM (as deployed) 59 s, PHP-FPM (tuned) 62 s, Octane (FrankenPHP) 25 s (the tuned image includes the deployed build it sits on). Local cold start to the first page at one CPU: Rust 0.27 s, PHP-FPM (as deployed) 0.44 s, PHP-FPM (tuned) 0.65 s, Octane (FrankenPHP) 1.53 s.

## cover

Title card reading "Laravel for Rust, first look", subtitle "the same app, measured against PHP", above the headline chart. Grouped bar chart on a log scale of throughput in req/s per workload at one CPU and 10 connections. home: Rust 4,531 req/s, PHP-FPM (as deployed) 80.1 req/s, PHP-FPM (tuned) 108 req/s, Octane (FrankenPHP) 128 req/s; calculate: Rust 3,281 req/s, PHP-FPM (as deployed) 82.6 req/s, PHP-FPM (tuned) 121 req/s, Octane (FrankenPHP) 131 req/s; decode: Rust 3,848 req/s, PHP-FPM (as deployed) 75.3 req/s, PHP-FPM (tuned) 96.2 req/s, Octane (FrankenPHP) 109 req/s; people: Rust 4,234 req/s, PHP-FPM (as deployed) 108 req/s, PHP-FPM (tuned) 134 req/s, Octane (FrankenPHP) 177 req/s.
