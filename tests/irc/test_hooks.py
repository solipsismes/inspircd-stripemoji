# SPDX-License-Identifier: GPL-2.0-only
"""Separate positive combinations, intentionally incompatible hooks and fault injections."""
import os
import unittest
from unittest.mock import patch

from . import lab
from .lab import BASE, Server, chat, expect
from .test_wire import ACTIVE, FILTER, blocked, delivered, module, pair


class Hooks(unittest.TestCase):
    def test_orders(self):
        plugins = ("stripcolor", "alias", "callerid", "repeat", "messageflood", "regex_glob",
                   "filter", "chanhistory", "ircv3_utf8only", "stripprobe")
        for order in ((*ACTIVE, *plugins), (*BASE, *plugins, "stripemoji")):
            with Server(order, extra=FILTER) as server:
                a, b = pair(server)
                a.oper()
                for reload in (False, True):
                    if reload:
                        module(a, "RELOAD")
                    rows = a.sync("PRIVMSG #lab :x😀")
                    trace = next(row for row in rows if b"PROBE " in row)
                    print(trace.split(b"PROBE ")[1].decode(), flush=True)
                    self.assertIn(b"PROBE 1 m_stripemoji.so ", trace)
                    delivered(b.sync(), "#lab", "x")
                    rows = blocked(a, b, "😀")
                    self.assertFalse(any(b"PROBE " in line for line in rows))

    def test_conflicting_hooks(self):
        for action in ("deny", "allow", "original", "mutate"):
            with Server((*ACTIVE, "stripprobe"), extra=f'<stripprobe action="{action}">') as server:
                a, b = pair(server)
                rows = a.sync("PRIVMSG #lab :a😀")
                incoming = b.sync()
                if action in ("deny", "allow"):
                    expect(rows, "PROBE 5 m_stripprobe.so ")
                if action == "deny":
                    self.assertFalse(chat(incoming))
                else:
                    # Characterize known unsupported orderings and mutations.
                    delivered(incoming, "#lab", "a" if action == "original" else "a😀")
                    delivered(rows, "#lab", "a😀")

    def test_silent_moderation(self):
        config = FILTER.replace('notifyuser="yes"', 'notifyuser="no"')
        with Server((*ACTIVE, "regex_glob", "filter"), extra=config) as server:
            a, b = pair(server)
            rows = a.sync("PRIVMSG #lab :bad😀word")
            self.assertFalse(chat(b.sync()))
            delivered(rows, "#lab", "bad😀word")


class Faults(unittest.TestCase):
    def setUp(self):
        context = patch.object(lab, "MODULES", lab.MODULES.parent / "faults")
        context.start()
        self.addCleanup(context.stop)

    def test_initialization(self):
        with patch.dict(os.environ, TEST_INIT="1"), Server(BASE) as server:
            a, b = pair(server)
            a.oper()
            expect(a.sync("LOADMODULE stripemoji"), " 974 ")
            a.sync("PRIVMSG #lab :baseline😀")
            delivered(b.sync(), "#lab", "baseline😀")

    def test_adapter_and_diagnostic(self):
        for key in ("TEST_EDIT", "TEST_REPORT"):
            with patch.dict(os.environ, {key: "1"}), Server(ACTIVE) as server:
                a, b = pair(server)
                for _ in range(3):
                    if key == "TEST_EDIT":
                        blocked(a, b, "partial😀", "STRIPEMOJI_UNSAFE")
                    else:
                        blocked(a, b, "😀", None)
                        blocked(a, b, "https://a/😀", None)
                        a.sync("PRIVMSG #lab :after😀")
                        delivered(b.sync(), "#lab", "after")
                    blocked(a, b, "😀", None, "NOTICE")


if __name__ == "__main__":
    unittest.main(verbosity=2)
