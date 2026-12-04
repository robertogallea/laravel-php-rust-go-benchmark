"""The figure command in Italian: `--lang it` draws the same figures with Italian words and number formats,
and writes them beside the English ones as <name>.it.png (the English outputs are never touched)."""
import hashlib

import pytest
from PIL import Image

from bench import figdata as fd
from bench import figures
from bench.cli import main
from bench.figures import build_figures
from test_figures import make_full_five, make_results


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_numbers_take_the_italian_separators():
    assert fd.fmt_rate(4531.2, "it") == "4.531"
    assert fd.fmt_rate(80.14, "it") == "80,1"
    assert fd.fmt_ms(2.43, "it") == "2,4"
    assert fd.fmt_ms(1234.0, "it") == "1.234"
    assert fd.fmt_rate(4531.2) == "4,531" and fd.fmt_rate(4531.2, "en") == "4,531"
    assert figures._compact(4531, "it") == "4,5k" and figures._compact(4531) == "4.5k"
    assert figures._compact(0.5, "it") == "0,50"


def test_variant_labels_are_translated_and_default_to_english():
    assert fd.label("php-fpm-deployed") == "PHP-FPM (as deployed)"
    assert fd.label("php-fpm-deployed", "it") == "PHP-FPM (come distribuito)"
    assert fd.label("php-fpm-tuned", "it") == "PHP-FPM (ottimizzato)"
    assert fd.label("rust", "it") == "Rust" and fd.label("go", "it") == "Go"
    assert fd.label("php-octane-frankenphp", "it") == "Octane (FrankenPHP)"


def test_an_unknown_language_is_refused():
    with pytest.raises(ValueError):
        fd.label("rust", "fr")


def test_alt_texts_read_in_italian_with_italian_numbers():
    data = {"home": {"rust": 4531.2, "php-fpm-deployed": 80.14}}
    alt = fd.alt_headline(data, lang="it")
    assert alt.startswith("Grafico a barre raggruppate")
    assert "home: Rust 4.531 richieste/s, PHP-FPM (come distribuito) 80,1 richieste/s" in alt
    assert "req/s" not in alt
    assert fd.alt_headline(data).startswith("Grouped bar chart")
    latency = fd.alt_latency({"home": {"rust": 2.43}}, {"home": {"rust": 2.9}}, lang="it")
    assert "Mediana (p50): home: Rust 2,4 ms" in latency and "99° percentile (p99): home: Rust 2,9 ms" in latency


def test_tables_and_provenance_in_italian():
    costs = {"rust": {"image_mb": 130.2, "gzip_mb": 46.1, "build_s": 182.0, "cold_cpu1_s": 0.29, "cold_free_s": 1.66}}
    table = fd.images_table(costs, "it")
    assert "| Variante | Dimensione | Compressa (docker save, gzip) | Build da zero | Avvio a freddo, 1 CPU | Avvio a freddo, 0,1 CPU |" in table
    assert "| Rust | 130,2 MB | 46,1 MB | 3 min 2 s | 0,29 s | 1,66 s |" in table
    assert fd.provenance([{"meta": {"run": 3, "measured_s": 60}}], "it") == "mediana di 3 esecuzioni, misurazione di 60 s"
    assert fd.provenance([{"meta": {"run": 1, "measured_s": 15}}], "it") == "mediana di 1 esecuzione, misurazione di 15 s"
    assert fd.provenance([{"meta": {"run": 3, "measured_s": 60}}]) == "median of 3 runs, 60 s measured window"
    assert "L'avvio a freddo" in fd.RENDER_CAPTIONS["it"] and fd.RENDER_CAPTION == fd.RENDER_CAPTIONS["en"]


