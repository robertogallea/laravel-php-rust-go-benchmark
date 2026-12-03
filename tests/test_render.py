import json

from bench.render import Sample, parse_probe

HEADERS = ("HTTP/2 200 \r\ncontent-type: text/html\r\ncf-ray: a639e5831817ea3f-FCO\r\nserver: cloudflare\r\n\r\n")
TIMING = {"http_code": 200, "time_namelookup": 0.19, "time_connect": 0.22, "time_appconnect": 0.30,
          "time_starttransfer": 0.54, "time_total": 0.56, "size_download": 123, "remote_ip": "104.21.1.2"}


def curl_stdout(headers=HEADERS, timing=TIMING):
    return headers + "\n@@TIMING@@" + json.dumps(timing)


def test_a_curl_answer_becomes_a_sample_with_per_phase_times_and_the_cloudflare_colo():
    s = parse_probe(curl_stdout(), url="https://x.example/up", at="2026-12-02T11:12:25Z")
    assert s == Sample(url="https://x.example/up", at="2026-12-02T11:12:25Z", status=200, dns_s=0.19, connect_s=0.22,
                       tls_s=0.30, ttfb_s=0.54, total_s=0.56, size=123, cf_ray="a639e5831817ea3f-FCO", colo="FCO")


def test_an_answer_without_a_cf_ray_header_has_no_colo():
    s = parse_probe(curl_stdout(headers="HTTP/2 200 \r\n\r\n"), url="u", at="t")
    assert (s.cf_ray, s.colo) == (None, None)


def sample(total=0.4, ttfb=None, status=200, **kw):
    return Sample(url="u", at="t", status=status, dns_s=0.1, connect_s=0.1, tls_s=0.2, ttfb_s=total if ttfb is None else ttfb,
                  total_s=total, size=10, cf_ray=None, colo=None, **kw)


def test_a_first_answer_that_takes_seconds_is_cold_and_a_fast_one_is_warm():
    from bench.render import is_cold

    assert is_cold(sample(total=13.5)) is True
    assert is_cold(sample(total=0.54)) is False


def test_the_cold_threshold_is_on_time_to_first_byte_and_can_be_changed():
    from bench.render import is_cold

    assert is_cold(sample(total=3.0, ttfb=3.0), threshold_s=5) is False
    assert is_cold(sample(total=3.0, ttfb=3.0), threshold_s=2) is True


def test_stats_give_median_p90_and_max():
    from bench.render import stats

    totals = [float(n) for n in range(1, 11)]  # 1..10
    assert stats(totals) == {"n": 10, "median": 5.5, "p90": 9.1, "max": 10.0}


class World:
    """A fake clock, and services that spin down after `spin_down_s` without traffic."""

    def __init__(self, services, spin_down_s=900, wake_s=20.0, warm_misses=()):
        self.t, self.last, self.spin_down_s, self.wake_s = 0.0, {}, spin_down_s, wake_s
        self.services, self.keepalive = services, set(warm_misses)  # (service, round) pairs another visitor kept alive
        self.rounds = {}
        self.calls = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def probe(self, url, request=None):
        svc = next(n for n, base in self.services.items() if url.startswith(base))
        idle = self.t - self.last.get(svc, -1e9)
        cold = idle > self.spin_down_s and (svc, self.rounds.get(svc, 0) + 1) not in self.keepalive
        if url.endswith("/up"):
            self.rounds[svc] = self.rounds.get(svc, 0) + 1
        took = self.wake_s if cold else 0.3
        self.t += took
        self.last[svc] = self.t
        self.calls.append(url)
        return sample(total=took)


def test_cold_campaign_waits_out_the_idle_period_and_collects_the_target_of_cold_samples_per_service():
    from bench.render import cold_campaign

    services = {"rust": "https://rs.example", "php": "https://php.example"}
    w = World(services)
    out = cold_campaign(services, w.probe, w.sleep, w.now, idle_s=1000, target=3, max_rounds=6)
    assert [(r["service"], r["cold"]) for r in out] == [(s, True) for _ in range(3) for s in services]
    assert all(r["idle_s"] >= 1000 for r in out)
    assert w.calls[:4] == ["https://rs.example/up", "https://rs.example/", "https://php.example/up", "https://php.example/"]


