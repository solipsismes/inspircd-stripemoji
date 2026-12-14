# Milestones 1 and 2 review checkpoint

> Historical results for this checkpoint. See [current deployment limits](compatibility.md) and [release status](release.md).

Branch `feature/stripemoji-engine` starts at reviewed commit `8d7e782`. The contract and provenance are in `4008dc5`, the corpus reader and fixtures in `56ffc83`, the remaining inputs in `0ac2d7d` and the generator, generated files and tests in `0230cc9`. This report follows those changes. This checkpoint predates runtime implementation.

## What to review

The [architecture](architecture.md) incorporates the approved local-ingress, service metadata, CTCP, whitespace, URL, text presentation, fragment and delivery rules. [Safety decisions](safety.md) define lexical URL protection and the proposed formatting and fantasy-command safeguards. Both were subsequently approved. In particular, rejecting any change in a URL-containing run can block nearby punctuation or emoji. Formatting disagreement and alias protection may reject valid chat. Hook order and moderation equivalence cannot be settled by these tests.

The [fixture file](../tests/fixtures/contract.json) has 84 explicit cases, including 11 safety proposals marked for review. The case iterator adds 75 independent whitespace cases. All 159 are expectations. Only their structure and byte-subsequence consistency have been checked. No protocol simulation or filtering has run.

## Inputs and generation

