# SPDX-License-Identifier: GPL-2.0-only
"""Read official emoji-test examples independently of production data tooling."""

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re

DEFAULT = Path(__file__).resolve().parents[1] / "data/unicode/18.0.0/emoji-test.txt"
COUNTS = {"fully-qualified": 3963, "minimally-qualified": 1029,
          "unqualified": 243, "component": 9}


@dataclass(frozen=True)
class Example:
    text: str
    status: str
    remove: bool


def read_corpus(path=DEFAULT):
    lines = path.read_text(encoding="utf-8").splitlines()
    if "# Version: 18.0" not in lines or lines[-1:] != ["#EOF"]:
        raise ValueError("Unexpected corpus release or incomplete file")
    seen = set()
    examples = []
    for number, line in enumerate(lines, 1):
        if not line.strip() or line.startswith("#"):
            continue
        match = re.fullmatch(r"([0-9A-F ]+);\s*([a-z-]+)\s*# (\S+) E\d+\.\d+ .+", line)
        if not match or match[2] not in COUNTS:
            raise ValueError(f"{path}:{number}: invalid example")
        # Use the printed glyph as the fixture and verify it against the hex column.
        glyph = match[3]
        if [ord(c) for c in glyph] != [int(x, 16) for x in match[1].split()]:
            raise ValueError(f"{path}:{number}: glyph mismatch")
        if glyph in seen:
            raise ValueError(f"{path}:{number}: repeated example")
        seen.add(glyph)
        examples.append(Example(glyph, match[2], match[2] != "unqualified" or len(glyph) > 1))
    if Counter(row.status for row in examples) != COUNTS:
        raise ValueError("Unexpected corpus status totals")
    if sum(row.remove for row in examples) != 5037:
        raise ValueError("Unexpected corpus removal count")
    return examples


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT)
    rows = read_corpus(parser.parse_args().path)
    removed = sum(row.remove for row in rows)
    print(f"{len(rows)} examples, {removed} removal and {len(rows) - removed} preservation expectations")
