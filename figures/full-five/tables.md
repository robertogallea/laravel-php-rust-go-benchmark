## Image size, clean build and local cold start

| Variant | Stored size | Compressed (docker save, gzip) | Clean build | Cold start, 1 CPU | Cold start, 0.1 CPU |
|---|---|---|---|---|---|
| Rust | 130.2 MB | 46.1 MB | 3 min 2 s | 0.29 s | 1.66 s |
| Go | 116.9 MB | 42.7 MB | 1 min 38 s | 0.31 s | 2.76 s |
| PHP-FPM (as deployed) | 170.7 MB | 56.3 MB | 1 min 14 s | 0.46 s | 3.77 s |
| PHP-FPM (tuned) | 177.7 MB | 57.6 MB | 1 min 17 s | 0.67 s | 6.08 s |
| Octane (FrankenPHP) | 255.5 MB | 84.1 MB | 38.3 s | 1.51 s | 17.99 s |

## Render free tier: cold start and warm latency

Cold start is mostly platform time: instance scheduling, image pull and boot. Render builds the PHP service from a Dockerfile, and the Rust and Go services are pulled from GHCR. Latencies are curl timings from one probe location over the internet (one new connection per request).

| Service | Cold samples | First byte of `/up` after spin-down (median) | `/` right after (median) |
|---|---|---|---|
| Rust | 3 | 11.6 s | 418 ms |
| PHP | 3 | 14.5 s | 1,219 ms |
| Go | 3 | 12.5 s | 601 ms |

| Workload | Rust median | PHP median | Go median |
|---|---|---|---|
| home | 345 ms | 457 ms | 352 ms |
| calculate | 356 ms | 436 ms | 355 ms |
| decode | 355 ms | 463 ms | 354 ms |
| people | 353 ms | 434 ms | 347 ms |