def test_render_tables_in_italian():
    cold = {"records": [{"service": "rust", "cold": True, "up": {"ttfb_s": 11.47, "total_s": 11.5}, "home": {"ttfb_s": 1, "total_s": 0.37}}]}
    warm = {"summary": {"rust": {"home": {"total_s": {"n": 30, "median": 0.345, "p90": 0.4, "max": 0.5}}}}}
    table = fd.render_tables(cold, warm, "it")
    assert "| Servizio | Campioni a freddo | Primo byte di `/up` dopo lo spegnimento (mediana) | `/` subito dopo (mediana) |" in table
    assert "| Rust | 1 | 11,5 s | 370 ms |" in table
    assert "| Workload | Rust mediana |" in table


def test_italian_figures_sit_beside_the_english_ones_and_leave_them_untouched(tmp_path):
    root = tmp_path / "results"
    make_full_five(root)
    out = tmp_path / "o"
    english = build_figures("full-five", results=root, out=out)
    before = {p.name: digest(p) for p in english}
    italian = build_figures("full-five", results=root, out=out, lang="it")
    assert {p.name for p in italian} == {"headline.it.png", "latency.it.png", "scaling.it.png", "free.it.png", "memory.it.png",
                                         "costs.it.png", "cover.it.jpg", "tables.it.md", "ALT.it.md"}
    assert {p.name: digest(p) for p in english} == before
    assert Image.open(out / "cover.it.jpg").size == (1600, 900)
    assert digest(out / "headline.it.png") != before["headline.png"]
    alt = (out / "ALT.it.md").read_text()
    assert alt.startswith("# Testo alternativo (dataset full-five, mediana di 3 esecuzioni, misurazione di 15 s)")
    assert "richieste/s" in alt and "req/s" not in alt
    assert "Copertina con il titolo \"Laravel per Rust e Go, prima occhiata\"" in alt


def test_the_italian_figures_carry_italian_text(tmp_path, monkeypatch):
    root = tmp_path / "results"
    make_full_five(root)
    seen = []
    monkeypatch.setattr(figures, "_save", lambda fig, path: seen.append(([t.get_text() for t in fig.texts], [a.get_ylabel() for a in fig.axes], path.name)) or path)
    records = figures.load_dataset_records(root, "full-five")
    rows = figures.summarize_records(records)
    with figures._style():
        figures.fig_headline(rows, "mediana di 3 esecuzioni", tmp_path / "h.png", lang="it")
    texts, ylabels, _ = seen[0]
    assert "Throughput per workload, 1 CPU, 10 connessioni" in texts
    assert any(t.startswith("Più alto è meglio.") for t in texts)
    assert ylabels == ["richieste al secondo (scala logaritmica)"]


def test_footers_capitalise_the_fragment_after_a_full_stop_in_italian_only():
    from bench import lang as lg

    assert lg.sentence("mediana di 3 esecuzioni", "it") == "Mediana di 3 esecuzioni"
    assert lg.sentence("median of 3 runs") == "median of 3 runs"
    assert lg.tick_label("PHP-FPM (come distribuito)", "it") == "PHP-FPM\n(come distribuito)"
    assert lg.tick_label("PHP-FPM (as deployed)") == "PHP-FPM (as deployed)"


def test_the_cover_uses_the_italian_title(tmp_path):
    root = tmp_path / "results"
    make_full_five(root)
    rows = figures.summarize_records(figures.load_dataset_records(root, "full-five"))
    alt = figures.fig_cover(rows, tmp_path / "c.jpg", lang="it")
    assert figures.COVER_TEXT["it"] == ("Laravel per Rust e Go, prima occhiata", "la stessa app, misurata contro PHP")
    assert "la stessa app, misurata contro PHP" in alt


def test_the_figures_command_takes_a_language(tmp_path):
    root = tmp_path / "results"
    make_full_five(root)
    out = tmp_path / "o"
    assert main(["figures", "--dataset", "full-five", "--results", str(root), "--out", str(out), "--lang", "it"]) == 0
    assert (out / "headline.it.png").exists() and not (out / "headline.png").exists()
    with pytest.raises(SystemExit):
        main(["figures", "--dataset", "full-five", "--lang", "fr"])
