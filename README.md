# inspircd-stripemoji

A third-party emoji removal module planned for InspIRCd 4.12.1. **Milestones 1 and 2 only.** This branch provides the contract, Unicode inputs, table generator and verification tools. It has no runnable IRC module or filtering engine.

- [Architecture and filtering contract](docs/architecture.md)
- [URL recognition, formatting and hook interactions](docs/safety.md)
- [Review checkpoint, measurements and commands](docs/checkpoint.md)
- [Unicode manifest](data/unicode/18.0.0/manifest.json) and [generated statistics](generated/stats.json)
- [Contract fixtures](tests/fixtures/README.md)

From the repository root, use Python 3.9 or later with the standard library. The following checks require no downloads.

```sh
python3 tests/corpus.py
python3 -m tools.generate --check
python3 -m unittest discover -s tests -v
python3 -m tests.mutate_generator
```

Use `python3 -m tools.generate` to regenerate the two committed artifacts, or specify an empty destination with `--output DIRECTORY`. The generator validates the raw inputs and license before parsing. Review a diff before accepting new data.

Original code and tools are licensed under [GPL-2.0-only](LICENSE). Unicode data and the generated data tables are distributed with the [Unicode License v3](LICENSES/Unicode-3.0.txt). Retain both notices when redistributing.
