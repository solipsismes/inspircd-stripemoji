#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# Run inside the isolated Debian container, from the repository root.
set -eu
out=${1:-/work/native}
mkdir -p "$out"
uname -sm
cat /etc/debian_version /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max
dpkg-query -W > "$out/packages.tsv"
g++ --version
clang++ --version
python3 --version
python3 -m unittest discover -s tests -v
python3 -m tools.generate --check
python3 -m tests.mutate_generator
for cxx in g++ clang++; do
    python3 -m tests.harden "$out/bin" "$cxx"
    STRIPEMOJI_ALLOCATION_REPORT=1 "$out/bin/$cxx-release-signed" </dev/null
    python3 -m tests.harden "$out/bin" "$cxx" --sanitize
done
python3 -m tests.mutate_engine
python3 -m tests.coverage "$out/coverage"
python3 -m tests.fuzz_campaign "$out/fuzz" --seconds 20 --workers 1
python3 -m tests.differential "$out/bin/g++-release-signed" --campaign "$out/fuzz"
python3 bench/run.py "$out/bench" --build
python3 bench/run.py "$out/bench"
echo NATIVE_COMPLETE
