# m_stripemoji architecture proposal

**Review draft · 13 December 2026 · InspIRCd 4.12.1 · Debian 13 amd64**

This is a design for approval. Only research and static inspection have been performed. There is no filter, generated table, build, load test, benchmark or deployment yet. Sections labelled **Verified** describe the inspected artifacts. All proposed behavior, paths, build steps and acceptance criteria remain untested.

## 1. Recommendation and scope

Build a standalone C++17 filter from pinned Unicode Emoji 18.0 data and call it from one InspIRCd pre-message hook. Delete complete emoji spans from the original bytes, preserving all other bytes. Use the same policy for all local users and channels, including operators and bots, without modes or per-client negotiation. Enable it with one line in the isolated test configuration.

```xml
<module name="stripemoji">
```

The proposed boundary is **client-originated chat at the sending server**. Cover ordinary PRIVMSG and NOTICE, plus the body of CTCP ACTION in PRIVMSG. Include user, channel, status-prefixed channel and authorized server-mask messages. Exempt direct messages to recognized services by default because their text can contain commands or passwords. This scope decision needs approval. A remote user as the *recipient* is in scope. A remote user as the *sender* is outside this server's enforcement boundary.

Leave commands, targets, nicknames, tags, metadata, SQUERY, TAGMSG, topics, reasons for PART, QUIT and KICK, non-ACTION CTCP and server-generated traffic alone. Never inspect raw IRC lines to find chat. No core changes, outbound serializer interception or client software are required.

## 2. Source audit

