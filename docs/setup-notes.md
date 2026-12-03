# Setup notes

## Pinned revisions

| Source | Ref | Commit |
|---|---|---|
| PHP showcase (Laravel 13, PHP 8.4 FPM + nginx) | `main` | `ba601b0af96c7372cce924b74d457bf2f547dcee` |
| Rust showcase (`laravel-rust` 0.1.4, PR #32, unmerged) | `deps/laravel-rust-0.1.4` | `7f59eb9701d9197dd9d5339162edf2a4efb43506` |

| Go showcase (Laravel Go, `go.laravel.com` v0.1.1, Go 1.27.1) | `main` | `a46a903a2b6f8d1fef50bb1659804cd3bbc87c56` |

The Go row is the final lock: the Go showcase's `main` after PR #1 (tickets 03 and 04) and PR #2 (which unsets the OTLP environment variables in the Dockerfile's dataset step, because buildx exports a `unix://` OTLP endpoint the framework rejects). `go.laravel.com` v0.1.1 is the latest release (`go list -m -versions go.laravel.com` on 2026-12-03 lists v0.1.0 and v0.1.1), so no version bump was needed before the lock. The lock was first taken at `e046754` (parity run on the five variants at that commit) and then moved to `a46a903` (PR #3: README live links and `scripts/smoke-live.sh` with its test, since Render runs that commit's image). The two commits differ only in README and scripts: `git diff --stat e046754 a46a903` shows `README.md` (+4), `scripts/smoke-live.sh` (+47) and `scripts/test-smoke-live.sh` (+58), 3 files, 109 insertions, and no app or Dockerfile change. The image built from `a46a903` has the same image ID (`2546d356e559`) as the one from `e046754`, and `bench parity --variants go` is green on it. The load run measures `a46a903`. The PHP and Rust pins did not change. The Go toolchain in the build is `golang:1.27.1-bookworm` (the framework needs Go 1.27).

All sources are exported with `git archive`; the showcase repos are untouched. The PHP image needs the BuildKit secret `composer_auth`; it is passed from the PHP repo's own `auth.json` by path and never copied here.

## Where the showcase clones live

`bench lock` and `bench prepare` read the showcase repos from `$BENCH_SHOWCASES_DIR`, or from the directory next to this repo when it is unset (`bench/sources.py`, `showcases_root`).
The clones are named after their GitHub repos and sit side by side in that directory: `laravel-codicefiscale-showcase` (PHP, ref `main`, also holds `auth.json`) and `laravel-codicefiscale-rs-showcase` (Rust, ref `deps/laravel-rust-0.1.4`).
The recorded runs used a directory holding exactly these two clones, with both pinned commits present in them.
The Go showcase is the third clone there: `laravel-codicefiscale-go-showcase` (ref `main`, a local branch tracking `origin/main`). Its `origin` is the GitHub repo.
Check `echo $BENCH_SHOWCASES_DIR` before `bench lock`: with it unset and no clones next to this repo, `git rev-parse` fails with a path error.

## Birthplace dataset

All three Dockerfiles (PHP, Rust and Go) import the same four release assets of `robertogallea/laravel-codicefiscale-showcase` (tag `anpr-sources`), so the data source is identical. Checked on 2026-12-02 after the builds (sha256, first 16 hex): `ANPR_archivio_comuni.csv` 2a83f63414e43eae, `ISTAT_comuni_soppressi.json` 78c4b00fd7bd2324, `tabella_2_statiesteri.xlsx` 9a1843f89ad6a0f6, `ISTAT_storico_paesi_esteri.json` 9f6076b40e2146cb.

Resulting datasets: 19,894 municipalities and 285 foreign countries in both (PHP: `places.sqlite`; Rust: `places.json`).

What differs, by design of the PHP and Rust apps: PHP imports into a SQLite file read per request; Rust loads the dataset into memory. The mirror is mutable (a weekly workflow refreshes it), so the hashes above identify the data of this run.

## `/people` rows

Both apps seed the same three people (Mario Rossi, Giulia Bianchi, Luca Verdi, the same birth dates and places), keyed on the generated code: PHP at image build (`ProductionDemoSeeder`), Rust at every container start (`people` seeder). Both render `RSSMRA85D12F205O`, `BNCGLI90P63F839R` and `VRDLCU78T01L219R` on `/people`.

## Request shapes

- `/`: plain GET in both.
- decode: `GET /?mode=decode&cf=<code>` in both, rendered server side.
- `/people`: plain GET in both.
- calculate: no plain GET exists. Go takes the same form POST as Rust (cookie from `GET /`, `X-CSRF-TOKEN` from the `csrf-token` meta, `HX-Request: true`), so it reuses the Rust preparer. Rust takes `POST /calculate` (form fields, CSRF token, `HX-Request: true`); PHP runs it as a Livewire call (`POST /livewire/update`, JSON with the component snapshot). The harness prepares one fixed request per container and oha replays it. See `docs/parity.md`.

## Harness deviations from the showcases' own images

- Every request sends `Host: localhost`. The Rust app's TrustHosts answers 400 to any other Host than its `APP_URL` host (outside local/testing); `/up` is exempt.
- The PHP image runs as `www-data` but its start script creates directories under `/tmp/nginx`, which the build leaves root-owned, so a container started with plain `docker run` stops. The harness mounts a tmpfs owned by uid 82 at `/tmp/nginx`.
- Variant environments: `php-fpm-deployed` mirrors the PHP `render.yaml` (`SESSION_DRIVER=database`, `CACHE_STORE=database`, `QUEUE_CONNECTION=sync`, `LOG_CHANNEL=stderr`); `rust` mirrors the Rust `render.yaml`. `APP_KEY` is a throwaway constant.

## Go variant

`go` builds the Go showcase's own Dockerfile (three stages: builder, dataset, runtime on `debian:bookworm-slim`) from the pinned commit; its environment mirrors Rust's: `APP_ENV=production`, `APP_DEBUG=false`, the throwaway `APP_KEY`, `APP_URL=http://localhost`, `SERVER_HOST=0.0.0.0`, `PORT=10000`. The image's entrypoint maps `PORT` to the framework's `SERVER_PORT`, migrates and seeds the three people at every start, and keeps sessions in a cookie, the cache in memory and the queue synchronous. Image: 117 MB.

The dependency/app split of the Go build is the `go build` step against the builder steps before it (`go mod download` and the Tailwind CLI download), because `go build` prints no lines of its own: `bench/sources.py` marks the step's header and `parse_build_log` takes the whole step as the app build. That step also compiles the `go.laravel.com` packages the app imports, since the build cache is empty in a clean build. One clean `docker build --no-cache` (not a static-metrics run) took 112 s of wall clock: 70.3 s in the builder steps before `go build` (`go mod download` 34.0 s, Tailwind CLI 36.3 s) and 15.2 s for the `go build` step; the dataset stage (apt 19.0 s, dataset 23.1 s) runs in parallel with the builder.

## Octane variant

`php-octane-frankenphp` is the same PHP revision on FrankenPHP (PHP 8.4.28) with Laravel Octane 2.23.0, built by an overlay Dockerfile instead of the showcase's. The change list, worker sizing and leak-check method are in `overlays/php-octane/README.md`. Its environment differs from `php-fpm-deployed` on purpose: `SESSION_DRIVER=file`, `CACHE_STORE=file`, Laravel caches built at container start, opcache with `validate_timestamps=0` and JIT.
