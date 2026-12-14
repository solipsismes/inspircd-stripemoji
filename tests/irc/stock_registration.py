# SPDX-License-Identifier: GPL-2.0-only
"""Isolate registration under ASan preload, with no third-party module."""
import os
from pathlib import Path
from . import lab

if __name__ == "__main__":
    lab.MODULES = Path("/usr/lib/inspircd")
    os.environ["TEST_SANITIZERS"] = "address"
    with lab.Server(lab.BASE) as server:
        server.client("Tester")
