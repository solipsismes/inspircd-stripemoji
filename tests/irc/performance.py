# SPDX-License-Identifier: GPL-2.0-only
"""Bounded round trips on loopback. Run separately from all compiler and fuzz jobs."""
import csv
from pathlib import Path
import statistics
import sys
import time

from .lab import BASE, Server, chat, check, encoded, expect
from .test_wire import ACTIVE, delivered, pair
from .test_link import network_pair

CASES = {
    "ascii": ("x"*128, "x"*128),
    "multilingual": ("漢éאب"*12, "漢éאب"*12),
    "sparse": ("x"*120 + "😀", "x"*120),
    "dense": ("x" + "😀"*32, "x"),
    "format": ("x" + "\x02"*120 + "😀", "x" + "\x02"*120),
    "urls": ("😀 " + "https://a.org/path "*6, " " + "https://a.org/path "*6),
    "rejected": ("😀"*32, None),
    "multi": ("x"*120 + "😀", "x"*120),
    "linked": ("x"*120 + "😀", "x"*120),
}


def resources(servers):
    cpu = rss = 0
    for s in servers:
        proc = Path("/proc") / str(s.proc.pid)
        cpu += int((proc / "schedstat").read_text().split()[0])
        rss += int((proc / "status").read_text().split("VmRSS:")[1].split()[0])
    return cpu, rss


def measure(writer, servers, a, b, c, case, enabled):
    text, filtered = CASES[case]
    expected = filtered if enabled else text
    target = b.name + ("," + c.name if c else "")
    request = encoded("PRIVMSG " + target + " :" + text)

    def send():
        a.send(request)
        if expected is None:
            expect(a.until(b" 412 "), b" 412 ")
        else:
            for peer in ([b, c] if c else [b]):
                delivered(peer.until(b" PRIVMSG "), peer.name, expected)

    for _ in range(10):
        send()
    for repeat in range(3):
        data = []
        cpu, rss = resources(servers)
        for _ in range(100):
            start = time.perf_counter_ns()
            send()
            data.append(time.perf_counter_ns() - start)
        after, final = resources(servers)
        check(not chat(b.sync()), "unexpected delivery or duplicate")
        data.sort()
        writer.writerow([case, int(enabled), repeat+1, 100, round(statistics.median(data)/1000, 3),
                         data[94]/1000, data[98]/1000, round(1e11/sum(data), 2),
                         round((after-cpu)/1000, 2), max(rss, final)])
        time.sleep(.1)


def main():
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["case", "enabled", "run", "messages", "p50_us", "p95_us", "p99_us",
                     "commands_s", "server_cpu_us", "server_rss_KiB"])
    for enabled in (False, True):
        modules = ACTIVE if enabled else BASE
        with Server(modules) as s:
            a, b = pair(s, "")
            c = s.client("Carol")
            for case in CASES:
                if case != "linked":
                    measure(writer, [s], a, b, c if case == "multi" else None, case, enabled)
        with Server(modules, 1, True) as first, Server(modules, 2, True) as second:
            a, b = network_pair(first, second)
            measure(writer, [first, second], a, b, None, "linked", enabled)


if __name__ == "__main__":
    main()
