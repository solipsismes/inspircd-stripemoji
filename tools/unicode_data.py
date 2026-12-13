# SPDX-License-Identifier: GPL-2.0-only
"""Validate the pinned release before deriving any generator inputs."""

from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/unicode/18.0.0"
LICENSE = ROOT / "LICENSES/Unicode-3.0.txt"
FILES = {
    "PropList.txt": "ucd/",
    "emoji-data.txt": "ucd/emoji/",
    "emoji-variation-sequences.txt": "ucd/emoji/",
    "emoji-test.txt": "emoji/",
    "emoji-sequences.txt": "emoji/",
    "emoji-zwj-sequences.txt": "emoji/",
}
PROPERTIES = {
    "Emoji": 1447, "Emoji_Presentation": 1228, "Emoji_Modifier": 5,
    "Emoji_Modifier_Base": 136, "Emoji_Component": 146, "Extended_Pictographic": 2830,
}
SEQUENCES = {
    "Basic_Emoji": 1409, "Emoji_Keycap_Sequence": 12,
    "RGI_Emoji_Flag_Sequence": 259, "RGI_Emoji_Tag_Sequence": 3,
    "RGI_Emoji_Modifier_Sequence": 675, "RGI_Emoji_ZWJ_Sequence": 1614,
}
STATUSES = {
    "fully-qualified": 3963, "component": 9,
    "minimally-qualified": 1029, "unqualified": 243,
}
OTHER_UCD_PROPERTIES = frozenset("""
    ASCII_Hex_Digit Bidi_Control Dash Deprecated Diacritic Extender Hex_Digit Hyphen
    IDS_Binary_Operator IDS_Trinary_Operator IDS_Unary_Operator ID_Compat_Math_Continue
    ID_Compat_Math_Start Ideographic Join_Control Logical_Order_Exception Modifier_Combining_Mark
    Noncharacter_Code_Point Other_Alphabetic Other_Default_Ignorable_Code_Point Other_Grapheme_Extend
    Other_ID_Continue Other_ID_Start Other_Lowercase Other_Math Other_Uppercase Pattern_Syntax
    Pattern_White_Space Prepended_Concatenation_Mark Quotation_Mark Radical Sentence_Terminal
    Soft_Dotted Terminal_Punctuation Unified_Ideograph Variation_Selector
""".split())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(items):
    result = {}
    for key, value in items:
        require(key not in result, f"Duplicate manifest key {key}")
        result[key] = value
    return result


def verified_inputs(directory=DATA, license_path=LICENSE):
    manifest = json.loads((directory / "manifest.json").read_bytes(),
                          object_pairs_hook=unique_keys)
    require(isinstance(manifest, dict), "Invalid manifest")
    inputs = manifest.pop("inputs", None)
    license_entry = manifest.pop("license", None)
    require(manifest == {"emoji": "18.0", "unicode": "18.0.0", "format": 1, "policy": 1},
            "Unsupported release, format or policy")
    require(isinstance(inputs, dict) and inputs.keys() == FILES.keys(), "Invalid input list")
    files = {}

    def verify(path, entry, url):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        require(entry == {"sha256": digest, "url": url}, f"{path.name}: URL or SHA-256 mismatch")
        files[path.name] = raw

    for name, folder in FILES.items():
        verify(directory / name, inputs[name], f"https://www.unicode.org/Public/18.0.0/{folder}{name}")
    verify(license_path, license_entry, "https://www.unicode.org/license.txt")
    return files


def records(files, name):
    lines = files[name].decode("utf-8").splitlines()
    require(lines, f"{name}: empty Unicode input")
    title = "PropList-18.0.0.txt" if name == "PropList.txt" else name
    require(lines[:1] == [f"# {title}"], f"{name}: wrong title or release")
    if name != "PropList.txt":
        version = "18.0" if FILES[name] == "emoji/" else "18.0.0"
        require([s for s in lines if s.startswith("# Version:")] == [f"# Version: {version}"],
                f"{name}: wrong release")
    require(lines[-1] in ("# EOF", "#EOF"), f"{name}: missing end marker")
    for number, line in enumerate(lines, 1):
        content = line.partition("#")[0].strip()
        if content:
            yield f"{name}:{number}", [field.strip() for field in content.split(";")]


def scalar(token, where):
    require(re.fullmatch(r"[0-9A-F]{4,6}", token), f"{where}: invalid hex value")
    cp = int(token, 16)
    require(cp <= 0x10FFFF and not 0xD800 <= cp <= 0xDFFF, f"{where}: invalid scalar")
    return cp


def interval(field, where):
    left, separator, right = field.partition("..")
    first = scalar(left, where)
    last = scalar(right, where) if separator else first
    require(first <= last and not (first < 0xD800 <= last), f"{where}: invalid range")
    return range(first, last + 1)


