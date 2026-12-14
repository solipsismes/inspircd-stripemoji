# Performance and line limits

**Use 512 bytes per IRC line by default.** Consider up to 2048 only after measuring local latency, queueing and memory under representative load. The line budget includes protocol overhead. Larger limits fall outside this recommendation.

## Packaged daemon

The [AMD64 lab](milestone-5.md) measured ten warm-ups then three runs of 100 sequential commands per case and configuration. These are client round trips including server processing, in microseconds.

| Traffic | Baseline p50 | Enabled p50 |
| --- | ---: | ---: |
| ASCII | 72.61 | 70.91 |
| Sparse emoji | 114.42 | 110.19 |
| Dense emoji | 77.67 | 122.69 |
| Formatting | 72.05 | 208.56 |
| URL-heavy | 72.22 | 114.69 |
| Linked | 139.95 | 193.35 |

The shared VM, CPU cap and scheduling stalls affected tails and throughput. Small differences do not establish a speedup. These samples cannot size a different server.

## Standalone engine

The [formatting sweep](milestone-5.1.md) took the median of three sweep medians, with two warm-ups and 15 samples per size. AMD64 GCC measured 276.7 µs at 512 bytes and 1087.5 µs at 2048. AMD64 Clang measured 209.0 and 842.2 µs respectively. macOS ARM64 Clang measured 97.6 and 388.0 µs. Payloads and timing boundaries differ from the daemon tests.

Fixed trie depth and monotone scans bound source-level work linearly for pinned data. Output storage can grow linearly with input size. A 32 to 64 KiB formatting jump on AMD64 remains unexplained. Operation counts cannot predict cache behaviour, CPU frequency or wall time. See [ARM64 measurements](milestone-4.md) and [reproduction](testing.md).
