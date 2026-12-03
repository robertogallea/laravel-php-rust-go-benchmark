# Render check, three services (3 December 2026)

The Render check of `docs/render-check.md` repeated on the PHP, Rust and Go showcase apps in one session from the same connection.
It is a new dataset in `results/render-go/` (`cold.json`, `warm.json`).
The 2 December dataset in `results/render/` and `docs/render-check.md` stay in place as the record of that probe.
It reproduces with `bench render cold --dir results/render-go` and `bench render warm --dir results/render-go`, and `bench render report --dir results/render-go` prints the tables.
The services are the `RENDER_SERVICES` entries in `bench/render.py`, in the order Rust, PHP, Go.

- PHP: https://laravel-codicefiscale-showcase.onrender.com/
- Rust: https://laravel-codicefiscale-rs-showcase.onrender.com/
- Go: https://laravel-codicefiscale-go-showcase.onrender.com/

## Which dataset the post should use

The three-service post should use this dataset (3 December) for every Render number, for all three services.
The 2 December numbers describe a different session and have no Go row, so mixing the two would compare services measured at different times.
The 2 December tables stay available only as the record of that probe.

## Where the probe ran

Same method as the 2 December probe: curl 8.5.0 pinned to CPUs 10-15, every request a fresh curl process with DNS, TCP and TLS included, `Accept-Encoding: identity`, times from curl and cumulative per request, the egress located only through the Cloudflare colo in `cf-ray`.
Every one of the 378 timed requests (9 cold rounds with two requests each, plus 360 warm) answered from FCO (Rome).
MXP (Milan), which appeared on 2 December, did not appear in this session.
The cold campaign ran from 15:58 to 16:53 CET and the warm run from 16:53 to 16:55 CET on 3 December.
Requests were one at a time throughout, with no concurrent load.

## Deployed commits against the lock

`sources.lock.json` locks PHP at `ba601b0`, Rust at `7f59eb9` and Go at `a46a903`.
Nothing in the live responses reveals the build, so this check relies on the repositories' deploy records.

