# Developer verification

Run from the source root. The [C++17 engine](../src/engine) uses a strict scalar decoder and byte cursors for raw and formatting-free views. Sorted property intervals and an immutable flat trie allow bounded lookahead. The scanner remembers the longest eligible terminal, protects registered text forms and handles contextual attachments. A separate verification scan can reject an edit but cannot delete more bytes. The message helper handles CTCP and fantasy rules. The [adapter](../src/inspircd/m_stripemoji.cpp) handles eligibility, configuration, diagnostics and one final swap.

## Portable checks

Use Python 3.9+ and a C++17 compiler on macOS or Linux. Run [table reproduction](unicode.md) and then

```sh
python3 -m unittest discover -s tests -v
work=$(mktemp -d)
c++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Isrc/engine src/engine/*.cpp tests/engine_driver.cpp -o "$work/driver"
python3 -m tests.engine "$work/driver"
```

The [Python oracle](../tests/reference.py) uses independent corpus parsing and decoding without the production trie. The native driver compares outcomes, reasons, bytes and decoding streams. It checks all scalars, corpus records, terminals, prefixes, variations, malformed streams, fixtures, subsequence preservation and idempotence. See the [original engine report](milestone-3.md) for historical counts.

## Hardening

On Linux with GCC, Clang, compiler runtimes and LLVM coverage tools, use a fresh output directory. Reserve separate CPU time for benchmarks.

```sh
work=$(mktemp -d)
for compiler in g++ clang++; do
  python3 -m tests.harden "$work/bin" "$compiler"
  STRIPEMOJI_ALLOCATION_REPORT=1 "$work/bin/$compiler-release-signed" </dev/null
  python3 -m tests.harden "$work/bin" "$compiler" --sanitize
done
python3 -m tests.mutate_engine
python3 -m tests.coverage "$work/coverage"
python3 -m tests.fuzz_campaign "$work/fuzz" --seconds 20 --workers 1
python3 -m tests.differential "$work/bin/g++-release-signed" --campaign "$work/fuzz"
python3 bench/run.py "$work/bench" --build
python3 bench/run.py "$work/bench"
```

The matrix varies optimization and char signedness. Allocation interception counts ordinary C++ allocations and fails successive calls independently, outside sanitizer runs. It cannot account for every allocator. ASan, UBSan and supported leak checks complement line, branch and function coverage. Mutation tests change actual implementation decisions. Six libFuzzer targets exercise raw bytes, Unicode structure, malformed streams, formatting, URLs and command framing. Keep failing seeds and reduced cases. The [ARM64 report](milestone-4.md) includes longer campaign and benchmark procedures.

## Packaged server

Use the [installation lab](../INSTALL.md) with loopback only. For the extended suite copy the full source tree without Git metadata into a fresh lab as in the [AMD64 reproduction procedure](milestone-5.md). From /work/repo inside that lab run

```sh
sh tests/irc/native.sh
bash tests/irc/build.sh
bash tests/irc/variants.sh
python3 -m unittest -v tests.irc.test_wire tests.irc.test_link tests.irc.test_hooks
INSTRUMENT=undefined bash tests/irc/build.sh /work/ubsan
TEST_MODULES=/work/ubsan/modules TEST_SANITIZERS=undefined python3 -m unittest -v tests.irc.test_wire tests.irc.test_link
python3 -m tests.irc.performance > /work/perf.csv
```

The probe and fault modules are confined to tests. Compare raw recipient lines, sender echoes, history and linked delivery. Read [negative controls](milestone-5.1.md) separately from positive cases. Module UBSan passed in the documented campaign. Stock registration blocked end-to-end ASan. See [performance](performance.md) for timing methodology and [compatibility](compatibility.md) for deployment boundaries.
