# Non-load metrics

Costs outside request handling, measured for the five variants (rust, php-fpm-deployed, php-fpm-tuned, php-octane-frankenphp, go) in one session on 2026-12-03, on the current locked images (PHP 8.4.28 in all three PHP images, Go showcase at `a46a903`). Raw values are in `results/static-five/images.json`, `results/static-five/coldstart.json` and `results/static-five/build.json`; the machine is in `results/machine.json`. Every run record carries a snapshot of the conditions (logical CPUs, load average, running containers).

The first measurement (2026-12-02, four variants, PHP images on 8.4.24 for the two FPM variants) stays as a record in `results/static/*.json`. Its figures are kept at the end of this document under "Previous measurement (2026-12-02)".

Reproduce with:

```sh
bench machine
bench static images --out results/static-five
bench static coldstart --cpuset 6,8 --runs 3 --out results/static-five
bench static build --runs 3 --out results/static-five
bench static report --out results/static-five     # prints the tables below from the JSON
```

The diagnostic variant `go-gomaxprocs1` is the same image as `go` and is not measured here. The session ran in two parts: images and cold start in one command, then the builds (a first attempt at the builds stopped at once because the working tree had no `build/` checkout of the sources; nothing had been built, and the cold start and image records are from the first command).

## Machine

Intel Core Ultra 7 155H, 16 cores and 22 threads (6 performance cores with two threads each, 8 efficiency cores, 2 low-power cores), 32 GB RAM (30.8 GiB), Ubuntu 24.04.5 LTS, kernel 7.0.0-44-generic, Docker 29.10.1 (overlay2, BuildKit 0.35.1, buildx 0.39.1), oha 1.17.0.

Before the session the machine was checked: load average 0.51, 0.98, 1.37 (1, 5, 15 minutes) at 17:02, no `docker stats` container above 1% CPU, and no go, compile or docker build processes from other work. During the cold start runs the load average (1 minute) was 1.4 to 2.0. During the builds it was 2 to 9.6 and mostly about 4.5; the builds themselves are most of that. The conditions snapshot in each record lists the same four unrelated containers (`nexus-compose-*`) as before. No benchmark container was left behind.

The whole session took about 4 min for images and cold start and 20 min for the builds.

## Summary

Sizes are decimal megabytes as `docker image ls` shows them, memory is MiB, times are medians of 3.

| Variant | Stored size | gzip of docker save |
|---|---|---|
| rust | 130.2 MB | 46.1 MB |
| php-fpm-deployed | 170.7 MB | 56.3 MB |
| php-fpm-tuned | 177.7 MB (+7.0 MB over deployed) | 57.6 MB (the deployed layers are 56.3 MB of it) |
| php-octane-frankenphp | 255.5 MB | 84.1 MB |
| go | 116.9 MB | 42.7 MB |

| Variant | Profile | First 200 on `/up` | First 200 on `/` | Idle memory (`docker stats`) | Idle anonymous memory |
|---|---|---|---|---|---|
| rust | free | 1.57 s | 1.66 s | 17.0 MiB | 16.5 MiB |
| rust | cpu1 | 0.28 s | 0.29 s | 17.0 MiB | 16.5 MiB |
| php-fpm-deployed | free | 2.86 s | 3.77 s | 42.9 MiB | 17.8 MiB |
| php-fpm-deployed | cpu1 | 0.38 s | 0.46 s | 42.7 MiB | 21.4 MiB |
| php-fpm-tuned | free | 4.48 s | 6.08 s | 52.2 MiB | 14.7 MiB |
| php-fpm-tuned | cpu1 | 0.53 s | 0.67 s | 57.7 MiB | 23.0 MiB |
| php-octane-frankenphp | free | 16.20 s | 17.99 s | 108.7 MiB | 69.5 MiB |
| php-octane-frankenphp | cpu1 | 1.38 s | 1.51 s | 108.2 MiB | 73.0 MiB |
| go | free | 2.27 s | 2.76 s | 23.6 MiB | 22.9 MiB |
| go | cpu1 | 0.29 s | 0.31 s | 23.1 MiB | 24.9 MiB |

| Variant | Clean build (wall clock) | Dependencies and downloads | App build |
|---|---|---|---|
| rust | 3 min 2 s | 84.6 s | 70.7 s |
| php-fpm-deployed | 1 min 14 s | no split | no split |
| php-fpm-tuned | 3 s on top of deployed (about 1 min 17 s in total) | no split | no split |
| php-octane-frankenphp | 38 s | no split | no split |
| go | 1 min 38 s | 57.5 s | 14.7 s |

