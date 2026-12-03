# Parity

Before anything is timed, `bench parity` starts each variant in a container and runs the four workloads against it with the fixed inputs from `bench/workloads.py`.
It compares what a visitor reads back with what the codice fiscale rules and the seeded data require, and exits non-zero on a value mismatch.
It works on any set of variants (`bench parity --variants rust php-fpm-deployed ...`) and writes `results/parity.json`.

## Result

Every app returns the same values on all four workloads, including the Go app (checked on 2026-12-03 against the provisional Go lock, commit `abd8cde`, 50 calculate replays per variant).
Calculating Mario Rossi, born 1985-04-12 in Milano (F205), gives `RSSMRA85D12F205O` in all.
Decoding `RSSMRA85D12F205O` gives Male, 1985-04-12, MILANO, and no omocodia variant, in all.
`/people` lists the same three rows in the same order: Giulia Bianchi `BNCGLI90P63F839R`, Mario Rossi `RSSMRA85D12F205O`, Luca Verdi `VRDLCU78T01L219R`.
The birthplace dataset is the same release assets in both (19,894 municipalities, 285 foreign countries).

## What each workload sends

`/`, decode and `/people` are the same plain GET in every app.
Calculate has no GET in either app, so the harness prepares one fixed request per container and oha replays it.
In the Rust and Go apps calculate is a form POST to `/calculate` with a session cookie, a CSRF token and the htmx header, which is what the page's own form sends.
In the PHP app calculate is a Livewire call: a JSON POST to `/livewire/update` with the session cookie, the CSRF token, the component snapshot taken from `/` and a `generate` call with the five field values.
The cookie, token and snapshot come from one GET of `/` when the container starts, and the request is then fixed.
Before every load run the request is replayed 50 times and each answer must be 2xx and contain the correct code, so a request that only works once never reaches the timer.
A 20 second run at 50 connections ended with 200 as the only status code in both apps (52,298 requests on Rust, 966 on PHP).

## Response sizes

| workload | Rust | PHP (FPM, as deployed) | Go |
|---|---|---|---|
| `/` | 23,993 B | 50,721 B | 23,987 B |
| decode | 32,120 B | 58,011 B | 32,114 B |
| `/people` | 9,283 B | 18,432 B | 9,279 B |
| calculate | 10,810 B | 30,374 B | 10,810 B |

The sizes are raw HTML. oha asks for compressed bodies by default and FrankenPHP's Caddy then answers with zstd (the home page shrank from 50.7 KB to 7.5 KB), while nginx and the Rust server send plain bodies. The load runs therefore send `Accept-Encoding: identity` on every request in every variant.
The calculate sizes depend on the protocol.
The Rust htmx request returns only the result panel.
The same POST without the htmx header returns the whole page (30,081 B).
Livewire returns the re-rendered component as JSON, including the snapshot it needs for the next call.

## Why `/` is 50.7 KB on PHP and 24 KB on Rust

The visible text is the same: about 1.5 KB in both pages.
The difference is all markup: fonts, images and bundles are linked from both pages and none is inlined.
The biggest part is Tailwind class strings: 25.2 KB of `class` attributes on PHP against 8.5 KB on Rust, for 148 and 114 elements.
Flux UI components emit long utility strings per element (about 170 B each on average, against 74 B in the hand-written Blade of the Rust app).
Inline SVG adds 4.5 KB: nine icons on PHP against one on Rust.
Livewire adds its component snapshot and effects (1.7 KB on the page), its inline style block (1.3 KB), a larger inline script (1.3 KB against 0.2 KB) and `wire:*`, `x-*` and `data-flux-*` attributes on many elements (4.4 KB against 0.2 KB, overlapping the snapshot).
The remaining few hundred bytes are Blade comment markers and extra whitespace.
Compressed with gzip the PHP page is 7.1 KB and the Rust page 4.0 KB, so on a real connection with compression the gap shrinks from 27 KB to about 3 KB.

## Differences that stay

The apps render different markup for the same content, so parity compares the values a visitor reads.
Calculate returns a fragment on Rust and a JSON envelope on PHP.
PHP reads the birthplace dataset from SQLite on each request and Rust holds it in memory.
Those are properties of the stacks and belong to what the benchmark measures.
