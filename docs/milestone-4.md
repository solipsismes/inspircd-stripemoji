# Milestone 4 — standalone engine hardening

> Historical results for this checkpoint. See [current deployment limits](compatibility.md) and [release status](release.md).

Branch `feature/stripemoji-engine` continues from `f6f9118`. The [standalone C++17 engine](milestone-3.md) and its filtering policy are unchanged. This checkpoint exercises it on two ARM64 systems. It covers neither native AMD64 nor InspIRCd module compatibility.

## Environments used

| | macOS host | Debian development VM |
| --- | --- | --- |
| System | macOS 27.2.1 (26B131), arm64, SDK 27.2 | Debian 13.8 Trixie, Linux 6.12.121+deb13-arm64, aarch64 |
| Resources | Apple M1 Pro, 8 CPUs, 16 GiB RAM | UTM hardware virtualization on the same host, 6 vCPUs, 4,007,100 KiB RAM (about 3.5 GiB available initially), 3.3 GiB swap, 53 GiB free on 59 GiB disk |
| Compilers | Apple Clang 21.0.0 (clang-2100.4.1.1) | GCC 14.2.0-19 and Debian Clang 19.1.7 (1:19.1.7-3+b1) |
| Standard library | libc++ `_LIBCPP_VERSION=220106` | Both compilers used libstdc++ 14.2.0-19, `__GLIBCXX__=20250315`, glibc 2.41-12+deb13u6 |
| Python | 3.15.2 | 3.13.5 |

SSH connectivity, guest inventory and tool availability were checked before the Linux runs. The Mac working tree was authoritative. The VM received a separate source copy via rsync, excluding Git and Python caches. All required development packages were already present. No installations or authentication changes were necessary.

Debian inventory included build-essential 12.12, g++ and GCC 14, libstdc++-14-dev, libstdc++6, libasan8, liblsan0 and libubsan1 at the GCC revision above, clang and llvm metapackages 1:19.0-63, llvm-19 and libclang-rt-19-dev 1:19.1.7-3+b1, binutils 2.44-3 and rsync 3.5.0+ds1-0+deb13u2. Linux timing used taskset.

## Matrix and verification

[tests/harden.py](../tests/harden.py) built the four engine translation units and the [driver](../tests/engine_driver.cpp). Each cell below represents two complete [native suites](../tests/engine.py), one each with `-fsigned-char` and `-funsigned-char`.

| Compiler | Debug | Release | Sanitized |
| --- | --- | --- | --- |
| Debian GCC | 2 passed | 2 passed | 2 passed, ASan + UBSan + leak detection |
| Debian Clang | 2 passed | 2 passed | 2 passed, same plus integer and bounds checks |
| Apple Clang | 2 passed | 2 passed | 2 passed, ASan + UBSan + integer and bounds checks |

All builds used `-std=c++17 -Wall -Wextra -Wpedantic -Werror -Wconversion -Wsign-conversion -Wshadow -Isrc/engine`. Debug added `-O0 -g -D_GLIBCXX_ASSERTIONS` (the macro applies to libstdc++). Release added `-O2 -DNDEBUG`. Sanitizer builds used `-O1 -g -fno-omit-frame-pointer -fno-optimize-sibling-calls -fno-sanitize-recover=all -fsanitize=address,undefined -DSTRIPEMOJI_NO_INTERPOSE` and Clang added `-fsanitize=integer,bounds`. The runner set `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1` and on Linux `ASAN_OPTIONS=detect_leaks=1:halt_on_error=1`. No sanitizer reports or suppressions. Leak checking was exercised through Linux ASan. No macOS leak result is claimed.

Each of the 18 final builds passed **1,264,137 cases** with identical totals. These are repeated measurements of the same suite. Both systems also passed 18 Python tests, generated artifact verification and all five generator mutation checks.

| Native inputs | Cases per build |
| --- | ---: |
| Scalars, including unassigned values | 1,112,064 |
| Official corpus / removal terminals / variation pairs | 5,244 / 9,779 / 742 |
| Contexts / prefixes / partial UTF-8 | 39,944 / 4,690 / 12,310 |
| All byte strings up to length two / malformed and boundary cases | 65,793 / 303 |
| UTF-8 thresholds / mixed streams / guard boundaries | 16 / 90 / 6 |
| Contract / earlier regressions | 159 / 3 |
| Links / combinations / payload boundaries | 670 / 10,648 / 495 |
| Formatting / message policy | 569 / 612 |

