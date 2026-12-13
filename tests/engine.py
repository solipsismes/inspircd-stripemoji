# SPDX-License-Identifier: GPL-2.0-only
"""Run the standalone C++ implementation against the independent oracle."""

import argparse
import os
from collections import Counter
from itertools import chain, islice, product
from pathlib import Path
import subprocess

from tests import reference as oracle
from tests.corpus import read_corpus
from tests.test_contract import cases
from tests.test_reference import check_case, setup
from tests.repertoire import source_fields


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def raw(items):
    for value in items:
        yield (value.encode() if isinstance(value, str) else value), "R", b"", None


def fixtures():
    for case in cases():
        source, command, alias, eligible = setup(case)
        mode = {"PRIVMSG": "P", "NOTICE": "N"}.get(command, "O") if eligible else "X"
        yield source, mode, alias, case


def expected(data, mode, alias):
    if mode == "R":
        return oracle.body(data)
    command = {"P": "PRIVMSG", "X": "PRIVMSG", "N": "NOTICE"}.get(mode, "OTHER")
    return oracle.message(data, command, alias, mode != "X")


def streams(data):
    def trace(visible, origins):
        result = []
        i = 0
        for char in oracle.decode(visible):
            cp = ord(char)
            invalid = 0xDC80 <= cp <= 0xDCFF
            width = 1 if invalid else len(char.encode())
            positions = ",".join(map(str, origins[i:i+width]))
            result.append(f"{0x110000 if invalid else cp},{positions};")
            i += width
        return "".join(result) + str(len(data))

    indices = range(len(data))
    original = trace(data, indices)
    yield original
    for grammar in oracle.GRAMMARS:
        if not grammar.search(data):
            yield original
        else:
            projected = oracle.View(data, indices, grammar)
            yield trace(projected.raw, projected.origins)


def mixed_streams():
    for value in (b"\xc3\xa9", b"\xed\x9f\xbf", b"\xf0\x9f\x98\x80", b"\xe0\x80\x80",
                  b"\xf4\x90\x80\x80", b"\xed\xa0\x80", b"\xf0\x90\x80"):
        for i in range(1, len(value)):
            for gap in (b"\x02", b"\x0301,2", b"\x04ABCDEF", b"\x04F", b"\x00", b"\x1d\x0f"):
                yield b"\x80a\x00" + value[:i] + gap + value[i:] + b"\xff\xc2\x85\xe2\x82"


def verify(executable, name, iterable):
    counts = Counter()
    rows = iter(iterable)
    # Exercise allocation failures once per suite group, not for each transport batch.
    env = dict(os.environ)
    env.pop('STRIPEMOJI_BATCH_ONLY', None)
    while True:
        batch = list(islice(rows, 8192))
        if not batch:
            break
        request = "".join(f"{mode}{prefix.hex()}:{data.hex()}\n"
                          for data, mode, prefix, _ in batch).encode()
        proc = subprocess.run([executable], input=request, capture_output=True, env=env)
        env['STRIPEMOJI_BATCH_ONLY'] = '1'
        if proc.returncode:
            raise RuntimeError(f"{name}, after {sum(counts.values())} rows: {proc.stderr!r}")
        lines = proc.stdout.decode("ascii").splitlines()
        require(len(lines) == len(batch), f"{name}: missing driver results")
        for (data, mode, alias, case), line in zip(batch, lines):
            status, *traces, replacement = line.split(" ")
            output = data if status == "unchanged" else bytes.fromhex(replacement)
            if traces != list(streams(data)):
                raise AssertionError(f"{name}: decoder mismatch on {data[:20]!r}")
            if name == "scalars":
                # Singletons are completely determined by the source property.
                wanted = (("empty", b"") if ord(data.decode()) in oracle.PROPS["Emoji_Presentation"]
                          else ("unchanged", data))
            else:
                wanted = expected(data, mode, alias)
            if (status, output) != wanted:
                raise AssertionError(f"{name}: {data[:80]!r} got {status} {output[:80]!r}, "
                                     f"expected {wanted[0]} {wanted[1][:80]!r}")
            if case:
                require(check_case(case, status, output), f"contract mismatch: {case['id']}")
            if name == "terminals":
                require(status == "empty", f"terminal survived: {data!r}")
            if name == "variations":
                require(status == ("empty" if data.endswith(b"\xef\xb8\x8f") else "unchanged"),
                        f"variation mismatch: {data!r}")
            if status == "changed":
                require(oracle.opaque(oracle.decode(output)) == oracle.opaque(oracle.decode(data)),
                        "invalid-byte count changed")
            counts[status] += 1
    print(name, sum(counts.values()), dict(sorted(counts.items())), flush=True)
    return counts