def test_a_sample_that_answers_fast_is_kept_but_marked_warm_and_does_not_count_toward_the_target():
    from bench.render import cold_campaign

    services = {"rust": "https://rs.example", "php": "https://php.example"}
    w = World(services, warm_misses={("rust", 1)})
    out = cold_campaign(services, w.probe, w.sleep, w.now, idle_s=1000, target=2, max_rounds=6)
    rust = [r["cold"] for r in out if r["service"] == "rust"]
    assert rust == [False, True, True]
    assert [r["cold"] for r in out if r["service"] == "php"] == [True, True]


def test_cold_campaign_gives_up_after_max_rounds_and_reports_what_it_got():
    from bench.render import cold_campaign

    services = {"rust": "https://rs.example"}
    w = World(services, warm_misses={("rust", n) for n in range(1, 10)})
    out = cold_campaign(services, w.probe, w.sleep, w.now, idle_s=1000, target=3, max_rounds=4)
    assert len(out) == 4 and not any(r["cold"] for r in out)


def test_curl_argv_replays_a_post_with_its_headers_and_body_and_asks_for_identity_encoding():
    from bench.render import curl_argv
    from bench.workloads import Request

    argv = curl_argv("https://x.example/calculate", Request("POST", "/calculate", (("X-CSRF-TOKEN", "T"),), "a=1"))
    assert argv[0] == "curl" and argv[-1] == "https://x.example/calculate"
    pairs = list(zip(argv, argv[1:]))
    assert ("-X", "POST") in pairs and ("--data-raw", "a=1") in pairs
    assert ("-H", "X-CSRF-TOKEN: T") in pairs and ("-H", "Accept-Encoding: identity") in pairs
    assert "-D" in argv and any(a.startswith("\n" + "@@TIMING@@") for a in argv)


def test_curl_argv_for_a_plain_get_sends_no_body():
    from bench.render import curl_argv

    argv = curl_argv("https://x.example/", None)
    assert "--data-raw" not in argv and ("-X", "GET") in list(zip(argv, argv[1:]))


def test_probe_runs_curl_through_the_runner_and_parses_the_answer():
    from bench.render import probe

    seen = []

    def runner(argv, timeout=None):
        seen.append(argv)
        return type("R", (), {"returncode": 0, "stdout": curl_stdout(), "stderr": ""})()

    s = probe("https://x.example/up", None, runner=runner, clock=lambda: "2026-12-02T10:00:00Z")
    assert (s.status, s.colo, s.at) == (200, "FCO", "2026-12-02T10:00:00Z")
    assert seen[0][-1] == "https://x.example/up"


def test_a_failing_curl_raises_with_its_error():
    import pytest

    from bench.render import probe

    def runner(argv, timeout=None):
        return type("R", (), {"returncode": 28, "stdout": "", "stderr": "timed out"})()

    with pytest.raises(RuntimeError, match="timed out"):
        probe("https://x.example/", None, runner=runner, clock=lambda: "t")


def test_warm_run_interleaves_services_within_each_workload_and_workloads_within_each_round():
    from bench.render import warm_run

    targets = {("rust", "home"): ("https://rs/", None), ("php", "home"): ("https://php/", None),
               ("rust", "people"): ("https://rs/people", None), ("php", "people"): ("https://php/people", None)}
    calls = []

    def fake_probe(url, request=None):
        calls.append(url)
        return sample()

    out = warm_run(targets, fake_probe, n=2)
    assert calls == ["https://rs/", "https://php/", "https://rs/people", "https://php/people"] * 2
    assert [(r["service"], r["workload"], r["i"]) for r in out[:4]] == [
        ("rust", "home", 1), ("php", "home", 1), ("rust", "people", 1), ("php", "people", 1)]


