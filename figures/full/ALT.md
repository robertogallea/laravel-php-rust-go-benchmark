# Alt text (full dataset, median of 1 run, 60 s measured window)

## headline

Grouped bar chart on a log scale of throughput in req/s per workload at one CPU and 10 connections. home: Rust 4,531 req/s, PHP-FPM (as deployed) 77.0 req/s, PHP-FPM (tuned) 102 req/s, Octane (FrankenPHP) 128 req/s; calculate: Rust 3,076 req/s, PHP-FPM (as deployed) 75.7 req/s, PHP-FPM (tuned) 108 req/s, Octane (FrankenPHP) 120 req/s; decode: Rust 3,742 req/s, PHP-FPM (as deployed) 64.7 req/s, PHP-FPM (tuned) 88.4 req/s, Octane (FrankenPHP) 101 req/s; people: Rust 4,022 req/s, PHP-FPM (as deployed) 98.1 req/s, PHP-FPM (tuned) 127 req/s, Octane (FrankenPHP) 162 req/s.

## latency

Two bar panels on a log scale of latency in milliseconds per workload at one CPU and 10 connections. Median (p50): home: Rust 2.4 ms, PHP-FPM (as deployed) 99.3 ms, PHP-FPM (tuned) 99.0 ms, Octane (FrankenPHP) 69.6 ms; calculate: Rust 3.5 ms, PHP-FPM (as deployed) 105 ms, PHP-FPM (tuned) 96.4 ms, Octane (FrankenPHP) 81.8 ms; decode: Rust 2.9 ms, PHP-FPM (as deployed) 119 ms, PHP-FPM (tuned) 107 ms, Octane (FrankenPHP) 91.8 ms; people: Rust 2.3 ms, PHP-FPM (as deployed) 82.7 ms, PHP-FPM (tuned) 87.1 ms, Octane (FrankenPHP) 47.9 ms. 99th percentile (p99): home: Rust 3.0 ms, PHP-FPM (as deployed) 605 ms, PHP-FPM (tuned) 209 ms, Octane (FrankenPHP) 153 ms; calculate: Rust 4.5 ms, PHP-FPM (as deployed) 508 ms, PHP-FPM (tuned) 160 ms, Octane (FrankenPHP) 108 ms; decode: Rust 3.6 ms, PHP-FPM (as deployed) 546 ms, PHP-FPM (tuned) 202 ms, Octane (FrankenPHP) 159 ms; people: Rust 12.2 ms, PHP-FPM (as deployed) 430 ms, PHP-FPM (tuned) 202 ms, Octane (FrankenPHP) 163 ms.

## scaling

Line chart on a log scale of home throughput in req/s against concurrency (connections), one CPU. Rust 3,829 at 1, 4,531 at 10, 4,507 at 50; PHP-FPM (as deployed) 60.0 at 1, 77.0 at 10, 82.8 at 50; PHP-FPM (tuned) 111 at 1, 102 at 10, 108 at 50; Octane (FrankenPHP) 129 at 1, 128 at 10, 118 at 50. Line chart on a log scale of calculate throughput in req/s against concurrency (connections), one CPU. Rust 2,723 at 1, 3,076 at 10, 3,087 at 50; PHP-FPM (as deployed) 57.2 at 1, 75.7 at 10, 78.5 at 50; PHP-FPM (tuned) 111 at 1, 108 at 10, 111 at 50; Octane (FrankenPHP) 120 at 1, 120 at 10, 119 at 50. Line chart on a log scale of decode throughput in req/s against concurrency (connections), one CPU. Rust 3,148 at 1, 3,742 at 10, 3,671 at 50; PHP-FPM (as deployed) 53.1 at 1, 64.7 at 10, 68.1 at 50; PHP-FPM (tuned) 89.7 at 1, 88.4 at 10, 88.6 at 50; Octane (FrankenPHP) 102 at 1, 101 at 10, 99.9 at 50. Line chart on a log scale of people throughput in req/s against concurrency (connections), one CPU. Rust 1,955 at 1, 4,022 at 10; PHP-FPM (as deployed) 74.9 at 1, 98.1 at 10; PHP-FPM (tuned) 121 at 1, 127 at 10; Octane (FrankenPHP) 167 at 1, 162 at 10.

## memory

Grouped bar chart of anonymous memory in MiB per variant at one CPU: idle after start, then mean and peak under 10-connection load (the highest of the workloads). Rust idle 20 MiB, mean under load 20 MiB, peak 20 MiB; PHP-FPM (as deployed) idle 21 MiB, mean under load 24 MiB, peak 25 MiB; PHP-FPM (tuned) idle 23 MiB, mean under load 20 MiB, peak 21 MiB; Octane (FrankenPHP) idle 73 MiB, mean under load 65 MiB, peak 69 MiB.

## costs

Three horizontal bar panels per variant. Image size: Rust 130.2 MB, PHP-FPM (as deployed) 167.1 MB, PHP-FPM (tuned) 174.1 MB, Octane (FrankenPHP) 255.5 MB. Clean build time: Rust 122 s, PHP-FPM (as deployed) 59 s, PHP-FPM (tuned) 62 s, Octane (FrankenPHP) 25 s (the tuned image includes the deployed build it sits on). Local cold start to the first page at one CPU: Rust 0.27 s, PHP-FPM (as deployed) 0.44 s, PHP-FPM (tuned) 0.65 s, Octane (FrankenPHP) 1.53 s.

## cover

Title card reading "Laravel for Rust, first look", subtitle "the same app, measured against PHP", above the headline chart. Grouped bar chart on a log scale of throughput in req/s per workload at one CPU and 10 connections. home: Rust 4,531 req/s, PHP-FPM (as deployed) 77.0 req/s, PHP-FPM (tuned) 102 req/s, Octane (FrankenPHP) 128 req/s; calculate: Rust 3,076 req/s, PHP-FPM (as deployed) 75.7 req/s, PHP-FPM (tuned) 108 req/s, Octane (FrankenPHP) 120 req/s; decode: Rust 3,742 req/s, PHP-FPM (as deployed) 64.7 req/s, PHP-FPM (tuned) 88.4 req/s, Octane (FrankenPHP) 101 req/s; people: Rust 4,022 req/s, PHP-FPM (as deployed) 98.1 req/s, PHP-FPM (tuned) 127 req/s, Octane (FrankenPHP) 162 req/s.
