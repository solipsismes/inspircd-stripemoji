# SPDX-License-Identifier: GPL-2.0-only
"""Separate build and measurement steps so both environments can be idle at timing."""
import argparse
import csv
from pathlib import Path
import statistics
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("out", type=Path)
parser.add_argument("--build", action="store_true")
parser.add_argument("--compiler", default="clang++")
parser.add_argument("--cpu", help="Pin with taskset on Linux")
args = parser.parse_args()
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
if args.build:
    for binary, flags in [("time", []), ("memory", ["-DCOUNT_ALLOCATIONS"])]:
        cmd = [args.compiler, "-std=c++17", "-O2", "-DNDEBUG", "-Wall", "-Wextra", "-Werror",
               "-Wconversion", "-Wshadow", "-pedantic", "-Isrc/engine", *flags,
               *sorted(Path("src/engine").glob("*.cpp")), "bench/bench.cpp", "-o", out / binary]
        subprocess.run(cmd, check=True)
    raise SystemExit


def read(name):
    prefix = ["taskset", "-c", args.cpu] if args.cpu is not None else []
    lines = subprocess.check_output([*prefix, out / name], text=True).splitlines()
    result = {(case, int(n)): list(map(float, values)) for case, n, *values in csv.reader(lines)}
    if len(result) != 132:
        raise ValueError("Incomplete benchmark")
    return result


memory = read("memory")
runs = [read("time") for _ in range(5)]
header = ["case", "bytes", "samples", "batch", "p50_ns", "p95_ns", "p99_ns",
          "MiB_s", "process_peak_KiB", "allocations", "requested_bytes"]
with (out / "runs.csv").open("w", newline="") as raw, (out / "summary.csv").open("w", newline="") as report:
    rows = csv.writer(raw, lineterminator="\n")
    summary = csv.writer(report, lineterminator="\n")
    rows.writerow(["run", *header])
    summary.writerow([*header, "ns_per_byte", "p50_doubling_ratio"])
    previous = {}
    for key in memory:
        values = [run[key] + memory[key] for run in runs]
        for i, record in enumerate(values, 1):
            rows.writerow([i, *key, *record])
        medians = list(map(statistics.median, zip(*values)))
        case, n = key
        latency = medians[2]
        ratio = round(latency / previous[case], 3) if case in previous else ""
        summary.writerow([*key, *medians, round(latency / n, 3), ratio])
        previous[case] = latency
