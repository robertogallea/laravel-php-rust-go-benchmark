# php-octane-frankenphp overlay

The PHP showcase (the same `git archive` of the pinned commit as `php-fpm-deployed`) served by Laravel Octane on FrankenPHP. The showcase repo is never modified: the image is built with `docker build -f overlays/php-octane/Dockerfile --build-context overlay=overlays/php-octane build/php-showcase` (`bench build php-octane-frankenphp`), with the same `composer_auth` BuildKit secret as the FPM image.

## Every change against the showcase's own Dockerfile

1. `composer require laravel/octane:2.23.0` in the vendor stage. 2.23.0 is the newest release that accepts the locked `laravel/framework` 13.25.0 (2.24 and later need 13.30). The lock gains exactly three packages (`laravel/octane`, `laminas/laminas-diactoros`, `symfony/psr-http-message-bridge`); nothing else moves. `--ignore-platform-req=ext-sockets` covers a dev-only requirement (`pest-plugin-browser`).
2. Runtime base `dunglas/frankenphp` pinned by digest `sha256:f81693fa...a641e5` (tag `1-php8.4-alpine`: FrankenPHP 1.14.0, PHP 8.4.28 ZTS) in place of `php:8.4-fpm-alpine`.
3. `install-php-extensions zip pdo_sqlite dom pcntl`: the FPM image's extensions plus `pcntl`, which `octane:start` needs (without it the command dies with an undefined `SIGINT` constant).
4. `composer.json` and `composer.lock` from step 1 are copied over the exported ones.
5. `php artisan octane:install --server=frankenphp` at build (publishes `config/octane.php`).
6. `php-opcache.ini`: opcache on, `validate_timestamps=0`, `memory_consumption=128`, `interned_strings_buffer=16`, `max_accelerated_files=20000`, JIT `tracing` with a 64M buffer (the tuned FPM variant's stated intent).
7. `start-octane` replaces `start-container` (nginx and FPM are gone): it runs `config:cache`, `route:cache`, `view:cache`, `event:cache` with the runtime environment, then `octane:start --server=frankenphp --host=0.0.0.0 --port=$PORT --workers=$OCTANE_WORKERS --max-requests=500` (500 is Octane's default).
8. The image runs as `www-data` as the original does; Caddy's config and data dirs point at `/tmp` (`XDG_*`), so it needs no tmpfs mount.

Data preparation (migrate, `ProductionDemoSeeder`, `codice-fiscale:import-places`) is unchanged.

## Environment

`APP_ENV=production`, `APP_DEBUG=false`, `SESSION_DRIVER=file`, `CACHE_STORE=file`, `QUEUE_CONNECTION=sync`, `LOG_CHANNEL=stderr`, SQLite for data. Ticket 04 (tuned FPM) had not chosen its session and cache drivers when this was written; `file` is the assumed tuned choice. If 04 picks differently, change `SESSION_DRIVER` and `CACHE_STORE` in `bench/variants.py`.

## Worker sizing

`OCTANE_WORKERS` is set per CPU profile in `Variant.profile_env`: `free` (0.1 CPU, 512 MB) 1, `cpu1` 1. Rule: one worker per CPU of quota. Indicative measurements on a loaded shared machine (oha, 5 s warm-up, 10 s, c=10, the same image, only the worker count varied):

| profile | path | workers 1 | workers 2 | workers 4 |
|---|---|---|---|---|
| cpu1 | `/` | 34.4 rps, p99 358 ms | 34.3 rps, p99 381 ms | 34.5 rps, p99 457 ms |
| cpu1 | `/people` | 127.6 rps, p99 150 ms | 82.5 rps, p99 188 ms | 66.1 rps, p99 286 ms |
| cpu1 | decode | 32.2 rps, p99 378 ms | 30.5 rps, p99 471 ms | |
| free | `/` | 4.1 rps, p99 3.5 s | 3.6 rps, p99 4.5 s | |

The workload is CPU bound, so extra workers add memory (about 12 MB each) and tail latency without throughput. Re-measure on a quiet machine before the full run.

## Leak check

`bench leakcheck <url>` (`bench/leakcheck.py`): locale (`/locale/it`, then fresh clients still get the default), decode (alternating codes never show each other's data), `/people` (same three rows every time), session ids distinct per client, and a Livewire `decode` call through `/livewire/update` for two codes. The checker flags a deliberately leaking middleware (a static holding the locale) on a fresh container; the unmodified image passes with 1 and with 2 workers.
