# SPDX-License-Identifier: GPL-2.0-only
"""Standalone engine build matrix. Run from the repository root."""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys

STRICT = "-std=c++17 -Wall -Wextra -Wpedantic -Werror -Wconversion -Wsign-conversion -Wshadow -Isrc/engine".split()
SOURCES = sorted(str(path) for path in Path("src/engine").glob("*.cpp"))
SAN = ["-O1", "-g", "-fno-omit-frame-pointer", "-fno-optimize-sibling-calls",
       "-fno-sanitize-recover=all", "-fsanitize=address,undefined"]
DRIVER = ["tests/engine_driver.cpp"]


def run(cmd, **kwargs):
    print("+", shlex.join(map(str, cmd)), flush=True)
    subprocess.run(cmd, check=True, **kwargs)


def matrix(out, compilers, instrument):
    out.mkdir(parents=True, exist_ok=True)
    for compiler in compilers:
        if instrument:
            variants = {"asan": SAN + ["-DSTRIPEMOJI_NO_INTERPOSE"]}
            if "clang" in compiler:
                variants["asan"] += ["-fsanitize=integer,bounds"]
        else:
            variants = {"debug": ["-O0", "-g", "-D_GLIBCXX_ASSERTIONS"],
                        "release": ["-O2", "-DNDEBUG"]}
        for name, flags in variants.items():
            for sign in ("signed", "unsigned"):
                binary = out / f"{Path(compiler).name}-{name}-{sign}"
                run([compiler, *STRICT, *flags, f"-f{sign}-char", *SOURCES, *DRIVER, "-o", binary])
                run([sys.executable, "-m", "tests.engine", binary])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("compilers", nargs="+")
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    if args.sanitize:
        os.environ["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
        if sys.platform.startswith("linux"):
            os.environ["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
    matrix(args.out, args.compilers, args.sanitize)
