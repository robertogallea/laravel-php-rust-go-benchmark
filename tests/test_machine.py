from bench.machine import collect_machine, conditions, parse_lscpu, parse_meminfo
from bench.runner import Result

LSCPU = """Architecture:                            x86_64
Model name:                              Intel(R) Core(TM) Ultra 7 155H
Thread(s) per core:                      2
Core(s) per socket:                      16
Socket(s):                               1
"""


def test_lscpu_gives_model_cores_and_sockets():
    cpu = parse_lscpu(LSCPU)
    assert cpu["model"] == "Intel(R) Core(TM) Ultra 7 155H" and cpu["cores"] == 16 and cpu["sockets"] == 1


def test_meminfo_total_is_in_bytes():
    assert parse_meminfo("MemTotal:       32000000 kB\nMemFree: 1 kB\n") == 32_000_000 * 1024


def fake_runner(argv, timeout=None):
    out = {"lscpu": LSCPU, "uname": "7.0.0-44-generic\n", "oha": "oha 1.17.0\n",
           "docker version": "29.10.1\n", "buildx version": "github.com/docker/buildx v0.39.1 abc\n",
           "docker ps": "nexus-compose-mcpo-1\tnexus-mcpo\nbench-rust\tbench/rust:7f59eb9\n"}
    for key, text in out.items():
        if key in " ".join(argv):
            return Result(0, text)
    return Result(1, "", "unknown")


FILES = {"/proc/meminfo": "MemTotal: 2048 kB\n", "/proc/loadavg": "4.29 4.92 5.37 3/900 1234\n",
         "/etc/os-release": 'PRETTY_NAME="Ubuntu 24.04.5 LTS"\nNAME="Ubuntu"\n'}


def test_machine_record_names_cpu_memory_os_kernel_and_tool_versions():
    m = collect_machine(fake_runner, FILES.__getitem__, logical_cpus=22)
    assert m["cpu"]["model"].startswith("Intel(R) Core(TM) Ultra 7") and m["cpu"]["threads"] == 22
    assert m["memory_bytes"] == 2048 * 1024
    assert m["os"] == "Ubuntu 24.04.5 LTS" and m["kernel"] == "7.0.0-44-generic"
    assert m["docker"] == "29.10.1" and m["oha"] == "oha 1.17.0"


def test_conditions_record_load_cpu_count_and_the_running_containers():
    c = conditions(fake_runner, FILES.__getitem__, logical_cpus=22)
    assert c["nproc"] == 22 and c["loadavg"] == [4.29, 4.92, 5.37]
    assert c["containers"] == ["bench-rust bench/rust:7f59eb9", "nexus-compose-mcpo-1 nexus-mcpo"]
