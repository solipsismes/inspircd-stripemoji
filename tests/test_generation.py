# SPDX-License-Identifier: GPL-2.0-only
"""Generator input validation, offline reproducibility and drift detection."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools import generate, unicode_data as data


class Inputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = data.verified_inputs()

    def test_digest_and_license(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "data"
            shutil.copytree(data.DATA, source)
            for name in data.FILES:
                path = source / name
                path.write_bytes(self.files[name] + b"\n")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    data.verified_inputs(source)
                path.write_bytes(self.files[name])
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                data.verified_inputs(source, source / "emoji-test.txt")

    def test_manifest(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "data"
            shutil.copytree(data.DATA, source)
            path = source / "manifest.json"
            original = path.read_bytes()
            for old, new in [(b"18.0.0", b"19.0.0"), (b'"policy": 1', b'"policy": 2'),
                             (b'"format": 1', b'"format": 1, "format": 1'),
                             (b"https://", b"http://"), (b"PropList.txt", b"../secret")]:
                with self.subTest(field=old):
                    path.write_bytes(original.replace(old, new, 1))
                    with self.assertRaises(ValueError):
                        data.verified_inputs(source)

    def test_malformed_after_digest_gate(self):
        # Exercise parsing independently of the raw-byte checksum gate.
        for name, old, new, reason in [
            ("emoji-data.txt", b"# Version: 18.0.0", b"# Version: 17.0.0", "release"),
            ("emoji-data.txt", b"#EOF", b"", "end marker"),
            ("emoji-data.txt", b"0023", b"00G3", "invalid hex"),
            ("emoji-data.txt", b"0023", b"D800", "invalid scalar"),
            ("emoji-data.txt", b"0023", b"110000", "invalid scalar"),
            ("emoji-data.txt", b"; Emoji ", b"; Unknown ", "unknown property"),
            ("PropList.txt", b"0009..000D", b"000D..0009", "invalid range"),
            ("PropList.txt", b"0009..000D", b"D7FF..E001", "invalid range"),
            ("PropList.txt", b"0009..000D", b"0009..000C", "count"),
            ("PropList.txt", b"0020 ", b"0009 ", "overlapping"),
            ("emoji-sequences.txt", b"231A..231B", b"231A 231B", "count"),
            ("emoji-sequences.txt", b"1F600 ", b"1F601 ", "duplicate"),
            ("emoji-sequences.txt", b"1F600 ", b"10FFFD ", "disagree"),
            ("emoji-zwj-sequences.txt", b"RGI_Emoji_ZWJ_Sequence  ;", b"Unknown  ;", "class"),
            ("emoji-variation-sequences.txt", b"0023 FE0E", b"0023 FE0F", "variation"),
            ("emoji-variation-sequences.txt", b"0023 FE0E", b"0041 FE0E", "bases"),
            ("emoji-test.txt", b"1F600 ", b"1F601 ", "duplicate"),
            ("emoji-test.txt", b"1F600 ", b"1F600 " * 11, "length"),
            ("emoji-test.txt", b"; fully-qualified ", b"; bogus ", "qualification"),
            ("emoji-test.txt", b"263A FE0F", b"0041 FE0F", "disagree"),
            ("emoji-test.txt", b"263A  ", b"0041  ", "omissions"),
        ]:
            with self.subTest(name=name, old=old, new=new):
                raw = self.files[name]
                self.assertIn(old, raw)
                bad = dict(self.files)
                bad[name] = raw.replace(old, new, 1)
                with self.assertRaisesRegex(ValueError, reason):
                    data.read_release(bad)

    def test_empty_and_truncated_files_without_checksum_gate(self):
        for name in data.FILES:
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, "empty Unicode input"):
                    list(data.records({name: b""}, name))
                for bad in (b"\n", self.files[name].splitlines()[0],
                            self.files[name].rsplit(b"#", 1)[0]):
                    with self.assertRaises(ValueError):
                        list(data.records({name: bad}, name))

    def test_invalid_utf8(self):
        bad = dict(self.files)
        bad["emoji-data.txt"] += b"\xff"
        with self.assertRaises(UnicodeDecodeError):
            data.read_release(bad)

    def test_capacity_guards(self):
        with self.assertRaisesRegex(ValueError, "capacity"):
            generate.flat_trie({(0x10000 + cp,) for cp in range(65536)})
        for long in [(0x41,) * 13, (0x1F600,) * 11]:
            with self.assertRaisesRegex(ValueError, "maximum"):
                generate.bounds({long})
        props, _ = data.read_release(self.files)
        with self.assertRaisesRegex(ValueError, "expansion"):
            generate.policy_sequences(props, {(0x1F44D, 0x1F3FB) * 3})


class Reproduction(unittest.TestCase):
    def test_committed_tables(self):
        generate.generate(generate.OUTPUT, check=True)

    def test_missing_artifact_cli(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(
                [sys.executable, "-m", "tools.generate", "--check", "--output", work],
                cwd=data.ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Generation failed:", result.stderr)
            self.assertIn("emoji_tables.h", result.stderr)
            self.assertFalse(list(Path(work).iterdir()))

    def test_clean_runs(self):
        with tempfile.TemporaryDirectory() as work:
            for seed in ("1", "8675309"):
                dest = Path(work) / seed
                subprocess.run([sys.executable, "-m", "tools.generate", "--output", str(dest)],
                               cwd=data.ROOT, env=dict(os.environ, PYTHONHASHSEED=seed), check=True)
                self.assertEqual({p.name for p in dest.iterdir()}, {"emoji_tables.h", "stats.json"})
                for path in dest.iterdir():
                    self.assertEqual(path.read_bytes(), (generate.OUTPUT / path.name).read_bytes())

    def test_check_does_not_repair_mutations(self):
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work)
            generate.generate(dest)
            for name in ("emoji_tables.h", "stats.json"):
                with self.subTest(name=name):
                    path = dest / name
                    original = path.read_bytes()
                    path.write_bytes(original[:-1])
                    with self.assertRaisesRegex(ValueError, "differs"):
                        generate.generate(dest, check=True)
                    self.assertEqual(path.read_bytes(), original[:-1])
                    path.write_bytes(original)
