# SPDX-License-Identifier: GPL-2.0-only
"""Run explicitly inside the lab with python3 -m tests.irc.test_wire."""
import unittest

from .lab import BASE, Server, chat, check, contains, encoded, expect

ACTIVE = (*BASE, "stripemoji")
CAPS = "echo-message message-tags standard-replies"
ALIAS = '<alias text="HELP" replace="PRIVMSG #lab :executed" channelcommand="yes">'
FILTER = """
<filteropts engine="glob" notifyuser="yes">
<keyword pattern="*badword*" action="block" reason="joined word">
<keyword pattern="*original😀*" action="block" reason="original only">
"""


def pair(server, caps=CAPS):
    a = server.client("Alice", caps)
    b = server.client("Bob", "message-tags")
    for user in (a, b):
        expect(user.sync("JOIN #lab"), " JOIN ")
    a.sync()
    return a, b


def delivered(lines, target, body, command="PRIVMSG"):
    marker = b" " + encoded(command) + b" " + encoded(target) + b" :"
    found = [line.split(marker, 1)[1] for line in lines if marker in line]
    check(found == [encoded(body)], (target, body, lines[-5:]))


def module(user, action, name="stripemoji"):
    marker = b" 973 " if action == "UNLOAD" else b" 975 "
    user.send(action + "MODULE " + name)
    rows = user.until(marker)
    expect(rows, name)
    user.sync()


def blocked(a, b, text, reason=" 412 ", command="PRIVMSG", target="#lab"):
    rows = a.sync(encoded(f"{command} {target} :") + encoded(text))
    if reason:
        expect(rows, reason)
    else:
        check(not rows, rows)
    check(not chat(b.sync()), "blocked message delivered")
    check(not any(b" PRIVMSG " in line and b" FAIL " not in line for line in rows), rows)
    return rows


