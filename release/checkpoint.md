# Milestone 6 review record

**Proposed 0.1.0-rc.1 · unpublished · feature/stripemoji-engine**

Base `b3f558b`. Commit `6b93aa1` adds packaging and the optional single-file build path. Commit `8eea8d5` is the source snapshot including the public guides and link checker. This separate evidence commit records the [manifest](manifest.json) without changing the source snapshot. Engine, adapter, Unicode inputs and tables are unchanged from the approved base.

## Documentation inventory

- [README](../README.md) introduces local filtering, examples, activation, compatibility, measured costs and test evidence.
- [Installation](../INSTALL.md), [user guide](../docs/user-guide.md), [compatibility](../docs/compatibility.md), [performance](../docs/performance.md) and [troubleshooting](../docs/troubleshooting.md) cover operator decisions.
- [Architecture](../docs/architecture.md), [safety](../docs/safety.md), [Unicode](../docs/unicode.md), [testing](../docs/testing.md) and [contributing](../CONTRIBUTING.md) cover maintenance.
- [Security](../SECURITY.md), [release procedure](../docs/release.md) and [proposed release notes](../CHANGELOG.md) cover reporting and distribution.
- Historical evidence remains available for [data](../docs/checkpoint.md), [engine](../docs/milestone-3.md), [hardening](../docs/milestone-4.md), [integration](../docs/milestone-5.md) and [operational closure](../docs/milestone-5.1.md).

## Executed verification

On macOS 27.2.1 ARM64 with Python 3.15.2 and Apple Clang 21.0.0, repeated generation produced byte-identical archives, candidate files and manifests. All 100 source archive members matched the tracked files. The archive is 2,426,880 bytes and the generated C++ file is 362,111 bytes. SHA-256 values are in the manifest. The manifest itself hashes to `bda1f5fd33641d9d3eded7d8d05247672de5f81df6977e8bc33a3bab5d1f3a30`.

The source snapshot passed `python3 -m tools.check_docs` across 20 Markdown files, 180 internal links and 25 shell blocks. Shell checking parses Bash syntax. It does not execute deployment instructions. Reviewed file paths, configuration examples, package pins and operator commands against the implementation and lab fixtures. A scan found no private host paths, connection details or keys in the documentation. External links were outside the automated check.

The unpacked archive passed generator verification, fresh table comparison, 18 Python tests and five generator mutation checks. The independent corpus reader counted 5,244 records. Compiled both forms with the flags in the release procedure, substituting `src/engine/*.cpp` for the candidate and omitting the engine-only macro for the modular driver. Each completed 1,264,137 native differential cases with zero mismatches. The two suite summaries were byte-identical.

The archived modular sources and the generated file were built serially inside the preserved native Debian 13 AMD64 image. Both passed ELF checks and loaded in the exact packaged daemon. Ran `python3 -m unittest -v tests.irc.test_wire tests.irc.test_link` with the candidate in /work/build, then built the modular form with `bash tests/irc/build.sh /work/modular` and repeated with `TEST_MODULES=/work/modular/modules`.

| Form | Wire and link tests | Module SHA-256 |
| --- | --- | --- |
| Single file | 12 passed in 36.051 s | `706126d898000b4e326fa19dd3e953e8f5fede23515f37b5b6a234679e2916f1` |
| Modular | 12 passed in 36.007 s | `41f24718c6f6b15d511633581313eca41d5f56dbfd1340f0ac91bf100d15fd82` |

These checks establish agreement on the exercised cases. The single translation unit has a distinct binary. The modular rebuild reproduced the original hash. The daemon hash remained unchanged. The disposable container had loopback only, one CPU, 400 MiB and no workspace mount. Automatic removal discarded both temporary builds. Zero containers and zero InspIRCd processes remained. The idle pause scope was stopped and systemd reported running. The original binary, image and retained volume were untouched.

## Distribution decision

The source archive includes [GPL v2](../LICENSE) and [Unicode License v3](../LICENSES/Unicode-3.0.txt). Verified the pinned notice digest and checked that every notice line is embedded in the generated candidate. Include both license texts when redistributing. No binary is shipped. Upstream acceptance of a generated file of this size remains open.

Stage the modular build on the exact target. Verify received text, denials, moderation and cross-link behaviour on every ingress. Drain ingress before replacing an unloaded module and restore the saved matching object and configuration on rollback. Use 512-byte lines and consider up to 2048 only with local measurements. Earlier ALLOW, later mutation, original echoes and asymmetric deployment limit coverage. Stock ASan remains unresolved. No new sanitizer, fuzzing or benchmark campaign was run. No production deployment, issue submission, release or merge occurred. Independent review is required before publication.
