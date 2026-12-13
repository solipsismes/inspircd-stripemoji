# SPDX-License-Identifier: GPL-2.0-only
"""Review the fixture format without simulating the future engine or server."""

import json
from pathlib import Path
import tempfile
import unittest

from tests.corpus import DEFAULT, read_corpus

FIXTURES = Path(__file__).with_name("fixtures") / "contract.json"
WHITE_SPACE = (0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0x85, 0xA0, 0x1680,
               *range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F, 0x205F, 0x3000)


def cases():
    yield from json.loads(FIXTURES.read_text(encoding="utf-8"))
    for cp in WHITE_SPACE:
        space = chr(cp)
        yield {"id": f"preserve-{cp:04X}", "in": space, "out": space}
        yield {"id": f"suppress-{cp:04X}", "in": space + "😀", "deny": "empty"}
        yield {"id": f"keep-{cp:04X}", "in": "x😀" + space, "out": "x" + space}


class Contract(unittest.TestCase):
    def test_fixture_consistency(self):
        names = set()
        for case in cases():
            with self.subTest(case=case["id"]):
                self.assertNotIn(case["id"], names)
                names.add(case["id"])
                self.assertEqual(len({"in", "in_hex"} & case.keys()), 1)
                self.assertEqual(len({"out", "out_hex", "deny"} & case.keys()), 1)
                source = (bytes.fromhex(case["in_hex"]) if "in_hex" in case
                          else case["in"].encode())
                if "deny" in case:
                    self.assertIn(case["deny"], ("url", "unsafe", "empty"))
                else:
                    output = (bytes.fromhex(case["out_hex"]) if "out_hex" in case
                              else case["out"].encode())
                    remaining = iter(source)
                    self.assertTrue(all(byte in remaining for byte in output))
        self.assertEqual(len(set(WHITE_SPACE)), 25)

    def test_corpus(self):
        rows = read_corpus()
        self.assertEqual(len(rows), 5244)
        self.assertEqual(max(len(row.text) for row in rows), 10)
        self.assertEqual(max(len(row.text.encode()) for row in rows), 35)

    def test_corrupt_corpus(self):
        original = DEFAULT.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "corpus"
            for bad in (original.replace("1F600", "1F601", 1),
                        original.replace("#EOF", ""), original.replace("18.0", "17.0")):
                path.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_corpus(path)
