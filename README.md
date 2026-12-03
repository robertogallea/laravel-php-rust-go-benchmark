# laravel-php-rust-go-benchmark

The benchmark behind the post [Laravel for Rust, first look: the same app, measured against PHP](https://robertogallea.com/posts/development/laravel-for-rust-first-look). The post is not live yet, so the link will not resolve until it is published.

It measures one app built once per stack: the Laravel PHP showcase of [`laravel-codicefiscale`](https://github.com/robertogallea/laravel-codicefiscale-showcase) and its twin on [Laravel for Rust](https://github.com/laravel/rust-framework) (`laravel-rust` 0.1.4), [`laravel-codicefiscale-rs-showcase`](https://github.com/robertogallea/laravel-codicefiscale-rs-showcase). The Laravel Go showcase ([`laravel-codicefiscale-go-showcase`](https://github.com/robertogallea/laravel-codicefiscale-go-showcase), `go.laravel.com` v0.1.1) is the fifth variant, a plain entry in `bench/variants.py` and `bench/sources.py`.
Each variant is built into a container from a pinned commit of the showcase repos and measured with [oha](https://github.com/hatoo/oha).
The harness is Python and never modifies the showcase repos.

## Variants

- `rust`: the Rust showcase on `laravel-rust` 0.1.4, as its own Dockerfile builds it.
- `php-fpm-deployed`: the PHP showcase as it runs on Render (PHP 8.4.28, FPM and nginx, database sessions and cache).
- `php-fpm-tuned`: the same image with standard production settings (opcache without timestamp checks, JIT, Laravel caches, static FPM pool, file sessions).
- `php-octane-frankenphp`: the same PHP revision on Laravel Octane and FrankenPHP.
- `go`: the Go showcase on Laravel Go (`go.laravel.com` v0.1.1, Go 1.27.1), as its own Dockerfile builds it.

Every setting that differs is listed in `docs/variants.md` and `overlays/*/README.md`.
Pinned commits are in `sources.lock.json` and `docs/setup-notes.md`.

## Workloads

Four requests, defined once in `bench/workloads.py`: the home page `/`, a decode (`/?mode=decode&cf=RSSMRA85D12F205O`), `/people`, and calculate (a form POST on Rust, a Livewire call on PHP).
`bench parity` checks before any load that every variant returns the same values on every workload; the results are in `docs/parity.md`.

## Protocols

Both protocols run each variant against each workload at concurrency 1, 10 and 50, three runs per cell, and report the median.
Profiles: `cpu1` (`--cpus=1`) and `free` (`--cpus=0.1 --memory=512m`).
Container and load generator are pinned to disjoint CPUs (`--cpuset`, `--oha-cpuset`) so they do not compete.

- Full: 30 s warm-up, 60 s measured window, a fresh container per run.
- Quick: 10 s warm-up, 15 s window, one warm container per variant, workload and profile with the three concurrencies interleaved. Records carry `"protocol": "quick"` and live in `results/quick/raw/`.

Which data the post uses: the full protocol. All 288 runs are done and sit in `results/raw/`; `docs/load-results.md` has the method, the medians and the comparison with the quick run.
The quick protocol records in `results/quick/raw/` and `docs/load-results-quick.md` are kept as the first draft.

## Prerequisites

- Linux with Docker and BuildKit.
- [oha](https://github.com/hatoo/oha) 1.17.0 on `PATH`.
- Python 3.12+ and [uv](https://docs.astral.sh/uv/).
- The showcase repos cloned next to this one (or point `BENCH_SHOWCASES_DIR` at the directory that holds them): `laravel-codicefiscale-showcase` and `laravel-codicefiscale-rs-showcase`.
- The PHP image needs a Flux Pro licence. The PHP showcase depends on `livewire/flux-pro`, served from the private registry `composer.fluxui.dev`. `bench build` passes the showcase's own `auth.json` (composer `http-basic` credentials for that registry) to the build as the BuildKit secret `composer_auth`, read from its original path and never copied into this repo or the image layers.

Without a Flux Pro licence the three PHP variants cannot be built and the Rust variant can still be built and run, so a reader can reproduce the Rust numbers and check the PHP numbers against the raw records in this repo, and cannot rebuild the PHP images.

## Commands, in order

```sh
uv venv .venv && uv pip install -e '.[dev]' -p .venv/bin/python
source .venv/bin/activate
pytest                      # harness tests
bench machine               # CPU, RAM, OS, Docker and oha versions -> results/machine.json
bench lock                  # pin each showcase ref to a commit -> sources.lock.json
bench prepare               # git archive the pinned commits into build/
bench build                 # docker build every variant (PHP variants need the Flux Pro auth.json)
bench parity --cpuset 6,8   # fail on any value mismatch between variants -> results/parity.json
bench leakcheck http://127.0.0.1:38001   # request state leaking between clients (Octane)
bench verify --container NAME            # opcache, JIT and caches inside a running php-fpm-tuned container
bench run --quick --cpuset 6,8 --oha-cpuset 0,1,3 --profiles cpu1   # quick protocol -> results/quick/raw/
bench run --cpuset 6,8 --oha-cpuset 0,1,3                           # full protocol -> results/raw/ (resumable)
bench summarize             # raw records -> medians, spread and flags (CSV, JSON, markdown tables)
bench static images|coldstart|build|report   # non-load metrics -> results/static-five/
bench render check|cold|warm|report          # light probes of the live Render services -> results/render/
bench figures --dataset full   # raw JSON -> figures/full/
bench figures --dataset full-five   # original PHP/Rust records + Go from results/full-go, statics from results/static-five -> figures/full-five/
```

Adjust the CPU numbers to your machine; the three sets must not overlap.
`bench run --help` lists the flags that narrow the matrix (`--variants`, `--workloads`, `--profiles`, `--concurrencies`, `--runs`, `--warmup`, `--duration`).
`bench run` and `bench parity` take `--port` and `--prefix` so parallel runs do not collide.

## Where things are

- `results/raw/`: full-protocol records, one JSON per run (oha output plus variant, workload, profile, concurrency, run, commits, tool versions, timestamp, machine conditions).
- `results/quick/raw/`: quick-protocol records, same shape.
- `results/static-five/` (current) and `results/static/` (first measurement): image sizes, cold start, idle memory and clean build times; `docs/non-load-metrics.md` has the method and results.
- `results/render/`: the live Render probes; `docs/render-check.md` has the method and results.
- `results/sweeps/`: FPM worker sweeps from `scripts/fpm-sweep.sh`.
- `results/machine.json`, `results/parity.json`: machine specs and parity results.
- `figures/`: charts generated by `bench chart` from the raw records.
- `logs/`: run logs (`full-run.log`, `full-go-run.log`, `quick-run.log`). Docker build logs are ignored by git.
- `docs/`: `variants.md`, `setup-notes.md`, `parity.md`, `non-load-metrics.md`, `render-check.md`.
- `bench/`: the harness; `tests/`: its tests; `overlays/`: Dockerfile overlays for the tuned and Octane variants.

## Machine

Intel Core Ultra 7 155H (16 cores, 22 threads), 32 GB RAM, Ubuntu 24.04.5 LTS, kernel 7.0.0-44-generic, Docker 29.10.1, oha 1.17.0 (`results/machine.json`).
Containers ran on CPUs 6 and 8, oha on CPUs 0, 1 and 3.

## Caveats

- All numbers come from one machine. Each cell has three runs and `bench summarize` reports the median, the spread and flags cells with a large spread.
- The machine was not idle. Each raw record stores the load average and the containers running at the time.
- The Rust showcase runs `laravel-rust` 0.1.4 from an unmerged pull request of the showcase repo (`deps/laravel-rust-0.1.4`).
- Calculate replays one fixed request per container, prepared once from the live page, so its session and CSRF token are reused.
- The birthplace dataset comes from a mutable release mirror; `docs/setup-notes.md` records the hashes of this run.
- Non-load metrics in `docs/non-load-metrics.md` were measured on 2026-12-03 on the same locked images as the load runs (PHP 8.4.28).
- The Render probes ran from Italy against free-tier services and say nothing about the local numbers.
- `APP_KEY` in the containers is a fixed throwaway value (`base64:` followed by zeros) used only for local runs.

## Licence

MIT, see `LICENSE`.
