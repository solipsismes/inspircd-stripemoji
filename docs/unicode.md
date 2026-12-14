# Unicode 18.0 policy

The [input manifest](../data/unicode/18.0.0/manifest.json) pins Unicode 18.0.0 and Emoji 18.0 files, origins and SHA-256 values. The [full qualification matrix](architecture.md) defines policy revision 1. No platform emoji database or network service is consulted at runtime.

## Presentation and sequences

- Remove default emoji presentations. Preserve plain text-default symbols such as © and ❤. Registered VS15 (U+FE0E) pairs protect text, including a watch in text style. Registered VS16 (U+FE0F) pairs request emoji, even for a digit. Emoji and Extended_Pictographic membership alone cannot trigger deletion.
- Match listed composite variants, including minimally qualified and eligible unqualified sequences. Prefer the longest complete match. Handle modifier bases with tones, keycaps with or without VS16, regional indicator pairs and lone indicators, subdivision flags and listed ZWJ chains. Unlisted pairs of indicators also disappear.
- For incomplete sequences, remove eligible components and associated attachments according to the contract. Preserve unrelated joiners, tag text and selectors. Never normalize. Invalid UTF-8 bytes are opaque and advance individually. Reject joins that would assemble a different scalar or a new removable sequence.
- Only a changed body can be suppressed for whitespace. The 25 White_Space scalars are U+0009–000D, 0020, 0085, 00A0, 1680, 2000–200A, 2028, 2029, 202F, 205F and 3000. No locale settings apply.

## Generation and updates

From the source root with Python 3.9+ run

```sh
python3 tests/corpus.py
python3 -m tools.generate --check
out=$(mktemp -d)
python3 -m tools.generate --output "$out"
diff -r generated "$out"
python3 -m tests.mutate_generator
```

The [generator](../tools/generate.py) produces the header and [statistics](../generated/stats.json). Current tables contain 11,960 nodes, 11,959 edges, 9,779 terminals and 359 intervals. Arrays occupy 123,904 bytes. Maximum generated matches span 12 scalars or 41 UTF-8 bytes.

For a new version, create a separate version directory. Fetch the corresponding official files and license, verify versions and record independent hashes and source URLs. Review notice changes. Update pins, counts, parser expectations, index widths and bounds in the tools and independent readers. Compare added and removed records and deliberate policy exceptions. Obtain review for changed semantics. Run `python3 -m tools.generate`, inspect the diff, update regression fixtures and repeat [testing](testing.md) and packaging on a dedicated branch. Keep [Unicode attribution](../LICENSES/Unicode-3.0.txt) with derived tables.
