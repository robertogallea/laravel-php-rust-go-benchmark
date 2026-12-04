"""Languages of the figures, the alt texts and the tables.

English is the original and the default. Italian is a translation of every word the figures print; identifiers
(workload names, variant names that mirror code, units such as ms and MiB) stay as they are.
"""

LANGS = ("en", "it")


def check(lang: str) -> str:
    if lang not in LANGS:
        raise ValueError(f"unknown language {lang!r}, expected one of {', '.join(LANGS)}")
    return lang


def number(text: str, lang: str = "en") -> str:
    """A number formatted the English way ('4,531', '80.1') in the language's own separators."""
    return text.translate(str.maketrans(",.", ".,")) if check(lang) == "it" else text


def sentence(text: str, lang: str = "en") -> str:
    """A footer fragment that follows a full stop: Italian starts it with a capital letter, English keeps it as written."""
    return text[:1].upper() + text[1:] if check(lang) == "it" else text


def tick_label(variant_label: str, lang: str = "en") -> str:
    """A variant label as an axis tick: Italian labels are long, so the parenthesis moves to a second line."""
    return variant_label.replace(" (", "\n(") if check(lang) == "it" else variant_label


def suffix(lang: str = "en") -> str:
    """File name suffix of a language's outputs: none for English, '.it' for Italian."""
    return "" if check(lang) == "en" else f".{lang}"


VARIANT_LABELS = {"it": {"php-fpm-deployed": "PHP-FPM (come distribuito)", "php-fpm-tuned": "PHP-FPM (ottimizzato)"}}

# Text of figdata's alt texts, tables and caption. {…} fields are filled by the caller.
TEXT = {
    "en": {
        "rate_unit": "req/s",
        "alt_headline": "Grouped bar chart on a log scale of throughput in {unit} per workload at one CPU and 10 connections. ",
        "alt_scaling": "Line chart on a log scale of {workload} throughput in {unit} against concurrency (connections), one CPU. ",
        "alt_scaling_at": "{rate} at {conc}",
        "alt_latency": "Two bar panels on a log scale of latency in milliseconds per workload at one CPU and 10 connections. "
                       "Median (p50): {p50}. 99th percentile (p99): {p99}.",
        "alt_free": "Two bar panels on a log scale for the free-tier profile (0.1 CPU, 512 MB) at 10 connections. "
                    "Throughput: {rps}. 99th percentile latency: {p99}.",
        "alt_memory": "Grouped bar chart of anonymous memory in MiB per variant at one CPU: idle after start, then mean and peak under "
                      "10-connection load (the highest of the workloads). ",
        "alt_memory_part": "{label} idle {idle} MiB, mean under load {mean} MiB, peak {peak} MiB",
        "alt_costs": "Three horizontal bar panels per variant. Image size: {image}. Clean build time: {build} "
                     "(the tuned image includes the deployed build it sits on). "
                     "Local cold start to the first page at one CPU: {cold}.",
        "alt_cover": "Title card reading \"{title}\", subtitle \"{subtitle}\", above the headline chart. ",
        "minutes": "{m} min {s} s",
        "images_header": ["Variant", "Stored size", "Compressed (docker save, gzip)", "Clean build", "Cold start, 1 CPU", "Cold start, 0.1 CPU"],
        "render_cold_header": ["Service", "Cold samples", "First byte of `/up` after spin-down (median)", "`/` right after (median)"],
        "render_warm_first": "Workload",
        "render_warm_median": "{service} median",
        "run_one": "median of {n} run, {w} s measured window",
        "run_many": "median of {n} runs, {w} s measured window",
        "alt_title": "# Alt text ({dataset} dataset, {foot})",
        "render_caption": "Cold start is mostly platform time: instance scheduling, image pull and boot. "
                          "Render builds the PHP service from a Dockerfile, and the Rust and Go services are pulled from GHCR. "
                          "Latencies are curl timings from one probe location over the internet (one new connection per request).",
        "tables_images": "## Image size, clean build and local cold start",
        "tables_render": "## Render free tier: cold start and warm latency",
    },
    "it": {
        "rate_unit": "richieste/s",
        "alt_headline": "Grafico a barre raggruppate, in scala logaritmica, del throughput in {unit} per workload con una CPU e 10 connessioni. ",
        "alt_scaling": "Grafico a linee, in scala logaritmica, del throughput di {workload} in {unit} al variare della concorrenza (connessioni), con una CPU. ",
        "alt_scaling_at": "{rate} a {conc}",
        "alt_latency": "Due pannelli a barre, in scala logaritmica, della latenza in millisecondi per workload con una CPU e 10 connessioni. "
                       "Mediana (p50): {p50}. 99° percentile (p99): {p99}.",
        "alt_free": "Due pannelli a barre, in scala logaritmica, per il profilo free tier (0,1 CPU, 512 MB) con 10 connessioni. "
                    "Throughput: {rps}. Latenza al 99° percentile: {p99}.",
        "alt_memory": "Grafico a barre raggruppate della memoria anonima in MiB per variante con una CPU: a riposo dopo l'avvio, poi media e picco "
                      "sotto un carico di 10 connessioni (il valore più alto tra i workload). ",
        "alt_memory_part": "{label} a riposo {idle} MiB, media sotto carico {mean} MiB, picco {peak} MiB",
        "alt_costs": "Tre pannelli a barre orizzontali per variante. Dimensione dell'immagine: {image}. Tempo di build da zero: {build} "
                     "(l'immagine ottimizzata include la build di quella distribuita su cui poggia). "
                     "Avvio a freddo in locale fino alla prima pagina con una CPU: {cold}.",
        "alt_cover": "Copertina con il titolo \"{title}\", sottotitolo \"{subtitle}\", sopra il grafico principale. ",
        "minutes": "{m} min {s} s",
        "images_header": ["Variante", "Dimensione", "Compressa (docker save, gzip)", "Build da zero", "Avvio a freddo, 1 CPU", "Avvio a freddo, 0,1 CPU"],
        "render_cold_header": ["Servizio", "Campioni a freddo", "Primo byte di `/up` dopo lo spegnimento (mediana)", "`/` subito dopo (mediana)"],
        "render_warm_first": "Workload",
        "render_warm_median": "{service} mediana",
        "run_one": "mediana di {n} esecuzione, misurazione di {w} s",
        "run_many": "mediana di {n} esecuzioni, misurazione di {w} s",
        "alt_title": "# Testo alternativo (dataset {dataset}, {foot})",
        "render_caption": "L'avvio a freddo è fatto soprattutto di tempo della piattaforma: assegnazione dell'istanza, download dell'immagine e avvio. "
                          "Render costruisce il servizio PHP da un Dockerfile, mentre i servizi Rust e Go scaricano l'immagine da GHCR. "
                          "Le latenze sono tempi misurati con curl da un solo punto di osservazione via internet (una nuova connessione per richiesta).",
        "tables_images": "## Dimensione dell'immagine, build da zero e avvio a freddo in locale",
        "tables_render": "## Render free tier: avvio a freddo e latenza a caldo",
    },
}

