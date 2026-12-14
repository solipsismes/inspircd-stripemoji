# URL integrity and unsafe edits

Policy revision 1 was approved at the review of `dc582da`. The [standalone engine](milestone-3.md) implements these checks. The [adapter](../src/inspircd/m_stripemoji.cpp) handles configuration, server metadata and replies. See [verified combinations](compatibility.md).

## URL recognition

Protect lexical candidates, even when they are malformed. This is a conservative deletion guard, not a validator or a guarantee about linkification in any particular client. Apply it to the selected body only, including inside ACTION.

1. Split into maximal nonempty runs at Unicode 18 White_Space, ASCII double quotes, less-than or greater-than signs. Opaque bytes stay in their run. Keep both the byte span and its origin in the input. All comparisons use raw bytes except for ASCII case folding when locating scheme and www markers.
2. Protect a whole run if it contains any of the following markers anywhere, even immediately after punctuation or text. Multiple matches in one run protect it once.
   - A hierarchical scheme with one or more ASCII letters, digits, plus, minus or dot, starting with a letter, followed by `://`. This includes http, https, ftp, ftps, irc, ircs, file and custom schemes. Also protect any `//` to cover network-path references and broken hierarchical schemes.
   - `mailto:`, `tel:`, `xmpp:`, `magnet:`, `news:`, `data:`, `urn:`, `http:`, `https:`, `ftp:`, `ftps:`, `irc:`, `ircs:` or `www.`, even with missing data. Other opaque schemes without // receive only the domain heuristic below.
   - A label character, a dot separator, and another label character in succession. A label character is an ASCII letter, digit, hyphen, underscore or **any** valid non-ASCII scalar within a run. Dot separators are U+002E, U+3002, U+FF0E and U+FF61 and never count as label characters. This deliberately covers scheme-less domains, dotted addresses, Unicode labels and literal punycode. Also protect bracketed address candidates containing a colon between ASCII square brackets within the run. No suffix list or address validation.
3. Everything in a protected run counts, including Unicode paths, ports, credentials, query, fragment, percent escapes, trailing punctuation, apostrophes, parentheses, brackets and surrounding emoji. No stripping punctuation or balancing nested parentheses. Angle brackets and double quotes alone (besides whitespace) delimit runs. Thus `(https://a/b)😀` is rejected while `<https://a/b>😀` can lose the outside emoji. A changed run containing several URLs rejects the whole message. Other runs can change.
4. Scan both input and candidate output. Require an ordered one-to-one correspondence of protected runs covering **exactly the same retained input byte positions** with no gaps, additions or omissions. A changed protected span, a new span, a lost span or an extension fails even if the spelling coincides elsewhere. Retained offsets can shift. Compare spans with monotone cursors over retained slices or by replaying the bounded edit decisions. No quadratic substring searches. Detect `htt😀ps:example`, `a😀.b` and `a.😀b` conservatively even if only one side is recognized. For example `a.😀b` was already protected by the broad label rule. Removing the emoji in `a😀.b` also touches a protected run. `http😀s:example` creates a recognized marker in the output.
5. Apply the same invariant to formatting-free views described below, retaining original byte boundaries and protecting internal formatting bytes. No network access, DNS, percent decoding, link expansion, Unicode normalization, case conversion of destinations, IDNA conversion or filesystem lookup. Use forward scans, bounded lookahead for fixed markers and constant-state tracking for unbounded runs and address brackets. Never restart scanning from every possible scheme start.

False positives include decimals, filenames, code, emoticons near dots and emoji adjacent to links. False negatives can include single-label intranet names, unsupported opaque schemes, links split across whitespace or quotes, unusual client escaping, malformed byte interpretations and undisclosed client formatting. A link synthesized from unrecognized text by a later module remains outside this guarantee. These cases are reasons to publish the lexical policy with the module.

## Decisions and diagnostics

Determine eligibility and framing before any edit. For supported messages compute a candidate privately. If no raw removal occurs, retain the original unless the formatting guard detects a hidden match. Preserve already whitespace-only payloads. For changed payloads check empty/White_Space first, then URL integrity, then malformed-byte recombination and newly removable matches in the single verification scan, then formatting and fantasy guards. A verification scan identifies conflicts only. Never delete again. A denial applies to the whole selected target, including the ACTION frame. Do not send an echo or insert a history item.

| Outcome | PRIVMSG response | NOTICE response |
| --- | --- | --- |
| Empty or all White_Space after removal | 412 No text to send | None |
| URL conflict | STRIPEMOJI_URL — Message blocked because emoji removal would change a URL. | None |
| Other unsafe edit | STRIPEMOJI_UNSAFE — Message blocked because emoji removal would be ambiguous. | None |