def sequence(field, where):
    tokens = field.split()
    require(1 <= len(tokens) <= 10, f"{where}: unexpected source sequence length")
    return tuple(scalar(token, where) for token in tokens)


def properties(files, name, counts):
    result = {key: set() for key in counts}
    for where, fields in records(files, name):
        require(len(fields) == 2, f"{where}: malformed property")
        field, key = fields
        values = interval(field, where)
        if name == "PropList.txt" and key in OTHER_UCD_PROPERTIES:
            continue
        require(key in counts, f"{where}: unknown property {key}")
        require(len(values) <= counts[key] and result[key].isdisjoint(values),
                f"{where}: oversized or overlapping interval")
        result[key].update(values)
    require({k: len(v) for k, v in result.items()} == counts, f"{name}: property count mismatch")
    return result


def variations(files):
    pairs = {"text style": set(), "emoji style": set()}
    for where, fields in records(files, "emoji-variation-sequences.txt"):
        require(len(fields) == 3 and fields[2] == "" and fields[1] in pairs,
                f"{where}: malformed variation")
        seq = sequence(fields[0], where)
        group = pairs[fields[1]]
        selector = 0xFE0E if fields[1] == "text style" else 0xFE0F
        require(len(seq) == 2 and seq[1] == selector and seq[0] not in group,
                f"{where}: invalid or duplicate variation")
        group.add(seq[0])
    bases = pairs["text style"]
    require(len(bases) == 371 and bases == pairs["emoji style"], "Variation bases disagree")
    return bases


def repertoire(files):
    result = {}
    for name in ("emoji-sequences.txt", "emoji-zwj-sequences.txt"):
        for where, fields in records(files, name):
            require(len(fields) == 3 and fields[2], f"{where}: malformed sequence")
            field, key, _ = fields
            require(key in SEQUENCES and (key == "RGI_Emoji_ZWJ_Sequence") == ("zwj" in name),
                    f"{where}: unexpected sequence class")
            if ".." in field:
                span = interval(field, where)
                require(key == "Basic_Emoji" and len(span) <= SEQUENCES[key],
                        f"{where}: invalid sequence range")
                entries = ((cp,) for cp in span)
            else:
                entries = [sequence(field, where)]
            for seq in entries:
                require(seq not in result, f"{where}: duplicate RGI sequence")
                result[seq] = key
    require(Counter(result.values()) == SEQUENCES, "RGI class count mismatch")
    return result


def read_release(files):
    props = properties(files, "emoji-data.txt", PROPERTIES)
    props.update(properties(files, "PropList.txt", {"White_Space": 25, "Regional_Indicator": 26}))
    props["Text_Variation_Base"] = variations(files)
    rgi = repertoire(files)
    rows = {}
    for where, fields in records(files, "emoji-test.txt"):
        require(len(fields) == 2 and fields[1] in STATUSES, f"{where}: unexpected qualification")
        seq = sequence(fields[0], where)
        require(seq not in rows, f"{where}: duplicate corpus entry")
        rows[seq] = fields[1]
    require(Counter(rows.values()) == STATUSES, "Qualification count mismatch")
    require({s for s, q in rows.items() if q in ("fully-qualified", "component")} == rgi.keys(),
            "RGI and qualification files disagree")
    # Cross-check the omitted selectors without using the corpus classification.
    variants = {}
    for seq in rgi:
        require(seq[0] != 0xFE0F and seq.count(0xFE0F) <= 3, "Unexpected RGI selector layout")
        choices = [(cp, None) if cp == 0xFE0F else (cp,) for cp in seq]
        for variant in product(*choices):
            if None in variant:
                short = tuple(cp for cp in variant if cp is not None)
                variants[short] = "unqualified" if variant[1] is None else "minimally-qualified"
    require(variants == {s: q for s, q in rows.items() if s not in rgi},
            "Selector omissions disagree with corpus")
    text = {s for s, q in rows.items() if q == "unqualified" and len(s) == 1}
    require(len(text) == 207 and all((s[0], 0xFE0F) in rgi for s in text),
            "Text-default repertoire mismatch")
    defaults = {s[0] for s in rgi if len(s) == 1} | props["Regional_Indicator"]
    require(defaults == props["Emoji_Presentation"], "Default presentation mismatch")
    require({s for s, q in rows.items() if q == "component"} ==
            {(cp,) for cp in (defaults & props["Emoji_Component"]) - props["Regional_Indicator"]},
            "Component classification mismatch")
    require(props["Text_Variation_Base"] <= props["Emoji"], "Invalid variation base")
    return props, rows.keys() - text
