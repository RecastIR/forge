# BUILD.1-V retained attempts

These archives preserve attempts separately. The original sibling
`python-preflight`, `go-preflight` and `go-preflight-reviewed` directories remain
unchanged.

| Attempt | Record | Meaning |
| --- | --- | --- |
| Pinned Linux producer and replay | [linux-pinned-runner.json](linux-pinned-runner.json), [archive](linux-pinned-runner.tar.gz) | Exact published source; test/vet/build succeed, actual execution and replay correctly remain blocked for native qualification. |
| Native macOS attempt | [native-attempt-1.json](native-attempt-1.json) | Selected GitHub run remains queued at the retained observation; no native capture exists yet. |
| Initial bootstrap metadata failure | [linux-bootstrap-failed.json](linux-bootstrap-failed.json), [archive](linux-bootstrap-failed.tar.gz) | Unpublished local development producer; compilation succeeded but build metadata qualification failed. Preserved as failed. |

The pinned archive contains `capture/` (including its actual compiled producer,
source snapshots, manifest, raw command records and blocked receipt) and
`validation/` (test/vet/run/replay commands, raw streams and outcomes).

The archives have external SHA-256 and length records. Use the trusted source at
the recorded revision and the pinned Go toolchain when replaying. Do not execute
an archived producer merely to inspect it. `-verify` reads bytes and Go metadata;
a valid blocked receipt exits 2 and never qualifies native mechanisms.

Hosted workflow artifacts retain attempt-specific run/attempt/revision identity.
Native mechanism qualification requires completed O0 and O2 captures plus
independent replay and the separately successful hosted Go test/vet stages.
