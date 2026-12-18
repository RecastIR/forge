# Saved imports and switch recovery · A2.REC.5-Release

**All 13 saved calls survived final revalidation. The recovered group
published 0 of 13 at each base.** The compiler partitioned the caller into
131 blocks with all three switches. Its ordered scan reached an earlier
`CALL64m` at `0x1749c` and reported `no complete validated IAT slot at
0x18170`. None of the saved sites had entered the caller's call map.
This is the stopping point for this assignment.

[Per-site ledger](ledger.txt) · [Observer costs](times.tsv) · [Replay](replay.md) ·
[Saved import contract](../../../program-architecture.md#stack-saved-ordinary-imports) ·
[Branch contract](../../../program-architecture.md#bounded-indirect-branches)

## Review corrections

The tables and ledger below describe the [original checkpoint][checkpoint].
Its observer checked the decoded JA and the partitioned JMP targets. The
retained logs cannot establish that both JA edges survived partitioning.
The revised [observer](group.inc) and [synthetic test][unit] share a
[guard check](../../../../tests/support/switch_guard.h) that reads both
successors in order and requires their destination blocks. The test removes
each edge, swaps the pair and removes the in-range block on graph copies.

The saved-call regressions also remove the RAX data and mark stores
independently from disposable IR. The intact stores must precede the seed
guard and use the same `[RSP+56]` location as the checked reloads. Separate
PE controls keep the original import error visible through dependent calls,
including a dependency that runs against address order. These checks use
synthetic inputs only. They do not update the private observation.

## One settled attempt per base

The private input was the [pinned Release PE][pin], 483,138 bytes, entry
`0x14d0`. The table below follows caller `0x17400` from that entry. Each
row uses the final notifying pass, 2 of 2, of one ordinary trace. The
first pass was quiet. Neither pass required a retry. The ASan/UBSan
replicas agreed byte for byte. All addresses below are hexadecimal RVAs
except the selected guest bases.

| Compiler | Base | Switches staged / validated | Bound | Revalidated | Blocks | Published | First refusal |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| [#152][base] | `0x140000000` | 1 / 0 | 0 | 0 | 0 | 0/13 | `17901` |
| [#152][base] | `0x143210000` | 1 / 0 | 0 | 0 | 0 | 0/13 | `17901` |
| [Candidate][candidate] | `0x140000000` | 3 / 3 | 13 | 13 | 131 | 0/13 | `1749c` |
| [Candidate][candidate] | `0x143210000` | 3 / 3 | 13 | 13 | 131 | 0/13 | `1749c` |

The baseline staged the first switch and bound the original import call
at `174dd`. Its unsupported `CALL64r` at `17901` in block `178eb` stopped
discovery before partition. The ledger prints zero for an absent diagnostic
slot. Both stream digests agree with the
[earlier compiler observation](../a2-crt4/README.md#measured-recovery).

The candidate staged the first switch, bound `174dd`, then bound all 13
saved sites. The byte and dword switches added their predecessors **after**
those bindings. Recovery recomputed each proof on that graph, validated
all guards and partitioned. It then scanned the blocks in order. A
deferred binding error at a lower RVA became the first diagnostic,
`LIFT_UNSUPPORTED_CONTROL_FLOW` at `1749c` in block `17493`. At failure
the partial group contained 18 function records. The only published calls
in `17400` were guest sites `17435` and `17458` and the `atoi` thunk at
`17484`. Even the seed `174dd` lay beyond the scan.

A binding observer reports successes during discovery. A final event
requires the same slot and activation offset from a new query with the
original dependency order. Publication counts distinct requested
instruction RVAs in `group.functions().at(0x17400).calls` at the failure
callback. The [checker](compare.py) takes all stages from a single trace
per configuration and keeps the final pass isolated. Two separate
executables without trace hooks cross-check the binding stream and group.
The checker rejected 15 mutations of captured logs, including omissions
with the quiet pass left intact, a duplicate proof, a different destination
and a fabricated publication.

## What the graph proved

| JMP | CMP and unsigned JA | In-range evidence | Table / load | Default | Slots / targets |
| --- | --- | --- | --- | --- | ---: |
| `17478` | `17466` EAX ≤ 118, `17469` | Dword self-copy, RDI from `17424` on every path | `1ae80` / `17471` | `17976` | 119 / 20 |
| `175d2` | `175b9` AL ≤ 41, `175bb` | `175c1` LEA preserves AL, MOVZX EAX,AL discards dirty upper bits | `1b05c` / `175cb` | `1799a` | 42 / 5 |
| `178e9` | `178c8` dword ≤ 13, `178cf` | `178d5` reloads `237a4` into EAX with only JA intervening | `1b104` / `178e2` | `17d09` | 14 / 12 |

The live dword has private managed backing. Each arrival compares it
again. A write from 13 to 14 between reads would put the indexed read at
`1b13c`, beyond the table, before any target comparison. The recognizer
excludes such a path and independent entries after CMP. The last JMP
has no fallthrough into the adjacent call path.

The observer validates each base. Recovery itself uses RVAs. At each
base, the checker compared all 175 signed little-endian words from the
image with [#133's recorded slots][csv], the scheduled destination vectors
and the partitioned successors, index by index, including duplicates.
It checked `base + table + signed word == base + destination` and hashed
the ordered signed dwords and guest qwords separately. Synthetic lifting
also checked the actual IR at both bases. The private observation stops
at source recovery.

The value walk traced the ordinary `msvcrt.dll!_stricmp` slot `253b0`
through load `174d1` and store `174d8`. With entry RSP `E`, the frame
analysis found `S = E − 152` and a checked lower bound of `E − 160`.
The save occupies `[S+56, S+64) = [E−96, E−88)`. The seed's return
push is below S. Its home and argument slots end before the save.
The [declared effect](../../../runtime-architecture.md#returning-service-effects)
permits writes only to the separately owned errno cell. The first reload
`178fc` feeds `17901`. Each subsequent proof crosses the seed and only
the previously bound saved calls, through `17f0e` → `17f13`. The ledger
lists every pair for both bases. No call supplies its own preservation.

| Work per notifying pass in this caller | Initial | Final |
| --- | ---: | ---: |
| Value states / predecessor visits, total | 663 / 663 | 663 / 663 |
| Largest value query, limit 256 / 256 | 93 / 93 | 93 / 93 |
| Crossed earlier service calls | 91 | 91 |
| Frame positions / charged visits, total | 1,910 / 3,495 | 4,134 / 8,164 |
| Largest frame query, limit 1,024 / 4,096 | 201 / 389 | 318 / 628 |

The [offline replay](../a2-rec4-guard/README.md) predicted 13 conditional
identities. Its 9, 16, …, 93 value counts match both phases. Its 237 / 273
final source-frame slice counts a different walk. Production also charges
activation origins, return witnesses, predecessor collection and forward
propagation. The two costs stay separate. Recomputing on demand avoided
a persistent cache and its invalidation across graph changes.

[#129][f1] reached 13 provisional bindings before `175d2`. [#133][byte]
provided historical byte-guard controls. The audit reproduced the
recorded inputs and results before any compiler edits. Neither frozen
branch was built or integrated. The candidate used the current binder,
frame analysis, checked return model and table reader. Neither #155 nor
#156 is a dependency. The overlapping recovery and test files require
separate integration review if those drafts advance.

## Synthetic evidence and CPU-D9

The [fixture][fixture], [variants][variants] and [C++ checks][unit] put
all three switches and the entire chain in one caller. Both orders publish
13/13 at both bases. Delaying a producer behind a new callee changes
the order of the switches relative to binding. Reversing the final query
order in a disposable synthetic build gives identical proofs and group
output. Withholding the seed's preservation gives zero saved bindings.
Using a separately certified seed and withholding the first saved call's
effect gives one. The next call fails in both controls.

The controls cover partial writes, unknown aliases, changed stack depth
and reuse, overlapping home and argument slots, unknown or ambiguous
effects, self-dependencies, late origins, resumed calls, restored branches,
wrong byte lanes, selector changes, bypasses, malformed destinations and
table ownership. Both value limits accept the boundary. Exhaustion stops
before allocating a 257th state or charging a 257th edge. The frame limit
is independent.

[CPU-D9](../../../instruction-qualification.md#cpu-d9-instruction-support-pr-acceptance-gate)
assessment follows the existing source-recovery boundary. This composes
existing AMD64 MOV, CMP, JA, LEA, MOVZX, MOVSXD, ADD, register JMP and
register CALL forms. No encoding, prefix, width, execution semantics,
calling convention or lowering changed. The new restrictions apply to
which control-flow sequences can be proved. There are no new
`--require-qualified` selections. The [24 existing selections][ci],
observation contracts and associations are unchanged.

Verified unoptimized IR checks the stack reload and marks, checked IAT
read, full-width equality before the push, RSP update and service, and
control fault without frame mutation. The comparison, reload and indexed
read stay separate and ordered. Each switch consumes the 64-bit ADD
result, has a fault default for mismatched addresses and passes ADD
carry to each case. These are static checks. No independent Windows
or Unicorn execution, optimized differential comparison, runtime test,
full build, repository-wide lint or sanitizer suite, hosted job, or
qualification was performed. No application admission follows.

## Memory and Resource Safety

- The image owns the parsed snapshot, immutable binding index and section
  data. The table reader checks ranges with widened endpoints, including
  zero-fill, before relying on the two live reads. It owns its initialization
  data and retains no guest pointer across a branch. Malformed, truncated,
  relocated, shared and writable-table controls exercised refusals.
- Each recovery attempt owns its staged CFGs, resolutions and dependency
  order. The synchronous proof borrows them and the service catalogue.
  Query-local maps and worklists own values and instruction keys. Replay
  destroys the old graph indices before clearing their owners and retains
  only refusal evidence and retry state. Rechecks precede instruction
  moves. Late edges, callbacks and both exhaustion paths exercised this.
- The synthetic IR test keeps its context, module and dominator tree alive
  in that order. ASan and UBSan instrumented the focused host probes and
  compiled Forge sources for PE parsing, analysis, recovery and synthetic
  IR generation. The private probes exercised recovery only. System and
  prebuilt LLVM libraries were outside instrumentation. No generated
  guest body or native service was executed.

The [replay record](replay.md) gives exact revisions, checks, resources
and limits. Keep all holds. The next decision is whether to authorize a
separate study of the first ordered refusal at `1749c`.

[pin]: ../../../../tests/differential/workloads/qrencode/images.json
[base]: https://github.com/RecastIR/forge/commit/1269f9182dd6345993101a90b4e0402c195eb122
[candidate]: https://github.com/RecastIR/forge/commit/d628e06b9d570751ed9340e0ee2153fd4b18a55c
[checkpoint]: https://github.com/RecastIR/forge/tree/2884f0da361943aca0b51c1004eddfbb39d00ee7/docs/research/application-workloads/a2-rec5-release
[f1]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/application.md
[byte]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/README.md
[csv]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/tables.csv
[fixture]: ../../../../tests/fixtures/executable-saved-import.s
[variants]: ../../../../tests/integration/saved_import.py
[unit]: ../../../../tests/unit/local_call.cpp
[ci]: ../../../../.github/workflows/ci.yml
