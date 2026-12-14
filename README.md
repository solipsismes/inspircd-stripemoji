# inspircd-stripemoji

A third-party emoji removal module for InspIRCd 4.12.1. **Milestone 5 review checkpoint.** The adapter built and loaded on Debian 13 AMD64. Distribution remains on hold pending review of the sanitizer, hook-ordering and performance findings.

- [Architecture and filtering contract](docs/architecture.md)
- [Milestone 5.1 compatibility, timing investigation and VPS cleanup](docs/milestone-5.1.md)
- [URL recognition, formatting and hook interactions](docs/safety.md)
- [AMD64 build, ABI, live protocol results and known limitations](docs/milestone-5.md)
- [ARM64 hardening results, fuzzing, benchmarks and reproduction](docs/milestone-4.md)
- [Standalone engine, runtime results and reproduction](docs/milestone-3.md)
- [Milestones 1 and 2 checkpoint](docs/checkpoint.md)
- [Unicode manifest](data/unicode/18.0.0/manifest.json) and [generated statistics](generated/stats.json)
- [Contract fixtures](tests/fixtures/README.md)

From the repository root, use a C++17 compiler and Python 3.9 or later with the standard library. The final command runs the native differential suite. No downloads are required.

```sh
python3 tests/corpus.py
python3 -m tools.generate --check
python3 -m unittest discover -s tests -v
python3 -m tests.mutate_generator
work=$(mktemp -d)
c++ -std=c++17 -O2 -Wall -Wextra -pedantic -Isrc/engine src/engine/*.cpp tests/engine_driver.cpp -o "$work/driver"
python3 -m tests.engine "$work/driver"
```

Use `python3 -m tools.generate` to regenerate the two committed artifacts, or specify an empty destination with `--output DIRECTORY`. The generator validates the raw inputs and license before parsing. Review a diff before accepting new data.

Original code and tools are licensed under [GPL-2.0-only](LICENSE). Unicode data and the generated data tables are distributed with the [Unicode License v3](LICENSES/Unicode-3.0.txt). Retain both notices when redistributing.
