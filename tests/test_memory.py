import time

from bench.memory import MemorySampler, parse_cgroup_sample, summarize_samples

MIB = 1024 * 1024


def sample(current, anon, inactive_file=0, cpu_usec=0, throttled=0):
    return {"current": current * MIB, "anon": anon * MIB, "inactive_file": inactive_file * MIB,
            "cpu_usec": cpu_usec, "nr_throttled": throttled}


def test_summary_reports_peak_and_mean_of_anon_and_of_docker_stats_usage():
    s = summarize_samples([sample(100, 20, 40), sample(120, 30, 40), sample(110, 25, 40)])
    assert s["anon_peak_bytes"] == 30 * MIB
    assert s["anon_mean_bytes"] == 25 * MIB
    # docker stats shows memory.current minus inactive file cache
    assert s["usage_peak_bytes"] == 80 * MIB
    assert s["usage_mean_bytes"] == 70 * MIB
    assert s["samples"] == 3


def test_summary_reports_cpu_time_and_throttling_consumed_during_the_window():
    s = summarize_samples([sample(1, 1, cpu_usec=1_000_000, throttled=5), sample(1, 1, cpu_usec=4_500_000, throttled=25)])
    assert s["cpu_seconds"] == 3.5
    assert s["throttled_periods"] == 20


def test_parse_cgroup_sample_reads_memory_current_memory_stat_and_cpu_stat():
    got = parse_cgroup_sample("1048576\n", "anon 2048\nfile 99\ninactive_file 512\n",
                              "usage_usec 77\nnr_throttled 3\nthrottled_usec 9\n")
    assert got == {"current": 1048576, "anon": 2048, "inactive_file": 512, "cpu_usec": 77, "nr_throttled": 3}


def test_sampler_collects_samples_while_running_and_one_more_at_stop():
    seen = []

    def read():
        seen.append(1)
        return sample(100 + len(seen), 10)

    sampler = MemorySampler(read, interval_s=0.01)
    sampler.start()
    time.sleep(0.1)
    summary = sampler.stop()
    assert summary["samples"] >= 3
    assert summary["samples"] == len(seen)
    assert summary["anon_peak_bytes"] == 10 * MIB


def test_a_failing_read_does_not_kill_the_sampler():
    calls = []

    def read():
        calls.append(1)
        if len(calls) == 1:
            raise OSError("cgroup vanished")
        return sample(1, 1)

    sampler = MemorySampler(read, interval_s=0.01)
    sampler.start()
    time.sleep(0.05)
    assert sampler.stop()["samples"] >= 1
