# Milestone 3 review checkpoint

> Historical results for this checkpoint. See [current deployment limits](compatibility.md) and [release status](release.md).

Branch `feature/stripemoji-engine` started this milestone at `dc582da`. The work stops at the standalone C++17 engine and deterministic differential tests. No daemon headers, runtime dependencies beyond the standard library, network requests, message logging or production deployment are part of the engine.

## Source inventory and API

| Path | Responsibility |
| --- | --- |
| [filter.h](../src/engine/filter.h) and [filter.cpp](../src/engine/filter.cpp) | Public length-delimited API, deletion-only candidate, whitespace classification, safety checks and resource-failure handling |
| [scan.h](../src/engine/scan.h) and [scan.cpp](../src/engine/scan.cpp) | Internal projected byte cursor, strict UTF-8 recovery, property and trie lookup, attachment and joiner handling |
| [guards.cpp](../src/engine/guards.cpp) | Original positions, URL runs, formatting token membership and independent potential_fantasy predicate |
| [message.cpp](../src/engine/message.cpp) | Eligibility switch, command type, ACTION framing and conditional fantasy checks without server dependencies |
| [repertoire.py](../tests/repertoire.py), [reference.py](../tests/reference.py) and [test_reference.py](../tests/test_reference.py) | Independent source-derived spellings, slow matcher and contract expectations |
| [engine.py](../tests/engine.py) and [engine_driver.cpp](../tests/engine_driver.cpp) | Native test driver, deterministic enumeration, byte and outcome comparison, allocation checks |
| [unicode_data.py](../tools/unicode_data.py) and [test_generation.py](../tests/test_generation.py) | Explicit empty-input diagnostic and parser regressions independent of the manifest |
| [test_tables.py](../tests/test_tables.py) | Reconstructs every committed terminal and compares the set against the independent repertoire used in the runtime suite |

Use `stripemoji::filter` for a bare payload. Use `stripemoji::message` for PRIVMSG or NOTICE content including possible CTCP framing. The caller supplies eligibility and an optional nonempty fantasy prefix only when the alias safeguard applies to a channel. Neither function retains borrowed input. No IRC parsing, service discovery or configuration loading occurs here.

| Outcome | Caller contract |
| --- | --- |
| Unchanged | Keep the exact original bytes. No replacement is returned. |
| Changed | Use the owned, strictly shorter replacement. |
| Empty | Suppress. Reason Whitespace includes zero remaining bytes. |
| Ambiguous | Suppress. Reasons distinguish Url, RecombinedUtf8, NewSequence, Formatting, Fantasy and Resource. |