Go is the smallest image (116.9 MB, 42.7 MB gzipped), 10% below Rust. It starts about as fast as Rust on `cpu1` (0.29 s on `/up`) and slower on `free` (2.27 s against 1.57 s). Its idle memory sits between Rust and the PHP images: 23.6 MiB in `docker stats` against 17.0 for Rust and 42.9 for deployed PHP. Rust still has the lightest anonymous memory. Rust has the longest clean build, about 2.4 times the Go build and 2.5 times the deployed PHP build.

Within 3 repetitions the cold start values are tight (the largest spread is the Go `free` start, 2.20 to 2.29 s, and the Rust `free` start, 1.40 to 1.71 s). The build times spread more than before: deployed PHP 70 to 81 s, Octane 36 to 44 s, Go 97 to 107 s; Rust is tight at 180 to 182 s.

### Changes above 10% from the previous figures

Only the variants measured before (rust and the three PHP variants) are compared. Everything else in the cold start and image tables moved by 10% or less (the largest are Rust `cpu1` `/` at +7%, the deployed PHP `cpu1` `/up` at +5% and the deployed PHP image size at +2.2%).

| Figure | Old (2026-12-02) | New (2026-12-03) | Change |
|---|---|---|---|
| rust clean build | 2 min 2 s (121.7 s) | 3 min 2 s (181.8 s) | +49% |
| rust build, dependency part | 39.3 s | 84.6 s | +115% |
| rust build, app crate and link | 74.9 s | 70.7 s | -5.6% (within 10%) |
| php-fpm-deployed clean build | 59.0 s | 74.4 s | +26% |
| php-octane-frankenphp clean build | 24.8 s | 38.3 s | +54% |
| rust `cpu1` idle anonymous memory | 20.1 MiB | 16.5 MiB | -18% |

The three build changes sit in steps that download or compile, and the Rust app crate step did not move (the dependency part of the Rust build did). The cause is not isolated by this run. The load average during the builds was about 4.5 in both measurements and the same four unrelated containers were running. The builds were tight within each session (Rust 180 to 182 s now, 115 to 122 s before), so the shift is between the sessions, not noise inside one. The build times are a measurement of this machine on this day.

The Rust `cpu1` anonymous memory is a quantised value that flips between 16.5 and 20.1 to 20.4 MiB from run to run (old runs 20.1, 20.1, 16.5; new runs 16.5, 16.5, 20.4), so the median moved with which two of the three runs landed on the same value. It is the same size of effect as the one-repetition spread, not a change in the app.

The PHP 8.4.24 caveat on the old PHP figures is replaced: the images measured here report PHP 8.4.28 (`php -v` in each of the three PHP images). The image size of the two FPM images grew by 3.6 MB (+2.2%) with the patch release, which confirms the old note that sizes would hardly move; start times and memory did not move beyond 10% either.

## Method

### Image size

`size_bytes` is `docker image inspect` `Size`: the uncompressed size of all layers, as stored. `compressed_bytes` is the byte count of `docker save IMAGE | gzip -c`. It is a stand-in for the compressed size in a registry (registries compress layer by layer, so it is close to that figure and not identical).

`php-fpm-tuned` is a Dockerfile layer on the deployed image. The 174.1 MB it shows includes all 167.1 MB of the deployed image; the layer adds 7.0 MB. Its compressed figure likewise contains the deployed layers.

### Cold start

The clock starts just before the `docker run -d` call and stops at the first `200` on `/up`. The harness then requests `/` straight away and records the first `200` on that too, measured from the same start. The `/` figure is therefore the first real page after the app reports ready, and any lazy work the first page triggers is inside it. Polling interval is 20 ms. Every request sends `Host: localhost` (the Rust app answers 400 to other hosts on `/`).

Each repetition starts a fresh container. Repetitions run round by round across all variants and profiles, so slow drift on the machine touches every variant alike. Image layers were already local, so the numbers exclude pulling.

Profiles: `free` is `--cpus=0.1 --memory=512m`, `cpu1` is `--cpus=1`. The PHP variants use their per-profile worker settings; Go and Rust have no worker settings from `bench/variants.py`.

What the start includes differs by design. The Rust entrypoint migrates and seeds SQLite at every start. `php-fpm-tuned` runs `config:cache` at start. `php-octane-frankenphp` runs `config:cache`, `route:cache`, `view:cache` and `event:cache` at start before Octane boots, which at 0.1 CPU takes 16 s.

### Idle memory

Sampled 2 s after the first `200` on `/`, with `docker stats --no-stream`. `docker stats` reports cgroup usage minus inactive file cache, so for the PHP images it still contains active page cache from reading the codebase. The anonymous memory column is the `anon` line of the container's cgroup `memory.stat` and is the closest figure to resident set size. Memory under load belongs to the load matrix (ticket 06).

### Clean build time

