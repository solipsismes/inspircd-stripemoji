# SPDX-License-Identifier: GPL-2.0-only
"""Compile one C++ fault at a time in a disposable tree and replay reference cases."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from tests.engine import verify, suites
from tests.harden import STRICT, SOURCES, DRIVER

MUTATIONS = [
    ("continuation", "scan", "c > 0xBF", "c > 0xBE"),
    ("overlong", "scan", "cp < 0x800", "cp < 0x400"),
    ("surrogate", "scan", "cp >= 0xD800", "cp > 0xD800"),
    ("terminal", "scan", "if (tables::Nodes[node].terminal)", "if (node != 0)"),
    ("VS15", "scan", "probe.peek() == 0xFE0E", "probe.peek() == 0xFE0F"),
    ("shortest", "scan", "found = true;", "found = true; break;"),
    ("modifier", "scan", "if (cp >= Invalid)", "if (cp >= Invalid || cp == 0x1F3FD)"),
    ("joiner", "scan", "cp == 0x200D)", "cp == 0x200C)"),
    ("tag", "scan", "if (next == 0xE007F)", "if (next == 0xE0080)"),
    ("space", "scan", "cp <= 0x3000", "cp < 0x3000"),
    ("URL origin", "guards", "origins.at(after.first) == before.first", "after.first == before.first"),
    ("URL creation", "guards", "return next_url(output, b);", "return false;"),
    ("format boundary", "scan", "hex ? 14u : 6u", "hex ? 14u : 5u"),
    ("verify", "filter", "Cuts(result, View::Raw).next() != Done", "false"),
    ("recombination", "filter", "after.invalid < before.invalid", "false"),
    ("CTCP", "message", "text.back() == '\\x01'", "text.back() == '\\x02'"),
    ("fantasy", "message", "potential_fantasy(result.replacement, fantasy_prefix)", "false"),
]


def run(root):
    root = Path(root)
    shutil.copytree("src", root / "src")
    shutil.copytree("generated", root / "generated")
    sources = [*SOURCES, *DRIVER]
    objects = [root / (Path(p).stem + ".o") for p in sources]

    def compile_unit(path, dest):
        subprocess.run(["clang++", *STRICT, "-O1", "-c", path, "-o", dest], check=True)

    for path, dest in zip(sources, objects):
        compile_unit(path, dest)
    driver = root / "driver"

    def link(inputs):
        subprocess.run(["clang++", *inputs, "-o", driver], check=True)

    # Focused deterministic set. The unmodified build must pass the identical checks first.
    samples = []
    for group, items in suites():
        if group in ("contract", "regressions", "guard_boundaries", "malformed_and_boundaries",
                     "mixed_streams", "utf8_thresholds", "links", "formatting", "message_policy"):
            samples.extend(items)
    samples.append((b"\\x0312,34Z", "R", b"", None))
    link(objects)
    verify(driver, "baseline", samples)
    survived = []
    for label, unit, old, new in MUTATIONS:
        index = sources.index("src/engine/" + unit + ".cpp")
        source = Path(sources[index]).read_text()
        if source.count(old) != 1:
            raise RuntimeError(f"Stale mutant {label}")
        path = root / sources[index]
        path.write_text(source.replace(old, new))
        mutant = root / "mutant.o"
        compile_unit(path, mutant)
        link(objects[:index] + [mutant] + objects[index+1:])
        try:
            verify(driver, label, samples)
        except (AssertionError, RuntimeError) as error:
            print("DETECTED", label, str(error)[:150], flush=True)
        else:
            survived.append(label)
    print("Survived", survived)
    if survived:
        raise SystemExit(1)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        run(work)