The [manifest](../data/unicode/18.0.0/manifest.json) and [provenance table](architecture.md#4-unicode-baseline-provenance-and-licensing) give each source URL and full SHA-256. The Unicode 18.0.0 and Emoji 18.0 inputs, including PropList.txt, are unmodified. Keep the separately pinned Unicode notice with the data. The review commit and pinned manifest are the trust anchor. Hashes detect drift, not a simultaneous malicious replacement of code and manifest.

The generator runs entirely offline. On an update, fetch the new versioned files separately, verify release status and copyright, review hashes and raw diffs, then revise the manifest, count assertions, schema, version markers and fixtures together. Never refresh hashes as part of generation. Review newly assigned characters, removals, selector omissions, extended spellings, lookahead and footprint. Run the clean comparisons below before accepting a new release.

1. `tools/unicode_data.py` validates the manifest, seven raw digests, file headers, scalar and range syntax, overlaps, duplicates, property counts and all six RGI categories. Compare the 3,972 expanded RGI entries with fully qualified and component rows. Independently expand the possible missing VS16 positions and reconcile the other 1,272 rows. Reject unknown property or qualification names. The remaining named UCD properties outside the two requested PropList sets are ignored after syntax validation.
2. `tests/corpus.py` separately reads the printed glyphs, verifies scalar spellings and checks reviewed counts. It imports no production code. Of 5,244 rows, 5,037 are removal terminals and 207 are textual singleton exceptions. This reader supplies test inputs, not the future differential matcher.
3. `tools/generate.py` unions those terminals with explicit emoji-style variations, individual indicators, all indicator pairs and all modifier base/tone pairs. Expand an optional legacy VS16 before each eligible tone including two-tone chains. Deduplicate. The result has 4,742 additional distinct spellings beyond the targeted corpus. The 207 text singletons do not become terminals. Neither Emoji nor Extended_Pictographic alone authorizes removal.
4. Sort children numerically and assign nodes breadth first. A node stores a 16-bit first edge index, outgoing count and terminal flag. The child of zero-based edge i is node i+1, so only 32-bit scalar labels are stored. Walks start at node zero. Use widened arithmetic for index sums. The generator rejects more than 65,535 edges. The independently checked interval table stores inclusive scalar endpoints and a bit mask as three 32-bit words. Contiguous equal masks are coalesced. Text_Variation_Base identifies bases where VS15 must be honored. Missing intervals imply zero flags.
5. The generated UTF-8 header has LF endings, provenance, fixed-width constants, no pointers and compile-time layout checks. Statistics and its digest appear in [stats.json](../generated/stats.json). A check regenerates in memory and compares exact bytes without repairing drift. Normal generation stages both files and replaces each individually. Recheck after interruption.

## Measurements

| Quantity | Observed |
| --- | ---: |
| Nodes | 11,960 |
| Edges | 11,959 |
| Terminals | 9,779 |
| Maximum outgoing edges | 1,447 |
| Disjoint intervals | 359 |
| Longest source example | 10 scalars, 35 UTF-8 bytes |
| Longest expanded terminal | 12 scalars, 41 UTF-8 bytes |
| Node array | 71,760 bytes |
| Edge array | 47,836 bytes |
| Interval array | 4,308 bytes |
| Total array storage | 123,904 bytes (121 KiB) |
| Generated header on disk | 338,197 bytes |

The arrays exclude object-file overhead, inter-array padding, code, transient buffers and process memory. The terminal maximum excludes contextual lookahead for a following VS15, arbitrary tag or joiner runs and intervening formatting. Plan one extra scalar of protection lookahead and monotone scans over suffixes. No runtime performance measurement has been made.

Header SHA-256 is `fc4d53e62c4353e1990e2f85b9ba6fd98b6c90c0558395b300d147a9a0e69122`. Statistics SHA-256 is `f12ee40a9d5e8e0eb3e1cbfbf07c426bb620f11a4fbc2433bfba4d96696b77d2`.

## Commands and evidence

Executed on macOS arm64 with Python 3.15.2, system Python 3.9.6 and Apple Clang 21.0.0. Run each block from the repository root. The trace directory was temporary and may be replaced with a fresh writable path.

```sh
set -e
python3 tests/corpus.py
python3 -m tools.generate
python3 -m tools.generate --check
/usr/bin/python3 -m tools.generate --check
python3 -m unittest discover -s tests -v
/usr/bin/python3 -m unittest discover -s tests -v
python3 -m tests.mutate_generator
clang++ -std=c++17 -Wall -Wextra -Werror -pedantic -x c++-header -fsyntax-only generated/emoji_tables.h
shasum -a 256 data/unicode/18.0.0/*.txt LICENSES/Unicode-3.0.txt generated/*
python3 -m trace --count --missing --summary --coverdir /tmp/stripemoji-audit.uaqg4f/coverage --module unittest discover -s tests | grep '/tools/'
```

Both interpreter runs passed all 15 tests, including malformed inputs, manifest and license drift, duplicate records, invalid UTF-8, range and capacity violations, and read-only check failures. The table tests independently reconstructed all terminal strings from the emitted arrays and compared them with a separate string-based enumeration. They also compared every interval with source properties. The C++17 header syntax and layout assertions passed. Only the data header was checked.

The mutation harness regenerated both artifacts in temporary copies. Independent tests detected all five faults, covering missing unsupported flags, missing legacy spellings, lost prefix terminals, reversed edges and lost U+00A0. This small sample is specific to the generator. Python trace with missing lines enabled reported 93.2% line coverage of tools.generate and 100.0% of tools.unicode_data. Child processes including the CLI are outside that trace. These numbers do not measure branch coverage or future C++ execution.

An early negative fixture modified a fully qualified row and triggered RGI reconciliation before reaching the intended omission check. The final suite targets the fully qualified and unqualified rows separately. A direct package import initially failed and was corrected to work both under discovery and from the repository root.

### Clean archive reproduction

```sh
set -e
work=$(mktemp -d)
git archive 0230cc9 | tar -xf - -C "$work"
cd "$work"
PYTHONHASHSEED=1 python3 -m tools.generate --output first
PYTHONHASHSEED=8675309 /usr/bin/python3 -m tools.generate --output second
diff -r first second
diff -r first generated
python3 -m unittest discover -s tests -v
```

Both directory comparisons returned success with no differences. All 15 tests passed again from the archive. No daemon was launched, no Debian compatibility or sanitizer claim is made and no production environment was accessed.

## Milestone 3 proposal after review

Settle the proposed guards first. Extend the independent reader into a slow reference matcher using language-native decoding and source lists. Implement the standalone C++17 decoder and protected longest-match traversal with fragment handling. Add the independently testable URL guard, whitespace classification and single verification pass. Compare all official rows, negative scalars, malformed fragments, ambiguous edits, prefixes and fixture outcomes against the reference on macOS and Linux. Keep IRC adapter behavior and live hook tracing for milestone 5.
