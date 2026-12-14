# SPDX-License-Identifier: GPL-2.0-only
"""Compare executed branch counts as long formatting runs double, independently of timing."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from tests.harden import SOURCES, STRICT

with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    body = root / "case.cpp"
    binary = root / "case"
    body.write_text(r'''
#include "filter.h"
#include <cstdlib>
int main(int, char** argv)
{
    size_t n = std::stoul(argv[1]);
    auto result = stripemoji::filter("a" + std::string(n - 5, '\x02') + "😀");
    return result.outcome != stripemoji::Outcome::Changed || result.replacement.size() != n-4;
}
''')
    subprocess.run(["clang++", *STRICT, "-O0", "-fprofile-instr-generate", "-fcoverage-mapping",
                    *SOURCES, body, "-o", binary], check=True)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["bytes", "total_branch_evaluations", "maximum_site_evaluations"])
    for exponent in range(13, 18):
        raw = root / "run.profraw"
        merged = root / "run.profdata"
        subprocess.run([binary, str(1 << exponent)], check=True,
                       env=dict(os.environ, LLVM_PROFILE_FILE=str(raw)))
        subprocess.run(["llvm-profdata", "merge", "-sparse", raw, "-o", merged], check=True)
        data = json.loads(subprocess.check_output(
            ["llvm-cov", "export", binary, "-instr-profile=" + str(merged), *SOURCES, "src/engine/scan.h"]))
        counts = [b[4] + b[5] for f in data["data"][0]["files"] for b in f["branches"]]
        writer.writerow([1 << exponent, sum(counts), max(counts)])
        raw.unlink()
