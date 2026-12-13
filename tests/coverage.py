# SPDX-License-Identifier: GPL-2.0-only
"""Collect LLVM coverage of the real engine, excluding the test driver and system files."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from tests.harden import DRIVER, SOURCES, STRICT, run


def tool(name):
    if shutil.which(name):
        return name
    return subprocess.check_output(["xcrun", "--find", name], text=True).strip()


def measure(root):
    root.mkdir(parents=True)
    binary = root / "driver"
    run(["clang++", *STRICT, "-O0", "-g", "-fprofile-instr-generate", "-fcoverage-mapping",
         *SOURCES, *DRIVER, "-o", binary])
    env = dict(os.environ, LLVM_PROFILE_FILE=str(root / "test-%m.profraw"))
    run([sys.executable, "-m", "tests.engine", binary], env=env)
    profile = root / "engine.profdata"
    run([tool("llvm-profdata"), "merge", "-sparse", *root.glob("*.profraw"), "-o", profile])
    cmd = [binary, "-instr-profile=" + str(profile), *SOURCES, "src/engine/scan.h"]
    cov = tool("llvm-cov")
    run([cov, "report", *cmd])
    with (root / "branches.txt").open("w") as log:
        run([cov, "show", "-show-branches=count", *cmd], stdout=log)
    data = json.loads(subprocess.check_output([cov, "export", "-summary-only", *cmd]))["data"][0]
    summary = {Path(f["filename"]).name: f["summary"] for f in data["files"]}
    summary["total"] = data["totals"]
    (root / "coverage.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    measure(parser.parse_args().out.resolve())
