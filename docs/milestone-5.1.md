# Milestone 5.1 — compatibility and operational closure

Branch `feature/stripemoji-engine`, base `63a5cf2`, investigation commit `7d92d6c`. The [package checkpoint](milestone-5.md) supplies the pinned inputs and original results. No adapter, engine, filtering policy or upstream source changes were necessary.

## Registration finding and draft for upstream review

**Unsent issue draft — 4.12.1 registration reports a sized delete mismatch in User::WriteNumeric**

On Debian 13 AMD64, the original package with GCC ASan preloaded reports new-delete-type-mismatch during ordinary client registration, even with only stock modules. I independently verified the source archive hash, extracted a fresh tree, and compiled the daemon and all core modules with GCC 14.2, C++17, -O0 -g0 -fno-omit-frame-pointer -fsanitize=address and the address runtime at link time. The [build](../tests/irc/stock_asan.sh) used one job. The [registration fixture](../tests/irc/stock51.py) verified ASan linkage on 22 binaries and loaded only core modules. It reproduced the same error without preload or stripemoji. The expected result is successful registration. The observed result is termination during registration, with a 152-byte allocation and a 144-byte deletion in User::WriteNumeric. No checks were disabled.

[users.cpp](https://github.com/inspircd/inspircd/blob/v4.12.1/src/users.cpp#L790-L811) creates a derived [Numeric](https://github.com/inspircd/inspircd/blob/v4.12.1/include/clientprotocolmsg.h#L48-L55) with an unsigned integer and a four-byte buffer. [MessageList](https://github.com/inspircd/inspircd/blob/v4.12.1/include/typedefs.h) stores Message pointers. [delete_all](https://github.com/inspircd/inspircd/blob/v4.12.1/include/stdalgo.h#L73-L76) therefore invokes default_delete on the [base type](https://github.com/inspircd/inspircd/blob/v4.12.1/include/clientprotocol.h#L191), which lacks a virtual destructor. The type mismatch and corresponding eight-byte size difference support an upstream ownership defect. Mixed instrumentation is unnecessary to reproduce it. Please review deletion through the base pointer and add a registration regression to upstream sanitizer testing.

**End of draft.** No upstream contact was made. This finding blocks an end-to-end ASan pass on this version. No inference about impact beyond the observed failure is needed.

## Dispatch and configuration guarantees

[Dispatch](https://github.com/inspircd/inspircd/blob/v4.12.1/include/modules.h#L1236-L1255) visits the current handler list in reverse and stops on the first decisive result. FIRST and LAST apply during the first prioritization round. BEFORE and AFTER can subsequently move handlers. [Dynamic loading](https://github.com/inspircd/inspircd/blob/v4.12.1/src/modulemanager.cpp#L122-L123) announces a module before reprioritizing. A load callback can therefore see an intermediate order. ReadConfig can track the alias prefix, and module lookup handles dynamic presence. Neither configuration nor load or unload callbacks describe all runtime decisions. Checking a settled list can identify preceding handlers but cannot establish whether they allow, deny, rewrite, or request original echoes for a particular target.

[MessageDetails](https://github.com/inspircd/inspircd/blob/v4.12.1/include/message.h) retains original text and tags separately from mutable text, echo flags and outgoing tags. [Core delivery](https://github.com/inspircd/inspircd/blob/v4.12.1/src/coremods/core_message.cpp#L105-L165) calls the blocked hook on denial. Otherwise the later OnUserMessage takes const details and has no veto. Post-message handlers run after local dispatch. Protocol event listeners can affect individual recipient sends without atomically cancelling history, aliases and spanningtree. A second pre-handler can itself be skipped. No supported universal final veto was found.

### Positive evidence

The 17-test rerun passed in 57.023 seconds. The 12 wire/link scenarios under standalone module UBSan passed in 36.317 seconds. The original deterministic engine and sanitizer matrix remains applicable to the unchanged engine. No new full engine run is claimed. The following observations are scoped to the [wire](../tests/irc/test_wire.py), [link](../tests/irc/test_link.py) and [hook](../tests/irc/test_hooks.py) fixtures. These are individual combinations, not a Cartesian product.

| Modules or configuration | Tested result and supported boundary |
| --- | --- |
| Local users, operators, bots, server masks | Eligible local chat edited, including multi-target and self messages. Service metadata exempts direct traffic. |
| stripcolor +S and -S | Projection conflicts denied before stripping. Ordinary retained formatting followed the selected mode. |
| alias, including dynamic load, unload and prefix rehash | Potential fantasy edits denied. Unchanged commands executed. Tested with stripcolor too. |
| filter and regex_glob, notifyuser enabled | Rules on delivered text see joined words in both tested module orders. |
| callerid +g, repeat +E, messageflood +f | Access control remained active. Repeat observed edited text. Blank denials did not consume later flood counters. |
| chanhistory +H and ircv3_echomessage | Accepted text replayed and echoed after filtering. Adapter denials produced neither copy. |
| ircv3_utf8only enabled and absent | Serializer rejected invalid input when enabled. Otherwise unrelated malformed bytes survived. |
| spanningtree on both ingress servers | Both directions, channel, private, ACTION, NOTICE, denials, metadata, split, reconnect and reload passed. |
| Lifecycle and failure fixtures | Three load cycles, rehash and reload passed. Initialization rejection and injected edit/report failures were controlled. |

### Negative evidence and release constraints

Two of the 17 tests specifically characterize unsupported behavior. Other tests include negative controls. Reproducing these effects does not establish support.

- An earlier ALLOW bypassed the adapter. Earlier DENY prevented delivery. A later test mutator reintroduced emoji. A later original-echo request exposed original text.
- A stock filter rule requiring removed emoji ceased matching. Silent moderation with notifyuser disabled echoed original text to the sender on a later moderator denial. Require rules expressed against delivered text and exclude original-echo policies where suppression is required.
- Later flood counters cannot measure adapter denials. Missing ingress installation allows remote emoji through by design. Never promise network coverage for asymmetric deployment.
- No reliable universal startup rejection follows from module names alone. For review, consider an optional operator diagnostic listing actual order after priorities settle and after changes. Dual-view moderation would require explicit cooperation from moderators. Neither proposal has been implemented. Retain the single approved transformation.

## Timing investigation

[Expanded harness](../tests/irc/scaling.cpp) used three sweeps, the middle reversed, two warm-ups and 15 samples per size. Each cell below is the median of three wall-time medians in microseconds. The CSVs also record thread CPU time.

| Bytes | [AMD64 Clang](results/closure/clang++.csv) | [AMD64 GCC](results/closure/g++.csv) | [Mac ARM64 Clang](results/closure/mac.csv) |
| ---: | ---: | ---: | ---: |
| 512 | 209.0 | 276.7 | 97.6 |
| 2048 | 842.2 | 1087.5 | 388.0 |
| 32768 | 14346.4 | 19612.5 | 6216.6 |
| 49152 | 23640.3 | 64705.7 | 9340.4 |
| 65536 | 72309.8 | 82921.4 | 12555.1 |
| 131072 | 104811.8 | 125212.4 | 25004.3 |

The AMD64 step shifted with compiler. GCC rose sharply between 40 and 48 KiB, Clang between 56 and 64 KiB. At 64 KiB the respective CPU medians were 82.918 and 72.307 ms. Clock granularity and descheduling alone cannot account for this. Repeated raw and projected scans revisit input and candidate buffers. Cache behavior, compiler code generation, host scheduling, frequency and virtualization remain plausible contributors. No hardware counters or fixed frequency were available to attribute causation. The Mac showed no comparable jump. The earlier LLVM branch counts doubled approximately linearly. This does not bound wall time. The Debian ARM64 VM was left intact.

**Proposed envelope** — prefer default MaxLine 512, consider up to 2048 including framing only after local capacity checks. Both limits passed wire tests. Larger lines remain outside the suggested support envelope. No new truncation or policy was added.

## Cleanup and verification

The previous cleanup left the container running. The destination was owned by irc with mode 0755 and the capability-restricted root process could not write there. Using irc and a private artifact directory fixed preservation without permission changes. The original binary was verified before removal of build trees and both retained copies matched SHA-256 `41f24718c6f6b15d511633581313eca41d5f56dbfd1340f0ac91bf100d15fd82`. One copy is in the named volume at /work/artifacts/m_stripemoji.so, another in the private project workspace under preserved/. The official daemon digest remained `f5da9043281c04b7eed746712b8d5985f25bf5af38e182eb2f101fe219df4a79`.

Removed the isolated release, smoke, sanitizer and stock build trees, native binaries, profiles, fuzz corpus, scaling binaries and Python caches. apt-get clean lacked access to partial directories. The owning accounts cleared the package lists and verified empty partial directories. Immutable image layers remain. Only idle sleep remained before Podman stopped and removed the temporary container. Its idle process required forced termination after the stop timeout. No dedicated network was created. Kept the 996 MB development image, base image, source copy, evidence and stripemoji-work volume. Stopped the temporary rootless pause scope and disabled only the newly installed Netavark helper units. All 21 original services were running, zero failed units, unchanged firewall rule listings, TCP ports 22, 53 and 111 only. No test processes, containers or startup units remained.

| Measurement | Before Milestone 5 | Final |
| --- | ---: | ---: |
| RAM used / available MiB | 378 / 572 | 414 / 536 |
| Swap | 0 | 0 |
| Root used / available | 2.4 / 42 GiB | 3.42 / 40.60 GiB |
| One-minute load | 0.17 | 0.04 |

The workspace shrank from 185,532 to 4,308 KiB. Root usage fell from 3,767,140 to 3,583,624 KiB during final cleanup, about 179 MiB recovered. The retained image and installed dependencies account for ongoing storage. Memory snapshots include unrelated host activity. The earlier container restart instruction is superseded. Recreate the isolated container using the retained image and volume with the original run flags.

## Reproduction and next gate

Use the [Milestone 5 procedure](milestone-5.md#reproduction) in a fresh volume, including the fixture and UBSan builds. From the repository root inside that lab run these individually. The stock registration command reproduced the finding and exited 1.

```sh
timeout 900 bash tests/irc/stock_asan.sh
python3 -m tests.irc.stock51
python3 -m unittest -v tests.irc.test_wire tests.irc.test_link tests.irc.test_hooks
TEST_MODULES=/work/ubsan/modules TEST_SANITIZERS=undefined python3 -m unittest -v tests.irc.test_wire tests.irc.test_link
mkdir -p /work/artifacts
bash tests/irc/measure51.sh
```

On macOS the comparison used the following commands with a temporary output directory.

```sh
work=$(mktemp -d)
clang++ -std=c++17 -O2 -DNDEBUG -Wall -Wextra -Werror -pedantic -Isrc/engine src/engine/*.cpp tests/irc/scaling.cpp -o "$work/scale51"
"$work/scale51" expanded > "$work/mac51.csv"
```

Hold distribution for independent decisions on the stock sanitizer blocker, module combinations and line budget. After approval, Milestone 6 would document deployment prerequisites, compatibility exclusions, rollback, artifact verification, licensing and contrib packaging. No issue was submitted or release prepared.