| Service | Locked | What the deploy records show | Verified |
|---|---|---|---|
| Go | `a46a903` | GitHub Actions Deploy run 47083967019, push of `a46a903` on main, success at 3 December 10:16 UTC, pushed the image `sha256:9132ad82...`; no later deploy run | Run recorded, build not observable live |
| Rust | `7f59eb9` | Deploy run 46866158086, push of `1a95679` (the merge of PR #32 whose head is `7f59eb9`), success at 2 December 11:03 UTC; the compare of `7f59eb9...1a95679` lists no changed files, so the trees are identical | Content identical to the lock, build not observable live |
| PHP | `ba601b0` | No deploy workflow, since Render builds from the Dockerfile on push; the GitHub deployment record for `ba601b0` (main, head of the repo) has status success at 2 December 08:19 UTC and no later commit exists on main | Deployment record matches the lock, build not observable live |

A deployment record shows what Render was told to deploy and that it finished, and the probe cannot confirm which build answers a request.
For Rust and PHP the last deploy predates the probe by a day, and for Go by about five hours.

## Cold start

Each cold round waits until a service has had no traffic from the probe for 17 minutes (Render spins free services down after about 15), then times `/up` and right after it `/`.
A sample counts as cold when the first byte of `/up` takes more than 2 seconds.
The three services were interleaved in every round, and all nine samples were cold on the first try, so no round was repeated.
Idle time before each sample is the time since the probe last touched that service, between 1020 and 1056 s.

| Service | Round | Idle before | Flag | `/up` first byte | then `/` total | colo |
|---|---|---|---|---|---|---|
| Rust | 1 | 1020 s | cold | 11.47 s | 0.37 s | FCO |
| PHP | 1 | 1032 s | cold | 21.62 s | 1.22 s | FCO |
| Go | 1 | 1055 s | cold | 12.50 s | 0.60 s | FCO |
| Rust | 2 | 1056 s | cold | 11.58 s | 0.42 s | FCO |
| PHP | 2 | 1045 s | cold | 14.55 s | 1.22 s | FCO |
| Go | 2 | 1048 s | cold | 12.47 s | 0.60 s | FCO |
| Rust | 3 | 1049 s | cold | 11.56 s | 0.44 s | FCO |
| PHP | 3 | 1045 s | cold | 13.53 s | 1.23 s | FCO |
| Go | 3 | 1047 s | cold | 11.50 s | 0.72 s | FCO |

Rust woke in 11.5 to 11.6 s, Go in 11.5 to 12.5 s and PHP in 13.5 to 21.6 s, with a median of 14.5 s for PHP.
Medians over three samples: Rust 11.56 s, Go 12.47 s, PHP 14.55 s.
The first `/` after the wake-up took 0.37 to 0.44 s on Rust, 0.60 to 0.72 s on Go and about 1.2 s on PHP.
Three samples per service is too few for a distribution, and the single 21.6 s PHP wake-up (13.5 and 14.5 s in the other rounds) shows how much one sample can vary.

## Warm sequential latency

After the cold rounds, 30 rounds of the four workloads were sent one request at a time, with the three services back to back inside every workload.
`calculate` replays one POST prepared once from the live page, as in the local runs: the form POST with session cookie and CSRF token on Rust and Go, and the Livewire update call with the component snapshot on PHP.
Before the run, the calculate request was replayed 3 times per service and each answer had to carry `RSSMRA85D12F205O`; all nine replays passed.
All 360 responses had status 200.
Times are total seconds per request, 30 requests per row.

| Service | Workload | median | p90 | max | first-byte median | size |
|---|---|---|---|---|---|---|
| Rust | `/` | 0.345 | 0.414 | 0.554 | 0.341 | 23,993 B |
| Rust | calculate | 0.356 | 0.397 | 0.479 | 0.353 | 10,810 B |
| Rust | decode | 0.355 | 0.396 | 0.483 | 0.349 | 32,120 B |
| Rust | `/people` | 0.353 | 0.381 | 0.413 | 0.352 | 9,283 B |
| PHP | `/` | 0.457 | 0.529 | 0.814 | 0.445 | 51,388 B |
| PHP | calculate | 0.436 | 0.484 | 0.550 | 0.431 | 30,374 B |
| PHP | decode | 0.463 | 0.730 | 1.100 | 0.451 | 58,678 B |
| PHP | `/people` | 0.434 | 0.482 | 0.650 | 0.426 | 18,900 B |
| Go | `/` | 0.352 | 0.392 | 0.471 | 0.349 | 23,987 B |
| Go | calculate | 0.355 | 0.377 | 0.481 | 0.353 | 10,810 B |
| Go | decode | 0.354 | 0.391 | 0.433 | 0.349 | 32,114 B |
| Go | `/people` | 0.347 | 0.376 | 0.552 | 0.346 | 9,279 B |

Rust and Go are indistinguishable here, at about 0.35 s per request with p90 between 0.38 and 0.41 s, and PHP sits near 0.43 to 0.46 s.
The roughly 0.1 s gap between PHP and the other two matches the 2 December probe.
Network time dominates: DNS, connect and TLS cost a large share of each 0.35 s request on every service.
Rust at 0.35 s here against 0.28 s on 2 December shows how much the connection and the neighbours at that moment move the baseline.

## Anomalies and caveats

The Rust and Go warm differences are within the noise of this probe and prove nothing about the apps.
The PHP decode p90 (0.730 s) and its max (1.100 s) come from a few slow requests, as on 2 December (1.081 s).
The Go `/` is 23,987 B and the Rust `/` is 23,993 B, with sizes that differ by a few bytes per workload, so the Go twin is not byte-identical.
All colos were FCO, so unlike 2 December the colo did not change inside the run.
The deployed builds could not be observed from outside, as described above.
The probe has no access to the Render dashboard.
Free instances share CPU with other tenants, so all numbers describe these three deployments from this connection at this moment.