def contexts():
    for word in sorted(oracle.WORDS | {row.text for row in read_corpus()}):
        yield "a" + word + "b"
        yield word * 2
        yield "文" + word + "😀ب"
        yield word + "\ufe0e"


def boundaries():
    for length in (64, 255, 256, 509, 510, 511, 512, 513, 4095, 4096, 4097):
        for suffix in ("😀", "👩🏿‍💻", "1️⃣", "😀\u200d", "❤\x02️"):
            encoded = suffix.encode()
            for cut in range(len(encoded)+1):
                yield b"x" * (length - cut) + encoded[:cut]


def combinations():
    tokens = ("\x030", "\x0312,", "\x04", "\x04ff00ff,", "\x02", "", "1", "f", ",", "x",
              "https:", "[]", "/", "❤", "❤\ufe0f", "\ufe0f", "\u200d", "\u20e3", "😀", ".", " ", "\ufe0e")
    for a, b, c in product(tokens, repeat=3):
        yield a + "😀" + b + c


def formatting():
    tokens = ["\x02", "\x0f", "\x11", "\x16", "\x1d", "\x1e", "\x1f", "\x03", "\x030",
              "\x0301,2", "\x03123", "\x03,3", "\x04", "\x04ABCD", "\x04ABCDEF",
              "\x04abcdef,123456", "\x04a,bc", "\x0301,02\x02"]
    for token in tokens:
        for word in ["❤️", "☝🏽", "👩🏿‍💻", "1️⃣", "1⃣", "⌚︎", "🏳️‍🌈", "🇫🇷", "👨‍👩‍👧‍👦"]:
            for index in range(1, len(word)):
                yield "x" + word[:index] + token + word[index:] + "y"
        for text in ["a{}😀7", "a{}😀f", "a{}😀,01", "ht{}tps:x😀", "{}😀", "😀{}!go",
                     "©{}️", "👩‍{}💻", "a{}1😀2", "a{}😀AB1234"]:
            yield text.format(token)
        yield b"\xc3" + token.encode() + b"\xa9"
        yield b"\xc3" + token.encode() + "😀".encode() + b"\xa9"
    for token in ("\x02", "\x0301,04", "\x04ABCDEF,ABCDEF"):
        yield "👨" + token * 8192 + "‍👩‍👧‍👦"
        yield "a" + token * 8192 + "😀b"
        yield token * 8192 + "漢字"
    yield "😀" + "\u200d" * 32768 + "😀"
    yield "🏴" + "\U000e0067" * 32768


def links():
    for marker in ["http:", "HTTPS:", "iRc:", "IRCShadow://", "//", "mailto:", "tel:", "xmpp:",
                   "magnet:", "news:", "data:", "urn:", "ftp:", "ftps:", "ircs:", "www.", "[::]",
                   "a.b", "a。b", "a．b", "a｡b", "0.5", "x-y.z", "文.字", "host._", "a...b"]:
        for index in range(len(marker)+1):
            yield marker[:index] + "😀" + marker[index:]
        for sep in (' ', '"', '<', '>', '(', '!', '\u3000', '\x02', '\u200b'):
            yield marker + sep + "😀"
            yield "😀" + sep + marker
        yield "😀 <" + marker + "> " + marker + " 😀"
        yield "😀 " + marker + " " + marker + "😀"
    yield b"a.\xff" + "😀".encode()
    yield b"https:" + b"\xc3" + "😀".encode() + b"\xa9"


