#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
# Build test fixtures in the disposable tree only. Keep the release object intact.
set -euo pipefail
repo=$PWD
cd "${1:-/work/build}"
export INSPIRCD_DISABLE_RPATH=1 INSPIRCD_VERBOSE=1
cp "$repo/tests/irc/m_stripprobe.cpp" src/modules/
make -j1 INSPIRCD_TARGET=m_stripprobe target
cp build/*/modules/m_stripprobe.so modules/
# Exercise the exact catch blocks without failing the daemon's own allocator.
mkdir -p faults
cp -s /usr/lib/inspircd/*.so faults/
python3 - <<'PY'
from pathlib import Path
src = Path("src/modules/m_stripemoji/m_stripemoji.cpp").read_text()
for point, hook in [
    ('        // Mirror m_alias', '        if (std::getenv("TEST_INIT")) throw ModuleException(this, "Expected init failure");'),
    ('            std::string_view fantasy;', '            if (std::getenv("TEST_EDIT")) throw std::bad_alloc();'),
    ('                Report(local, reason);', '                if (std::getenv("TEST_REPORT")) throw std::bad_alloc();'),
]:
    if src.count(point) != 1:
        raise RuntimeError("Injection point changed")
    src = src.replace(point, hook + "\n" + point)
dest = Path("src/modules/m_stripfault")
dest.mkdir(exist_ok=True)
(dest / "entry.cpp").write_text(src)
PY
cp "$repo"/src/engine/* src/modules/m_stripfault/
make -j1 INSPIRCD_TARGET=m_stripfault target
cp build/*/modules/m_stripfault.so faults/m_stripemoji.so
sha256sum modules/m_stripemoji.so
