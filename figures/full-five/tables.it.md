## Dimensione dell'immagine, build da zero e avvio a freddo in locale

| Variante | Dimensione | Compressa (docker save, gzip) | Build da zero | Avvio a freddo, 1 CPU | Avvio a freddo, 0,1 CPU |
|---|---|---|---|---|---|
| Rust | 130,2 MB | 46,1 MB | 3 min 2 s | 0,29 s | 1,66 s |
| Go | 116,9 MB | 42,7 MB | 1 min 38 s | 0,31 s | 2,76 s |
| PHP-FPM (come distribuito) | 170,7 MB | 56,3 MB | 1 min 14 s | 0,46 s | 3,77 s |
| PHP-FPM (ottimizzato) | 177,7 MB | 57,6 MB | 1 min 17 s | 0,67 s | 6,08 s |
| Octane (FrankenPHP) | 255,5 MB | 84,1 MB | 38,3 s | 1,51 s | 17,99 s |

## Render free tier: avvio a freddo e latenza a caldo

L'avvio a freddo è fatto soprattutto di tempo della piattaforma: assegnazione dell'istanza, download dell'immagine e avvio. Render costruisce il servizio PHP da un Dockerfile, mentre i servizi Rust e Go scaricano l'immagine da GHCR. Le latenze sono tempi misurati con curl da un solo punto di osservazione via internet (una nuova connessione per richiesta).

| Servizio | Campioni a freddo | Primo byte di `/up` dopo lo spegnimento (mediana) | `/` subito dopo (mediana) |
|---|---|---|---|
| Rust | 3 | 11,6 s | 418 ms |
| PHP | 3 | 14,5 s | 1.219 ms |
| Go | 3 | 12,5 s | 601 ms |

| Workload | Rust mediana | PHP mediana | Go mediana |
|---|---|---|---|
| home | 345 ms | 457 ms | 352 ms |
| calculate | 356 ms | 436 ms | 355 ms |
| decode | 355 ms | 463 ms | 354 ms |
| people | 353 ms | 434 ms | 347 ms |