**Verified.** Inspected the [v4.12.1 tree](https://github.com/inspircd/inspircd/tree/v4.12.1) at [4785cd00553ac81cfbef7f0278803ebec42225f3](https://github.com/inspircd/inspircd/commit/4785cd00553ac81cfbef7f0278803ebec42225f3), including the following paths.

| Source | Finding and consequence |
| --- | --- |
| [m_stripcolor.cpp](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_stripcolor.cpp) | Checks locality, user/channel modes, exemptions and an acting extban, skips server masks, mutates the current text and passes through. It separately handles PART. Reuse the pre-message pattern only. |
| [message.h](https://github.com/inspircd/inspircd/blob/v4.12.1/include/message.h#L24-L90) and [modules.h](https://github.com/inspircd/inspircd/blob/v4.12.1/include/modules.h#L477-L533) | The hook receives a source, mutable target and mutable details. The current text and type are writable. Original text and inbound tags are const. The later message and post-message hooks see const details. |
| [core_message.cpp](https://github.com/inspircd/inspircd/blob/v4.12.1/src/coremods/core_message.cpp#L105-L335) | PRIVMSG and NOTICE share a handler. LoopCall splits targets. The core checks initially empty input, resolves the target and creates details per target. It checks mass-message privilege for a server mask. SQUERY has a separate handler. |
| [Dispatch macro](https://github.com/inspircd/inspircd/blob/v4.12.1/include/modules.h#L1228-L1255) and [priority manager](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules.cpp#L274-L420) | Handlers run in reverse list order. The first result other than PASSTHRU stops traversal, including ALLOW. FIRST and LAST are placement requests. Relative constraints and other requests can affect the final order. Priorities are revisited on load. |
| [Core pre-events](https://github.com/inspircd/inspircd/blob/v4.12.1/src/coremods/core_message.cpp#L105-L139) and [numerics](https://github.com/inspircd/inspircd/blob/v4.12.1/include/numeric.h) | DENY fires OnUserMessageBlocked and stops delivery. Otherwise an empty text triggers ERR_NOTEXTTOSEND (412) for either type, without that blocked event. Nonempty text proceeds to OnUserMessage, delivery, idle handling and OnUserPostMessage. |
| [Spanningtree](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_spanningtree/main.cpp#L412-L455) | OnUserPostMessage forwards current text and outgoing tags for local sources. Remote routing follows a different path. Rewriting at a receiving server cannot guarantee consistent downstream copies. |
| [Echo](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_ircv3_echomessage.cpp#L71-L159), [history](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_chanhistory.cpp#L245-L269) and [aliases](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_alias.cpp#L193-L260) | Echo normally uses current text but can use original text, including for a blocked message. Channel history consumes post-event text. A fantasy alias can interpret a rewritten channel PRIVMSG as a command. |
| [Limits](https://github.com/inspircd/inspircd/blob/v4.12.1/src/configreader.cpp#L45-L58), [RFC serializer](https://github.com/inspircd/inspircd/blob/v4.12.1/src/coremods/core_serialize_rfc.cpp) and [UTF8ONLY](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_ircv3_utf8only.cpp) | Default MaxLine is 512 bytes including CRLF. Tags have a separate allowance. The available body depends on framing. RFC parsing can cut bytes. The UTF-8 serializer rejects invalid input and adjusts truncation. Raw input can be logged before the hook. |

The core also enforces channel restrictions such as +n and +m in its own pre-message hook. The stock [repeat](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_repeat.cpp#L518-L521), [messageflood](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_messageflood.cpp#L386) and [callerid](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_callerid.cpp#L472) modules request LAST on this event. [Botmode](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_botmode.cpp#L107-L120) can change PRIVMSG to NOTICE and illustrates the services-server check.

## 3. Integration contract

**Proposed.** A third-party Module with VF_NONE and MODULE_INIT overrides OnUserPreMessage and Prioritize. Request PRIORITY_FIRST only for I_OnUserPreMessage so later content checks normally see the text recipients will see. A later filter can then catch words joined by deletion. This ordering also puts filtering cost ahead of some access checks and may change which error the sender receives. Check actual behavior with the target module set in isolation.

1. Require IS_LOCAL(source) and an eligible type and target. For a user target, check its server's IsService() before touching the payload. Never guess from a nickname.
2. Classify **current** details.text. Do not recover text from original_text, which would undo previous module edits. Use byte offsets for any subrange. No views survive a string mutation.
3. On unchanged input, return MOD_RES_PASSTHRU without assigning. On a nonempty edit, publish the complete replacement once and return PASSTHRU. Preserve type, status, target, tags, exemptions, echo and idle policy. Never return ALLOW.
4. If the selected body becomes zero bytes, deny immediately. Send the core's 412 “No text to send” once per rejected PRIVMSG target. Silently deny NOTICE, consistent with [RFC 2812 §3.3.2](https://www.rfc-editor.org/rfc/rfc2812.html#section-3.3.2). Set details.echo false on this denial to suppress stock blocked echoes. This deliberately uses the blocked-event path and avoids exposing an empty string to subsequent pre-hooks or letting them refill it. The original, already-empty IRC parameter remains the core's responsibility.
5. Never trim, collapse whitespace, normalize Unicode or remove IRC formatting. A surviving space is text. A message containing only formatting bytes can therefore look empty. A byte-empty ACTION body produced by filtering suppresses the entire frame.

**Network assumption.** For network-wide coverage every client ingress server must run the same policy and data. A single installation cannot enforce remote ingress, direct server writes, history recorded earlier or local client-side echoes. A preceding ALLOW can skip the hook. Later mutators can add emoji or join separated pieces, and other modules may force original echoes. Verify combinations instead of promising unconditional final-wire filtering.

### CTCP decision table

**Verified.** [MessageDetailsImpl](https://github.com/inspircd/inspircd/blob/v4.12.1/src/coremods/core_message.cpp#L30-L96) recognizes a leading SOH (byte 01 hex) with a suitable second byte. Its parser tolerates a missing closing SOH and skips spaces when extracting the body. The [CTCP specification](https://modern.ircdocs.horse/ctcp#message-syntax) recommends accepting that missing terminator. [ACTION](https://modern.ircdocs.horse/ctcp#action) is user-visible PRIVMSG formatting.

**Proposed.** Use the core's CTCP classification as a hint and validate the shape directly. Do not reconstruct a frame from the helper's trimmed views.

| Input | Action |
| --- | --- |
| No SOH | Filter the entire ordinary PRIVMSG or NOTICE body. |
| PRIVMSG beginning SOH, ASCII case-insensitive ACTION, one or more ASCII spaces, payload, optional final SOH, no interior SOH | Keep the exact command spelling, the whole initial space run and original terminator state. Filter only after that run and before the terminator. If a nonempty payload disappears, deny. Preserve trailing spaces that survive. |
| ACTION without a payload, including separator-only input | Already empty before filtering. Leave it unchanged. |
| CTCP NOTICE, including ACTION, or a different command such as DCC, PING or VERSION | Preserve all bytes. A NOTICE can be a protocol reply. |
| Embedded SOH, multiple frames, malformed or ambiguous framing outside the accepted ACTION shape | Preserve the whole message. This conservative exception can carry visible emoji. It avoids changing protocol arguments or exposing a new leading CTCP command by deletion. |

## 4. Unicode baseline, provenance and licensing

**Verified.** As of this review the latest stable data are Unicode **18.0.0** and Emoji **18.0**. The [latest UCD readme](https://www.unicode.org/Public/UCD/latest/ucd/ReadMe.txt), [versioned UCD readme](https://www.unicode.org/Public/18.0.0/ucd/ReadMe.txt) and [Emoji release readme](https://www.unicode.org/Public/18.0.0/emoji/ReadMe.txt) identify final files. Use the approved [UTS #51 revision 31](https://www.unicode.org/reports/tr51/tr51-31.html) for definitions. The versioned data readmes resolve a draft banner observed on the general version overview. Do not generate from a moving latest URL.

SHA-256 values below are from the downloaded raw files, before line-ending conversion.

| Input | SHA-256 | Use |
| --- | --- | --- |
| [emoji-data.txt](https://www.unicode.org/Public/18.0.0/ucd/emoji/emoji-data.txt) | `80d00f8e616a0ef27fd6b8de3b758c06383b5d917e2977709578e68baf733bf1` | Scalar properties |
| [emoji-variation-sequences.txt](https://www.unicode.org/Public/18.0.0/ucd/emoji/emoji-variation-sequences.txt) | `ff1707564aa1f1b2fcf4ec92d609d4cb26940bc0d4dcf07f5328ad6879e84da3` | Valid text and emoji variations |
| [emoji-sequences.txt](https://www.unicode.org/Public/18.0.0/emoji/emoji-sequences.txt) | `1823dce71f3dd9cb0ad1976797baee4ffbdc1909756f43af8ce4c57f732843a4` | Basic, keycap, flag, tag and modifier sets |
| [emoji-zwj-sequences.txt](https://www.unicode.org/Public/18.0.0/emoji/emoji-zwj-sequences.txt) | `f61b5213bdf85a57741a9f903cb38d0f39a3d13be6ff4aca3b39857e859a9191` | Recommended ZWJ sequences |
| [emoji-test.txt](https://www.unicode.org/Public/18.0.0/emoji/emoji-test.txt) | `8f3735cda1f92a779d78af67cf86066bb1f07143dc22f2ac29394d9bc57ab21a` | Qualification variants and corpus |
| [Unicode License v3](https://www.unicode.org/license.txt) | `e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96` | Notice snapshot, copyright 1991–2026 Unicode, Inc. |

**Proposed distribution.** License original code and tools under GPL-2.0-only, matching the [daemon license](https://github.com/inspircd/inspircd/blob/v4.12.1/docs/LICENSE.txt). Include its full text and offer corresponding source, generator, inputs and build instructions with binaries. Retain all upstream notices. The [Unicode terms](https://www.unicode.org/copyright.html) and [Unicode-3.0 license](https://www.unicode.org/license.txt) allow modification and redistribution with the copyright and permission notice in the copies or accompanying documentation. Keep the full separate notice with data, generated source, standalone distribution and binary documentation. Record derivation and changes. Do not imply Unicode endorsement or redistribute charts or artwork.

## 5. Filtering semantics for approval

**Verified corpus.** Counting the 5,244 records in emoji-test.txt gives the following acceptance matrix. The longest observed record is 10 scalars and 35 UTF-8 bytes. These are input measurements, not hard-coded future limits. RGI means recommended for general interchange.

| Qualification | Rows | Proposed result for each row in isolation |
| --- | ---: | --- |
| Fully qualified | 3,963 | Remove all, including 1,193 singletons. |
| Component | 9 | Remove the five standalone skin tones and four standalone hair components. |
| Minimally qualified | 1,029 | Remove the listed sequences with omitted selectors. |
| Unqualified, multiple scalars | 36 | Remove the listed keycaps and ZWJ variants. |
| Unqualified, one scalar | 207 | Preserve text-default symbols such as ©, ☺ and ❤. |

The RGI set is the union of the first two rows. A generator should independently reconcile those 3,972 entries with the expanded sequence files. The policy predicts 5,037 removed and 207 preserved rows. These counts are expectations for tests.

Under [UTS #51 ED-17a through ED-19](https://www.unicode.org/reports/tr51/tr51-31.html#def_qualified_emoji_character), a qualified character has default emoji presentation, is the base of an emoji presentation sequence, or is the first character of an emoji modifier sequence. Fully qualified forms qualify every emoji character. Minimally qualified forms qualify the first but omit some later qualification. Unqualified forms lack qualification on the first character. Matching the listed multi-scalar variants avoids guessing from every possible omission of VS16.

**Proposed precedence.** Match from left to right at scalar boundaries. Protect valid text variations before deciding on a shorter emoji prefix. Then take the longest eligible complete match. Apply the following rules to original input.

| Category | Decision |
| --- | --- |
| Emoji | Candidate property only. Preserve plain digits, #, *, ©, ™, arrows and other text-default characters in isolation. Preserve ASCII emoticons such as `:-)` and `;)`. |
| Emoji_Presentation | Remove default-emoji singletons, including the nine components above. Handle regional indicators separately. |
| VS15 (U+FE0E) | Preserve each registered text-style pair as a unit, including a default-emoji base such as U+231A. The protected base cannot be consumed as the final element of a longer match. Split a broken ZWJ chain around it. Unregistered VS15 cannot turn arbitrary emoji into protected text. |
| VS16 (U+FE0F) | Remove a registered emoji-style pair, even `0031 FE0F`, `0023 FE0F` or `002A FE0F`. Those are explicit requests for emoji. Prefer a longer keycap or ZWJ match. Preserve selectors attached to unrelated retained text. |
| Emoji_Modifier_Base and Emoji_Modifier | A base alone follows its presentation. Remove a base plus a tone, including a text-default base. Accept the legacy extra VS16 immediately before a tone per UTS #51 §2.4, including inside chains. A tone by itself never consumes an unrelated preceding character. |
| Regional indicators | Consume adjacent indicators in pairs from the left, including unsupported pairs as a policy extension. Remove an odd final indicator as a default-emoji component. Only the 259 listed pairs are valid flags. Never match ordinary country letters. |
| Keycaps | Remove digit, # or * followed by optional VS16 and U+20E3. Keep the base alone and unrelated combining marks. |
| Tags | Match all three RGI subdivision flags including CANCEL TAG. For other or truncated forms consume an attached run of U+E0020–U+E007E plus optional U+E007F only after a removed emoji base. Preserve independent tag text. |
| ZWJ and Extended_Pictographic | Remove listed chains as single matches. Extended_Pictographic includes symbols and reserved scalars, so it cannot authorize deletion. For unlisted chains remove independently eligible emoji and their connecting joiners. Keep text-default elements without independent emoji evidence. |

**Incomplete input and attachment.** A trie prefix alone never authorizes deletion. Fall back to the deepest eligible terminal or retain one scalar. Extend a removed span through immediately trailing, otherwise stranded VS15/VS16, tag scalars as defined above, and a keycap mark attached to a removed keycap base. Consume U+200D runs inside a match, between removed elements or dangling against a removed element at a body edge or ASCII whitespace boundary. For an ambiguous joiner next to surviving non-space text, favor that text. In particular retain the joiner in an Indic consonant sequence and preserve Arabic joining controls. Never globally strip U+200D, U+200C, combining marks, ideographic variation selectors or invisible characters. Pre-existing unrelated controls stay untouched. Mixed-script boundaries need explicit fixtures because intent cannot be inferred from adjacency alone.

**Malformed UTF-8.** Decode strictly, rejecting overlong forms, surrogate encodings, out-of-range values, bad continuation bytes and truncation. For each decoding failure retain one original byte as an opaque barrier and advance. Never read beyond the body or match across a barrier. Remove valid matches elsewhere. No replacement characters or locale conversion. This preserves even malformed input byte for byte when unaffected.

**A subtle idempotence case.** Removing 😀 from `1 + 😀 + U+20E3` could create a keycap from a retained digit. Likewise removing emoji between invalid byte fragments can create a valid scalar. For changed nonempty results, run one read-only verification scan. If it finds a new removable match or fewer opaque bytes, report an ambiguous edit and withhold that target instead of silently consuming additional text or allowing a second pass to change it. With one-byte recovery, retained valid scalars stay intact and only recombined invalid fragments can lower this count. Use the same denial path as above, with no misleading 412 for a nonempty result. This exceptional loss of delivery needs approval. Never rescan to a fixed point.

**URLs and ordinary text.** Apply the same rules inside literal URLs. No URL detection, percent decoding, punycode conversion, link expansion or exception based on a client renderer. ASCII URLs and percent-encoded emoji survive exactly. A literal emoji can change a destination, including a hostname. Never claim the resulting link is equivalent or safe.

| Input | Expected body or result |
| --- | --- |
| `café 😀 שלום مرحبا 中文 日本語` | `café  שלום مرحبا 中文 日本語` with both spaces |
| `© ©️ ❤ ❤️ 1 1️⃣` | `©  ❤  1 ` including the last space |
| `A👩🏽‍💻🇫🇷B` | `AB` |
| `https://example.org/a😀b?q=%F0%9F%98%80` | `https://example.org/ab?q=%F0%9F%98%80` |
| `SOH ACTION waves👋 SOH` (spaces around SOH are diagram separators) | Same frame with payload `waves` |
| `😀` or ACTION with only `😀` as payload | Suppressed |
| `😀 😀` | One ASCII space |

## 6. Engine and table design

**Proposed interface.** The engine accepts a length-delimited byte view and returns unchanged, changed, empty or ambiguous, with an owned replacement only when needed. It has no IRC types, global mutable state, network access, locale dependency or logging. The adapter owns framing and policy on delivery. The engine is independently testable on macOS and Linux.

| Candidate | Trade-off |
| --- | --- |
| Broad ranges, property-only deletion or a regex over emoji blocks | Cannot express text intent and shared prefixes precisely. Reject. |
| Sorted packed sequence list with first-scalar index | Simple independent reference matcher. Comparing shared prefixes repeatedly is less attractive on the message path. |
| Dense direct transitions or a pointer trie | Fast lookup at the cost of sparse storage or many relocations, allocations and poor locality. |
| Minimized automaton or double-array trie | May save space. Construction, review and upgrade diffs are harder. Revisit only after measuring. |
| **Flat scalar trie plus sorted intervals** | Shared prefixes, deterministic layout, no runtime construction. Choose this for the first implementation. |

Store immutable nodes with terminal flags and edge offsets/counts, and sorted edges with a scalar and child index. Use binary search for sparse transitions and disjoint intervals for properties. Store text-variation protection separately. Derive and check integer widths, counts, maximum depth and maximum encoded length during generation. Never assume a 16-bit index fits.

1. Return immediately for a wholly ASCII body. In mixed input check ASCII keycap starters before skipping ASCII. UTF-8 decoding is local and bounds checked.
2. Walk the trie using bounded lookahead, remembering the deepest eligible terminal. Reject paths through protected text pairs. Treat the single optional legacy VS16 before a modifier as a bounded input variation. Count extra input in the generated lookahead bound. Never drop a failed lookahead.
3. Resolve adjacent controls in a forward scan, delaying ambiguous joiner runs by offset. Consume each unbounded malformed suffix once. Retain original byte slices. Allocate output lazily on the first deletion and reserve at most the body length. Verify once before publishing. Do not repeatedly erase from the middle.
4. For n bytes, maximum effective depth L and maximum search fan-out D, trie work is O(n L log(D+1)) plus fixed-table property searches and linear copying. L and D are constants for a pinned release. Extra output storage is O(n), scratch O(L), with no recursion, per-client cache or work proportional to channel membership. Multi-target commands multiply work by the number of resolved targets.

Use the C++17 standard library at runtime. A small strict decoder needs exhaustive review and differential tests. Compare against an independent decoder in tests. InspIRCd vendors utfcpp, but relying on daemon-private headers would couple standalone tests to its tree. Python 3 standard library suffices for offline generation and external test drivers. No runtime Unicode database, ICU, regex engine or Python interpreter is needed by the module.

### Reproducible generation

After approval, vendor the five files and the license snapshot with raw-byte Git attributes. Store release IDs, canonical URLs, hashes and generator format revision in a manifest. Separate an explicit download/update operation from offline generation.

Verify all hashes and headers before parsing. Expand documented ranges, validate scalars, reject unknown record types and conflicting duplicates, reconcile RGI data and qualification counts, then add the policy variants. Sort by numeric scalar sequence, number nodes in a specified traversal order and emit stable UTF-8 source with LF endings and no time, host or path metadata. Include the input hashes, policy revision, notice and bounds. Generate twice in clean directories, compare bytes and fail CI on drift from committed tables. Review counts, changed classifications and regression results on every Unicode upgrade.

## 7. Repository and contribution plan

**Proposed paths after approval**

| Path | Responsibility |
| --- | --- |
| `src/engine/filter.{h,cpp}` | Standalone decoder and filtering policy |
| `src/inspircd/m_stripemoji.cpp` | Hook, framing, scope, delivery and diagnostics |
| `generated/emoji_tables.h` | Reviewed, reproducible constants |
| `data/unicode/18.0.0/` | Versioned inputs, manifest and upstream notice |
| `tools/` | Verification, generation and packaging |
| `tests/{unit,regression,corpus,property,fuzz,integration}/` | Fixtures, seeds, oracle and isolated protocol tests |
| `bench/` and `ci/` | Benchmarks, pinned build environment and automation |
| `README.md`, `docs/`, `LICENSE`, `LICENSES/` | Public usage, policy, build and test procedures, GPL and data notices |

**Verified constraint.** [InspIRCd's dependency scanner](https://github.com/inspircd/inspircd/blob/v4.12.1/make/calcdep.pl#L91-L118) supports a module directory. The [contrib index generator](https://github.com/inspircd/inspircd-contrib/blob/6a54b147296ef2d347725250f6ff429ae2b48c8b/regen-modules) indexes individual branch-level .cpp files. Follow the [contrib guidance](https://github.com/inspircd/inspircd-contrib#development) and [v4 censor example](https://github.com/inspircd/inspircd-contrib/blob/master/4/m_censor.cpp) for author, description and core dependency metadata.

Keep the canonical sources separate. For a future contrib submission, generate a self-contained `4/m_stripemoji.cpp` from the reviewed inputs, including provenance and notices. Test both representations for equivalence. Discuss generated file size and maintenance with maintainers before submission. Acceptance is unknown.

## 8. Debian build and ABI

**Verified artifacts.** The [official Debian guide](https://docs.inspircd.org/4/installation/debian/) identifies the [upstream release](https://github.com/inspircd/inspircd/releases/tag/v4.12.1). I inspected the archive and ELF files without executing them.

| Artifact | Evidence |
| --- | --- |
| [inspircd_4.12.1.deb13u1_amd64.deb](https://github.com/inspircd/inspircd/releases/download/v4.12.1/inspircd_4.12.1.deb13u1_amd64.deb) | Control version `4.12.1~deb13u1`, architecture amd64. SHA-256 `ab4e5d3a0784ea5952d6ce1cb05d3f612f7d896702cae4ebfa7ff647910815ed` matched the [release API digest](https://api.github.com/repos/inspircd/inspircd/releases/tags/v4.12.1). |
| [Tagged source archive](https://codeload.github.com/inspircd/inspircd/tar.gz/refs/tags/v4.12.1) | Observed SHA-256 `d88d16014349c572776d5dc0a55e4b28e61caba857b5fbee47c3a49ca1591fef`. Record the commit too, since archives can be repacked. |
| Package contents | x86-64 ELF `/usr/bin/inspircd`, `/usr/lib/inspircd/m_stripcolor.so`, `/etc/inspircd/`, `/lib/systemd/system/inspircd.service` running as irc. No development headers, modulemanager or module SDK in this package. The shipped AppArmor profile permits mapping `/usr/lib/inspircd/m_*.so`. Actual host policy is unknown. |
| Stock module | Dynamic symbols include `inspircd_module_init`, `inspircd_module_version`, `inspircd_module_abi`. The latter two contain `InspIRCd-4.12.1-deb1` and little-endian 0x0FAC (4012). The binary references the libstdc++ C++11 string ABI. |

[MODULE_INIT](https://github.com/inspircd/inspircd/blob/v4.12.1/include/moduledefs.h#L24-L47) supplies those exports. The [loader](https://github.com/inspircd/inspircd/blob/v4.12.1/src/dynamic.cpp#L32-L102) uses immediate local dynamic loading, requires the ABI symbol to equal 4012 and requires the init function. The version string helps diagnose a mismatch. Matching the number alone cannot prove C++ layout or symbol compatibility. [ExpandModName](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules.cpp#L695-L706) maps stripemoji to m_stripemoji.so.

**Proposed procedure, not run.**

1. Use a disposable Debian 13 linux/amd64 VM or container on an x86-64 runner for release validation. Pin the image digest, package repository snapshot, compiler, libstdc++, Perl and build dependencies. Verify architecture inside the guest. Apple Silicon is suitable for native engine work and emulated preliminary checks. Produce final evidence on native amd64.
2. Verify the archive and package pins above. Install the exact upstream .deb with its dependencies in a clean runtime guest with automatic service startup inhibited. Record the installed package revision and executable digest. The extracted daemon SHA-256 was `f5da9043281c04b7eed746712b8d5985f25bf5af38e182eb2f101fe219df4a79`.
3. In a separate build tree, use pristine v4.12.1 sources. Stage the adapter, engine and generated header together under `src/modules/m_stripemoji/` with relative includes resolved. Leave all upstream source files untouched. Derive dependencies and hardening from the [Debian 13 profile](https://github.com/inspircd/package-builder/blob/ef28ca375cf1c6e54074e7627bcadea272d62ed9/deb/platforms/debian-13.sh) and [packaging rules](https://github.com/inspircd/package-builder/blob/ef28ca375cf1c6e54074e7627bcadea272d62ed9/deb/files/rules.in). Use build-essential, Perl, debhelper, libpsl-dev, pkg-config and the profile dependencies of enabled extras. Ensure the irc account exists. Derive enabled extras from the actual package inventory, since the builder defaults may differ.
4. Mirror the package's separate enable-extras step followed by `./configure --development --disable-auto-extras --distribution-label deb1 --gid irc --system --uid irc`. Check the generated include/config.h and build flags. Use Debian hardening=+all with dpkg-buildflags and the normal release level. The [make template](https://github.com/inspircd/inspircd/blob/v4.12.1/make/template/main.mk#L42-L54) supplies C++17, PIC, hidden visibility, vendor includes, FMT_SHARED and release-mode no-RTTI. Avoid debug STL, alternate C++ ABI settings and host-specific CPU flags.
5. The [target rule](https://github.com/inspircd/inspircd/blob/v4.12.1/make/template/main.mk#L196-L214) and [directory rule](https://github.com/inspircd/inspircd/blob/v4.12.1/make/calcdep.pl#L194-L221) support the proposed command `INSPIRCD_DISABLE_RPATH=1 make INSPIRCD_TARGET=m_stripemoji target`. Collect only `build/<compiler>-<version>/modules/m_stripemoji.so`. Do not run a full make install. Capture build commands, generated config, dependency versions and artifact hashes.
6. Inspect ELF class, architecture, exports and values, NEEDED entries, symbol versions and runtime paths with readelf and objdump. Expect daemon-provided imports. Standalone linking cannot prove they resolve. Load the module in the clean runtime guest under `/usr/lib/inspircd/` with a synthetic loopback-only configuration and the package daemon running unprivileged. Confirm the module list, behavior, reload and unchanged executable hash. Preserve sanitized logs and results. Repeat for any package or compiler change.

The builder revision is evidence of upstream practice. The precise build environment of the published binary has not been independently reproduced. Real loading and message tests against that binary remain release gates. No production host access, deployment, service edits or network changes are part of this plan.

## 9. Test and measurement strategy

**Planned, none executed.** Start with the oracle and failure cases. Keep an independent slow reference matcher based on the source lists, without production tables or a shared UTF-8 decoder. Freeze reviewed outputs for tricky cases so the generator and tests cannot agree on the same error unnoticed. Each defect gets a minimized failing regression before the fix.

| Layer | Required evidence |
| --- | --- |
| Data and generation | Verify the manifest, count matrix, RGI set equality and all 371 text/emoji variation bases. Corrupt a checksum, range, status, scalar and bound in separate fixtures. Require explicit failure, stable generation and reviewable diffs. |
| Deterministic engine tests | All 5,244 rows alone, between text sentinels, doubled and adjacent to different matches. Exercise all registered variation pairs, valid and unsupported flag pairs, lone indicators, tone combinations, all keycaps, tag runs, ZWJ chains, overlapping terminals, every proper prefix and byte truncation. Test a valid shorter terminal before a failed longer match. |
| Negative and preservation tests | Enumerate every Unicode scalar including unassigned values, excluding surrogates, and compare the singleton decision against independent source sets. Cover NFC and decomposed Latin, Hebrew marks, Arabic and Persian joining, Indic conjuncts, Chinese ideographic variation sequences, Japanese, mixed scripts, URLs, digits, IRC formatting, emoticons, existing orphan controls, empty input and space-only survivors. Compare bytes, lengths and order. |
| Decoder and property tests | Exhaust short byte strings up to two bytes. Target every UTF-8 boundary, overlong, surrogate, stray continuation, embedded NUL at engine level and split scalar. Generate seeded mixtures of text, sequences, fragments and malformed bytes. Assert determinism, output as a byte subsequence, non-growth, valid output for valid input, unchanged identity, idempotence of delivered output, and exact agreement on denials. Verify attached controls disappear without damage to independent controls. |
| Fuzzing and instrumentation | Separate libFuzzer targets for raw bytes, structured sequence mutations and CTCP framing. Seed from official rows and regressions. Use Clang AddressSanitizer and UndefinedBehaviorSanitizer with frame pointers. Exercise signed and unsigned char builds, optimized and debug builds, allocation failures and corrupted generator input. Retain minimized reproducers, seeds and sanitizer reports. Track branch coverage and challenge the suite with deliberate matcher mutations. |
| Isolated IRC | Capture exact traffic with raw clients, including sender, recipient and observer. Verify private, channel, status, multi-target, self, away, bot, service, server-mask and remote cases. Assert one delivery or none, correct 412 behavior, no blocked echo or history entry, unchanged tags and status, ACTION framing and exclusions, and untouched non-message commands. Use acknowledgments to bound negative checks. |
| Compatibility | Run baseline without the module, then with it, then vary load order alongside stripcolor, filter, moderation, alias, echo-message, history, UTF8ONLY, flood and repeat checks. Check cold start, rehash, unload and reload. Test two linked isolated servers with matching and asymmetric installations. Check results for local and remote recipients and the limits of ingress-only enforcement. |
| Length limits | Derive the budget from MaxLine minus CRLF, command, target and separators. Exercise one byte below, exactly at and one above that boundary with and without tags, long prefixes, ACTION delimiters and cuts at every byte of a multibyte sequence. Repeat at a larger configured limit. Compare parser, hook and recipient behavior separately. |
| Performance | Compare unchanged ASCII, multilingual text, dense emoji, deep prefix failures, long control runs and malformed input. Measure 64, 256, 512 and 4,096-byte engine inputs, doubling stress sizes and multi-target IRC traffic. Compare with the unmodified package baseline. Record median and p99 latency, throughput, allocations, peak scratch, table and binary sizes. Check linear scaling and no allocation for unchanged bodies. Establish numeric budgets on the target hardware before release. |

**Reproduction contract.** Publish exact commands with the future harness for generation checks, fast tests, exhaustive tests, seeded properties, sanitizer and fuzz replay, benchmarks and isolated IRC runs. Pin toolchains and image digests, record source and data hashes, locale, configuration, workload counts, random seeds, warm-up, sample size, CPU model and governor. Use at least five repeated benchmark runs on an idle native runner. Separate short per-change fuzz runs from longer scheduled campaigns. Fail on any new crash, mismatch or non-reproducible table. A report should list executed commands, environment, counts, failures and skipped cases. A proposed command is never evidence of success.

## 10. Risks and review decisions

**Operational safeguards.** The server handles untrusted bytes on its message path. Require bounds checks before every read, checked index arithmetic, no recursive traversal, immutable tables and no shared scratch between calls. Build a replacement before changing details. Handle allocation or length failure at the adapter boundary by denying delivery without an echo or partial edit. Do not rely on the event dispatcher to catch arbitrary standard exceptions. Avoid per-message logging, especially text, links and service credentials. This filter cannot redact earlier raw logs, prevent spoofing or control fonts and client rendering.

Deletion can join words, alter links and turn `😀!help` into a fantasy command. A formatting control can split a sequence before a later module removes that control. Filtering all unlisted ZWJ combinations as emoji would erase legitimate text. Future emoji remain undetected until an explicit data update. These trade-offs need user-visible documentation.

**Decisions requested with architecture approval**

| Question | Recommended default | Consequence |
| --- | --- | --- |
| How global is filtering? | All local chat ingress including server masks, except direct traffic to recognized services. | Protects command arguments. Unrecognized bots can still receive changed commands. All ingress servers need the module. |
| How should CTCP be handled? | Filter PRIVMSG ACTION only, tolerate a missing final SOH and preserve ambiguous frames. | Protects replies and protocol data. Mixed frames can bypass filtering. |
| What counts as empty? | Exactly zero remaining payload bytes. Deny with 412 for PRIVMSG and silently for NOTICE. | Whitespace can survive. An early denial can precede ordinary access errors and later flood hooks. |
| How far beyond RGI? | Include listed qualification variants except text singletons, explicit emoji variations, standalone components, unsupported indicator pairs and attached fragment cleanup. | Unusual text-style usage and unregistered chains cannot always be disambiguated. |
| What if deletion changes interpretation? | Filter literal emoji even in URLs. Withhold an edit that creates a new removable sequence or recombines malformed bytes. | Links can change. Rare ambiguous messages are dropped as a whole. |
| What must still be measured? | Confirm exact package loading, module interactions, contribution format and performance on isolated amd64. | No compatibility or throughput claim until measured. |

## 11. Milestones after explicit approval

1. **Freeze the contract.** Record review decisions, GPL and Unicode notices, pinned inputs, expected cases and an independent corpus reader. Establish the isolated package baseline.
2. **Generate tables.** Implement validation and deterministic generation. Demonstrate reproducibility, independent repertoire accounting and reviewed size bounds.
3. **Build the standalone engine.** Work from failing fixtures through UTF-8, variation protection, longest match, cleanup and edit verification. Run the exhaustive and property suites on macOS and Linux.
4. **Stress the engine.** Run sanitizers, fuzzing, differential checks and scaling benchmarks. Resolve defects with regressions before enabling the adapter.
5. **Integrate and verify.** Build only the third-party module, check the ABI and load it against the exact upstream package. Run single-server and linked-server tests and record the results.
6. **Prepare distribution.** Document reproducible builds, tests, limitations and upgrade procedure. Validate the self-contained contrib artifact and licensing. Keep implementation work on dedicated branches with atomic commits. Merging, publishing and production deployment require separate direction.

**Review gate.** Stop here pending explicit architecture approval.
