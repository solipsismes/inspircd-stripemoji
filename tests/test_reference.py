# SPDX-License-Identifier: GPL-2.0-only

import unittest

from tests import reference
from tests.corpus import read_corpus
from tests.test_contract import cases


def setup(case):
    source = bytes.fromhex(case["in_hex"]) if "in_hex" in case else case["in"].encode()
    eligible = case.get("sender") != "remote" and case.get("target") != "service-server"
    return source, case.get("cmd", "PRIVMSG"), case.get("alias", "").encode(), eligible


def check_case(case, status, output):
    if "deny" in case:
        expected = case["deny"]
        if expected == "unsafe":
            return status in ("sequence", "utf8", "format", "alias") and not output
        return status == expected and not output
    expected = bytes.fromhex(case["out_hex"]) if "out_hex" in case else case["out"].encode()
    return output == expected and status == ("unchanged" if expected == setup(case)[0] else "changed")


class Reference(unittest.TestCase):
    def test_examples(self):
        for case in cases():
            with self.subTest(case=case["id"]):
                result = reference.message(*setup(case))
                self.assertTrue(check_case(case, *result), result)

    def test_official_expectations(self):
        for row in read_corpus():
            data = row.text.encode()
            self.assertEqual(reference.body(data), ("empty", b"") if row.remove else ("unchanged", data))