Only Changed publishes bytes. The functions are noexcept. Failures during construction of a candidate or rebuilt frame yield Ambiguous/Resource. The future adapter must preserve the [response and echo policy](safety.md#decisions-and-diagnostics) and handle failure of its own reporting path.

## Algorithm and interpretation

The [approved contract](architecture.md#5-filtering-semantics) and [safety decisions](safety.md) apply. There are no intended changes to the approved deletion policy.

- Python uses the official glyph and property lists, UTF-8 with surrogateescape, protected-index sets, descending complete substring membership, regular expressions for formatting and explicit original byte lists. It imports no production decoder, generator or generated trie. The native engine uses none of the Python matching code.
- C++ consumes one opaque byte on malformed input. It uses ordered property intervals and breadth-first trie transitions with a maximum terminal depth of 12 scalars. A registered VS15 pair blocks matching the base, including inside a longer path. A separate forward scan handles trailing selectors, keycap marks, tag runs and contextual joiners. Controls unrelated to a removal survive. The selected bytes are skipped without re-encoding text.
- The raw body and two read-only formatting projections are streamed. For wholly ASCII input no emoji can match. Without controls the three views coincide. A changed candidate is verified without applying a second edit. The engine rejects new matches, recombined malformed fragments, changed formatting tokens and mismatched deletion positions. Unchanged raw input can still be rejected if a projection reveals a hidden match or recombination.
- URL and formatting comparisons replay the raw deletion decisions with a monotone cursor. A span with equal length and identical mapped first and last positions must contain exactly the same original bytes under deletion-only editing. Compare runs in order in each view. A changed run or a newly recognized URL blocks the whole message. This deliberately includes false positives such as dotted filenames and nearby emoji. See [recognition limits](safety.md#url-recognition).
- Verification uses several bounded forward traversals of the same original and candidate. Only one candidate is ever evaluated. No fixed-point deletion, input-sized offset map or recursive walk is used. Work is linear for the pinned tables and grammars. Cursor lookahead is bounded in visible scalars, though it may traverse long hidden runs. Such gaps are revisited only a bounded number of times per traversal. Output storage is O(n), auxiliary cursor state is constant. These are design bounds, not measured throughput or memory benchmarks.

## Executed commands

The test host was macOS arm64 with Apple Clang 21.0.0, Python 3.15.2 and system Python 3.9.6. The following were run from the project root. The test binary and clean extraction were outside the working tree.

```sh
python3 -m unittest tests.test_generation -v
python3 -m unittest tests.test_reference -v
python3 -m unittest discover -s tests -v
python3 -m tools.generate --check
clang++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic -Wconversion -Wshadow -Isrc/engine src/engine/*.cpp tests/engine_driver.cpp -o /tmp/stripemoji-m3-driver
python3 -m tests.engine /tmp/stripemoji-m3-driver
```

The focused ACTION regression was reproduced before and after the fix with this command. The first field selects PRIVMSG with a one-byte SOH fantasy prefix. The remaining hex encodes a framed ACTION.

```sh
printf 'P01:01414354494f4e2061f09f988001\n' | /tmp/stripemoji-m3-driver
```

The following clean archive check used the same compiler and a second Python interpreter.

```sh
set -e
work=$(mktemp -d)
git archive 767402a | tar -xf - -C "$work"
cd "$work"
/usr/bin/python3 -m tools.generate --check
/usr/bin/python3 -m unittest discover -s tests -v
clang++ -std=c++17 -O2 -Wall -Wextra -Werror -pedantic -Wconversion -Wshadow -Isrc/engine src/engine/*.cpp tests/engine_driver.cpp -o "$work/driver"
/usr/bin/python3 -m tests.engine "$work/driver"
```

## Actual results

Both final runs passed 18 Python tests and the generated-file check. Each native run completed **1,264,025 cases with zero mismatches**. Counts below describe one run, not unique messages across groups. Counts exclude repeated checks inside the native driver.

| Group | Cases |
| --- | ---: |
| Approved contract, including all 25 whitespace values in three contexts | 159 |
| Additional ACTION prefix regressions | 3 |
| Official Emoji 18.0 corpus | 5,244 |
| Every distinct generated removal terminal | 9,779 |
| Registered variation pairs | 742 |
| Adjacent text, consecutive sequences, multilingual context and trailing VS15 | 39,944 |
| Distinct proper scalar prefixes, including empty | 4,690 |
| Additional distinct partial UTF-8 byte prefixes | 12,310 |
| Targeted malformed sequences, truncations and recombinations | 303 |
| All byte strings of lengths zero, one and two | 65,793 |
| URL creation, edits, delimiters and unchanged destinations | 670 |
| Combined selectors, formatting, URLs, joiners and adjacent text | 10,648 |
| Payload boundary lengths including 509–513 and 4,095–4,097 bytes | 495 |
| Formatting insertion, long hidden runs, tag and joiner runs | 569 |
| Fantasy prefixes, ACTION variants and other CTCP | 612 |
| Every Unicode scalar, excluding surrogates | 1,112,064 |

For the scalar sweep the independent expected result is direct membership in the source Emoji_Presentation set, including single indicators. The remaining 151,961 cases use the slow Python oracle. Every case also checks the first decoded scalar and consumed width against the Python decoder. The official corpus yielded 5,037 Empty and 207 Unchanged outcomes. All 9,779 terminal-only cases yielded Empty. The 371 text variations survived and the 371 emoji variations were removed.

The native driver observed 1,179,699 Unchanged, 42,281 Changed, 38,717 Empty and 3,328 Ambiguous results. Ambiguous reasons were 2,029 URL conflicts, 1,147 formatting conflicts, 81 fantasy conflicts, 54 new sequences and 17 UTF-8 recombinations. The driver verified byte equality through the unchanged contract, strict shrinkage and subsequence order on edits, exact replacement bytes and idempotence for every deliverable result. No ordinary C++ new/new[] allocations were observed on unchanged calls or the second pass. This instrumentation does not intercept every possible allocator. Separate forced allocation failures on a long changed payload and an ACTION yielded no partial output.

All 159 contract cases executed against the native message helper. They yielded 42 unchanged, 54 changed, 35 empty and 28 ambiguous. Eligibility and prefix were supplied by the harness. These are standalone decisions. No claim is made about an actual IRC response, service classification, echo, history or message routing.

## Findings and regressions

- Empty files previously failed the title check before reaching the final-line access. The reported IndexError did not reproduce. An explicit empty-input guard now precedes all line access. Direct parser tests cover zero bytes, a blank line, a title alone and a missing end marker for each of the six inputs.
- The initial helper checked fantasy prefixes only on unframed messages. With a prefix containing SOH the test input above produced Changed instead of a fantasy denial. The helper now checks the full original and final PRIVMSG frames. Regressions cover SOH, SOH followed by ACT and a normal exclamation prefix inside an action. This is a standalone prefix test, without assuming that any particular prefix is configured on a server.

## Limits and next gate

Linux was not exercised. No running isolated Linux test environment or container runtime was available. An unrelated stopped VM was left untouched. Re-run the README commands on Linux before claiming portability. The test driver uses the platform C++ standard library. macOS results do not establish Debian ABI compatibility.

The engine cannot determine client rendering, alias configuration, service metadata, hook ordering or changes made by later modules. Ambiguous SOH mixtures are intentionally left alone. Formatting-only survivors are outside White_Space. No guarantee of moderation equivalence is made. Adversarial throughput, sanitizer coverage, fuzzing and broader failure injection require separate hardening work. No hardening campaign, integration adapter, IRC daemon test, merge or deployment has been started.

## Implementation commits

| Commit | Scope |
| --- | --- |
| `6d6d56f` | Explicit parser boundary handling and tests |
| `886d90e` | Independent reference matcher and expectations |
| `fa9dbd4` | Standalone C++17 engine and policies |
| `8b8fdfc` | Native driver and differential enumeration |
| `767402a` | Full-frame fantasy safeguard and regressions |

This report and the documentation refresh follow the implementation commits. Stop here for independent review.
