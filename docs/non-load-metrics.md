# Non-load metrics

Costs outside request handling, measured for every variant on 2026-12-02. Raw values are in `results/static/images.json`, `results/static/coldstart.json` and `results/static/build.json`; the machine is in `results/machine.json`. Every run record carries a snapshot of the conditions (logical CPUs, load average, running containers).

Reproduce with:

```sh
bench machine
bench static images
bench static coldstart --cpuset 6,8 --runs 3
bench static build --runs 3
bench static report     # prints the tables below from the JSON
```

## Machine

Intel Core Ultra 7 155H, 16 cores and 22 threads (6 performance cores with two threads each, 8 efficiency cores, 2 low-power cores), 33 GB RAM (30.8 GiB), Ubuntu 24.04.5 LTS, kernel 7.0.0-44-generic, Docker 29.10.1 (overlay2, BuildKit 0.35.1, buildx 0.39.1), oha 1.17.0.

The machine is shared. `nproc` is 22. During the cold start runs the load average was 3 to 5, and during the builds 6 to 15 (the builds themselves are most of that). Four unrelated containers (`nexus-compose-mcpo-1`, `-open-webui-1`, `-postgres-1`, `-neo4j-1`) were running throughout and were not touched. No benchmark container was left behind.

## Summary

Sizes are decimal megabytes as `docker image ls` shows them, memory is MiB, times are medians of 3.

| Variant | Stored size | gzip of docker save | Clean build |
|---|---|---|---|
| rust | 130.2 MB | 46.1 MB | 2 min 2 s |
| php-fpm-deployed | 167.1 MB | 55.1 MB | 59 s |
| php-fpm-tuned | 174.1 MB (+7.0 MB over deployed) | 56.5 MB (the deployed layers are 55.1 MB of it) | 3 s on top of deployed, about 1 min 2 s in total |
| php-octane-frankenphp | 255.5 MB | 84.1 MB | 25 s |

| Variant | Profile | First 200 on `/up` | First 200 on `/` | Idle memory (`docker stats`) | Idle anonymous memory |
|---|---|---|---|---|---|
| rust | free | 1.59 s | 1.69 s | 17.0 MiB | 16.5 MiB |
| rust | cpu1 | 0.26 s | 0.27 s | 17.0 MiB | 20.1 MiB |
| php-fpm-deployed | free | 2.85 s | 3.76 s | 42.7 MiB | 17.8 MiB |
| php-fpm-deployed | cpu1 | 0.36 s | 0.44 s | 42.7 MiB | 21.4 MiB |
| php-fpm-tuned | free | 4.63 s | 6.03 s | 52.2 MiB | 14.6 MiB |
| php-fpm-tuned | cpu1 | 0.52 s | 0.65 s | 57.6 MiB | 23.0 MiB |
| php-octane-frankenphp | free | 16.24 s | 18.04 s | 108.8 MiB | 69.7 MiB |
| php-octane-frankenphp | cpu1 | 1.40 s | 1.53 s | 108.4 MiB | 73.4 MiB |

Rust is the smallest image, the quickest to start and the lightest in memory. Its clean build takes about twice as long as the deployed PHP image and about five times as long as the Octane image.

Within 3 repetitions the cold start values are tight (the largest spread is the Rust `cpu1` start, 0.25 to 0.41 s); the build times spread by about 10% or less (Rust 115 to 122 s, deployed PHP 58 to 65 s).

## Method

### Image size

`size_bytes` is `docker image inspect` `Size`: the uncompressed size of all layers, as stored. `compressed_bytes` is the byte count of `docker save IMAGE | gzip -c`. It is a stand-in for the compressed size in a registry (registries compress layer by layer, so it is close to that figure and not identical).

`php-fpm-tuned` is a Dockerfile layer on the deployed image. The 174.1 MB it shows includes all 167.1 MB of the deployed image; the layer adds 7.0 MB. Its compressed figure likewise contains the deployed layers.

### Cold start