def test_warm_summary_gives_stats_sizes_statuses_and_colos_per_service_and_workload():
    from bench.render import summarize_warm

    rows = [{"service": "rust", "workload": "home", "i": i,
             "sample": Sample("u", "t", 200, 0.1, 0.1, 0.2, i / 10, i / 10, 100 + i % 2, "r-FCO", "FCO")} for i in range(1, 11)]
    s = summarize_warm(rows)["rust"]["home"]
    assert s["total_s"] == {"n": 10, "median": 0.55, "p90": 0.91, "max": 1.0}
    assert s["ttfb_s"]["median"] == 0.55
    assert (s["size_min"], s["size_max"], s["statuses"], s["colos"]) == (100, 101, [200], ["FCO"])


def test_cold_campaign_hands_every_record_to_on_record_as_it_is_taken():
    from bench.render import cold_campaign

    services = {"rust": "https://rs.example"}
    w = World(services)
    seen = []
    out = cold_campaign(services, w.probe, w.sleep, w.now, idle_s=1000, target=2, max_rounds=3, on_record=seen.append)
    assert seen == out and len(seen) == 2


def test_targets_reuse_the_local_workloads_and_prepare_calculate_from_the_live_page():
    from bench.render import SERVICES, warm_targets
    from bench.workloads import WORKLOADS
    from test_calculate import PHP_HOME, RUST_HOME, FakeClient

    homes = {"rust": RUST_HOME, "php": PHP_HOME, "go": RUST_HOME}
    targets = warm_targets(lambda service: FakeClient(homes[service]))
    assert list(targets) == [(s, w) for w in ("home", "calculate", "decode", "people") for s in ("rust", "php", "go")]
    url, req = targets[("rust", "calculate")]
    assert (url, req.method, req.path) == (SERVICES["rust"] + "/calculate", "POST", "/calculate")
    url, req = targets[("php", "calculate")]
    assert (url, req.path) == (SERVICES["php"] + "/livewire/update", "/livewire/update")
    url, req = targets[("php", "decode")]
    assert url == SERVICES["php"] + WORKLOADS["decode"].path and req is None


def _cold_record(service, rnd, cold, ttfb, total, colo="FCO"):
    from dataclasses import asdict

    mk = lambda t, tt: asdict(Sample("u", "2026-12-02T11:30:00Z", 200, 0.1, 0.12, 0.2, t, tt, 10, "r-" + colo, colo))
    return {"service": service, "round": rnd, "idle_s": 1020.5, "cold": cold, "up": mk(ttfb, total), "home": mk(0.6, 0.7)}


def test_report_renders_cold_and_warm_tables_from_the_stored_json(tmp_path):
    from dataclasses import asdict

    from bench.render import render_report, summarize_warm

    (tmp_path / "cold.json").write_text(json.dumps({"records": [
        _cold_record("rust", 1, True, 5.0, 5.1), _cold_record("php", 1, False, 0.3, 0.31)]}))
    rows = [{"service": "php", "workload": "home", "i": 1, "sample": sample(total=0.5)}]
    (tmp_path / "warm.json").write_text(json.dumps({"summary": summarize_warm(rows)}))
    text = render_report(tmp_path)
    assert "| rust | 1 | cold | 1020 | 5.000 | 5.100 |" in text
    assert "| php | 1 | warm | 1020 | 0.300 | 0.310 |" in text
    assert "| php | home | 1 | 0.500 | 0.500 | 0.500 | 10 |" in text


def test_services_come_from_one_table_naming_url_label_and_local_variant():
    from bench.render import RENDER_SERVICES, SERVICES, VARIANT_OF

    assert list(SERVICES) == list(RENDER_SERVICES) == ["rust", "php", "go"]
    assert all(v.url == SERVICES[k] and v.variant == VARIANT_OF[k] for k, v in RENDER_SERVICES.items())
    assert RENDER_SERVICES["php"].label == "PHP" and RENDER_SERVICES["php"].variant == "php-fpm-deployed"


def test_go_service_is_the_go_showcase_on_render_mapped_to_the_go_variant():
    from bench.render import RENDER_SERVICES, VARIANT_OF

    go = RENDER_SERVICES["go"]
    assert (go.url, go.label, go.variant) == ("https://laravel-codicefiscale-go-showcase.onrender.com", "Go", "go")
    assert VARIANT_OF["go"] == "go"