class Wire(unittest.TestCase):
    def test_baseline(self):
        with Server(BASE) as s:
            a, b = pair(s)
            for original in ("x😀", "😀", "https://example.test/😀", "\x01ACTION x😀\x01"):
                delivered(a.sync("PRIVMSG #lab :" + original), "#lab", original)
                delivered(b.sync(), "#lab", original)

    def test_payloads(self):
        with Server(ACTIVE) as s:
            a, b = pair(s)
            for command, text, expected in (
                ("PRIVMSG", "a😀 b🇫🇷👩🏽‍💻1️⃣", "a b"),
                ("NOTICE", "x😀  ", "x  "),
                ("PRIVMSG", "é愛あאب ©☺❤ :-)", "é愛あאب ©☺❤ :-)"),
                ("PRIVMSG", "https://example.org/普通话 😀", "https://example.org/普通话 "),
                ("PRIVMSG", "\x01aCtIoN  hi😀\x01", "\x01aCtIoN  hi\x01"),
                ("PRIVMSG", "\x01ACTION hi😀", "\x01ACTION hi"),
                ("PRIVMSG", "\x01VERSION 😀\x01", "\x01VERSION 😀\x01"),
                ("NOTICE", "\x01ACTION hi😀\x01", "\x01ACTION hi😀\x01"),
                ("PRIVMSG", "\x01ACTION a😀\x01tail", "\x01ACTION a😀\x01tail"),
                ("PRIVMSG", b"\xffx" + "😀".encode(), b"\xffx"),
                ("PRIVMSG", "  ", "  "),
            ):
                with self.subTest(text=text):
                    echo = a.sync(encoded(command + " #lab :") + encoded(text))
                    delivered(b.sync(), "#lab", expected, command)
                    delivered(echo, "#lab", expected, command)
            for text in ("😀", "  😀\u3000", "\x01ACTION 😀\x01"):
                blocked(a, b, text)
            for text in ("https://example.org/a😀b", "htt😀ps:example"):
                blocked(a, b, text, " FAIL PRIVMSG STRIPEMOJI_URL ")
            for text in ("❤\x02️", "1😀⃣", b"\xc3" + "😀".encode() + b"\xa9"):
                blocked(a, b, text, " FAIL PRIVMSG STRIPEMOJI_UNSAFE ")
            for text in ("😀", "http://a/😀", "❤\x02️"):
                blocked(a, b, text, None, "NOTICE")

    def test_targets(self):
        with Server((*ACTIVE, "botmode")) as s:
            a, b = pair(s, "")
            c = s.client("Carol")
            c.sync("JOIN #lab")
            b.sync()
            a.sync()
            blocked(a, b, "http://a/😀", " NOTICE Alice :*** PRIVMSG:")
            a.sync("PRIVMSG Bob,Carol :two😀")
            for dest in (b, c):
                delivered(dest.sync(), dest.name, "two")
            rows = a.sync("PRIVMSG Bob,Carol :😀")
            self.assertEqual(sum(b" 412 " in v for v in rows), 2)
            self.assertFalse(chat(b.sync()) + chat(c.sync()))
            delivered(a.sync("PRIVMSG Alice :self😀"), "Alice", "self")
            b.sync("AWAY :away😀")
            expect(a.sync("PRIVMSG Bob :hey😀"), " 301 ")
            delivered(b.sync(), "Bob", "hey")
            b.sync("PRIVMSG @#lab :ops😀")
            delivered(a.sync(), "@#lab", "ops")
            self.assertFalse(chat(c.sync()))
            expect(b.sync("MODE Bob +B"), "+B")
            b.sync("PRIVMSG #lab :bot😀")
            delivered(a.sync(), "#lab", "bot")
            a.oper()
            a.sync("PRIVMSG $* :mask😀")
            delivered(b.sync(), "$*", "mask")
            a.sync("PRIVMSG #lab :oper😀")
            delivered(b.sync(), "#lab", "oper")
            a.sync("TOPIC #lab :topic😀")
            expect(b.sync(), " TOPIC #lab :topic😀")

    def test_tags_and_history(self):
        with Server((*ACTIVE, "ircv3_servertime", "chanhistory")) as s:
            a, b = pair(s)
            expect(a.sync("MODE #lab +H 20:1h"), "+H")
            b.sync()
            a.sync("@+example.test/x=😀 PRIVMSG #lab :kept😀")
            lines = b.sync()
            expect(lines, "+example.test/x=😀")
            delivered(lines, "#lab", "kept")
            blocked(a, b, "😀")
            blocked(a, b, "https://a/😀", "STRIPEMOJI_URL")
            history = s.client("Late").sync("JOIN #lab")
            delivered(history, "#lab", "kept")

    def test_lifecycle_and_alias(self):
        with Server(BASE, extra=ALIAS) as s:
            a, b = pair(s)
            a.oper()
            for _ in range(3):
                module(a, "LOAD")
                a.sync("PRIVMSG #lab :loaded😀")
                delivered(b.sync(), "#lab", "loaded")
                module(a, "UNLOAD")
                a.sync("PRIVMSG #lab :raw😀")
                delivered(b.sync(), "#lab", "raw😀")
            module(a, "LOAD")
            module(a, "RELOAD")
            a.sync("PRIVMSG #lab :😀!help")
            delivered(b.sync(), "#lab", "!help")
            module(a, "LOAD", "alias")
            for text in ("😀!help", "!he😀lp", "!help arg😀"):
                blocked(a, b, text, "STRIPEMOJI_UNSAFE")
            a.sync("PRIVMSG #lab :!help")
            expect(b.sync(), "executed")
            s.configure(ALIAS + '<fantasy prefix="?"><module name="alias"><module name="stripemoji">')
            a.send("REHASH")
            expect(a.until(b"Successfully rehashed server"), " 382 ")
            a.sync()
            blocked(a, b, "😀?help", "STRIPEMOJI_UNSAFE")
            a.sync("PRIVMSG #lab :😀!help")
            delivered(b.sync(), "#lab", "!help")
            module(a, "UNLOAD", "alias")
            a.sync("PRIVMSG #lab :😀?help")
            delivered(b.sync(), "#lab", "?help")

    def test_utf8only(self):
        with Server((*ACTIVE, "ircv3_utf8only")) as s:
            a, b = pair(s)
            expect(a.sync(b"PRIVMSG Bob :\xff"), "INVALID_UTF8")
            self.assertFalse(chat(b.sync()))
            a.sync("PRIVMSG Bob :é😀")
            delivered(b.sync(), "Bob", "é")

    def test_length(self):
        for limit in (512, 2048):
            with Server(ACTIVE, limit=limit) as s:
                a, b = pair(s)
                header = b"PRIVMSG Bob :"
                for delta in (-1, 0, 1):
                    # Shrink enough to leave room for the outbound source prefix.
                    data = "😀".encode() * 20
                    count = limit - 2 - len(header) - len(data)
                    a.sync(header + data + b"x" * (count + delta))
                    delivered(b.sync(), "Bob", b"x" * (count + min(delta, 0)))

    def test_moderation(self):
        with Server((*BASE, "regex_glob", "filter"), extra=FILTER) as s:
            a, b = pair(s)
            blocked(a, b, "original😀", "original only")
            a.sync("PRIVMSG #lab :bad😀word")
            delivered(b.sync(), "#lab", "bad😀word")
        for order in (("stripemoji", "stripcolor", "regex_glob", "filter"),
                      ("regex_glob", "filter", "stripcolor", "stripemoji")):
            with Server((*BASE, *order), extra=FILTER) as s:
                a, b = pair(s)
                expect(a.sync("MODE #lab +S"), "+S")
                b.sync()
                blocked(a, b, "❤\x02️", "STRIPEMOJI_UNSAFE")
                a.sync("PRIVMSG #lab :\x02visible😀")
                delivered(b.sync(), "#lab", "visible")
                blocked(a, b, "bad😀word", "joined word")
                a.sync("PRIVMSG #lab :original😀")
                delivered(b.sync(), "#lab", "original")

    def test_stripcolor_alias(self):
        with Server((*ACTIVE, "stripcolor", "alias"), extra=ALIAS) as s:
            a, b = pair(s)
            expect(a.sync("MODE #lab +S"), "+S")
            b.sync()
            blocked(a, b, "\x02😀!help", "STRIPEMOJI_UNSAFE")
            blocked(a, b, "\x03" + "02!he😀lp", "STRIPEMOJI_UNSAFE")
            expect(a.sync("MODE #lab -S"), "-S")
            b.sync()
            a.sync("PRIVMSG #lab :\x02text😀")
            delivered(b.sync(), "#lab", "\x02text")

    def test_accounting(self):
        with Server((*ACTIVE, "callerid", "repeat", "messageflood")) as s:
            a, b = pair(s)
            expect(a.sync("MODE Alice +g"), "+g")
            expect(b.sync("PRIVMSG Alice :private😀"), " 716 ")
            self.assertFalse(any(b" PRIVMSG Alice " in v for v in a.sync()))
            expect(a.sync("MODE #lab +f 2:60"), "+f")
            b.sync()
            for _ in range(4):
                blocked(b, a, "😀")
            for body in ("first", "second", "third"):
                b.sync("PRIVMSG #lab :" + body + "😀")
                lines = chat(a.sync())
                if body == "first":
                    delivered(lines, "#lab", "first")
                if body == "third":
                    self.assertFalse(lines)
            expect(a.sync("MODE #lab -f"), "-f")
            expect(a.sync("MODE #lab +E ~2:60"), "+E")
            b.sync()
            for emoji in ("😀", "👍", "🎉"):
                b.sync("PRIVMSG #lab :same" + emoji)
                lines = chat(a.sync())
                if emoji == "😀":
                    delivered(lines, "#lab", "same")
                if emoji == "🎉":
                    self.assertFalse(lines)


if __name__ == "__main__":
    unittest.main(verbosity=2)
