# SPDX-License-Identifier: GPL-2.0-only
"""Isolated protocol tests for the pinned package. Generate secrets only in temporary files."""
from pathlib import Path
import hashlib
import itertools
import os
import secrets
import socket
import subprocess
import tempfile
import time

DAEMON = Path("/usr/bin/inspircd")
MODULES = Path(os.environ.get("TEST_MODULES", "/work/build/modules")).resolve()
DIGEST = "f5da9043281c04b7eed746712b8d5985f25bf5af38e182eb2f101fe219df4a79"
HOST = "127.0.0.1"
BASE = ("cap", "ircv3", "ircv3_echomessage", "ircv3_ctctags")
IDS = itertools.count()
LINK_KEY = secrets.token_hex(20)


def check(test, why):
    if not test:
        raise AssertionError(why)


def verify():
    check(os.geteuid() and set(os.listdir("/sys/class/net")) == {"lo"}, "requires unprivileged loopback isolation")
    check(hashlib.sha256(DAEMON.read_bytes()).hexdigest() == DIGEST, "daemon checksum")


def encoded(data):
    return data.encode() if isinstance(data, str) else data


def contains(lines, needle):
    return any(encoded(needle) in line for line in lines)


def expect(lines, needle):
    check(contains(lines, needle), (needle, lines[-6:]))


def chat(lines):
    return [line for line in lines if b" PRIVMSG " in line or b" NOTICE " in line]


class Client:
    def __init__(self, server, name, caps):
        self.server = server
        self.name = name
        self.socket = socket.create_connection((HOST, server.port), 5)
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.reader = self.socket.makefile("rb")
        if caps:
            self.send("CAP REQ :" + caps)
        self.send(f"NICK {name}\r\nUSER lab 0 * :Tester\r\nCAP END")
        rows = self.until(b" 001 ")
        if caps:
            expect(rows, " ACK ")
        self.sync()

    def send(self, line):
        self.socket.sendall(encoded(line) + b"\r\n")

    def until(self, marker):
        rows = []
        for _ in range(1024):
            line = self.reader.readline(16384)
            check(line, ("connection closed", rows[-4:]))
            rows.append(line.rstrip(b"\r\n"))
            if marker in line:
                return rows
        raise AssertionError("reply budget exceeded")

    def sync(self, line=None):
        token = f"barrier{next(IDS)}".encode()
        self.send((encoded(line) + b"\r\n" if line else b"") + b"PING :" + token)
        rows = self.until(token)
        expect(rows[-1:], " PONG ")
        return rows[:-1]

    def oper(self):
        rows = self.sync("OPER tester " + self.server.key)
        check(contains(rows, " 381 "), "synthetic OPER failed")

    def close(self):
        self.reader.close()
        self.socket.close()


class Server:
    def __init__(self, modules=(), index=1, linked=False, extra="", limit=512, service=False):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)
        self.key = secrets.token_hex(18)
        self.port = 16500 + index
        self.name = f"node{index}.test"
        self.clients = []
        self.config = self.path / "test.conf"
        self.settings = f"""
<server name="{self.name}" id="00{index}" network="Lab" description="Isolated test">
<admin name="Lab" email="test@example.invalid">
<path moduledir="{MODULES}" datadir="{self.path}" logdir="{self.path}" runtimedir="{self.path}">
<bind address="{HOST}" port="{self.port}" type="clients">
<connect allow="*" threshold="100000" localmax="50" globalmax="50" recvq="65536" sendq="1M">
<limits maxline="{limit}">
<class name="lab" commands="*" privs="*" usermodes="*" chanmodes="*">
<type name="Lab" classes="lab">
<oper name="tester" type="Lab" host="*@127.0.0.1" password="{self.key}">
"""
        if linked:
            other = 3 - index
            self.settings += f"""
<module name="spanningtree">
<bind address="{HOST}" port="{16600+index}" type="servers">
<link name="node{other}.test" ipaddr="{HOST}" port="{16600+other}" password="{LINK_KEY}">
"""
            if service:
                self.settings += f'<services server="node{other}.test">\n'
        self.settings += "".join(f'<module name="{m}">\n' for m in modules)
        self.configure(extra)
        self.log = (self.path / "startup").open("wb")

    def configure(self, extra):
        self.config.write_text(self.settings + extra + "\n")

    def client(self, name, caps=""):
        client = Client(self, name, caps)
        self.clients.append(client)
        return client

    def __enter__(self):
        verify()
        env = os.environ.copy()
        if "address" in os.environ.get("TEST_SANITIZERS", ""):
            env["LD_PRELOAD"] = subprocess.check_output(
                ["g++", "-print-file-name=libasan.so"], text=True).strip()
            env["ASAN_OPTIONS"] = "halt_on_error=1:detect_leaks=1"
        if os.environ.get("TEST_SANITIZERS"):
            env["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
        self.proc = subprocess.Popen([DAEMON, "--nofork", "--nopid", "--nolog", "--config", self.config],
                                     cwd=self.path, stdout=self.log, stderr=subprocess.STDOUT, env=env)
        for _ in range(200):
            if self.proc.poll() is not None:
                break
            try:
                with socket.create_connection((HOST, self.port), .1):
                    return self
            except OSError:
                time.sleep(.04)
        self.close()
        raise RuntimeError("startup failed")

    def close(self):
        for c in self.clients:
            c.close()
        running = self.proc.poll() is None
        if running:
            self.proc.terminate()
        try:
            rc = self.proc.wait(8)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            raise
        self.log.close()
        log = (self.path / "startup").read_text(errors="replace").replace(self.key, "***").replace(LINK_KEY, "***")
        self.tmp.cleanup()
        verify()
        # InspIRCd 4.12.1 src/server.cpp handles SIGTERM via Exit(EXIT_FAILURE).
        if "ERROR: AddressSanitizer" in log:
            raise AssertionError(log[log.index("ERROR: AddressSanitizer"):][:5500])
        check(running and rc == 1 and "Sanitizer" not in log and "runtime error:" not in log,
              (rc, log[-1400:]))

    def __exit__(self, *_):
        self.close()


if __name__ == "__main__":
    with Server(BASE) as s:
        a = s.client("Tester", "echo-message message-tags standard-replies")
        a.oper()
        print(a.sync("JOIN #lab"))
        print(a.sync("PRIVMSG #lab :Hello 😀"))