def messages():
    for prefix in ("!", "??", "λ", "\x02"):
        for token in ("go", "", "😀", "go😀", "go 😀", "a😀b"):
            for lead in ("", " ", "😀", "\x02", "text ", "\x0302"):
                for mode in ("P", "N"):
                    yield (lead + prefix + token).encode(), mode, prefix.encode(), None
    for cmd in ("ACTION", "actIon", "PING", "ACTIONX", "", " ACTION"):
        for body in ("", " ", "  a😀 ", " 😀 ", " 😀", " 😀!go", " 😀\x01extra", " \x01", "😀"):
            for trailer in ("", "\x01", "\x01\x01"):
                for mode in ("P", "N"):
                    yield ("\x01" + cmd + body + trailer).encode(), mode, b"!", None


def regressions():
    # Prefix matching is on the full frame. An ordinary ! in the action payload
    # is not the first command token, but a prefix including SOH can match it.
    for prefix, status in ((b"\x01", "alias"), (b"\x01ACT", "alias"), (b"!", "changed")):
        source = "\x01ACTION !go😀\x01".encode()
        case = {"id": "framed-alias", "in": source.decode()}
        if status == "alias":
            case["deny"] = "unsafe"
        else:
            case["out"] = "\x01ACTION !go\x01"
        yield source, "P", prefix, case


def broken():
    emoji = "😀".encode()
    for seq in ("80", "bf", "c0 af", "c1 81", "e0 80 80", "ed a0 80", "ed bf bf", "f0 80 80 80",
                "f4 90 80 80", "f5 80 80 80", "ff", "fe", "c2 80", "e0 a0 80", "ed 9f bf",
                "f0 90 80 80", "f4 8f bf bf", "ef b8 8f", "f0 9f 98 80"):
        data = bytes.fromhex(seq)
        yield data
        for i in range(len(data)+1):
            yield data[:i] + emoji + data[i:]
            yield data[:i] + b"\x02" + data[i:]
            yield data[:i] + b"A" + data[i:]
            yield data[:i]


def suites():
    # E0 90 80 encodes U+0400 in three bytes. Reject each overlong byte
    # independently, including when a control vanishes in a projected view.
    yield "utf8_thresholds", raw(
        prefix + bytes.fromhex(value) + b"\x00z"
        for prefix in (b"", b"\x80x")
        for value in ("e0 8f bf", "e0 90 80", "e0 9f bf", "e0 a0 80",
                      "e0 02 90 80", "f0 8f bf bf", "f0 90 80 80", "f4 90 80 80"))
    yield "mixed_streams", raw(mixed_streams())
    yield "guard_boundaries", iter([
        ("http😀: http:".encode(), "R", b"", None),
        (b"\xc3\x02\xa9" + "😀".encode(), "R", b"", None),
        ("a😀\U000e0067\U000e007fb".encode(), "R", b"", None),
        ("a😀\U000e0067b".encode(), "R", b"", None),
        ("\x01ACTIVE 😀\x01".encode(), "P", b"", None),
        ("\x03123!help😀".encode(), "P", b"3!", None),
    ])
    yield "contract", fixtures()
    yield "regressions", regressions()
    yield "corpus", raw(row.text for row in read_corpus())
    yield "terminals", raw(sorted(oracle.WORDS))
    yield "variations", raw("".join(chr(int(x, 16)) for x in field.split())
                            for field, _, _ in source_fields("emoji-variation-sequences.txt"))
    yield "contexts", raw(contexts())
    prefixes = {word[:i] for word in oracle.WORDS for i in range(len(word))}
    yield "prefixes", raw(sorted(prefixes))
    cut = {word.encode()[:i] for word in oracle.WORDS for i in range(len(word.encode()))}
    yield "partial_utf8", raw(sorted(cut - {word.encode() for word in prefixes}))
    yield "malformed_and_boundaries", raw(broken())
    yield "short_bytes", raw(bytes(t) for n in range(3) for t in product(range(256), repeat=n))
    yield "links", raw(links())
    yield "combinations", raw(combinations())
    yield "payload_boundaries", raw(boundaries())
    yield "formatting", raw(formatting())
    yield "message_policy", messages()
    yield "scalars", raw(chr(cp) for cp in chain(range(0xD800), range(0xE000, 0x110000)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("driver", type=Path)
    args = parser.parse_args()
    total = Counter()
    for group, samples in suites():
        total.update(verify(args.driver.resolve(), group, samples))
    print("total", sum(total.values()), dict(sorted(total.items())))
