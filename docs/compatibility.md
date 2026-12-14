# Deployment boundaries

The tested server is the upstream Debian 13 AMD64 package `4.12.1~deb13u1` with ABI 4012. macOS and Linux ARM64 testing covers the standalone engine only. Other daemon revisions, architectures, vendor rebuilds and arbitrary combinations require fresh validation.

## Tested combinations

These observations come from [wire and link tests](milestone-5.md) and the [ordering rerun](milestone-5.1.md). Each row describes an individual configuration. Validate the full module set after changes.

| Module or setting | Observed behaviour and conditions |
| --- | --- |
| Local clients | Ordinary, operator and bot chat filtered, including self, multiple, status and permitted server-mask targets. Direct service-server recipients exempt. |
| `m_stripcolor` | With and without +S, projection conflicts denied before stripping. Later mode processing may remove retained controls. |
| `m_alias` | Dynamic loading, unloading and prefix rehash tested, including use alongside stripcolor. Potential command edits blocked. |
| `m_filter` with `m_regex_glob` | With notifyuser enabled, rules matched joined words in delivered text in both tested load orders. |
| `m_repeat`, `m_messageflood`, `m_callerid` | +E saw transformed messages, +f excluded earlier blank denials, +g still restricted access. |
| `m_chanhistory` and `m_ircv3_echomessage` | +H replay and sender echo reflected edited text. Adapter denials produced neither. |
| `m_ircv3_utf8only` | When enabled the serializer rejected invalid input. Without it unrelated malformed bytes survived. |
| `m_spanningtree` | Symmetric installation tested in both directions across a split, reconnection and reload. Install on every server accepting client traffic. |

## Unsupported expectations

The [adapter](../src/inspircd/m_stripemoji.cpp) requests FIRST on OnUserPreMessage and returns passthrough after success. Priority can change. A preceding ALLOW can skip filtering entirely. A later writer can reintroduce emoji. The API offers no final veto covering all sends, history, aliases and links. Module names and rehash notifications cannot establish safe order or behaviour for every target.

A rule matching `a😀b` may miss `ab` after filtering. Conversely a moderator running before deletion may miss `ab`. Use rules intended for delivered text. Do not rely on simultaneous moderation of both versions. Later original-echo requests, including tested silent filter denial with notifyuser disabled, can expose the original to the sender. Exclude such policies where suppression matters. Count rejected attempts separately if required.

A receiving server never repairs a missing ingress installation. Asymmetric deployment, earlier ALLOW, later mutation and original echoes were **negative controls**. Their reproduction is evidence of limitations. Test with actual clients after load-order or configuration changes.

Keep the [line-size recommendation](performance.md). An independent stock daemon sanitizer finding remains unresolved. End-to-end ASan validation is incomplete.
