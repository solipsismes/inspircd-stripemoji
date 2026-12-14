# SPDX-License-Identifier: GPL-2.0-only
"""Two isolated servers. Use ordered traffic across the link as a delivery barrier."""
import time
import unittest

from .lab import BASE, Server, chat, check, contains, expect
from .test_wire import ACTIVE, delivered, module


def wait_presence(client, name, present):
    for _ in range(100):
        rows = client.sync("ISON " + name)
        if any(b" 303 " in row and (name.encode() in row.split(b" :", 1)[-1]) == present
               for row in rows):
            return
        time.sleep(.05)
    raise AssertionError(("remote presence", name, present, rows[-5:]))


def connect(a, b):
    a.sync("CONNECT " + b.server.name)
    wait_presence(a, b.name, True)
    wait_presence(b, a.name, True)


def network_pair(first, second):
    a = first.client("Alice")
    b = second.client("Bob")
    a.oper()
    b.oper()
    connect(a, b)
    expect(a.sync("JOIN #lab"), " JOIN ")
    b.sync("JOIN #lab")
    for user, peer in ((a, b), (b, a)):
        for _ in range(60):
            if contains(user.sync("NAMES #lab"), peer.name):
                break
            time.sleep(.05)
        else:
            raise AssertionError("remote channel member missing")
    return a, b


def cross(sender, receiver, original, expected=None, channel=False, command="PRIVMSG"):
    target = "#lab" if channel else receiver.name
    reply = sender.sync(f"{command} {target} :{original}")
    sender.send(f"PRIVMSG {receiver.name} :end-of-case")
    rows = chat(receiver.until(b" :end-of-case"))[:-1]
    if expected is None:
        check(not rows, ("cross-link leak", rows))
        if command == "PRIVMSG":
            check(contains(reply, " 412 ") or contains(reply, "Message blocked"), reply)
        else:
            check(not reply, reply)
    else:
        delivered(rows, target, expected, command)
        check(len(rows) == 1, rows)


class Links(unittest.TestCase):
    def test_symmetric_and_asymmetric(self):
        with Server(ACTIVE, 1, True) as first, Server(ACTIVE, 2, True) as second:
            a, b = network_pair(first, second)
            for x, y in ((a, b), (b, a)):
                for channel in (False, True):
                    cross(x, y, "chat😀", "chat", channel)
                    cross(x, y, "notice😀", "notice", channel, "NOTICE")
                    cross(x, y, "\x01ACTION hi😀\x01", "\x01ACTION hi\x01", channel)
                    cross(x, y, "😀", channel=channel)
                    cross(x, y, "https://a/😀", channel=channel)
                    cross(x, y, "😀", channel=channel, command="NOTICE")
                module(x, "RELOAD")
                cross(x, y, "reload😀", "reload")
            module(b, "UNLOAD")
            cross(b, a, "asymmetric😀", "asymmetric😀")
            cross(b, a, "asymmetric😀", "asymmetric😀", True)
            cross(a, b, "filtered😀", "filtered")
            module(b, "LOAD")
            cross(b, a, "restored😀", "restored")
            a.sync("SQUIT node2.test :test split")
            wait_presence(a, b.name, False)
            wait_presence(b, a.name, False)
            connect(a, b)
            cross(a, b, "again😀", "again")
            cross(b, a, "again😀", "again", True)

    def test_service_metadata(self):
        with Server(ACTIVE, 1, True, service=True) as first, Server(ACTIVE, 2, True) as second:
            a, b = network_pair(first, second)
            cross(a, b, "direct😀", "direct😀")
            cross(a, b, "😀", "😀", command="NOTICE")
            cross(a, b, "channel😀", "channel", True)
            cross(b, a, "regular😀", "regular")


if __name__ == "__main__":
    unittest.main(verbosity=2)