Results per build were 1,179,776 unchanged, 42,283 changed, 38,717 empty and 3,361 ambiguous (2,030 URL, 1,178 formatting, 82 fantasy, 54 new sequence, 17 UTF-8). The harness checked output bytes, rejection reasons, strict shrinkage and subsequence order on edits, empty replacement on rejection and idempotence of delivered messages.

Each input also produced three full decoder traces. For raw bytes and both formatting grammars, Python independently constructs the visible bytes and their original indices. Its UTF-8 decoder with surrogateescape supplies scalars and one-byte errors. The comparison covers **every** scalar or error, the source position of each byte consumed, width and final cursor position. The driver requires forward progress and reads EOF twice. The cases include embedded NUL, truncated tails, valid text surrounded by invalid bytes, and color or other controls between continuation bytes.

### Allocation failure

The driver intercepted ordinary throwing C++ new and new[] separately from sanitizers. It checked zero allocations for unchanged results and unchanged second passes. Twenty scenarios crossed five body lengths (16, 32, 256, 4096 and 65536) with a regular edit, ACTION reconstruction, URL conflict and color-token conflict. Each measured allocation failed in isolation, then the first index past the last allocation had to complete normally. Two more calls after every attempt had to match the baseline.

Per release signed-char probe, **23** failures on libc++ and **27** on each libstdc++ compiler produced Ambiguous/Resource with the original input intact and no replacement. Small-string storage and growth strategies affect counts. These single-threaded hooks do not simulate process exhaustion, stack pressure, direct malloc, custom or over-aligned allocation, or future daemon-side allocations.

## Fuzzing and independent comparisons

[Six Clang libFuzzer binaries](../tests/fuzz/target.cpp) ran on Debian ARM64. Each exercised raw bytes. The other targets also generated structured inputs or invoked the message policy. The [campaign runner](../tests/fuzz_campaign.py) used the strict and sanitizer flags above without the driver, plus `-fsanitize=fuzzer,integer,bounds`. Seeds included official rows, contract fixtures, regressions, malformed bytes and target-specific cases.

| Target | Seed | Seed files | Evolved files | Final in-memory corpus | Executions | Seconds | cov / ft | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw | 42001 | 5737 | 639 | 706 | 251566 | 91 | 395 / 2076 | 258 |
| Unicode | 42002 | 5391 | 637 | 738 | 185025 | 91 | 398 / 2115 | 261 |
| Malformed | 42003 | 494 | 562 | 665 | 165658 | 91 | 399 / 2150 | 260 |
| Formatting | 42004 | 238 | 571 | 634 | 104013 | 91 | 401 / 2190 | 259 |
| URL | 42005 | 818 | 586 | 725 | 92472 | 91 | 428 / 2254 | 261 |
| CTCP and fantasy | 42006 | 439 | 665 | 768 | 128778 | 91 | 513 / 2540 | 261 |

[Machine-readable results](results/fuzz.json) include evolved byte counts. The in-memory corpus includes retained seeds. The cov and ft columns are libFuzzer feedback counters, independent of source coverage below. Counts vary with scheduling and compiler instrumentation. The 90-second budget per target ended at 91 reported seconds. Two processes ran at once, each with a 4096-byte input cap, 10-second unit timeout, 512 MiB RSS limit and 128 MiB single-allocation limit. A half-second watchdog checked a 12,000-file evolved corpus threshold per target and 45 seconds of shutdown grace. These are monitored thresholds, not filesystem quotas. The largest observed final mutation length limit was 334 bytes. The timed campaign did not exhaust the input cap.

**927,512 executions**, no crashes, timeouts, sanitizer diagnostics or invariant failures. No crash reproducer required minimization. Assertions covered deterministic results, shrinking subsequences, idempotence, no partial replacement, malformed-byte counts and, on edited bare payloads, absence of matches and URL conflicts in all three views. The URL target also required denial for an appended protected URL with an emoji inside and exercised shifting a preserved URL. Some in-process checks use engine helpers, so the independent comparison matters.

[tests/differential.py](../tests/differential.py) compared **100,000** seeded mutations per system (seed 20261213) with the Python matcher, including arbitrary byte insertions, Unicode examples, controls, aliases and CTCP. Linux additionally replayed all 3,660 evolved files as raw payloads and three extra variants of each of the 665 CTCP files, for **5,655** replay cases. No differences in outcome, reason, bytes or traced decoding. The Python matcher uses independent source data, decoding and matching. It did not observe every transient libFuzzer input or token expansion. The fixed-seed generator is reproducible separately from the time-limited campaign.

## Coverage, mutations and regressions

