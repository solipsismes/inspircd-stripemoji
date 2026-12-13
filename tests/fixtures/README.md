# Contract fixtures

Each case specifies input and exact output as JSON strings or hexadecimal bytes, or a denial category. The default is local ordinary channel PRIVMSG with no fantasy aliases. Sender, target and command fields override those defaults. A service-server target has service metadata. A nickname alone carries none. An alias field enables m_alias with that prefix. Cases marked review are proposed safety mitigations pending review. Use malformed bytes and line delimiters at engine level only.

For every denial require zero recipient deliveries, blocked echoes and history insertions. For PRIVMSG expect 412 on empty, STRIPEMOJI_URL on url and STRIPEMOJI_UNSAFE on unsafe, with the documented fallback for clients without standard replies. For NOTICE expect silence in every case. See [the decision table](../../docs/safety.md).

The cases() iterator in test_contract.py adds three fixed expectations for each of the 25 White_Space scalars independently of the generator. The current checks cover fixture integrity and the independent official corpus reader. Actual behavior remains untested until the engine and adapter exist.