# Words printed inside the figures.
TEXT["en"].update({
    "ylabel_rps": "requests per second (log scale)",
    "headline_title": "Throughput per workload, 1 CPU, 10 connections",
    "headline_foot": "Higher is better. Log scale, so each gridline is 10x. {foot}.",
    "ylabel_latency": "latency, ms (log scale)",
    "p50_title": "Median (p50)",
    "p99_title": "99th percentile (p99)",
    "latency_foot": "Lower is better. 1 CPU, 10 connections, log scale. {foot}.",
    "scaling_xlabel": "concurrent connections",
    "scaling_foot": "1 CPU. Higher is better, log scale. {foot}.",
    "free_rps_title": "Throughput",
    "free_p99_title": "99th percentile latency",
    "ylabel_p99": "p99 latency, ms (log scale)",
    "free_foot": "Free-tier profile: 0.1 CPU, 512 MB, 10 connections. Log scale. {foot}.",
    "ylabel_memory": "anonymous memory, MiB",
    "memory_title": "Memory: idle and under load, 1 CPU",
    "memory_idle": "idle after start",
    "memory_mean": "mean under load",
    "memory_peak": "peak under load",
    "memory_foot": "Lower is better. cgroup anon memory; under load is the highest of the workloads at 10 connections. {foot}.",
    "costs_image": "Image size (MB)",
    "costs_build": "Clean build (s)",
    "costs_cold": "Cold start to first page (s), 1 CPU",
    "costs_foot": "Lower is better. Medians of 3. The tuned image builds on the deployed one, so its build time includes it.",
    "cover_title": "Laravel for Rust and Go, first look",
    "cover_subtitle": "the same app, measured against PHP",
})
TEXT["it"].update({
    "ylabel_rps": "richieste al secondo (scala logaritmica)",
    "headline_title": "Throughput per workload, 1 CPU, 10 connessioni",
    "headline_foot": "Più alto è meglio. Scala logaritmica: ogni linea della griglia vale 10 volte la precedente. {foot}.",
    "ylabel_latency": "latenza, ms (scala logaritmica)",
    "p50_title": "Mediana (p50)",
    "p99_title": "99° percentile (p99)",
    "latency_foot": "Meno è meglio. 1 CPU, 10 connessioni, scala logaritmica. {foot}.",
    "scaling_xlabel": "connessioni concorrenti",
    "scaling_foot": "1 CPU. Più alto è meglio, scala logaritmica. {foot}.",
    "free_rps_title": "Throughput",
    "free_p99_title": "Latenza al 99° percentile",
    "ylabel_p99": "latenza p99, ms (scala logaritmica)",
    "free_foot": "Profilo free tier: 0,1 CPU, 512 MB, 10 connessioni. Scala logaritmica. {foot}.",
    "ylabel_memory": "memoria anonima, MiB",
    "memory_title": "Memoria: a riposo e sotto carico, 1 CPU",
    "memory_idle": "a riposo dopo l'avvio",
    "memory_mean": "media sotto carico",
    "memory_peak": "picco sotto carico",
    "memory_foot": "Meno è meglio. Memoria anonima (cgroup); sotto carico è il massimo dei workload a 10 connessioni. {foot}.",
    "costs_image": "Dimensione dell'immagine (MB)",
    "costs_build": "Build da zero (s)",
    "costs_cold": "Avvio a freddo (s), 1 CPU",
    "costs_foot": "Meno è meglio. Mediane di 3 esecuzioni. L'immagine ottimizzata parte da quella distribuita, quindi il suo tempo di build include anche il suo.",
    "cover_title": "Laravel per Rust e Go, prima occhiata",
    "cover_subtitle": "la stessa app, misurata contro PHP",
})


def t(lang: str, key: str, **fields) -> str:
    return TEXT[check(lang)][key].format(**fields)
