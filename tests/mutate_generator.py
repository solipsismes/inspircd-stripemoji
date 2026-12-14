# SPDX-License-Identifier: GPL-2.0-only
"""Challenge independent table tests with deliberate faults in disposable copies."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Regenerate both artifacts for each mutant so a stale digest cannot catch the fault.
MUTATIONS = [
    ("missing non-RGI flags", "entries.update(product(indicators, repeat=2))", "pass",
     "test_graph_and_repertoire"),
    ("missing legacy tones", "variant.insert(index, 0xFE0F)", "pass",
     "test_graph_and_repertoire"),
    ("lost prefix terminals", "int(prefix in entries)", "int(prefix in entries and not labels)",
     "test_graph_and_repertoire"),
    ("reversed edges", "sorted(set(children.get(prefix, ())))",
     "sorted(set(children.get(prefix, ())), reverse=True)", "test_graph_and_repertoire"),
    ("lost nonbreaking space", "for cp in props[key]:", "for cp in props[key] - {0xA0}:",
     "test_all_intervals"),
]


def run():
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for folder in ("tools", "data", "LICENSES", "tests"):
            shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("__pycache__"))
        path = root / "tools/generate.py"
        source = path.read_text(encoding="utf-8")
        for label, old, new, method in MUTATIONS:
            if source.count(old) != 1:
                raise RuntimeError(f"Stale mutation: {label}")
            path.write_text(source.replace(old, new), encoding="utf-8")
            subprocess.run([sys.executable, "-B", "-m", "tools.generate"], check=True, cwd=root)
            result = subprocess.run(
                [sys.executable, "-B", "-m", "unittest", f"tests.test_tables.Tables.{method}"],
                cwd=root, capture_output=True, text=True)
            if result.returncode != 1 or f"FAIL: {method}" not in result.stderr:
                raise RuntimeError(f"Mutation survived or failed unexpectedly: {label}\n{result.stderr}")
            print(f"Detected {label}")


if __name__ == "__main__":
    run()