[LLVM coverage](../tests/coverage.py) used `-O0 -g -fprofile-instr-generate -fcoverage-mapping` with the full native suite. The initial Mac report reached 439/441 lines, 37/37 functions and 408/418 branch outcomes. Gaps prompted cases for tag endings, a non-ACTION frame, projection-only alias recognition, split UTF-8 adjacent to an edit, reordered URL spans and synthetic defensive helper checks for dropped formatting and spliced URLs.

Both [macOS](results/macos-coverage.json) and [Debian](results/debian-coverage.json) then reached **441/441 lines, 37/37 functions, 418/418 branch outcomes**. The scope was the four engine .cpp files and scan.h, excluding the driver, system code and generated data. Some defensive branches required direct helper calls with deliberately inconsistent replacements. This measures execution of mapped code, without establishing exhaustive path combinations or security.

[Mutation testing](../tests/mutate_engine.py) compiled actual singly modified translation units with Clang at `-O1` in disposable source copies. The unmodified baseline had to pass first. Of 17 mutations, 16 were detected initially. Lowering the three-byte UTF-8 minimum from 0x800 to 0x400 survived. The minimized sequence `E0 90 80` distinguishes the mutant's U+0400 from three required one-byte errors. The permanent utf8_thresholds group adds 16 cases covering this boundary, embedded controls, adjacent errors and four-byte limits. This was a **test gap**. No production decoder defect was observed.

Both final 2,429-case baselines passed. **17/17 mutations detected on each platform, zero survivors.** A supplemental color sample used literal backslash text during development. It now contains the IRC color byte followed by `12,34Z`. The final mutation runs include this correction.

| Detected mutations | Check that distinguished them |
| --- | --- |
| Continuation upper limit, overlong minimum, surrogate start | Complete decoder comparison |
| Nonterminal accepted, VS15 changed to VS16, shortest terminal, modifier skipped | Projected mismatch or wrong decision / replacement |
| Joiner changed to ZWNJ, tag terminator missed, U+3000 excluded | Leftover bytes or incorrect suppression |
| URL shift misclassified, new URL ignored | URL helper or link outcome |
| Shortened color token | Projected decoder trace |
| Post-edit sequence check removed, malformed recombination allowed | Idempotence or denial comparison |
| ACTION terminator and fantasy predicate broken | Framing baseline or alias denial |

## Performance measurements

The [harness](../bench/bench.cpp) calls the standalone payload filter. The [runner](../bench/run.py) compiles Clang with `-std=c++17 -O2 -DNDEBUG -Wall -Wextra -Werror -Wconversion -Wshadow -pedantic -Isrc/engine`. A separate build adds `-DCOUNT_ALLOCATIONS` for one ordinary allocation probe after a baseline call per input. The timing executable has no allocation overrides. On each system a single process measured memory and **five separate sequential processes** measured timing. Compilations and fuzzing were stopped. Host and guest timing did not overlap. The VM used affinity to guest CPU 2. The Mac used normal scheduling. Clock rates and physical core assignments were uncontrolled. No guest CPU governor was exposed.

Each process tested 12 workloads at every power of two from 64 to 65,536 bytes, including 64, 256, 512 and 4096. Inputs are fixed, hot and reused. In addition to ASCII, multilingual, sparse and dense inputs, cases include a long ZWJ composite, an incomplete sequence, malformed encodings, tag and ZWJ runs, bold controls alongside an edit, repeated Unicode URLs beside an edit and a newly formed keycap requiring denial.

Each point uses 12 warm-up batches and 301 measured batches through 4096 bytes, 101 above. A batch contains max(1, floor(1024 / size)) calls, increased to max(1, floor(262144 / size)) for ASCII. The C++ steady clock surrounds the entire batch. Nearest-rank p50, p95 and p99 measure batch averages in ns per call, so short-input tails can understate individual call stalls. Throughput divides total input MiB by summed elapsed seconds. The summary takes the median of each statistic across the five processes. The doubling ratio compares consecutive median p50 values within a workload.

The initial five runs on each system used a 1024-byte target for all batches. Debian ASCII at 128 and 256 bytes gave 5.25 and 20.75 ns per call, a 3.952× jump. Multiplying by the respective batch sizes (8 and 4) gives only 42 and 83 ns per measured interval. The corresponding change in throughput was small. To test clock quantization, the final experiment increased only the ASCII batch size and repeated all five processes per environment. The committed CSV files record the final experiment.

### Debian ARM64 VM

[Five runs](results/debian-runs.csv) and [all sizes](results/debian-summary.csv). Latencies below are in nanoseconds per call at 512 bytes.

