# inspircd-stripemoji

**Remove emoji from IRC chat while keeping the surrounding text intact.** This third-party InspIRCd module runs on the sending server. It works with ordinary IRC clients, bots and bridges, without channel modes or per-user settings.

**Release candidate under review.** The tested target is the upstream InspIRCd 4.12.1 package `4.12.1~deb13u1` for Debian 13 AMD64, module ABI 4012. Recognition uses pinned Unicode 18.0 data. Check the [compatibility matrix](docs/compatibility.md) before enabling it.

## What users see

| Sent | Delivered |
| --- | --- |
| `Hi 👋🏽Sam` | `Hi Sam` |
| `Hello 😀 world` | `Hello  world` (both spaces remain) |
| `שלום 🇮🇱中文` | `שלום 中文` |
| `© ❤ :-)` | Unchanged |
| `❤️` or `😀 😀` | Suppressed |
| `https://example.org/a😀b` | Rejected to preserve the destination |
| `https://example.org/ 😀` | `https://example.org/ ` (trailing space retained) |

The module handles ordinary PRIVMSG and NOTICE, plus PRIVMSG CTCP ACTION bodies such as `/me waves 👋`. It leaves other CTCP traffic, ambiguous frames, IRC commands, topics and metadata alone. Direct messages to users on recognized service servers pass through unchanged.

Flags, skin tones, keycaps and listed joined sequences are matched as units. Plain text symbols stay readable. An explicit emoji presentation can change the decision. Edits that could change a link, expose a hidden emoji or alter a potential fantasy command can block the whole message. See the [user guide](docs/user-guide.md) for replies and examples.

## Quick start

1. Confirm the exact package and review your moderation and echo settings. Follow the [isolated build and installation steps](INSTALL.md) to test and install `/usr/lib/inspircd/m_stripemoji.so`.
2. Add this line to the active configuration under `/etc/inspircd/`.

```xml
<module name="stripemoji">
```

3. As an authorized operator, use `/REHASH` and check `/MODULES`. Send `a😀b` to a second client and confirm it receives `ab`. Repeat on **every client ingress server** including servers accepting bridges. Remote messages are trusted.

Use the default 512-byte line limit. Later modules can change text or echo the original. Moderation after filtering sees the delivered wording and can miss patterns that depended on removed emoji.

## Performance and verification

In a shared Debian AMD64 lab, median client round trips with the module were 71 µs for ASCII and 209 µs for formatting-heavy traffic. The corresponding baselines were 73 and 72 µs. See [measurements and capacity limits](docs/performance.md) before sizing a server.

The [test suite](docs/testing.md) compares C++ output to an independent Python implementation, exercises the Unicode corpus and every scalar, and checks raw IRC traffic on one and two packaged servers. Engine testing includes fuzzing, allocation failures, mutations and sanitizers. A separate stock daemon issue prevents an end-to-end ASan pass.

## Documentation

- [Installation, upgrade and rollback](INSTALL.md) · [Troubleshooting](docs/troubleshooting.md) · [Compatibility](docs/compatibility.md)
- [Architecture](docs/architecture.md) · [Unicode policy and updates](docs/unicode.md) · [Safety contract](docs/safety.md)
- [Release procedure](docs/release.md) · [Change log](CHANGELOG.md) · [Reporting concerns](SECURITY.md)

Please [contribute](CONTRIBUTING.md) focused changes with regression cases. Original code is [GPL-2.0-only](LICENSE). Unicode data and derived tables carry the [Unicode License v3](LICENSES/Unicode-3.0.txt). Keep both notices with redistributions.
