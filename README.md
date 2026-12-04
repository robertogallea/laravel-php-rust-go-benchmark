# laravel-php-rust-go-benchmark

The benchmark behind the post "Laravel for Rust and Go, first look: the same app, measured against PHP" on robertogallea.com. The post is at [robertogallea.com/posts/development/laravel-for-rust-and-go-first-look](https://robertogallea.com/posts/development/laravel-for-rust-and-go-first-look).

It measures one app built once per stack, three stacks in all, and compares five variants of it.

## Stacks and showcases

| Stack | Showcase repo | Live on Render | Framework |
|---|---|---|---|
| PHP | [`laravel-codicefiscale-showcase`](https://github.com/robertogallea/laravel-codicefiscale-showcase) | [laravel-codicefiscale-showcase.onrender.com](https://laravel-codicefiscale-showcase.onrender.com/) | Laravel 13.25.0 on PHP 8.4.28 |
| Rust | [`laravel-codicefiscale-rs-showcase`](https://github.com/robertogallea/laravel-codicefiscale-rs-showcase) | [laravel-codicefiscale-rs-showcase.onrender.com](https://laravel-codicefiscale-rs-showcase.onrender.com/) | [Laravel for Rust](https://github.com/laravel/rust-framework) (`laravel-rust` 0.1.4) |
| Go | [`laravel-codicefiscale-go-showcase`](https://github.com/robertogallea/laravel-codicefiscale-go-showcase) | [laravel-codicefiscale-go-showcase.onrender.com](https://laravel-codicefiscale-go-showcase.onrender.com/) | [Laravel Go](https://github.com/laravel/go) (`go.laravel.com` v0.1.1, Go 1.27.1) |

The app computes and decodes the Italian codice fiscale. The domain logic comes from a library per stack: the PHP package `laravel-codicefiscale`, the Rust crates in [`laravel-codicefiscale-rs`](https://github.com/robertogallea/laravel-codicefiscale-rs) and the Go module [`laravel-codicefiscale-go`](https://github.com/robertogallea/laravel-codicefiscale-go).

Pinned versions (`sources.lock.json`, `docs/setup-notes.md`): Laravel 13.25.0, PHP 8.4.28, `laravel-rust` 0.1.4, `go.laravel.com` v0.1.1, Go 1.27.1, oha 1.17.0.
The pinned showcase commits are PHP `ba601b0`, Rust `7f59eb9` and Go `a46a903`.

## Variants

Five variants take part in the matrix. Each is built into a container from the pinned commit of a showcase repo and measured with [oha](https://github.com/hatoo/oha).
The harness is Python and never modifies the showcase repos.

- `rust`: the Rust showcase on `laravel-rust` 0.1.4, as its own Dockerfile builds it.
- `go`: the Go showcase on Laravel Go (`go.laravel.com` v0.1.1, Go 1.27.1), as its own Dockerfile builds it.
- `php-fpm-deployed`: the PHP showcase as it runs on Render (PHP 8.4.28, FPM and nginx, database sessions and cache).
- `php-fpm-tuned`: the same image with standard production settings (opcache without timestamp checks, JIT, Laravel caches, static FPM pool, file sessions).
- `php-octane-frankenphp`: the same PHP revision on Laravel Octane and FrankenPHP.

A sixth entry, `go-gomaxprocs1`, is a diagnostic. It is the same Go image started with `GOMAXPROCS=1`, it explains Go's tail latency under one CPU, it sits outside the matrix and never appears in the figures (`docs/go-gomaxprocs1.md`).

Every setting that differs is listed in `docs/variants.md` and `overlays/*/README.md`.
Figures and tables list the variants in the order Rust, Go, PHP-FPM (as deployed), PHP-FPM (tuned), Octane (FrankenPHP). That presentation order (`PRESENTATION_ORDER` in `bench/figdata.py`) is separate from the run plan, which follows `VARIANTS` in `bench/variants.py`.

## Workloads

Four requests, defined once in `bench/workloads.py`: the home page `/`, a decode (`/?mode=decode&cf=RSSMRA85D12F205O`), `/people`, and calculate (a form POST on Rust and Go, a Livewire call on PHP).
`bench parity` checks before any load that every variant returns the same values on every workload; the results are in `docs/parity.md`.

## Method

Each variant runs against each workload at concurrency 1, 10 and 50, three runs per cell, and the report is the median.
Profiles: `cpu1` (`--cpus=1`) and `free` (`--cpus=0.1 --memory=512m`).
Container and load generator are pinned to disjoint CPUs (`--cpuset`, `--oha-cpuset`) so they do not compete.

- Full protocol: 30 s warm-up, 60 s measured window, a fresh container per run.
- Quick protocol: 10 s warm-up, 15 s window, one warm container per variant, workload and profile with the three concurrencies interleaved. Records carry `"protocol": "quick"`. It was the first draft.

Non-load metrics (image size, clean build time, cold start, idle memory) are measured separately (`bench static`, `docs/non-load-metrics.md`), and the live Render services get light probes (`bench render`).

## The Go addition and the anchor

The first full run covered four variants: 288 runs, all done, in `results/raw/` (`docs/load-results.md`).
Go was added later, on the same machine but in a different session. To know whether the two sessions are comparable, the Rust variant was run again in the same session as Go, as an anchor: 144 runs, 48 cells (Go and Rust, 4 workloads, 2 profiles, 3 concurrencies, 3 runs).
The rule: the new Rust median req/s of every cell must sit within 10% of the original median, or within 20% for the cells that were flagged for spread in the original run.
The verdict is PASS, 24 of 24 cells (`docs/anchor.md`, `results/anchor.json`); the largest deviation is +5.4%.
Because the anchor holds, the published Rust and PHP numbers come from the original 288 runs, and the Go numbers (`docs/load-results-go.md`) are comparable with them.

## Datasets

- `results/raw/`: the original 288 full-protocol runs of the four PHP and Rust variants, one JSON per run (oha output plus variant, workload, profile, concurrency, run, commits, tool versions, timestamp, machine conditions).
- `results/full-go/`: the Go runs plus the Rust anchor re-run (144 records in `raw/`, summaries beside it).
- `results/diag-gomaxprocs1/`: the 24 records of the `go-gomaxprocs1` diagnostic and 16 counter captures (CFS throttling).
- `results/static-five/`: image sizes, cold start, idle memory and clean build times of the five variants on the locked images. `results/static/` is the first measurement, kept as a record.
- `results/render-go/`: probes of the three live Render services (cold starts and warm latency). `results/render/` is the earlier two-service probe.
- `results/quick/raw/`: the quick-protocol draft.

## Figures

`figures/full-five/` holds the figures of the post: `headline.png`, `latency.png`, `free.png`, `memory.png`, `costs.png`, `scaling.png`, the cover `cover.jpg`, `ALT.md` (alt texts with the numbers) and `tables.md`.
`figures/full/` is the 2 December record of the four-variant figures, kept as it was.
One command regenerates the five-variant figures from the committed records:

```sh
bench figures --dataset full-five
```

The dataset takes the PHP and Rust records from `results/raw`, Go from `results/full-go`, statics from `results/static-five` and the Render tables from `results/render-go`.

`--lang it` draws the same figures with Italian words and number formats and writes them beside the English ones as `headline.it.png`, `cover.it.jpg`, `ALT.it.md` and so on. The English files are never touched, and regenerating them gives byte-identical output.

```sh
bench figures --dataset full-five --lang it
```

## Prerequisites

- Linux with Docker and BuildKit.
- [oha](https://github.com/hatoo/oha) 1.17.0 on `PATH`.
- Python 3.12+ and [uv](https://docs.astral.sh/uv/).
- The showcase repos cloned next to this one (or point `BENCH_SHOWCASES_DIR` at the directory that holds them): `laravel-codicefiscale-showcase`, `laravel-codicefiscale-rs-showcase` and `laravel-codicefiscale-go-showcase`.
- The PHP image needs a Flux Pro licence. The PHP showcase depends on `livewire/flux-pro`, served from the private registry `composer.fluxui.dev`. `bench build` passes the showcase's own `auth.json` (composer `http-basic` credentials for that registry) to the build as the BuildKit secret `composer_auth`, read from its original path and never copied into this repo or the image layers.

Without a Flux Pro licence the three PHP variants cannot be built and the Rust and Go variants can still be built and run, so a reader can reproduce the Rust and Go numbers and check the PHP numbers against the raw records in this repo, and cannot rebuild the PHP images.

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
bench run --cpuset 6,8 --oha-cpuset 0,1,3                           # full protocol -> results/raw/ (resumable); add --variants go rust --out results/full-go/raw for the Go session
bench summarize             # raw records -> medians, spread and flags (CSV, JSON, markdown tables)
bench static images|coldstart|build|report   # non-load metrics -> results/static-five/
bench render check|cold|warm|report          # light probes of the live Render services -> results/render/ (the three-service run used --out results/render-go)
bench figures --dataset full   # raw JSON -> figures/full/
bench figures --dataset full-five   # original PHP/Rust records + Go from results/full-go, statics from results/static-five -> figures/full-five/
```

Adjust the CPU numbers to your machine; the three sets must not overlap.
`bench run --help` lists the flags that narrow the matrix (`--variants`, `--workloads`, `--profiles`, `--concurrencies`, `--runs`, `--warmup`, `--duration`).
`bench run` and `bench parity` take `--port` and `--prefix` so parallel runs do not collide.

## Where else things are

- `results/sweeps/`: FPM worker sweeps from `scripts/fpm-sweep.sh`.
- `results/machine.json`, `results/parity.json`, `results/anchor.json`: machine specs, parity results and the anchor comparison.
- `results/load-summary.*`, `results/load-tables.md`: summaries of the original 288 runs.
- `logs/`: run logs (`full-run.log`, `full-go-run.log`, `diag-gomaxprocs1-run.log`, `quick-run.log`). Paths in them are relative to the repo root. Docker build logs are ignored by git.
- `docs/`: `variants.md`, `setup-notes.md`, `parity.md`, `load-results.md`, `load-results-go.md`, `anchor.md`, `go-gomaxprocs1.md`, `non-load-metrics.md`, `render-check.md`, `render-check-go.md`.
- `bench/`: the harness; `tests/`: its tests; `overlays/`: Dockerfile overlays for the tuned and Octane variants.

## Machine

Intel Core Ultra 7 155H (16 cores, 22 threads), 32 GB RAM, Ubuntu 24.04.5 LTS, kernel 7.0.0-44-generic, Docker 29.10.1, oha 1.17.0 (`results/machine.json`).
Containers ran on CPUs 6 and 8, oha on CPUs 0, 1 and 3.

## Caveats

- All numbers come from one machine. The Go runs were taken in a later session than the PHP and Rust runs; the Rust anchor is what ties the two together. Each cell has three runs and `bench summarize` reports the median, the spread and flags cells with a large spread.
- The machine was not idle. Each raw record stores the load average and the containers running at the time.
- The Rust showcase runs `laravel-rust` 0.1.4 from an unmerged pull request of the showcase repo (`deps/laravel-rust-0.1.4`).
- Calculate replays one fixed request per container, prepared once from the live page, so its session and CSRF token are reused.
- The birthplace dataset comes from a mutable release mirror; `docs/setup-notes.md` records the hashes of this run.
- Non-load metrics in `docs/non-load-metrics.md` were measured on 2026-12-03 on the same locked images as the load runs (PHP 8.4.28).
- The Render probes ran from Italy against free-tier services and say nothing about the local numbers.
- `APP_KEY` in the containers is a fixed throwaway value (`base64:` followed by zeros) used only for local runs.

## Licence

MIT, see `LICENSE`.
