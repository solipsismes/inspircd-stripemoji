# SPDX-License-Identifier: GPL-2.0-only
"""Run the registration check against the separate instrumented stock build."""
import hashlib
from pathlib import Path
import subprocess
from . import lab

if __name__ == "__main__":
    lab.verify()
    build, = Path("/work/stock51/build").glob("GCC-*")
    lab.DAEMON = build / "bin/inspircd"
    lab.MODULES = build / "modules"
    lab.DIGEST = hashlib.sha256(lab.DAEMON.read_bytes()).hexdigest()
    files = [lab.DAEMON, *lab.MODULES.glob("*.so")]
    if len(files) < 2 or any(not f.name.startswith("core_") for f in files[1:]):
        raise RuntimeError("Expected only the daemon and stock core modules")
    for f in files:
        if b"libasan.so" not in subprocess.check_output(["readelf", "-d", f]):
            raise RuntimeError(f"Missing ASan dependency in {f.name}")
    print("ASan-linked binaries", len(files), flush=True)
    with lab.Server() as server:
        server.client("Tester")
