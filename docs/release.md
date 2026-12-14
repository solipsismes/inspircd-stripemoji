# Prepare a release candidate

Proposed **0.1.0-rc.1**. See the [release notes](../CHANGELOG.md). No publication, upstream submission or deployment is part of preparation.

## Reproduce the source artifacts

Use a Git checkout with Python 3.9+. Run at the repository root with the packaging tool from the reviewed revision. The checkpoint commit records the preceding source commit in `release/manifest.json` to avoid a self-referential hash. When preparing a new candidate set `rev=$(git rev-parse HEAD)` instead.

```sh
set -eu
python3 -m tools.check_docs
rev=$(python3 -c 'import json; print(json.load(open("release/manifest.json"))["source_revision"])')
work=$(mktemp -d)
python3 -m tools.distribute --revision "$rev" --output "$work/first"
python3 -m tools.distribute --revision "$rev" --output "$work/repeat"
diff -r "$work/first" "$work/repeat"
cmp "$work/first/manifest.json" release/manifest.json
cd "$work/first"
shasum -a 256 inspircd-stripemoji-0.1.0-rc.1.tar 4/m_stripemoji.cpp
tar -xf inspircd-stripemoji-0.1.0-rc.1.tar
cd inspircd-stripemoji-0.1.0-rc.1
python3 -m tools.generate --check
python3 -m unittest discover -s tests -v
clang++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -DSTRIPEMOJI_ENGINE_ONLY -Isrc/engine ../4/m_stripemoji.cpp tests/engine_driver.cpp -o "$work/driver"
python3 -m tests.engine "$work/driver"
```

Compare both printed digests with the manifest. The packager reads tracked regular files from the commit, excluding release records. Sorted USTAR entries use fixed modes, zero IDs and epoch timestamps. The unpacked tree is for builds and tests. Packaging itself requires Git history.

## Two representations

The modular tree is authoritative. Follow [INSTALL](../INSTALL.md) for normal builds. The generator orders tables, headers, engine and adapter, replacing local includes with their contents and retaining InspIRCd headers. The `4/m_stripemoji.cpp` candidate includes contrib metadata, revision, input hashes and Unicode notice. The macro above omits only the daemon adapter for standalone comparison. Never set it for the module build.

For full candidate validation, put the candidate at `/work/repo/4/m_stripemoji.cpp` inside a fresh installation lab alongside the extracted tree's `tests` directory. Run from /work/repo before any modular build there.

```sh
SINGLE_SOURCE=/work/repo/4/m_stripemoji.cpp bash tests/irc/build.sh
python3 -m unittest -v tests.irc.test_wire tests.irc.test_link
```

Verify actual loading and wire results for both forms. The single translation unit can produce different object bytes. The preserved **modular** Milestone 5 binary SHA-256 is `41f24718c6f6b15d511633581313eca41d5f56dbfd1340f0ac91bf100d15fd82`. It is excluded from the source distribution. Check package and source pins in the [build evidence](milestone-5.md). Record any toolchain changes.

## Review before publication

- Verify internal links, examples, hashes, [compatibility](compatibility.md), release notes and rollback on a staging system. Confirm the intended commit and review any untracked output separately.
- Retain [GPL version 2](../LICENSE) and the [Unicode notice](../LICENSES/Unicode-3.0.txt). Include both with source distributions and provide corresponding source with any future binary distribution. Keep the revision and data attribution in the generated file.
- Review generated file size, maintenance expectations and version metadata with contrib maintainers before any separately approved submission. The core 4 metadata does not establish support across the entire series. Do not edit the generated copy.
- Obtain independent approval before merging, tagging, publishing or deploying.
