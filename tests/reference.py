# SPDX-License-Identifier: GPL-2.0-only
"""Slow byte-origin oracle. No generated tables, production decoder or trie."""

import re
from itertools import accumulate, chain

from tests.repertoire import expected_terminals, reference_properties

PROPS = reference_properties()
WORDS = expected_terminals(PROPS)
WIDTH = max(map(len, WORDS))
TEXT_BASES = set(map(chr, PROPS["Text_Variation_Base"]))
SPACE = set(map(chr, PROPS["White_Space"]))
BREAK = SPACE | set('"<>')


def decode(raw):
    return raw.decode("utf-8", "surrogateescape")


def offsets(text):
    return list(accumulate((len(c.encode("utf-8", "surrogateescape")) for c in text), initial=0))


def opaque(text):
    return sum(0xDC80 <= ord(c) <= 0xDCFF for c in text)


def deletions(text):
    # Mark protected scalars first. Try complete strings in descending length.
    protected = {i for i in range(len(text)-1)
                 if text[i] in TEXT_BASES and text[i+1] == "\ufe0e"}
    remove = set()
    i = 0
    while i < len(text):
        for end in range(min(i + WIDTH, len(text)), i, -1):
            if text[i:end] in WORDS and protected.isdisjoint(range(i, end)):
                break
        else:
            i += 1
            continue
        key = text[i] in "#*0123456789"
        while end < len(text):
            if text[end] in "\ufe0e\ufe0f" or (key and text[end] == "\u20e3"):
                end += 1
            elif "\U000e0020" <= text[end] <= "\U000e007e":
                while end < len(text) and "\U000e0020" <= text[end] <= "\U000e007e":
                    end += 1
                end += text[end:end+1] == "\U000e007f"
            else:
                break
        remove.update(range(i, end))
        i = end

    for run in re.finditer("\u200d+", text):
        left, right = run.start()-1, run.end()
        if left in remove or right in remove:
            if all(j in remove or j < 0 or j == len(text) or text[j] in " \t\n\v\f\r"
                   for j in (left, right)):
                remove.update(range(left+1, right))
    return remove


TOGGLES = rb"[\x02\x0f\x11\x16\x1d-\x1f]"
GRAMMARS = [
    re.compile(TOGGLES + rb"|\x03[0-9,]{0,5}|\x04[0-9A-Fa-f,]{0,13}"),
    re.compile(TOGGLES + rb"|\x03(?:[0-9]{1,2}(?:,[0-9]{1,2})?)?"
               rb"|\x04(?:[0-9A-Fa-f]{6}(?:,[0-9A-Fa-f]{6})?)?"),
]
MARKER = re.compile(r"//|(?:mailto|tel|xmpp|magnet|news|data|urn|https?|ftps?|ircs?):|www\.",
                    re.I | re.ASCII)


def link(run):
    if MARKER.search(run):
        return True
    if ":" in run[run.find("[")+1:run.rfind("]")] and "[" in run and "]" in run:
        return True
    dots = ".。．｡"

    def label(c):
        return c not in dots and (c.isascii() and (c.isalnum() or c in "_-")
                                   or not c.isascii() and not opaque(c))
    return any(b in dots and label(a) and label(c) for a, b, c in zip(run, run[1:], run[2:]))


class View:
    def __init__(self, source, origins, grammar=None):
        self.tokens = []
        visible = list(origins)
        if grammar:
            for match in grammar.finditer(source):
                self.tokens.append(origins[match.start():match.end()])
                visible[match.start():match.end()] = [None] * len(match[0])
            self.origins = [i for i in visible if i is not None]
            source = grammar.sub(b"", source)
        else:
            self.origins = visible
        self.raw = source
        self.text = decode(source)
        self.pos = offsets(self.text)
        self.bad = opaque(self.text)

    def removed(self):
        return {b for i in deletions(self.text)
                for b in self.origins[self.pos[i]:self.pos[i+1]]}

    def links(self):
        start = 0
        for i, c in enumerate(chain(self.text, [' '])):
            if c in BREAK:
                if link(self.text[start:i]):
                    yield self.origins[self.pos[start]:self.pos[i]]
                start = i + 1

    def fantasy(self, prefix):
        first = self.raw.lstrip(b" ").partition(b" ")[0]
        return bool(prefix and first.startswith(prefix) and len(first) > len(prefix))


def body(source, alias=b""):
    original = list(range(len(source)))
    raw = View(source, original)
    cut = raw.removed()
    kept = [i for i in original if i not in cut]
    output = bytes(source[i] for i in kept)
    if cut and set(decode(output)) <= SPACE:
        return "empty", b""
    after = View(output, kept)
    pairs = [(raw, after)]
    if any(grammar.search(source) for grammar in GRAMMARS):
        pairs.extend((View(source, original, g), View(output, kept, g)) for g in GRAMMARS)
    if cut and any(list(a.links()) != list(b.links()) for a, b in pairs):
        return "url", b""
    if cut and after.bad < raw.bad:
        return "utf8", b""
    if cut and after.removed():
        return "sequence", b""
    for a, b in pairs[1:]:
        if (a.bad != raw.bad or b.bad != after.bad or a.tokens != b.tokens
                or a.removed() != cut or b.removed()):
            return "format", b""
    if cut and any(v.fantasy(alias) for pair in pairs for v in pair):
        return "alias", b""
    return ("changed" if cut else "unchanged"), output


def message(source, cmd="PRIVMSG", alias=b"", eligible=True):
    if not eligible or cmd not in ("PRIVMSG", "NOTICE"):
        return "unchanged", source
    if b"\x01" not in source:
        return body(source, alias if cmd == "PRIVMSG" else b"")
    match = re.fullmatch(rb"(\x01ACTION +)([^\x01]*)(\x01?)", source, re.I)
    if cmd != "PRIVMSG" or not match:
        return "unchanged", source
    status, replacement = body(match[2])
    if status in ("unchanged", "changed"):
        result = match[1] + replacement + match[3]
        if status == "changed" and alias:
            for frame in (source, result):
                if any(View(frame, list(range(len(frame))), g).fantasy(alias)
                       for g in [None, *GRAMMARS]):
                    return "alias", b""
        return status, result
    return status, b""
