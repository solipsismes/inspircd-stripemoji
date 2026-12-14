# What happens to a message?

The sending server checks each eligible target separately. A multi-target command can succeed for one destination and fail for another. Users, operators, bridges and bots follow the same rules. The module does not edit tags, nicknames, topics, PART or QUIT text, or arbitrary commands.

## Examples

| Payload | Outcome |
| --- | --- |
| `café العربية 日本語 ;)` | Same bytes |
| `1 2 3 © ™ ❤ ♥ ☺` | Same bytes |
| `A1️⃣B👩🏽‍💻C` | `ABC` |
| `hello ❤️there` | `hello there` |
| `x 😀 y` | `x  y` |
| Spaces alone | Passed through |
| Spaces and emoji only | Suppressed |
| `/me waves👋` | ACTION with payload `waves` |
| `/me 😀` | Entire ACTION suppressed |
| `https://example.org/普通话` or `https://example.org/?q=%F0%9F%98%80` | Unchanged |
| `https://example.org/path😀` | Blocked |
| `😀!help` in a channel with alias and default prefix | Blocked |

**Direct service messages are exempt.** The server must identify the recipient's server as a service server. A familiar nickname alone has no effect. Chat in a channel where a service is present still qualifies.

## Replies

If removal leaves nothing except Unicode White_Space, PRIVMSG gets numeric 412. A changed link produces `STRIPEMOJI_URL`. An ambiguous edit or resource failure produces `STRIPEMOJI_UNSAFE`. These last two use IRCv3 FAIL with standard replies or a server notice otherwise. If the diagnostic itself fails the message still stays blocked. Rejected NOTICE is silent. Other server rules can reject messages independently.

## Avoid unexpected rejections

- Put whitespace between links and emoji. The guard checks whole runs before and after editing. Quotes (ASCII double only) and angle brackets also separate runs. Parentheses and trailing punctuation stay inside. Even `report.txt😀` and `3.14😀` can trigger it. A new marker such as `http😀s:example` becoming `https:example` also blocks delivery. No URL lookup or decoding occurs.
- Keep formatting outside emoji sequences. The raw bytes and two formatting interpretations must agree on removals. Surviving control bytes remain intact unless another module acts. A surviving formatting byte alone does not count as whitespace.
- With `m_alias` active, send channel fantasy commands without emoji, including in arguments. The configured prefix defaults to `!`. A potential command can be blocked even if the command name is undefined.
- Only a single PRIVMSG ACTION with ASCII spaces and a payload is edited. Command case, separators and presence or absence of final SOH survive. CTCP replies, other commands, embedded frames and ambiguous framing pass unchanged and may display emoji.

See [Unicode examples and rules](unicode.md), [exact safety rules](safety.md) and [operational limits](compatibility.md).
