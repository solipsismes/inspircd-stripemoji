#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
set -eu
for compiler in clang++ g++; do
    "$compiler" -std=c++17 -O2 -DNDEBUG -Wall -Wextra -Werror -pedantic -Isrc/engine src/engine/*.cpp tests/irc/scaling.cpp -o "/work/scale-$compiler"
done
for compiler in clang++ g++; do
    "/work/scale-$compiler" expanded > "/work/artifacts/$compiler.csv"
done
