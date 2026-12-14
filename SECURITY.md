# Reporting a security concern

The current review scope is the candidate and [tested configurations](docs/compatibility.md). No maintenance timeline or response deadline has been announced.

Use the repository's [Security tab](https://github.com/solipsismes/inspircd-stripemoji/security) to report privately if that option is enabled. Otherwise ask the maintainer for a private channel in a public issue without disclosing sensitive details. Do not attach real chat, service commands, credentials or private server files.

Include the revision, operating system, package and module hashes, relevant module order, expected behaviour and a minimal synthetic example. Explain what reached a second client and whether the effect also occurs with stock modules alone.

This module changes chat at local ingress. It cannot redact client logs, earlier server logs, existing history or copies produced by other hooks. It does not validate destinations or enforce a network-wide moderation policy. Review [known limits](docs/compatibility.md) and use the [rollback procedure](INSTALL.md) if a build behaves unexpectedly.
