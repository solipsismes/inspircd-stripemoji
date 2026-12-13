# SPDX-License-Identifier: GPL-2.0-only
"""Inspect exported arrays directly, without calling the generator or a matcher."""

from collections import defaultdict
import hashlib
from itertools import product
import json
from pathlib import Path
import re
import unittest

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


def array(header, name):
    return header.split(f"{name}[] = {{\n", 1)[1].split("};", 1)[0]


def triples(body):
    return [tuple(int(x, 0) for x in row.split(", ")) for row in re.findall(r"{([^}]+)}", body)]


class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header = (ROOT / "generated/emoji_tables.h").read_bytes()
        cls.stats = json.loads((ROOT / "generated/stats.json").read_bytes())
        text = cls.header.decode()
        cls.nodes = triples(array(text, "Nodes"))
        cls.edges = [int(x, 16) for x in re.findall(r"0x[0-9A-F]+", array(text, "Edges"))]
        cls.ranges = triples(array(text, "Intervals"))
        cls.props = reference_properties()

    def test_graph_and_repertoire(self):
        labels = [""]
        terminals = set()
        offset = 0
        for index, (first, count, terminal) in enumerate(self.nodes):
            self.assertEqual(first, offset)
            self.assertIn(terminal, (0, 1))
            self.assertLessEqual(first + count, len(self.edges))
            self.assertLessEqual(first + count, 65535)
            outgoing = self.edges[first:first+count]
            self.assertEqual(outgoing, sorted(set(outgoing)))
            prefix = labels[index]
            if terminal:
                terminals.add(prefix)
            labels.extend(prefix + chr(cp) for cp in outgoing)
            offset += count
        self.assertEqual(offset, len(self.edges))
        self.assertEqual(len(labels), len(self.nodes))
        self.assertEqual(terminals, expected_terminals(self.props))
        self.assertEqual(len(terminals), 9779)
        self.assertEqual(len(terminals), self.stats["terminals"])
        self.assertEqual(self.stats["corpus_terminals"], 5037)
        self.assertEqual(max(map(len, terminals)), 12)
        self.assertEqual(max(len(s.encode()) for s in terminals), 41)
        self.assertEqual((self.stats["max_scalars"], self.stats["max_utf8_bytes"]), (12, 41))
        self.assertIn(b"MaxScalars = 12;", self.header)
        self.assertIn(b"MaxUtf8Bytes = 41;", self.header)

    def test_all_intervals(self):
        names = ["White_Space", "Text_Variation_Base", "Regional_Indicator",
                 "Emoji_Modifier", "Emoji_Modifier_Base", "Emoji_Presentation"]
        values = defaultdict(set)
        end, last_bits = -1, 0
        for first, last, bits in self.ranges:
            self.assertTrue(end < first <= last <= 0x10FFFF)
            self.assertFalse(end + 1 == first and bits == last_bits)
            self.assertTrue(0 < bits < 1 << len(names))
            for index, name in enumerate(names):
                if bits & (1 << index):
                    values[name].update(range(first, last + 1))
            end, last_bits = last, bits
        for index, name in enumerate(names):
            self.assertIn(f"    {name} = {1 << index},".encode(), self.header)
            self.assertEqual(values[name], self.props[name])
            self.assertEqual(len(values[name]), self.stats["property_counts"][name])

    def test_layout_and_digest(self):
        self.assertEqual(self.stats["nodes"], len(self.nodes))
        self.assertEqual(self.stats["edges"], len(self.edges))
        self.assertEqual(self.stats["intervals"], len(self.ranges))
        self.assertEqual(self.stats["max_fanout"], max(node[1] for node in self.nodes))
        self.assertEqual(self.stats["header_bytes"], len(self.header))
        self.assertEqual(self.stats["header_sha256"], hashlib.sha256(self.header).hexdigest())
        self.assertEqual(self.stats["array_bytes"],
                         6 * len(self.nodes) + 4 * len(self.edges) + 12 * len(self.ranges))