The clock starts just before the `docker run -d` call and stops at the first `200` on `/up`. The harness then requests `/` straight away and records the first `200` on that too, measured from the same start. The `/` figure is therefore the first real page after the app reports ready, and any lazy work the first page triggers is inside it. Polling interval is 20 ms. Every request sends `Host: localhost` (the Rust app answers 400 to other hosts on `/`).

Each repetition starts a fresh container. Repetitions run round by round across all variants and profiles, so slow drift on the machine touches every variant alike. Image layers were already local, so the numbers exclude pulling.

Profiles: `free` is `--cpus=0.1 --memory=512m`, `cpu1` is `--cpus=1`. The PHP variants use their per-profile worker settings from `bench/variants.py`.

What the start includes differs by design. The Rust entrypoint migrates and seeds SQLite at every start. `php-fpm-tuned` runs `config:cache` at start. `php-octane-frankenphp` runs `config:cache`, `route:cache`, `view:cache` and `event:cache` at start before Octane boots, which at 0.1 CPU takes 16 s.

### Idle memory

Sampled 2 s after the first `200` on `/`, with `docker stats --no-stream`. `docker stats` reports cgroup usage minus inactive file cache, so for the PHP images it still contains active page cache from reading the codebase. The anonymous memory column is the `anon` line of the container's cgroup `memory.stat` and is the closest figure to resident set size. Memory under load belongs to the load matrix (ticket 06).

### Clean build time

Method: `docker build --no-cache --progress=plain`, with no `--pull`, tagged `bench-timing/<variant>:<n>` and removed straight afterwards. The cache is ignored through the flag, so no builder cache, image or volume on the machine was pruned or removed (the host builder cache holds 175 GB of unrelated work). The benchmarked images are untouched.

Every `RUN` step executes again, so downloads belong to the measurement: apk and apt packages, composer packages, npm packages, the Tailwind CLI, crates, and the Rust dataset download. Base images were already on the machine and are not re-pulled, so that first pull is outside these numbers. Remote `ADD` steps (the four dataset files in the PHP Dockerfiles) show as cached even under `--no-cache`, because BuildKit revalidates a remote file by its checksum instead of fetching it again; they took 0.1 to 0.4 s each.

Builds are not pinned to a cpuset: a release build uses whatever the host gives it, here 22 threads shared with other work.

The Rust build splits at the `Compiling codice-fiscale-studio` line of the single `RUN` that does the CSS and `cargo build`: median 39.3 s before it (downloads and compiling dependencies including the `laravel-rust` crates) and 74.9 s from it (the app crate and link). The split comes from cargo's own timestamps in the BuildKit log; the dependency part includes the crate and CSS CLI downloads. The dataset stage (7 s of apt plus the dataset download) runs in parallel with the cargo step, which was 117 s of the 122 s wall clock in the first repetition.

`php-fpm-tuned` is built on top of `php-fpm-deployed`. Its 3 s is the overlay alone; the base image was reused. A clean build from nothing is the deployed time plus 3 s.

## CPU pinning (harness setting)

`--cpuset CPUS` on `bench run`, `bench parity` and `bench static coldstart` adds `--cpuset-cpus=CPUS` to the container's `docker run`, next to the profile's `--cpus` quota. The setting is `Harness.cpuset` in `bench/runner.py` and is recorded in each run's provenance. Ticket 06 reuses it unchanged. Without the flag the kernel schedules freely.

The cold start measurements used `--cpuset 6,8`: one thread on each of two performance cores (core ids 3 and 4, 4.5 GHz) with idle sibling threads at selection time. The quota still limits CPU time, so `cpu1` is one CPU of time on two pinned CPUs and `free` is a tenth. Pinning keeps the container off the efficiency cores and away from the busier CPUs; it cannot keep other processes off those two CPUs, so the load average is recorded next to each run.

`oha` is not pinned. Before the load matrix, pick a cpuset for the containers and consider a disjoint one for `oha` (for example `taskset -c 0-1`).
