# Troubleshooting

| Symptom | Check |
| --- | --- |
| Module missing from `/MODULES` | Read the rehash response and service journal. Confirm the active include, file permissions, module path and exact package fingerprint in [INSTALL](../INSTALL.md). |
| Load fails with ABI, version or missing symbols | Keep ingress drained. Restore the previous matching build or rebuild in the pinned environment. Do not bypass the loader check. |
| Emoji survive | Test `a😀b` from a local ordinary account to another ordinary account. Check the sending server, service metadata, CTCP framing, presentation style and handler order. |
| 412 or silent NOTICE | Check for an empty or whitespace-only result. A local client may still display its own outgoing line. Verify at a separate receiver. |
| URL error on ordinary text | Separate emoji from dotted words, numbers, links and punctuation with spaces. See [recognition boundaries](safety.md). |
| Unsafe edit | Retry with plain formatting and a separate line for commands. Check the active fantasy prefix and rehash status. Persistent failures may indicate resource pressure. |
| Echo differs from receiver | Check original-echo policies and later moderation. Test channel history from a fresh join. |
| Latency increases | Compare locally with the same traffic and module set at 512 bytes. Review [timing limits](performance.md). |

Use synthetic messages for diagnosis. Record the package revision, module hash, target type, mode and expected versus observed replies. Exclude private chat and configuration secrets. Follow [reporting guidance](../SECURITY.md) for sensitive findings.
