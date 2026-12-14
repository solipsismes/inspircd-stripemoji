# SPDX-License-Identifier: GPL-2.0-only
"""Independent reference sets from the raw Unicode sources."""

from collections import defaultdict
from itertools import product
from pathlib import Path

from tests.corpus import read_corpus
from tests.test_contract import WHITE_SPACE

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/unicode/18.0.0"


def source_fields(name):
    for line in (DATA / name).read_text(encoding="utf-8").splitlines():
        if line and line[0] in "0123456789ABCDEF":
            yield [x.strip() for x in line.split("#")[0].split(";")]


def reference_properties():
    properties = defaultdict(set)
    for field, name in source_fields("emoji-data.txt"):
        codes = [int(x, 16) for x in field.split("..")]
        properties[name].update(range(codes[0], codes[-1] + 1))
    properties["Text_Variation_Base"] = {
        int(seq.split()[0], 16) for seq, style, _ in source_fields("emoji-variation-sequences.txt")
        if style == "text style"
    }
    properties["Regional_Indicator"] = set(range(0x1F1E6, 0x1F200))
    properties["White_Space"] = set(WHITE_SPACE)
    return properties


def expected_terminals(props):
    # Independent reference set, using strings and Cartesian products of spellings.
    expected = {row.text for row in read_corpus() if row.remove}
    expected.update(chr(cp) + "\ufe0f" for cp in props["Text_Variation_Base"])
    indicators = list(map(chr, props["Regional_Indicator"]))
    expected.update(indicators)
    expected.update(a + b for a in indicators for b in indicators)
    tones = set(map(chr, props["Emoji_Modifier"]))
    expected.update(chr(base) + tone for base in props["Emoji_Modifier_Base"] for tone in tones)
    for word in list(expected):
        parts = [(c, "\ufe0f" + c) if i and c in tones else (c,) for i, c in enumerate(word)]
        expected.update(map("".join, product(*parts)))
    return expected