| Workload | Median | p95 | p99 | MiB/s | Allocations | Requested bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ascii | 12.451 | 12.857 | 13.348 | 38734.312 | 0 | 0 |
| multilingual | 5791.5 | 5979.0 | 6125.0 | 82.802 | 0 | 0 |
| sparse | 44541.5 | 48063.0 | 53583.5 | 10.766 | 1 | 513 |
| dense | 6416.5 | 6604.0 | 11021.0 | 74.5 | 1 | 513 |
| composite | 8750.0 | 9000.0 | 13750.0 | 54.688 | 1 | 513 |
| failed prefix | 14979.0 | 15750.0 | 20291.5 | 32.047 | 1 | 513 |
| malformed | 5833.5 | 6104.5 | 9187.5 | 81.672 | 0 | 0 |
| tag run | 2958.5 | 2979.5 | 3000.0 | 164.364 | 1 | 513 |
| zwj run | 2896.0 | 2979.5 | 3021.0 | 167.371 | 1 | 513 |
| format run | 87292.0 | 95667.0 | 108605.0 | 5.502 | 1 | 513 |
| urls | 27313.0 | 28354.5 | 34687.5 | 17.648 | 1 | 513 |
| ambiguous | 44313.0 | 46771.0 | 59688.0 | 10.809 | 1 | 513 |

### macOS ARM64 host

[Five runs](results/macos-runs.csv) and [all sizes](results/macos-summary.csv). Latencies below are in nanoseconds per call at 512 bytes.

| Workload | Median | p95 | p99 | MiB/s | Allocations | Requested bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ascii | 13.021 | 13.672 | 14.322 | 36638.704 | 0 | 0 |
| multilingual | 5604.5 | 6000.0 | 12604.0 | 83.312 | 0 | 0 |
| sparse | 49625.0 | 55271.0 | 74062.5 | 9.64 | 1 | 520 |
| dense | 6187.5 | 6521.0 | 7666.5 | 76.844 | 1 | 520 |
| composite | 8625.0 | 9208.5 | 15875.0 | 55.237 | 1 | 520 |
| failed prefix | 14833.0 | 16042.0 | 22875.0 | 31.762 | 1 | 520 |
| malformed | 5937.5 | 6395.5 | 10375.0 | 78.644 | 0 | 0 |
| tag run | 2916.5 | 3000.0 | 6187.5 | 162.471 | 1 | 520 |
| zwj run | 2812.5 | 2854.5 | 2896.0 | 172.875 | 1 | 520 |
| format run | 98646.0 | 117229.0 | 147312.5 | 4.777 | 1 | 520 |
| urls | 29062.5 | 31146.0 | 47979.0 | 16.437 | 1 | 520 |
| ambiguous | 49937.5 | 58479.5 | 69583.5 | 9.515 | 1 | 520 |

### Scaling and resource interpretation

The longer ASCII batches gave 5.127 and 7.772 ns per call at 128 and 256 bytes on Debian (1.516×). The original jump disappeared. This is consistent with the earlier timer-resolution problem. For doublings ending at 4 KiB through 64 KiB, median ratios across all workloads ranged from **1.903 to 2.031** on Debian and **1.863 to 2.033** on macOS. No sustained superlinear growth appeared. The design argument in [Milestone 3](milestone-3.md) relies on fixed trie depth and bounded forward passes. Finite measurements alone cannot establish that bound.

Long runs of formatting with an edit cost the most. At 64, 256, 512 and 4096 bytes their Debian medians were 11.46, 43.86, 87.29 and 695.96 µs. Mac medians were 12.44, 49.15, 98.65 and 779.46 µs. From 2 KiB through 64 KiB the workload stayed around 170–171 ns/byte on Debian and 190–193 ns/byte on Mac. This path repeatedly checks projections, URL boundaries, token membership and deletion agreement. Dense emoji reach the blank-result shortcut. The slower path reached 11.22 ms and 12.64 ms respectively at 64 KiB. Retain the guards and assess actual line budgets and fan-out before making performance changes.

At every size the ASCII, multilingual and malformed workloads made zero observed allocations. The remaining workloads made one each, at most 65,537 requested bytes on Debian and 65,544 on macOS. The memory probe counts cumulative requests in a single filter call, copied into all five rows. It excludes setup, stack use and allocator overhead. The largest process RSS high-water marks from getrusage were 13,276 KiB on Debian and 6,672 KiB on macOS. These include the runtime, harness and previous workloads. They cannot isolate per-call scratch or be compared directly across operating systems.