Method: `docker build --no-cache --progress=plain`, with no `--pull`, tagged `bench-timing/<variant>:<n>` and removed straight afterwards. The cache is ignored through the flag, so no builder cache, image or volume on the machine was pruned or removed (the host builder cache holds 175 GB of unrelated work). The benchmarked images are untouched.

Every `RUN` step executes again, so downloads belong to the measurement: apk and apt packages, composer packages, npm packages, the Tailwind CLI, crates, and the Rust dataset download. Base images were already on the machine and are not re-pulled, so that first pull is outside these numbers. Remote `ADD` steps (the four dataset files in the PHP Dockerfiles) show as cached even under `--no-cache`, because BuildKit revalidates a remote file by its checksum instead of fetching it again; they took 0.1 to 0.4 s each.

Builds are not pinned to a cpuset: a release build uses whatever the host gives it, here 22 threads.

The Go build splits at the header of the `RUN CGO_ENABLED=0 go build` step, because `go build` prints nothing: the dependency part is the sum of the builder steps before it (`go mod download` and the CSS step that downloads the Tailwind CLI), the app part is the `go build` step. The step also compiles the `go.laravel.com` packages and the other modules the app imports, because the build cache is empty in a clean build, so the split is download against build and not framework against app. The dataset stage (apt and the dataset download, about 40 s) runs in parallel with the builder stage.

The Rust build splits at the `Compiling codice-fiscale-studio` line of the single `RUN` that does the CSS and `cargo build`: median 84.6 s before it (downloads and compiling dependencies including the `laravel-rust` crates) and 70.7 s from it (the app crate and link); the first measurement had 39.3 s and 74.9 s. The split comes from cargo's own timestamps in the BuildKit log; the dependency part includes the crate and CSS CLI downloads. The dataset stage (7 s of apt plus the dataset download) runs in parallel with the cargo step, which was most of the wall clock of the build.

`php-fpm-tuned` is built on top of `php-fpm-deployed`. Its 3 s is the overlay alone; the base image was reused. A clean build from nothing is the deployed time plus 3 s.

## CPU pinning (harness setting)

`--cpuset CPUS` on `bench run`, `bench parity` and `bench static coldstart` adds `--cpuset-cpus=CPUS` to the container's `docker run`, next to the profile's `--cpus` quota. The setting is `Harness.cpuset` in `bench/runner.py` and is recorded in each run's provenance. Ticket 06 reuses it unchanged. Without the flag the kernel schedules freely.

The cold start measurements (both sessions) used `--cpuset 6,8`: one thread on each of two performance cores (core ids 3 and 4, 4.5 GHz) with idle sibling threads at selection time. The quota still limits CPU time, so `cpu1` is one CPU of time on two pinned CPUs and `free` is a tenth. Pinning keeps the container off the efficiency cores and away from the busier CPUs; it cannot keep other processes off those two CPUs, so the load average is recorded next to each run.

`oha` is not pinned. Before the load matrix, pick a cpuset for the containers and consider a disjoint one for `oha` (for example `taskset -c 0-1`).

## Previous measurement (2026-12-02)

Four variants, measured on 2026-12-02 with the two FPM images on PHP 8.4.24 (Octane was on 8.4.28). The records are `results/static/images.json`, `results/static/coldstart.json` and `results/static/build.json`, left unchanged. During those cold start runs the load average was 3 to 5 and during the builds 6 to 15.

| Variant | Stored size | gzip of docker save | Clean build |
|---|---|---|---|
| rust | 130.2 MB | 46.1 MB | 2 min 2 s |
| php-fpm-deployed | 167.1 MB | 55.1 MB | 59 s |
| php-fpm-tuned | 174.1 MB | 56.5 MB | 3 s on top of deployed |
| php-octane-frankenphp | 255.5 MB | 84.1 MB | 25 s |

| Variant | Profile | `/up` | `/` | `docker stats` | Anonymous |
|---|---|---|---|---|---|
| rust | free | 1.59 s | 1.69 s | 17.0 MiB | 16.5 MiB |
| rust | cpu1 | 0.26 s | 0.27 s | 17.0 MiB | 20.1 MiB |
| php-fpm-deployed | free | 2.85 s | 3.76 s | 42.7 MiB | 17.8 MiB |
| php-fpm-deployed | cpu1 | 0.36 s | 0.44 s | 42.7 MiB | 21.4 MiB |
| php-fpm-tuned | free | 4.63 s | 6.03 s | 52.2 MiB | 14.6 MiB |
| php-fpm-tuned | cpu1 | 0.52 s | 0.65 s | 57.6 MiB | 23.0 MiB |
| php-octane-frankenphp | free | 16.24 s | 18.04 s | 108.8 MiB | 69.7 MiB |
| php-octane-frankenphp | cpu1 | 1.40 s | 1.53 s | 108.4 MiB | 73.4 MiB |
