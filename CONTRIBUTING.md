# Contributing

Start a dedicated branch from the revision you intend to change. Keep commits focused and write code, diagnostics, documentation and review notes in English. Use synthetic fixtures only. Do not commit credentials, private configurations, local build outputs or generated release copies.

1. Read the [contract](docs/architecture.md) and [safety decisions](docs/safety.md). Propose policy changes for review before changing behaviour.
2. Reduce a defect to a failing [fixture](tests/fixtures/README.md) where practical. Preserve the reproducer, then fix it in the modular source tree. Keep the Python oracle independent.
3. Run [verification](docs/testing.md) appropriate to the change. Include platform, commands, results, skipped checks and any compatibility impact in the pull request. Never count fixture parsing as runtime success.
4. Regenerate derived files from their sources. Follow the [Unicode update procedure](docs/unicode.md) for repertoire changes. Include attribution and compatible license terms. Submit original project code under GPL-2.0-only.

For another InspIRCd version, pin the new source, package, executable and image in a separate test environment. Review the event API, CTCP parsing, formatting, alias and service rules, build flags, compiler ABI and loader exports. Update the version checks and run the complete matrix, including lifecycle, negative controls and linked servers. Record new evidence before extending support. Keep the existing target reproducible.

Report sensitive concerns [privately](SECURITY.md).