UTM virtualization, guest scheduling, host contention, power management, compiler and standard library differences can all affect timing and tails. A virtual CPU pin does not reserve a physical core. The measurements do not isolate virtualization overhead. No production CPU or server throughput estimate follows from these ARM64 results.

## Reproducing the checkpoint

Use a fresh checkout of this branch at the review commit and run from its root in each environment. Use the same compiler, library and Python versions above to reduce variation. Commands below normalize the temporary directory and serialize independent build jobs. The runners print the underlying compiler and test commands for the matrix and coverage. Results are written outside the checkout. Use a fresh directory for each campaign and coverage run.

Both systems

```sh
set -e
work=$(mktemp -d)
python3 -m unittest discover -s tests -v
python3 -m tools.generate --check
python3 -m tests.mutate_generator
python3 -m tests.harden "$work/check" clang++
python3 -m tests.harden "$work/check" clang++ --sanitize
STRIPEMOJI_ALLOCATION_REPORT=1 "$work/check/clang++-release-signed" </dev/null
python3 -m tests.coverage "$work/coverage"
python3 -m tests.mutate_engine
```

macOS additional comparison

```sh
python3 -m tests.differential "$work/check/clang++-asan-signed" --seed 20261213 --count 100000
```

Debian additional matrix, libFuzzer campaign and replay

```sh
python3 -m tests.harden "$work/check" g++
python3 -m tests.harden "$work/check" g++ --sanitize
STRIPEMOJI_ALLOCATION_REPORT=1 "$work/check/g++-release-signed" </dev/null
python3 -m tests.fuzz_campaign "$work/fuzz" --seconds 90 --workers 2
python3 -m tests.differential "$work/check/g++-release-signed" --campaign "$work/fuzz" --seed 20261213 --count 100000
```

The campaign and extra differential runs used earlier builds of the same engine during this milestone, before the final test-only additions. The final matrix and coverage runs include the new boundaries. For future failures, preserve the target, seed and reproducer in the campaign directory. Replay the artifact directly with the corresponding fuzzer, minimize it using libFuzzer crash minimization and add the reduced bytes and independent expectation to the deterministic suite before changing engine behavior.

Build on **both** machines before timing. Use the default Clang compiler.

```sh
python3 bench/run.py "$work/repeat" --build
```

Time the idle Mac first and wait for it to finish.

```sh
python3 bench/run.py "$work/repeat"
```

Then time the idle Debian VM. Use an allowed guest CPU if CPU 2 is unavailable.

```sh
python3 bench/run.py "$work/repeat" --cpu 2
```

## Remaining risks and proposed next milestone

ARM64 tests leave native AMD64 portability, packaging, binary compatibility and actual IRC behavior open. Coverage and short fuzz campaigns cannot exclude rare inputs or allocator failures. Client-specific rendering, URL false positives, unrecognized links, ambiguous CTCP frames and moderation or alias interactions remain subject to the [safety contract](safety.md). The measured costs exclude command parsing, multi-target fan-out, other modules, diagnostics and network delivery.

**Original Milestone 5 proposal**

1. Use a separately provisioned isolated native AMD64 Debian 13 environment. Verify CPU architecture, package and source hashes, toolchain, enabled extras and stock daemon digest against the [build plan](architecture.md). Repeat standalone checks there and establish a local performance baseline.
2. Build the thin adapter in a disposable tree against pristine 4.12.1 sources with matching package flags. Inspect ELF exports, libraries, ABI 4012 and version. Validate actual loading against the unchanged official upstream Debian package with a synthetic loopback configuration.
3. Test raw client traffic on one server and then two isolated linked servers. Verify ingress and service exemptions, numeric and silent denials, framing, history, echo, alias prefix updates, rehash and unload/reload. Vary module order and inspect early allows, later mutations, moderation and flood interactions. Test adapter-side allocation failure and failure of diagnostics.
4. Record limitations and obtain independent review before distribution. No adapter, AMD64 guest, installation, production access, merge or deployment was part of this checkpoint.

## Commit guide

| Commit | Change |
| --- | --- |
| `5db17b4` | Compiler matrix, decoder traces and allocation checks |
| `725c03b` | Fuzz targets, bounded campaign and differential replay |
| `c740aea` | Source coverage, mutation driver and boundary checks |
| `5529448` | UTF-8 threshold regression for the surviving mutation |
| `f6447a8` | Benchmark and memory harness |
| `10b3566` | Correct the supplemental mutation input's color byte |
| `1847ade` | Increase ASCII timing batch size |
| `73f6c05` | Coverage summaries, fuzz metrics and final benchmark datasets |

The review report follows these commits. Stop here for independent review.
