# Render check

A light check of the two live showcase apps on Render's free tier: how long the first request takes after a spin-down, and how long a few dozen sequential requests take once the service is warm.
It reproduces with `bench render check|cold|warm|report` and stores JSON in `results/render/` (`check.json`, `cold.json`, `warm.json`).
The probe is sequential and light: one request at a time, about 240 warm requests in total and 6 cold rounds.

- PHP: https://laravel-codicefiscale-showcase.onrender.com/ (PHP 8.4.28 behind nginx, per the response headers)
- Rust: https://laravel-codicefiscale-rs-showcase.onrender.com/ (laravel-rust 0.1.4)

## Where the probe ran

The probe ran from the author's machine (a home connection in Italy) with curl 8.5.0, pinned to CPUs 10-15 and away from the load matrix's CPUs.
The egress location comes from the Cloudflare colo code at the end of the `cf-ray` response header, and nothing else was looked up.
Responses came from two colos: FCO (Rome) and MXP (Milan).
The colo changes between consecutive requests of the same run, so both services see both colos.
Every probe is a fresh curl process, so each request includes DNS, TCP and TLS setup.
Requests send `Accept-Encoding: identity`, as the local load runs do, so the sizes are raw HTML.
Times are curl's own and cumulative from the start of the request: dns, connect, tls, first byte, total.

## Did the Rust service run the new deploy

Not confirmed.
At 12:12 CET (about an hour after the 11:03 CET deploy) `/up` returned 200 on the Rust service in 0.54 s, so the service was up and warm.
Neither `/up` nor the response headers carry a version or build id, and the probe has no access to the Render dashboard.
The 200 and the warm state fit a finished deploy, and they cannot show which build is answering.
The PHP service was spun down at that moment (13.5 s for `/up`).
That request is not one of the cold samples because the idle time before it is unknown.

## Cold start

Each cold round waits until a service has had no traffic from the probe for 17 minutes (Render spins free services down after about 15), then times `/up` and right after it `/`.
A sample counts as cold when the first byte of `/up` takes more than 2 seconds.
Both services were interleaved in every round.
All six samples were cold, so 3 genuinely cold samples per service were collected on the first try.
The ticket says "idle long enough to spin down"; other visitors could have kept a service awake, and none did.

| service | round | idle before | flag | `/up` first byte | `/up` total | then `/` total | colo |
|---|---|---|---|---|---|---|---|
| Rust | 1 | 1020 s | cold | 12.58 s | 12.58 s | 0.35 s | FCO |
| PHP | 1 | 1033 s | cold | 13.44 s | 13.44 s | 1.03 s | FCO |
| Rust | 2 | 1034 s | cold | 12.61 s | 12.61 s | 0.33 s | FCO |
| PHP | 2 | 1033 s | cold | 21.44 s | 21.44 s | 1.13 s | FCO |
| Rust | 3 | 1043 s | cold | 12.18 s | 12.18 s | 0.30 s | FCO |
| PHP | 3 | 1032 s | cold | 11.53 s | 11.53 s | 1.01 s | MXP |

Rust woke in 12.2 to 12.6 s on every round.
PHP woke in 11.5 to 21.4 s, with a median of 13.4 s.
DNS, connect and TLS together took between 0.1 and 0.5 s in each sample, so the wait is the service starting.
Once `/up` had woken a service, the first `/` took about 0.3 s on Rust and about 1.0 s on PHP.
Three samples per service is too few for a distribution; the one 21 s PHP sample shows how much a single wake-up can vary.

## Warm sequential latency

After the cold rounds, 30 rounds of the four workloads were sent one request at a time, with Rust and PHP back to back inside every workload.
`calculate` replays one POST prepared once from the live page (session cookie and CSRF token, plus the Livewire snapshot on PHP), as in the local runs.
Before the run, the calculate request was replayed 3 times per service and each answer had to carry `RSSMRA85D12F205O`.
All 240 responses had status 200.
Times are total seconds per request, 30 requests per row.

| service | workload | median | p90 | max | size | first-byte median |
|---|---|---|---|---|---|---|
| Rust | home | 0.281 | 0.316 | 0.606 | 23,993 B | 0.280 |
| PHP | home | 0.397 | 0.499 | 0.828 | 51,388 B | 0.391 |
| Rust | calculate | 0.277 | 0.323 | 0.667 | 10,810 B | 0.276 |
| PHP | calculate | 0.399 | 0.488 | 0.886 | 30,374 B | 0.396 |
| Rust | decode | 0.288 | 0.325 | 0.346 | 32,120 B | 0.286 |
| PHP | decode | 0.420 | 0.576 | 1.081 | 58,678 B | 0.407 |
| Rust | people | 0.281 | 0.313 | 0.654 | 9,283 B | 0.281 |
| PHP | people | 0.370 | 0.490 | 0.678 | 18,900 B | 0.369 |

Rust answers in about 0.28 s at the median and PHP in about 0.37 to 0.42 s, a gap of roughly 0.1 s.
The Rust and calculate sizes match the local parity sizes exactly.
The PHP sizes run a little above the local ones (`/` is 51,388 B live against 50,721 B local) because the live pages carry per-request values such as snapshots and tokens, and the deployed image may differ slightly.

## Caveats

Network time dominates the warm numbers.
A fresh connection from Italy to a Cloudflare edge costs 0.1 to 0.4 s in DNS, connect and TLS before the app is asked anything, and the first-byte medians sit near 0.28 s for Rust and near 0.4 s for PHP.
The 0.1 s difference between the two services is much smaller than that fixed cost, and a single-sample difference of that size means little.
Both services run on Render's free tier, which shares CPU with other tenants, so the app time varies with their neighbours at that moment.
The colo changed between FCO and MXP inside the run, which adds some spread of its own.
Latencies measured here describe these two deployments from this connection and cannot be compared with the local container numbers.
The cold start measures Render waking a container plus the app booting, and the 12 to 21 s range is dominated by the platform.
Cold starts were measured only after at least 17 minutes of silence from the probe, and other visitors could have woken a service earlier, which would have shown up as a warm flag.
