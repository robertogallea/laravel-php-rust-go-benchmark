# laravel-php-vs-rust-benchmark

Benchmark harness for the same app on two stacks: the Laravel PHP showcase of `laravel-codicefiscale` and its twin on Laravel for Rust (`laravel-rust` 0.1.4). Each variant is built into a container from a pinned commit and measured with [oha](https://github.com/hatoo/oha).

Status: tracer bullet. One cell (`/`, profile `cpu1`, 10 connections) runs end to end for `rust` and `php-fpm-deployed`. The rest of the matrix follows.

## Setup

```sh
uv venv .venv && uv pip install -e '.[dev]' -p .venv/bin/python
# oha 1.17.0 on PATH, Docker with BuildKit
```

## Commands

```sh
bench lock       # pin each showcase ref to a commit -> sources.lock.json
bench prepare    # git archive the pinned commits into build/ (showcase repos are never modified)
bench build      # docker build every variant; the PHP image gets composer_auth as a build secret read from its original path
bench run        # run cells; defaults to the full protocol
bench parity     # start each variant, run the four workloads once, fail on a value mismatch; writes results/parity.json
bench leakcheck http://127.0.0.1:38001   # request state leaking between clients (Octane)
bench verify --container NAME   # opcache/JIT/caches inside a running php-fpm-tuned container
bench machine    # CPU, RAM, OS, Docker and oha versions -> results/machine.json
bench static images|coldstart|build|report   # non-load metrics -> results/static/; see docs/non-load-metrics.md
bench chart      # raw JSON -> figures/latency-<workload>-<profile>-c<N>.png
pytest           # harness tests
```

The one-cell smoke run:

```sh
bench run --variants rust php-fpm-deployed --workloads home --profiles cpu1 --concurrencies 10 --runs 1 --warmup 5 --duration 15
bench chart --workload home --profile cpu1 --concurrency 10
```

## Protocol (`bench/protocol.py`)

Warm-up 30 s, measured 60 s, profiles `free` (`--cpus=0.1 --memory=512m`) and `cpu1` (`--cpus=1`), concurrency 1/10/50, 3 runs, median. `bench run` and `bench parity` take `--port` and `--prefix` (container name prefix) so parallel runs do not collide.

`bench run`, `bench parity` and `bench static coldstart` take `--cpuset 6,8` (a `--cpuset-cpus` pin for the container; see `docs/non-load-metrics.md`).

`bench run` with no flags runs all of it; flags narrow the cell and shorten the durations.

## Layout

- `bench/variants.py`: variants as data (source, env, port, health path).
- `bench/workloads.py`: workloads and their fixed inputs, defined once.
- `bench/sources.py`: pinned source revisions; `sources.lock.json` holds the commits.
- `bench/runner.py`: starts the container, waits for `/up`, warms up, measures, saves, removes the container.
- `bench/records.py`: one raw record per run (oha JSON plus variant, workload, profile, concurrency, run index, commits, tool versions, timestamp) in `results/raw/`.
- `bench/results.py`, `bench/chart.py`: oha parsing, medians, charts.
- `bench/observe.py`, `bench/parity.py`: what each response means, and the parity check built on it.
- `bench/http.py`: the small HTTP client that prepares and replays requests.
- `docs/parity.md`: parity results, response sizes and the `/` size gap.
- `overlays/php-octane/`: build overlay for `php-octane-frankenphp` (Laravel Octane on FrankenPHP); its README lists every change against the showcase Dockerfile.
- `bench/leakcheck.py`: the leak and Livewire checks behind `bench leakcheck`.
- `overlays/php-fpm-tuned/`: the tuned PHP variant, a Dockerfile layer on the deployed image; `docs/variants.md` lists every setting and why.
- `bench/static.py`, `bench/machine.py`: the non-load measurements, the machine and conditions records; `docs/non-load-metrics.md` has the results and method.
- `docs/setup-notes.md`: dataset and `/people` parity, and the harness-level deviations from the showcases' own images.

`results/raw/` currently holds the smoke run (5 s warm-up, 15 s measured, 1 run).