For nonempty rejections use [IRCv3::Replies::Fail with SendIfCap](https://github.com/inspircd/inspircd/blob/v4.12.1/include/modules/ircv3_replies.h) for PRIVMSG. Use the indicated code and description for standard-replies, otherwise a server notice with the description. Never reflect message text, URLs or secrets. If reporting itself fails, still deny safely. Original core command errors remain separate.

## Formatting investigation and approved mitigation

A simple scalar trie treats a formatting byte as a break. For example, U+2764, bold, VS16 can survive unchanged, then become an emoji when a client hides bold. A modifier or joiner can also be separated from its base, and protected VS15 pairs can be split. [IRC formatting conventions](https://modern.ircdocs.horse/formatting.html) and the [4.12.1 StripColor implementation](https://github.com/inspircd/inspircd/blob/v4.12.1/src/helperfuncs.cpp#L98-L145) do not consume exactly the same bytes. In particular, the latter accepts up to five decimal/comma bytes after 03 or thirteen hexadecimal/comma bytes after 04. Deletion can make a surviving digit become part of a color code.

**Standalone guard.** Keep all formatting bytes. Compare removal spans in raw input with two read-only views skipping controls. Both views skip 02 bold, 0F reset, 11 monospace, 16 reverse, 1D italic, 1E strikethrough and 1F underline (hexadecimal). One mirrors the core's 03 and 04 behavior above. The other skips 03 followed by an optional one- or two-digit foreground, then an optional comma and one or two background digits if a foreground exists. For 04 accept exactly six hex digits per color with the same optional comma/background rule. Leave incomplete arguments as text. Never consume a dangling comma as part of the second grammar.

Reject as unsafe if the sets of original scalar bytes selected for deletion differ, a formatting token changes its original byte membership, projection recombines malformed fragments or the projected result exposes another removable match. Apply URL checks in all views. Preserve separated emoji components when they are legitimate text by refusing ambiguous edits instead of guessing at display. Matching removals across views may proceed with every original formatting byte intact. This includes a formatting control surviving alone, which is outside White_Space. No global color stripping. Streaming views need a constant number of monotone cursors and bounded token buffers. Test very long control runs for linear work. Unrecognized controls and other rendering grammars remain a limitation.

## Alias and moderation review

[Alias](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modules/m_alias.cpp#L202-L264) parses the first space-delimited token of a local channel PRIVMSG after delivery. It reads a configurable fantasy prefix, default `!`. Deleting an emoji can reveal a command or change its name or arguments. Post-message interception is too late.

**Adapter.** When alias is loaded, read the configured fantasy prefix on load and rehash. For channel PRIVMSG reject an edit if the first nonempty ASCII-space-delimited token in either input or output starts with that exact prefix and has a nonempty command suffix, in raw or either projected view. This covers `😀!help`, `!h😀elp` and changes to arguments, at the cost of blocking unconfigured command names. Do not infer bot command languages or apply this guard to private chat. A different module can still implement arbitrary commands. The standalone message helper accepts a prefix from the caller. It checks the complete original and rebuilt frame, so the first token of an ACTION includes the initial SOH. The adapter supplies the prefix only when the guard applies.

**Integration regression checklist.** Test real ordering on the exact packaged daemon. Use isolated trace instrumentation or a test-only observer module and transcript assertions. Record entry order, decision, length and fixture ID without logging content. Vary load and reload order, run with earlier ALLOW and DENY probes, and compare to a no-module baseline.

| Modules | Required checks |
| --- | --- |
| m_stripcolor, m_filter | Check both orders, mode and exemption changes, hidden selectors, moderation of joined words and filters targeting original emoji. |
| m_alias | Default and custom prefixes, leading spaces, edited arguments, rehash and no unintended command side effects. |
| m_repeat, m_messageflood, m_callerid | Confirm final text checks, rate counters on denied attempts and unchanged access restrictions. Early denial can skip later accounting. |
| m_chanhistory, m_ircv3_echomessage | Assert absence on denial, delivery of edited bodies, echo_original interactions and history replay. |
| m_ircv3_utf8only, m_spanningtree | Check parser rejection, byte boundaries, both directions across a link with matching and asymmetric installations. |

PRIORITY_FIRST cannot guarantee execution before every third-party hook. ALLOW can skip filtering. A moderator running first may miss a word formed by deletion. A moderator running later may miss a pattern present only in the original. The supported API cannot promise both views to arbitrary modules or stop all subsequent mutations. Do not claim universal moderation equivalence. Treat a demonstrated moderation bypass in a supported combination as a release blocker pending a reviewed ordering or configuration decision. Never modify core.
