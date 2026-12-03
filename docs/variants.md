# Variants

All PHP variants build from the same pinned PHP showcase commit (`ba601b0`). The FPM variants run on `php:8.4.28-fpm-alpine` (PHP 8.4.28 NTS, nginx 1.30) and Octane on FrankenPHP 1.14.0 (PHP 8.4.28 ZTS). The application files, vendor packages and database are identical.

The showcase's Dockerfile says `FROM php:8.4-fpm-alpine`, a moving tag; the copy on this machine was PHP 8.4.24 when tickets 04 and 07 were measured, while Octane's base was 8.4.28 and the live site reports 8.4.28. `bench build` now passes `--build-context php:8.4-fpm-alpine=docker-image://php:8.4.28-fpm-alpine`, which replaces that base image without editing the showcase. Both FPM images were rebuilt on 2026-12-02 and report PHP 8.4.28 (`docker run --rm --entrypoint php IMAGE -v`). The non-load metrics in `docs/non-load-metrics.md` were measured again on 2026-12-03 on the 8.4.28 images; the first measurement on the 8.4.24 images is kept there as a record.

## php-fpm-deployed

The showcase's own Dockerfile and `render.yaml` environment, as it runs on Render. Measured state of that image:

- opcache is already enabled (the image's `docker-php-ext-opcache.ini` loads it), with PHP's defaults: `validate_timestamps=1` (re-stat every 2 s), 128 MB, 8 MB interned strings, 10,000 files, JIT disabled.
- No `php.ini` is shipped, so `zend.assertions=1`.
- No Laravel caches (`bootstrap/cache` holds only `packages.php` and `services.php`).
- FPM pool: `pm=dynamic`, `max_children=5`, `start_servers=2`, TCP `127.0.0.1:9000`, access log to stderr (`docker.conf`).
- nginx: `worker_processes auto`, `access_log /dev/stdout`, default fastcgi buffers.
- `SESSION_DRIVER=database`, `CACHE_STORE=database`.
- Composer autoloader generated in the vendor stage before the app was copied, so `App\` classes resolve through PSR-4 lookups.

## php-fpm-tuned

Built by `overlays/php-fpm-tuned/Dockerfile` as a layer on top of `bench/php-fpm-deployed:<commit>`. It changes configuration, caches and the autoloader and touches no application file. The fairness question it answers: how fast is this PHP app when deployed with the standard production settings?

### Settings, as a diff against php-fpm-deployed

PHP (`php-tuned.ini`, loaded as `zz-tuned.ini` after the opcache ini):

| Setting | deployed | tuned |
|---|---|---|
| `opcache.enable` | `1` (already on) | `1` |
| `opcache.validate_timestamps` | `1` (revalidate every 2 s) | `0` |
| `opcache.memory_consumption` | `128` | `256` |
| `opcache.interned_strings_buffer` | `8` | `32` |
| `opcache.max_accelerated_files` | `10000` | `20000` |
| `opcache.jit` | `disable` | `tracing` |
| `opcache.jit_buffer_size` | `64M` (unused while JIT is disabled) | `128M` |
| `zend.assertions` | `1` | `-1` |
| `realpath_cache_ttl` | `120` | `600` |

Laravel (all at image build except `config:cache`, which runs in the start script so it captures the container's real environment):

| Cache | deployed | tuned |
|---|---|---|
| `config:cache` | none | at container start |
| `route:cache` | none | build |
| `event:cache` | none | build |
| `view:cache` | none (views compile on first hit) | build (687 compiled views) |
| `composer dump-autoload --no-dev --classmap-authoritative` | optimized, app classes not in the map | all 5,021 classes in the map, no filesystem fallback |

`config:cache` + `route:cache` + `event:cache` + `view:cache` is what `php artisan optimize` runs; they are called individually so `config:cache` can move to start.

Environment (the only differences, `bench/variants.py`):

| Variable | deployed | tuned |
|---|---|---|
| `SESSION_DRIVER` | `database` | `file` |
| `CACHE_STORE` | `database` | `file` |

Everything else in the environment (`APP_ENV`, `APP_DEBUG`, `LOG_CHANNEL=stderr`, `QUEUE_CONNECTION=sync`, SQLite for application data) is shared. `file` is used rather than `array` because sessions must persist across requests.

FPM pool (`php-fpm.conf.template`, rendered at start into `zz-tuned.conf`):

| Setting | deployed | tuned |
|---|---|---|
| `pm` | `dynamic` | `static` |
| `pm.max_children` | `5` | `1` for profile `free`, `4` for `cpu1` (`PHP_FPM_MAX_CHILDREN`, set per profile by the harness) |
| `listen` | `127.0.0.1:9000` | unix socket `/tmp/php-fpm.sock` |
| `access.log` | `/proc/self/fd/2` (one line per request) | `/dev/null` |

nginx (`nginx.conf`, `default.conf.template`):

| Setting | deployed | tuned |
|---|---|---|
| `worker_processes` | `auto` (one per host core, 22 here) | `1` |
| `access_log` | `/dev/stdout` | `off` |
| `fastcgi_pass` | `127.0.0.1:9000` | `unix:/tmp/php-fpm.sock` |
| `fastcgi_buffer_size` / `fastcgi_buffers` | default (8 buffers of one memory page) | `16k` / `16x16k`; pages are 50-58 KB, above the 32 KB default that spills to a temp file |
| `tcp_nopush`, `open_file_cache` | off | on, `max=1000 inactive=60s` |

Also added: `/__bench/status` (loopback only, `allow 127.0.0.1; deny all`), a PHP script that reports what the workers run. It is outside the benchmarked paths.

Considered and left out: opcache preloading (fragile with Laravel's autoloading, gains small), `pm.max_requests` recycling (adds respawn cost, no leak observed), gzip (oha sends no `Accept-Encoding`), Redis (not part of either showcase).

### Why static, and why these sizes

The workload is CPU-bound: a request is about 11 ms of CPU on `/` (about 3.7 ms for `/up`), so the CPU quota is the limit and extra workers only add context switching. `static` avoids spawn work under sustained load and gives a fixed memory footprint. Sweep on `/`, 5 s warm-up, 10 s measured, shared machine (indicative; raw output in `results/sweeps/`, script `scripts/fpm-sweep.sh`):

`cpu1`, static, requests/s at c10 / c50: 1 worker 87 / 93, 2 workers 93 / 89, 4 workers 89 / 90, 8 workers 76 / 77, 16 workers 72 / 65. Up to 4 workers are within noise, beyond that throughput and p99 get worse. 4 (four times the CPU count) leaves headroom for requests that wait on disk.

`free` (`--cpus=0.1`), static, requests/s at c10: 1 worker 9, 2 workers 7, 4 workers 6; `dynamic` is no better at any size (9, 6, 5). One worker is best, so `free` runs `static` with 1.

JIT A/B on the tuned image (`cpu1`, c10, `/`, two alternating pairs): 96 and 97 requests/s with tracing JIT, 91 and 91 with it disabled, about +5%.

### Verification

`bench verify --container <name>` reads `/__bench/status` from inside the running container and fails on any missing piece. Output of a `cpu1` container started by the harness's own `docker run` arguments: PHP 8.4.24 `fpm-fcgi` (before the 8.4.28 pin); `opcache_enabled: true`; `validate_timestamps: false`; `jit_enabled: true`, `jit_on: true`, `opcache.jit=tracing`, `jit_buffer_size` 134217712 (128 MB); `zend.assertions=-1`; `classmap_authoritative: true`; config, routes and events caches present; 687 compiled views; `SESSION_DRIVER=file`, `CACHE_STORE=file`. `/`, `/people` and the decode request all answer 200 (50,721, 18,432 and 58,011 bytes), `/people` lists the three seeded codes and decode renders MILANO and 1985-04-12.

### Rebuilding

```sh
bench build php-fpm-deployed php-fpm-tuned   # deployed first: the tuned image is built on it
```

The overlay mounts `composer:2.8` (a moving tag) for one step to rebuild the autoloader; composer is not left in the image.
