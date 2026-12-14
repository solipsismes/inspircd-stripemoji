# SPDX-License-Identifier: GPL-2.0-only
"""Replay evolved inputs and deterministic mixed mutations against the Python oracle."""
import argparse
from pathlib import Path
import random

from tests.engine import verify
from tests.repertoire import read_corpus
from tests.fuzz_campaign import NAMES


def evolved(root):
    for name in NAMES:
        for path in sorted((root / name / "evolved").iterdir()):
            data = path.read_bytes()
            yield data, "R", b"", None
            if name == "ctcp":
                yield data, "P", b"!", None
                yield data, "N", b"", None
                yield b"\x01ACTION " + data + b"\x01", "P", data[:3], None


def mutations(seed, count):
    rng = random.Random(seed)
    words = [row.text.encode() for row in read_corpus()]
    atoms = ["😀", "⌚", "☝", "🏽", "‍", "️", "︎", "⃣", "🏴", "\U000e0067", "\U000e007f",
             "🇹", "©", "❤", "中", "ب", "1", "3", "!", "x", " ", "\t", ".", ":", "/", "http",
             "https://a/", "www.", "[", "]", "。", "!", "\x01ACTION ", "\x01", "\x02", "\x03",
             "\x04", "ABCDEF", ",12", "\x0312,", "\x1d", "\x00"]
    tokens = [s.encode() for s in atoms] + [bytes([v]) for v in (0x80, 0xBF, 0xC2, 0xED, 0xF0, 0xFF)]
    for i in range(count):
        data = b"".join(rng.choices(tokens, k=rng.randrange(1, 24)))
        at = rng.randrange(len(data)+1)
        if i % 3 == 0:
            data = data[:at] + rng.choice(words) + data[at:]
        if i % 3 == 1:
            data = data[:at] + rng.randbytes(rng.randrange(1, 10)) + data[at:]
        if i % 5 == 0:
            data = b"\x01ACTION " + data + b"\x01"
        mode = rng.choice(("R", "R", "P", "N"))
        yield data, mode, rng.choice((b"!", b"??", b"\x01", b"")) if mode == "P" else b"", None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    parser.add_argument("--campaign", type=Path)
    parser.add_argument("--seed", type=int, default=20261213)
    parser.add_argument("--count", type=int, default=100000)
    args = parser.parse_args()
    if args.campaign:
        verify(args.driver.resolve(), "evolved", evolved(args.campaign))
    verify(args.driver.resolve(), f"mutations-{args.seed}", mutations(args.seed, args.count))
