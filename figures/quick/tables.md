## Image size, clean build and local cold start

| Variant | Stored size | Compressed (docker save, gzip) | Clean build | Cold start, 1 CPU | Cold start, 0.1 CPU |
|---|---|---|---|---|---|
| Rust | 130.2 MB | 46.1 MB | 2 min 2 s | 0.27 s | 1.69 s |
| PHP-FPM (as deployed) | 167.1 MB | 55.1 MB | 59.0 s | 0.44 s | 3.76 s |
| PHP-FPM (tuned) | 174.1 MB | 56.5 MB | 1 min 2 s | 0.65 s | 6.03 s |
| Octane (FrankenPHP) | 255.5 MB | 84.1 MB | 24.8 s | 1.53 s | 18.04 s |

## Render free tier: cold start and warm latency

Cold start is mostly platform time: instance scheduling, image pull and boot. Render builds the PHP service from a Dockerfile, and the Rust service is pulled from GHCR. Latencies are curl timings from one probe location over the internet (one new connection per request).

| Service | Cold samples | First byte of `/up` after spin-down (median) | `/` right after (median) |
|---|---|---|---|
| Rust | 3 | 12.6 s | 330 ms |
| PHP | 3 | 13.4 s | 1,027 ms |

| Workload | Rust median | PHP median |
|---|---|---|
| home | 281 ms | 397 ms |
| calculate | 277 ms | 399 ms |
| decode | 288 ms | 420 ms |
| people | 281 ms | 370 ms |
