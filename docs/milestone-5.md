# Milestone 5 — native AMD64 integration review

> Historical results for this checkpoint. See [current deployment limits](compatibility.md) and [release status](release.md).

Branch `feature/stripemoji-engine` continues from `bf6bd2d`. This checkpoint covers the third-party adapter and isolated tests against the unmodified upstream daemon. No production configuration, credentials or private infrastructure identifiers are required.

## Environment and isolation

The read-only inventory found Ubuntu 26.04.1 LTS, Linux 7.0.0-1015-oracle x86_64 under KVM, an AMD EPYC 7551 model with two virtual CPUs, 951 MiB RAM, 572 MiB initially available, no swap and 42 GiB free on the 45 GiB root filesystem. The account had noninteractive administrative access. The guest CPU architecture, Debian dpkg architecture and module ELF machine were checked separately. No instruction emulation was needed.

The host ran system and cloud-management services. No Docker or Podman runtime or existing container workload was found. The lxc launcher had no installed LXD snap. Python and curl were available. There was no host C++ toolchain in PATH. The initial rules used iptables-nft with explicit input restrictions and instance-service rules. The setup did not require host network changes. No host upgrade, service restart request, authentication change, reboot or swap change was made.

The host package transaction installed Podman, uidmap and passt with no recommended packages, upgrades or removals. Dependencies were conmon, crun, golang-github-containers-common, golang-github-containers-image, libsubid5, libyajl2 and netavark. The test image used the [official Debian image](https://hub.docker.com/_/debian), tag 13-slim, AMD64 manifest `sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d` and image configuration `sha256:cf7c9dcedc058a74762f2e1f01f6254e2376f3752452ddb347c1bb2a17618fd7`. The [Containerfile](../tests/irc/Containerfile) disables service starts with policy-rc.d before installing the package. Network access is needed during the image build only.

The rootless test container runs as irc, with no capabilities, no new privileges, no host directory binds, no port publishing and only loopback networking. A named volume retains the project copy, build trees and evidence. The Mac checkout remains authoritative. Host memory, swap, disk and load were sampled every 15 seconds. The image build and container were capped at 400 MiB and one CPU. Compilers, native test configurations, fuzz targets and benchmarks were serialized. The lab rejects root, additional interfaces or an unexpected daemon digest. Synthetic credentials are generated per run. Temporary configurations are removed on exit.

## Provenance

The [upstream package](https://github.com/inspircd/inspircd/releases/download/v4.12.1/inspircd_4.12.1.deb13u1_amd64.deb) and [tag archive](https://codeload.github.com/inspircd/inspircd/tar.gz/refs/tags/v4.12.1) were independently downloaded on the Mac and inside Debian. All hashes matched the [approved pins](architecture.md#8-debian-build-and-abi).

| Artifact | SHA-256 |
| --- | --- |
| Debian AMD64 package 4.12.1~deb13u1 | `ab4e5d3a0784ea5952d6ce1cb05d3f612f7d896702cae4ebfa7ff647910815ed` |
| Installed /usr/bin/inspircd | `f5da9043281c04b7eed746712b8d5985f25bf5af38e182eb2f101fe219df4a79` |
| Pristine source v4.12.1 | `d88d16014349c572776d5dc0a55e4b28e61caba857b5fbee47c3a49ca1591fef` |

The [build script](../tests/irc/build.sh) follows the [upstream Debian rules](https://github.com/inspircd/package-builder/blob/ef28ca375cf1c6e54074e7627bcadea272d62ed9/deb/files/rules.in). It intersects the pristine extra module names with the package inventory. It stages the engine, adapter and generated header in a disposable tree and asks the original make system for a single module. The daemon and core sources stay unchanged. A private module directory links stock modules and holds a copy of the test artifact.

## Native engine results

The [native runner](../tests/irc/native.sh) used GCC 14.2.0-19, Clang 19.1.7, libstdc++ 14.2.0-19, glibc 2.41-12+deb13u6 and Python 3.13.5. The [package inventory](results/amd64/packages.tsv) records versions for all 237 packages. The [Milestone 4 matrix and flags](milestone-4.md#matrix-and-verification) apply unchanged to Linux. GCC and Clang each ran debug, optimized and sanitized configurations, each with signed and unsigned char. ASan and UBSan ran with frame pointers, leak detection and no sanitizer recovery. Clang added integer and bounds checks. Allocation interposition was separate.

- All 12 builds passed 1,264,137 deterministic differential cases each. The 18 Python tests, generated table verification and five generator mutations passed.
- Both release probes covered 20 scenarios and 27 injected failures each. No unexpected allocation, partial replacement, corrupted state or sanitizer report appeared.
- All 17 C++ mutations were detected. [Engine coverage](results/amd64/coverage.json) reached 441/441 lines, 37/37 functions and 418/418 branch outcomes. These counts exclude adapter and daemon code.
- [Six libFuzzer targets](results/amd64/fuzz.json) completed 54,969 executions with seeds 42001–42006. One worker and 20 seconds per target replaced the ARM64 campaign's two workers and 90 seconds to accommodate the host budget. Each reported 21 seconds. Peak fuzzer RSS was 138 MiB. No crashes, timeouts or invariant failures occurred. The container memory cap was stricter than the fuzzer's own RSS limit.
- Independent Python comparisons agreed on all 100,000 mutations with seed 20261213 and 2,819 replay rows (1,856 evolved files plus CTCP variants). Transient internal mutations were checked by native assertions, without a Python comparison for every execution.

## Adapter and ABI

[ModuleStripEmoji](../src/inspircd/m_stripemoji.cpp) registers a VF_NONE module and requests FIRST for OnUserPreMessage. It ignores remote sources and user targets marked by the destination server's IsService(). For channel PRIVMSG it supplies the configured prefix only while alias is loaded. It mirrors the alias module's default and length bounds at load and rehash. The existing message helper owns framing and policy. The adapter passes the current text, swaps a completed replacement once and returns PASSTHRU on success. An unchanged message incurs no assignment.

On denial the adapter disables echo before any diagnostic and returns DENY even when reporting fails. Only PRIVMSG gets a diagnostic. Whitespace maps to numeric 412. Other denials use standard-replies FAIL with STRIPEMOJI_URL or STRIPEMOJI_UNSAFE and fall back to a server notice. Exceptions during lookup or editing fail closed. No payload logging, new engine dependencies, core patches or standalone policy changes were introduced.

Installed extras detected from the official package were argon2, ldap, log_json, log_syslog, mysql, pgsql, regex_pcre2, regex_posix, regex_re2, sqlite3, ssl_gnutls and sslrehashsignal. Compilation used GCC C++17, PIC, hidden symbol and inline visibility, vendor headers, FMT_SHARED, no RTTI and release optimization. The commands included `-O2 -g1 -Wdate-time -D_FORTIFY_SOURCE=2 -g -O2 -fstack-protector-strong -fstack-clash-protection -Wformat -Werror=format-security -fcf-protection` and source path remapping. No -march=native or CPU-specific tuning was selected.

The [ELF check](../tests/irc/elf.py) reads exported objects from loadable segments without calling the module. It verified little-endian ELF64 x86-64 ET_DYN, global default-visible inspircd_module_init, inspircd_module_version and inspircd_module_abi, version InspIRCd-4.12.1-deb1 and ABI 4012. The binary references the libstdc++ C++11 ABI. NEEDED entries were libstdc++.so.6, libgcc_s.so.1 and libc.so.6. Required versions were GCC_3.0, GLIBC_2.2.5/2.4/2.14/2.32, GLIBCXX_3.4/3.4.20/3.4.21 and CXXABI_1.3/1.3.9. GNU_RELRO, immediate binding and a non-executable stack were present. No RPATH, RUNPATH, TEXTREL or elevated ISA note appeared. Only an AMD64 guest of the recorded model was exercised. The dynamic loading and protocol tests below provided the actual runtime compatibility evidence.

**Module SHA-256** `41f24718c6f6b15d511633581313eca41d5f56dbfd1340f0ac91bf100d15fd82`. Two independent build directories, /work/smoke and /work/build, produced this same unstripped artifact. The linker command used -fPIC -shared -rdynamic -Wl,-z,relro -Wl,-z,now. The .so remains in the isolated lab. No generated binary is committed or published.

## Protocol and lifecycle results

**17/17 passed in 57.302 seconds** in the final normal run. This comprises ten [wire tests](../tests/irc/test_wire.py), two [linked tests](../tests/irc/test_link.py) and five [hook and failure tests](../tests/irc/test_hooks.py). Several tests intentionally demonstrate unsupported behavior. Passing them confirms the observation, not compatibility with that configuration. The [harness](../tests/irc/lab.py) sends raw bytes, checks exact message bodies and uses PING/PONG barriers locally or a second message over the same link. Each server used synthetic configuration, a private temporary directory and loopback sockets. No external networks were linked.

| Case | Observation |
| --- | --- |
| Baseline and active | The stock server echoed and delivered original emoji and URLs. Loading stripemoji edited ordinary PRIVMSG, NOTICE and ACTION while preserving other CTCP, malformed frames, Unicode, spaces, non-emoji text and unaffected formatting. |
| Targets | Channel, direct, multi-recipient, status, self, away, bot, operator and server-mask cases passed. Targets were evaluated separately. Topics stayed untouched. |
| Rejections | 412 for removed-to-blank PRIVMSG including ACTION. URL and unsafe denials used FAIL with standard-replies and a server notice fallback. Suppressed NOTICE produced no diagnostic. No recipient copy or blocked echo appeared for the adapter's own denials. |
| History and tags | Client tags survived byte-for-byte in the tested case. A later join replayed only the delivered filtered message. Rejected empty and URL messages were absent. |
| Encoding and limits | Invalid bytes outside a removal were preserved on the normal serializer. UTF8ONLY rejected invalid input before filtering. The 512 and 2048 byte line configurations passed tests one byte below, at and above the input boundary. |
| Alias | Loading alias after stripemoji enabled the safeguard. Name, prefix and argument edits were denied. Unmodified commands executed. Rehash changed the prefix and unloading alias disabled the safeguard. Formatting before a potential command with stripcolor also caused denial. |
| Lifecycle | Cold start, three load/unload cycles with delivery checks, reload, successful rehash and shutdown were exercised. [Upstream SIGTERM handling](https://github.com/inspircd/inspircd/blob/v4.12.1/src/server.cpp#L37-L38) calls Exit(EXIT_FAILURE). The harness requires a live process before termination and status 1 after the explicit signal. |
| Links | With both ingress servers enabled, private and channel traffic, NOTICE and ACTION were filtered in either direction. Rejected traffic did not cross. Both servers reloaded the module. SQUIT and reconnect restored traffic. With the module unloaded on one side, that side's unfiltered traffic arrived unchanged on the enabled server, proving the ingress boundary. |
| Service metadata | Marking the peer as a services server preserved direct messages and notices to its user. Channel traffic and the reverse ordinary direct message were filtered. The test only changes server metadata, without nickname matching. |

### Interactions and limits

The [test-only observer](../tests/irc/m_stripprobe.cpp) reads the actual reverse event list during dispatch and reports the observed length to the synthetic sender. Both module orderings and reloads placed stripemoji first, with a five-byte input reduced to one byte before the observer. Denied inputs never reached that observer. After unused hooks detached, the observed order was stripemoji, stripprobe, stripcolor, ircv3_ctctags, filter, alias, core_message, callerid, messageflood, repeat. Post-event behavior was verified separately through delivery, history and alias effects.

- Stripcolor +S removed retained formatting after the safety checks. Hidden VS16 and fantasy cases were denied before stripping. Without +S, formatting survived.
- Caller ID continued to deny unauthorized private traffic. Repeat saw identical delivered text despite different input emojis. Four blank-result attempts did not exhaust a two-message flood limit. Early denial means later modules cannot account for those attempts.
- The same filter rules with and without stripemoji demonstrated the trade-off. A rule for a word split by emoji matched after deletion. A rule requiring the original emoji matched only without the adapter. **Original-sensitive moderation is a release blocker for that configuration.** A downstream moderator observes the transformed text only.
- Stock echo-message respected stripemoji denials. A later m_filter block with notifyuser disabled requested echo_original and returned the original text to the sender. The recipient got nothing. Exclude configurations requiring suppression of those original echoes.
- Test-only early DENY prevented delivery. Early ALLOW skipped the adapter completely. A later mutator reintroduced emoji and a later original-echo request exposed original text. These are unsupported combinations. The supported API cannot enforce a final-wire guarantee over arbitrary hooks.

### Failure injection and sanitizer findings

[Disposable variants](../tests/irc/variants.sh) injected an initialization exception, bad_alloc in the adapter edit path and bad_alloc during reporting. Initialization returned 974 and normal baseline traffic still worked. Repeated edit and reporting failures denied delivery without partial output or echoes. Subsequent ordinary traffic survived the diagnostic failure. This targets catch paths rather than interposing on all daemon allocations. No test hooks or failure switches appear in the actual artifact.

**UBSan integration passed all 12 wire and link tests in 36.018 seconds.** This separately instrumented the module and engine against the unchanged packaged daemon. The daemon itself was never rebuilt.

**ASan integration failed all 12 tests during registration.** With the address runtime preloaded, ASan reported new-delete-type-mismatch in User::WriteNumeric during LocalUser::FullConnect before the chat tests ran. The [minimal stock registration check](../tests/irc/stock_registration.py) reproduced the diagnostic with the original package module directory and no stripemoji module. The [pinned source](https://github.com/inspircd/inspircd/blob/v4.12.1/src/users.cpp#L790-L811) creates numeric messages and deletes the message list there. This is a separate open upstream compatibility finding. No sanitizer suppression or upstream code change was used. No successful ASan integration or integration leak result is claimed. The standalone sanitizer passes remain separate evidence.

## Performance

The [five standalone runs](results/amd64/runs.csv) used the [Milestone 4 methodology](milestone-4.md#performance-measurements). The [132-point summary](results/amd64/summary.csv) records the measurements separately from daemon traffic. The 512-byte p50 values were 30.859 ns for ASCII, 18.58 µs for multilingual, 110.41 µs for sparse, 15.51 µs for dense emoji and 215.42 µs for the formatting case. Unchanged workloads had zero observed allocations. Edited or suppressed candidates used one allocation, at most 65,537 requested bytes.

**Scaling concern.** Formatting p50 rose from 14.42 ms at 32 KiB to 67.71 ms at 64 KiB, a 4.697× step. [Three follow-up sweeps](results/amd64/scaling.csv) measured thread CPU and wall time in both size orders with two warm-ups and 15 samples per point. At 64 KiB CPU medians ranged from 47.49 to 104.55 ms. Wall-clock scheduling alone cannot explain this. [LLVM counters](results/amd64/paths.csv) showed 23,134,008, 46,268,216 and 92,536,632 source branch evaluations at 32, 64 and 128 KiB respectively. This is consistent with the linear traversal design. The timing discontinuity remains unexplained. Do not rely on linear elapsed-time extrapolation or increase message limits on this evidence.

The [daemon harness](../tests/irc/performance.py) used normal package binaries without the observer or instrumentation. Each case had ten warm-ups then three runs of 100 sequential commands, 5,400 measured commands total across both configurations. Each command waited for the recipient, both recipients for multi-target, or 412 after suppression. The linked case used one private message across the link. The table shows medians of the three run statistics. Each pair is baseline / enabled. CPU uses main-thread schedstat deltas summed over involved servers. RSS is the larger of two endpoint samples summed over servers. [Raw results](results/amd64/perf.csv) include p95 and p99.

| Workload | p50 µs | Commands/s | Server CPU µs/command | RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| ascii | 72.61 / 70.91 | 12122 / 13102 | 40.56 / 38.24 | 7900 / 7944 |
| multilingual | 93.00 / 87.81 | 10257 / 9549 | 49.26 / 53.14 | 7940 / 7980 |
| sparse | 114.42 / 110.19 | 7112 / 8254 | 50.53 / 79.73 | 8068 / 8116 |
| dense | 77.67 / 122.69 | 11087 / 1034 | 45.53 / 70.22 | 8092 / 8140 |
| format | 72.05 / 208.56 | 12327 / 944 | 40.49 / 882.38 | 8164 / 8212 |
| urls | 72.22 / 114.69 | 12739 / 8096 | 40.52 / 74.62 | 8244 / 8292 |
| rejected | 72.88 / 68.27 | 11413 / 10889 | 41.42 / 46.50 | 8320 / 8368 |
| multi | 117.29 / 169.62 | 7999 / 5295 | 63.89 / 125.21 | 8396 / 8444 |
| linked | 139.95 / 193.35 | 6558 / 4807 | 105.96 / 158.92 | 17108 / 17324 |

These are client-observed serialized round trips on a small shared VPS. Throughput divides the command count by summed measured intervals, so long stalls affect it more than p50. Dense and formatting traffic had especially variable tails. A higher observed rate in some enabled cases does not establish a speedup. Scheduling, host contention, acknowledgments, cached inputs, the CPU cap and different reply paths influence the measurements. The samples provide no production Xeon capacity estimate.

## Reproduction

Use an isolated AMD64 test host with rootless Podman 5.7.0 and delegated cgroup v2 controllers. On the audited Ubuntu machine the host installation commands were as follows.

```sh
sudo apt-get -s install --no-install-recommends podman uidmap passt
sudo env NEEDRESTART_MODE=l DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends --no-upgrade podman uidmap passt
```

From the repository root on the development host, use a fresh volume and container name on each independent run. The commands below combine the source copy and container steps from the session. The audit used a tar stream of these same project directories from the authoritative Mac checkout. Do not mount the checkout, home directory or runtime socket. Verify the package inventory before relying on binary reproducibility because the Debian repositories can change.

```sh
set -e
lab=$(mktemp -d "$HOME/stripemoji.XXXXXXXX")
mkdir "$lab/image" "$lab/repo"
cp tests/irc/Containerfile "$lab/image/"
tar --exclude=__pycache__ -cf - src generated tests bench tools data LICENSES | tar -xf - -C "$lab/repo"
cd "$lab"
podman pull --arch amd64 docker.io/library/debian@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d
nice -n 10 podman build --memory 400m --cpu-period=100000 --cpu-quota=100000 --network=private --jobs=1 --pull=never -t localhost/stripemoji:5 image
podman run -d --name stripemoji5 --network none --cpus=1 --memory=400m --pids-limit=64 --cap-drop=ALL --security-opt=no-new-privileges -v stripemoji-work:/work localhost/stripemoji:5
podman exec stripemoji5 mkdir -p /work/repo
podman cp repo/. stripemoji5:/work/repo
debian() { podman exec -w /work/repo stripemoji5 "$@"; }
debian sh tests/irc/native.sh
debian bash tests/irc/build.sh /work/smoke
debian bash tests/irc/build.sh
debian bash tests/irc/variants.sh
debian readelf -h -d -W -s -V -n /work/build/modules/m_stripemoji.so
debian python3 -m unittest -v tests.irc.test_wire tests.irc.test_link tests.irc.test_hooks
debian env INSTRUMENT=undefined bash tests/irc/build.sh /work/ubsan
debian env TEST_MODULES=/work/ubsan/modules TEST_SANITIZERS=undefined python3 -m unittest -v tests.irc.test_wire tests.irc.test_link
debian python3 -m tests.irc.performance > perf.csv
debian bash -c 'clang++ -std=c++17 -O2 -DNDEBUG -Wall -Wextra -Werror -pedantic -Isrc/engine src/engine/*.cpp tests/irc/scaling.cpp -o /work/scaling && /work/scaling' > scaling.csv
debian python3 -m tests.irc.count_paths > paths.csv
debian sha256sum /usr/bin/inspircd /work/build/modules/m_stripemoji.so
```

Run the following separately to investigate the **known failing** ASan configuration. The initial combined build used the earlier INSTRUMENT=1 switch. The final script accepts an explicit sanitizer list to make the separation reproducible. Each test command below is expected to return nonzero with the observed package and instrumentation. Do not suppress errors.

```sh
debian env INSTRUMENT=address,undefined bash tests/irc/build.sh /work/asan
debian env TEST_MODULES=/work/asan/modules TEST_SANITIZERS=address,undefined python3 -m unittest -v tests.irc.test_wire tests.irc.test_link
debian python3 -m tests.irc.stock_registration
```

The first smoke build ran between the native coverage and fuzz stages. The reproduction sequence places it after native verification so no manual scheduling is necessary. A preliminary stock baseline, link smoke check, initial 11-test wire run and five-test hook run preceded the final combined suite. No compiler or fuzzer ran during benchmark timing. Host monitoring used `free -m`, `df -m /` and `cat /proc/loadavg`. The lowest sampled available RAM was 317 MiB. The cgroup reported zero OOM events and zero OOM kills. Host firewall rule listings remained stable during testing.

All IRC daemons exited before the container was stopped. Podman escalated the stop of the idle sleep process to SIGKILL after eight seconds. Container exit 137 belongs to that idle process. The container, image and named workspace volume were retained. Milestone 5.1 subsequently removed this container. The ARM64 VM was left untouched.

## Review decision and remaining gates

The module loaded and executed against the pinned package. The subsequent review considered the upstream ASan finding, moderation and original-echo constraints and resource budgets. Only the tested local ingress policy with compatible ordering is supported by this evidence. Installing on every ingress server is necessary. The module cannot retroactively sanitize stored messages, control arbitrary client rendering, prevent a previous ALLOW, or guarantee that subsequent hooks preserve its result. Retain the conservative [URL, CTCP and formatting limits](safety.md). Large lines remain outside the recommended envelope.

The tests added permanent fixtures for the observed ordering and moderation limitations and a separate stock ASan reproducer. No change was made to the approved engine, upstream daemon or filtering contract. The initial test harness used an incorrect path tag and assumed successful SIGTERM returned zero. Source inspection corrected both before the final suite.

**Proposed Milestone 6 only after approval.** Resolve the compatibility gates, agree on supported module combinations, repeat performance checks on representative isolated hardware, finalize operator documentation and rollback instructions, then evaluate a self-contained contrib artifact and licensing. No distribution work, merge, production change or upstream submission has been performed.

## Commit guide

| Commit | Scope |
| --- | --- |
| `110967b` | Isolated container and native verification |
| `b4f9575` | Adapter |
| `9aaefa7` | Build and ELF validation |
| `e392e38` | Raw single-server and linked fixtures |
| `c28c5f0` | Hook observer and fault injection |
| `52c2517` | Stock ASan reproducer |
| `c82f91a` | Independently selectable UBSan build |
| `7ea871e` | Daemon and scaling measurements |
| `5c096ad` | Branch counts and AMD64 measurement files |

The checkpoint documentation commit follows these changes.
