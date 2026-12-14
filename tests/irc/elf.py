# SPDX-License-Identifier: GPL-2.0-only
"""Inspect exports without executing the module or resolving daemon symbols."""
from pathlib import Path
import re
import struct
import subprocess
import sys

module = Path(sys.argv[1])
blob = module.read_bytes()


def require(ok, detail):
    if not ok:
        raise SystemExit("ELF mismatch: " + detail)


def readelf(*options):
    return subprocess.check_output(["readelf", "-W", *options, module], text=True)


require(blob[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<HH", blob, 16) == (3, 62),
        "expected little-endian ELF64 x86-64 shared object")
segments = readelf("-l")
dynamic = readelf("-d")
symbols = readelf("--dyn-syms")
require("GNU_RELRO" in segments and "BIND_NOW" in dynamic, "RELRO or immediate binding")
require(re.search(r"GNU_STACK.* RW ", segments), "executable stack")
require(not re.search("RPATH|RUNPATH|TEXTREL", dynamic), "dynamic paths or text relocation")
needed = re.findall(r"NEEDED.*?\[(.*?)\]", dynamic)
require(set(needed) <= {"libstdc++.so.6", "libgcc_s.so.1", "libc.so.6", "libm.so.6"}
        and "libstdc++.so.6" in needed, repr(needed))
require("__cxx11" in symbols, "missing C++11 ABI references")


def export(name, kind):
    for line in symbols.splitlines():
        fields = line.split()
        if len(fields) == 8 and fields[-1] == "inspircd_module_" + name:
            require(fields[3:6] == [kind, "GLOBAL", "DEFAULT"] and fields[6] != "UND", name)
            addr, size = int(fields[1], 16), int(fields[2])
            for segment in segments.splitlines():
                parts = segment.split()
                if parts and parts[0] == "LOAD":
                    delta = addr - int(parts[2], 16)
                    if 0 <= delta and delta + size <= int(parts[4], 16):
                        start = int(parts[1], 16) + delta
                        return blob[start:start+size]
    raise SystemExit("Missing export " + name)


require(export("init", "FUNC"), "init")
require(export("abi", "OBJECT") == struct.pack("<Q", 4012), "ABI 4012")
require(export("version", "OBJECT") == b"InspIRCd-4.12.1-deb1\x00", "distribution string")
print("ELF64 AMD64 ABI 4012 InspIRCd-4.12.1-deb1", needed)
print(readelf("-V", "-n").split("Version needs section")[-1])
