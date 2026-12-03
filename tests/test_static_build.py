from pathlib import Path

from bench.runner import build_argv
from bench.sources import Lock
from bench.static import parse_build_log

LOCK = Lock(commits={"rust-showcase": "7f59eb9701d9197dd9d5339162edf2a4efb43506",
                     "php-showcase": "ba601b0af96c7372cce924b74d457bf2f547dcee"})

LOG = """\
#1 [internal] load build definition from Dockerfile
#1 DONE 0.0s

#7 [builder 6/8] RUN scripts/build-css.sh && test -s public/css/app.css && cargo build --release --locked --bin codice-fiscale-studio
#7 2.114 fetched tailwind
#7 9.800  Downloading crates ...
#7 41.250    Compiling serde v1.0.200
#7 170.500    Compiling laravel-rust v0.1.4
#7 190.000    Compiling codice-fiscale-studio v0.1.0 (/app)
#7 235.400     Finished `release` profile [optimized] target(s) in 3m 54s
#7 DONE 236.0s

#9 [dataset 3/3] RUN mkdir -p /app/storage/codicefiscale
#9 DONE 12.5s

#10 [runtime 2/2] COPY --from=builder /app/resources ./resources
#10 CACHED
"""


def test_build_log_gives_each_step_its_duration_and_cached_steps_none():
    steps = parse_build_log(LOG)["steps"]
    by = {s["name"].split("]")[0] + "]": s for s in steps}
    assert by["[builder 6/8]"]["seconds"] == 236.0
    assert by["[dataset 3/3]"]["seconds"] == 12.5
    assert by["[runtime 2/2]"]["cached"] is True


def test_cargo_step_is_split_at_the_app_crate_compile_line():
    split = parse_build_log(LOG, app_marker=r"Compiling codice-fiscale-studio v")["split"]
    assert split == {"before_app_crate_s": 190.0, "app_crate_s": 46.0, "step_s": 236.0}


def test_no_split_without_an_app_crate_line():
    assert parse_build_log(LOG, app_marker=r"Compiling nope v")["split"] is None


def test_clean_build_argv_ignores_the_cache_never_pulls_and_can_use_a_throwaway_tag():
    argv = build_argv("rust", LOCK, build_root=Path("/b"), no_cache=True, tag="bench-timing/rust:1")
    assert "--no-cache" in argv and "--progress=plain" in argv
    assert "--pull" not in argv
    assert argv[argv.index("-t") + 1] == "bench-timing/rust:1"
    assert "--no-cache" not in build_argv("rust", LOCK, build_root=Path("/b"))
    overlay = build_argv("php-fpm-tuned", LOCK, build_root=Path("/b"), no_cache=True, tag="t:1")
    assert "--no-cache" in overlay and overlay[overlay.index("-t") + 1] == "t:1"


def test_a_step_header_that_buildkit_prints_again_is_listed_once():
    log = "#3 [a 1/2] RUN x\n#4 [a 2/2] RUN y\n#3 [a 1/2] RUN x\n#3 DONE 1.0s\n#4 DONE 2.0s\n"
    assert [s["name"] for s in parse_build_log(log)["steps"]] == ["[a 1/2] RUN x", "[a 2/2] RUN y"]


def test_each_source_declares_where_its_app_build_starts():
    import re

    from bench.sources import SOURCES

    assert re.search(SOURCES["rust-showcase"].app_build_marker, "#12 190.0 Compiling codice-fiscale-studio v0.1.0 (/app)")
    assert SOURCES["php-showcase"].app_build_marker is None


GO_LOG = """\
#13 [builder 4/7] RUN go mod download
#13 DONE 34.0s

#17 [builder 5/7] COPY . .
#17 DONE 0.0s

#18 [builder 6/7] RUN scripts/build-css.sh     && test -s public/css/app.css
#18 36.15 Done in 60ms
#18 DONE 36.3s

#19 [builder 7/7] RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/codice-fiscale-studio .
#19 DONE 15.2s

#24 [dataset 6/6] RUN mkdir -p /app/storage/codicefiscale
#24 DONE 23.1s
"""


def test_a_build_step_that_prints_nothing_is_split_off_by_its_header_from_the_builder_steps_before_it():
    # `go build` is silent: the app build is the whole step, the dependency part the builder steps before it.
    split = parse_build_log(GO_LOG, app_marker=r"RUN CGO_ENABLED=0 go build")["split"]
    assert split == {"before_app_crate_s": 70.3, "app_crate_s": 15.2, "step_s": 15.2}


def test_the_go_source_declares_the_go_build_step_as_its_app_build():
    import re

    from bench.sources import SOURCES

    header = '#19 [builder 7/7] RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/codice-fiscale-studio .'
    assert re.search(SOURCES["go-showcase"].app_build_marker, header)
    assert parse_build_log(GO_LOG, app_marker=SOURCES["go-showcase"].app_build_marker)["split"]["app_crate_s"] == 15.2
