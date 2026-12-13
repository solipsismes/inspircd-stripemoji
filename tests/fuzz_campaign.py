# SPDX-License-Identifier: GPL-2.0-only
"""Run bounded single-process libFuzzer targets in a new output directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

from tests.corpus import read_corpus
from tests.engine import broken, fixtures, links, messages, mixed_streams, regressions
from tests.harden import SAN, SOURCES, STRICT, run

NAMES = ("raw", "unicode", "malformed", "formatting", "url", "ctcp")


def seeds():
    common = {data for data, *_ in [*fixtures(), *regressions()] if data}
    emoji = {row.text.encode() for row in read_corpus()}
    bad = set(broken()) | set(mixed_streams())
    return [common | emoji | bad, common | emoji, common | bad, common | set(mixed_streams()),
            common | {s.encode() if isinstance(s, str) else s for s in links()},
            common | {data for data, *_ in messages()}]


def campaign(root, index, inputs, seconds):
    name = NAMES[index]
    work = root / name
    start, corpus = work / "seeds", work / "evolved"
    start.mkdir(parents=True)
    corpus.mkdir()
    for data in sorted(inputs - {b""}):
        (start / hashlib.sha256(data).hexdigest()).write_bytes(data)
    seed = 42001 + index
    cmd = [str(root / name / "fuzzer"), str(corpus), str(start), f"-seed={seed}",
           f"-max_total_time={seconds}", "-max_len=4096", "-timeout=10", "-rss_limit_mb=512",
           "-malloc_limit_mb=128", "-print_final_stats=1", "-verbosity=1",
           f"-artifact_prefix={work}/"]
    t = time.monotonic()
    with (work / "log").open("wb") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        try:
            while proc.poll() is None:
                if time.monotonic() - t > seconds + 45 or len(list(corpus.iterdir())) > 12000:
                    raise RuntimeError(f"{name}: time or disk budget exceeded")
                time.sleep(0.5)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    if proc.returncode:
        raise RuntimeError(f"{name} exited with {proc.returncode}, inspect the log and reproducer")
    log = (work / "log").read_text()
    def metric(pattern):
        return int(re.findall(pattern, log)[-1])
    summary = dict(target=name, seed=seed, seed_files=len(list(start.iterdir())),
                   evolved_files=len(list(corpus.iterdir())),
                   evolved_bytes=sum(p.stat().st_size for p in corpus.iterdir()),
                   executions=metric(r"stat::number_of_executed_units:\s+(\d+)"),
                   seconds=metric(r"Done \d+ runs in (\d+) second"),
                   edges=metric(r"DONE\s+cov: (\d+)"), features=metric(r"DONE.*ft: (\d+)"),
                   peak_mib=metric(r"stat::peak_rss_mb:\s+(\d+)"))
    print(summary, flush=True)
    (work / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seconds", type=int, default=90)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 600:
        parser.error("Choose between 1 and 600 seconds per target")
    root = args.out.resolve()
    root.mkdir(parents=True)
    flags = ["clang++", *STRICT, *SAN, "-fsanitize=fuzzer,integer,bounds"]
    objects = []
    for path in SOURCES:
        obj = root / (Path(path).stem + ".o")
        run([*flags, "-c", path, "-o", obj])
        objects.append(obj)
    for i, name in enumerate(NAMES):
        (root / name).mkdir()
        run([*flags, f"-DSTRIPEMOJI_TARGET={i}", "tests/fuzz/target.cpp", *objects,
             "-o", root / name / "fuzzer"])
    os.environ["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
    os.environ["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = [pool.submit(campaign, root, i, samples, args.seconds)
                for i, samples in enumerate(seeds())]
        summary = [job.result() for job in jobs]
    (root / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
