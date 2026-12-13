# Independent omission controls

All eight omissions were detected on 2026-12-13. The [runner](omissions.py)
uses the Dev build of the candidate based on
`827e96d753a96bbbc25a75735c802431c7b38947`. The [ledger](omissions.json)
identifies the source snapshots, each modified source and the six synthetic
PEs by SHA-256. The host ran macOS 26.7.3 (25G342) on ARM64 with Apple clang
21.0.0, LLVM 23.1.5 and Python 3.12.16.

## Observations

Each ordinary CLI refusal preserved the preceding output and reported
`LIFT_UNSUPPORTED_CONTROL_FLOW` at the exported `CALL64r` (`ff d0`). The
unmodified recovery observer published no external call there. With the
specified omission, recovery incorrectly published the final call through
`KERNEL32.dll!GetLastError` at slot `0x2090`. This is publication in the
recovered graph. No mutated PE was linked into a native product or executed.
Each modified observer also matched the original observer on the positive
`saved` fixture.

| Omission in private observer | Ordinary result and distinguishing evidence |
| --- | --- |
| Treat a path reaching the prologue without a save as grounded | `missing_init` refused at `0x1031`. One branch bypassed all calls and the save. The other supplied the otherwise valid IAT identity. |
| Walk past an overlapping nondefining store | `partial` refused at `0x102c` and `overlap` at `0x102f`. The former touches the last byte. The latter crosses the start. |
| Permit a bound service with `Unknown` effects | `across` refused at `0x102f` after a direct register call to GetLastError. |
| Ignore a failed saved-proof recheck | `split different` and `split resumed different` first resolved the final call provisionally. They lost the proof at `0x1041` and `0x1046` respectively when an incoming path supplied another IAT slot. The second path required a guest helper to return. |

Four other variants ran the [recovery contract](../../../../tests/unit/recovery.cpp).
Each exited 1 with exactly the expected failure and empty stdout. Both the
configured and freshly recompiled unmodified contracts passed. These tests
supply controlled proof inputs, including parallel predecessors and a
disconnected cycle, to the actual walk over LLVM-decoded instructions.

| Private change | Observation |
| --- | --- |
| Ignore missing managed stack separation for the errno exception | The proof helper claimed preservation for a comparison at RSP + 56 without the required evidence. No invalid runtime occurrence was created. |
| Allow state 257 | With 254 NOPs the wrong refusal appeared. The walk reached the edge limit after admitting an extra state. The stage-specific assertion caught this even though recovery still failed. |
| Allow edge 257 | The walk incorrectly succeeded with 254 parallel dispatch entries and only four distinct states. |
| Accept an ungrounded cycle whenever another path supplied a slot | The mixed orphan and initialized join incorrectly succeeded. The pure orphan and a loop carrying an established definition serve as controls. |

The unchanged suite also checks equality at both 256 limits, duplicate
edges in the target-register phase, and direct-register acceptance with
257 parallel edges. The [native executable suite](../../../../tests/integration/test_executable.py)
checks the live target independently by changing bit 32 of the reload.
That execution check is outside this static runner.

## Reproduction

Use the existing macOS Dev Unix Makefiles build with `forge` and
`recovery_contract` built and its `fixtures` CTest setup complete. Put the
provisioned LLVM tools and Python on PATH. From the repository root run

```bash
set -euo pipefail
d=docs/research/application-workloads/a2-rec2b1
mkdir -p build/tmp/rec2b1/omit
python3 -B "$d/omissions.py" >build/tmp/rec2b1/omit/result.json
cmp "$d/omissions.json" build/tmp/rec2b1/omit/result.json
```

The runner reads the generated compile flags, contract link line and CTest
fixture arguments. Set `BUILD_ROOT` to the parent of `dev` for an isolated
build. It compiles the unmodified contract, walk and CFG once
and replaces one exact source fragment per variant. Both consumers of the
inline effects helper are recompiled for each header change. The explicit
objects precede the unchanged core archive. All variants use the same
link inputs and sequential commands with bounded waits. Scratch directories
under `build/tmp/rec2b1/omit` are released on exit. The normal sources,
Dev products and qualification gates remain unchanged by the runner.
