# Change log

## 0.1.0-rc.1 (proposed, unpublished)

First review candidate for the upstream InspIRCd 4.12.1 Debian 13 AMD64 package.

- Filter local PRIVMSG, NOTICE and PRIVMSG ACTION with Unicode 18.0 tables. Preserve text presentations, spacing, unrelated controls and direct service messages.
- Suppress blank results and refuse edits that conflict with URL integrity, formatting, decoding or active fantasy commands.
- Include a standalone C++17 engine, thin server module, pinned data, independent reference tests and a reproducible source distribution.

Review [deployment constraints](docs/compatibility.md) before use. Every ingress needs the module. Prefer 512-byte lines. End-to-end ASan remains incomplete due to an independent stock daemon finding. No published binary or upgrade from an earlier release is assumed.
