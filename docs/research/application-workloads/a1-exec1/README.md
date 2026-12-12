# A1.EXEC.1 selected-root workspace candidate

**Disposition: workspace observations pass; ordinary qualification is blocked.**
The [fifth ordinary allocation](hosted-qualification-fifth.md) timed out in
Sanitize `guest_process` after 120.035 s. Dev passed 88/88 and Sanitize
passed 87/88. Release differential passed 82/82 and all 26 mandatory
negatives passed. Debug differential did not run. All 19 ordinary and five
managed selections remain blocked without a Sanitize producer. EXEC is frozen
pending [CI.6a review](../../compilation-validation/ci6/README.md) and
separately authorized implementation and qualification.

Accepted main `4f6690db7b742966c0aa8b4ab2b79e0f8349161c` now supplies the qualified
CPU2 forms. The [main reconciliation](main-reconciliation.md) retains both tasks'
contracts and evidence. The [authorized activation](contract-activation.md) installs
the exact 29 proposed successors and resolves all 13 stale-binding test failures.
All 17 affected regression groups pass. The [fourth ordinary allocation](hosted-qualification-fourth.md)
tested the integrated producer `28aba557c6a698d7d8940e580544a0a6fefa8b88`.
Dev and Sanitize each passed 88/88 CTests; all four native workspace variants
passed and matched actual same-PE Windows observations. Debug `arithmetic/flag_sbb`
O2 left process-group retirement unconfirmed after an `Operation not permitted`
probe, so Sanitize and the mandatory regression gate failed. That attempt was never
retried. PR #106 remains draft and unmerged.

The [A1.EXEC.1b investigation](retirement-investigation.md) leaves the cause
unresolved. The separately authorized [Darwin diagnostic](retirement-diagnostic.md)
confirmed all four retirements without reproducing EPERM. The original failure,
owner and qualification contracts remain unchanged.

The third authorized ordinary run remains a historical failure. GitHub cancelled
Dev and Sanitize before assigning runners, citing macOS ARM64 capacity. Presets/quality
and independent Windows fixture references passed, but both native differential
configurations and their mandatory negative-test stage were not run. See the
[complete third outcome](hosted-qualification-third.md). A subsequent conditional
failed-job rerun authorization is [blocked at preflight](failed-job-rerun-preflight.md):
cancelled-job selection and the exclusive allocation window remain unconfirmed.
No rerun was triggered. The exact shared test-only correction is admitted and locally validated;
its [provenance and authorization](authorized-correction.md) are retained. The
[first](hosted-qualification.md) and [second](hosted-qualification-second.md) failed
allocations remain unchanged. No observations are combined to claim qualification,
and this record claims no A1.2 execution.
The inspected baseline and isolated branch parent are
`d180526b10b5eab2ec470d9bc9688802b03aa2af`. A1.CPU.1 publication
`89df75344d55374f1735dd65ab166b4727455cef`, qualified producer
`266b3377029bb005b3edf36969c9b497425c5a00` and ordinary run
[48685094788](https://github.com/RecastIR/forge/actions/runs/48685094788)
remain historical identities, not this candidate's producers.

Inspected authorities include AGENTS.md, the design/runtime/guest-memory guides,
function-entry and managed-process contracts, differential/process ownership,
accepted INT.2 decisions (including INT2-D05), A1.1 contract and A1.2 handoff,
A1.CPU.1 qualification and CI.5 budgets. The original candidate consumed no
A1.CPU.2 instruction implementation; its shared synthetic-test file was the sole
authorized exception. The current reconciliation consumes CPU2 through accepted main.

## Exact bounded contract

The accepted API mechanism is unchanged. Host owner creates an instance and thread,
obtains the generated descriptor, and registers it. A stackless observation activation
validates and copies the whole workspace in, then independently reads initialized bytes
and leaves. The existing generated checked selected-root entry receives `(case, guestVA)`;
it owns its activation, checked stack, marks, shadow space, return slot, nonvolatile
preservation and recovered direct/nested calls. After return, a fresh stackless activation
reads the same attached image and leaves. The host retires registration, thread and
instance before its process owner confirms retirement. No observation token spans the
selected-root call or is reused after leave.

The integer guest pointer is `descriptor.base + workspaceRva`, checked for overflow,
image reservation extent and the workload's four-byte alignment. Checked copies prove
actual byte backing and read/write permissions independently on every transfer.
A reserved range is insufficient. Metadata is borrowed only while the module and
registration remain live. The host never reads or writes `row.bytes` directly.

For A1 the root RVA is `0x1530`, ECX is the u32 case ID, RDX is the u64 guest pointer,
and architectural EAX is the independently captured low 32 bits of the actual return.
The entire workspace is 11,184 bytes:

| Offset | Size | Observation |
| --- | ---: | --- |
| 0 | 4 | stored status |
| 4 | 4 | full Adler-32 checksum |
| 8 | 32 | leading guard |
| 40 | 11,111 | complete payload including unused suffix |
| 11,151 | 32 | trailing guard |
| 11,183 | 1 | reserved byte |

The input authority remains `tests/differential/workloads/zlib-adler32/corpus.json`
(SHA-256 `36d3dbc9397752b857d2b61dfca6a391bbaa3ff79c1200fda5ab7727cefc8bf6`)
and its existing `corpus.py`. Native reconstruction checks every full payload hash,
seeds status/checksum to all ones, guards to A5/5A and reserved byte to CC, and follows
the original case order. There is no new active corpus definition.

`workspace.py` owns input encoding and observation validation under the existing
differential owner; `tests/support/workspace.cpp` owns only bounded host transfers
and invocation. WSV1 captures exact input/readback and raw 64-bit return. The A1
serializer takes those actual observations, projects return low32, and emits the
unchanged little-endian A1V1 format: magic, case, returned status, stored status,
checksum, leading guard, complete payload, trailing guard. Each record is 11,195
bytes; ten records are 111,950 bytes. The reserved byte stays in native readback
and is checked independently. The adapter does not calculate an expected checksum,
repair output, or substitute original input for failed readback.

## Backing and ownership assessment

`image_memory.cpp` emits descriptor rows and the scalar resolver from the same
image plan. Mutable rows use the generated writable storage; unknown dynamic
addresses select the eligible image data intervals, including zero-filled .bss.
The full-section storage may contain excluded holes; only published rows grant
access. `execution_context.cpp` calls the descriptor accessor and owns exactly
one execution enter/leave. `memory.cpp` preserves the checked guards. Runtime
registration/copy and existing checked-memory tests retain authority over fault
precedence, whole-range preflight, destination atomicity, last error and invocation
association. No production compiler/runtime code or optimization policy changes.

| Resource | Owner / borrowers and retirement |
| --- | --- |
| Instance and thread | Observer; thread used only in its owning live instance; explicit destroy statuses retained |
| Descriptor, rows, writable storage | Generated module; runtime borrows while attached; one original writable claim occurrence |
| Input/output buffers | Observer-owned disjoint arrays; no aliases to guest storage, marks, metadata or fault output |
| Observer activation | Observer enters/leaves each time; no escaped native byte pointers |
| Guest activation, stack, marks | Existing generated entry; nested guest calls stay within it |
| Executable and process | Existing native differential owner; closed input, bounded streams/deadline, process-group retirement |
| Windows reference process | Existing Job-object owner; no new launcher or signal recovery |

One admitted occurrence serves all cases. Detach or instance destruction does not
release its writable claim for arbitrary reuse. Fresh independent controls use
fresh isolated processes, which obtain fresh module backing. Main observation
cases do not rebuild or replace backing. Serial ownership stops future entries,
settles active borrows and retires in order. Cleanup failures remain failures even
when the guest returned valid bytes.

## Fixture and controls

The linked `workspace_case` leaf has 31 instructions, using existing MOV/MOVZX,
ADD, XOR and RET forms, with zero reachable imports. Explicit assembly freezes
the forms; `workspace_shape.py` checks the linked body. The selected graph and
actual instruction bytes are retained in local receipts. It reads both dword
fields, qwords in the payload and across guest page boundaries, both guard
regions, payload endpoints and reserved byte. It produces a full64 return from
those bytes, stores an independently specified status, and stores a different
checksum-like value. Every other byte must remain unchanged. Four different
complete initializations run through the same admitted occurrence.

Positive observations cover all 11,184 bytes, initialized-data dependence,
independent returned/stored values, high result bits, payload/unused suffix,
guards, reserved byte, repeated reinitialization, rebasing and baseline/O2.
The fresh controls additionally verify initially zero-filled published backing.

Native adverse controls exercise busy detach/entry; host capacity and access
direction; zero length; unsigned overflow; unmapped and read-only access; crossing
an incomplete interval; first failing address; unchanged destinations after failed
copies; foreign thread/instance and wrong invocation; retired invocation and
repeated leave; detached entry and retired writable claim; repeated detach and
last-error preservation. Truncated input and invalid workload alignment must exit
2 before execution. Alignment is a workload condition, not a ban on unaligned x86
loads: the fixture intentionally reads unaligned qwords.

The actual acceptance boundary rejects corrupted high/low returns, stored fields,
checksum bits, consumed/unused payload, both guards, reserved byte, missing/truncated/
duplicate/reordered records, stale initialization, duplicate/reordered lifecycle
metadata, mismatched producer identity and unconfirmed cleanup. Independent Windows
reference controls test producer identity, PE join, exact streams and Job settlement.
Synthetic controls are labeled as such and are never Windows execution evidence.

A generated guard trap is terminal. It retains `invoke_begin` with no return/readback
or claimed in-process teardown. The process owner must confirm termination separately;
that confirmation cannot promote the trap into a semantic observation. Input,
registration, entry, initialization, invocation, readback and cleanup phases remain
attributable. Native launch, timeout, cancellation, signal, harness/observer and
unconfirmed cleanup outcomes retain the existing INT2-D05 process classifications.

## Frozen Release applicability

Both frozen PEs rebuilt byte-identically through the existing A1.1 recipe:

| Configuration | SHA-256 |
| --- | --- |
| Debug | `bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f` |
| Release | `cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f` |

Release checked IR at RVA 0x1530 verifies and realizes to ARM64 in baseline and O2.
The generated descriptor has 12 rows and SizeOfImage 151,552. At base `0x140000000`,
its writable .bss row `[base+0x8000, base+0xac4c)` includes the entire workspace
`[base+0x8040, base+0xabf0)`, including reserved byte at `base+0xabef`. The row uses
`@image_8000`, a zero-initialized 11,616-byte backing allocation. The excluded
four-byte interval beginning at 0xac4c is outside the workspace. Immutable row
`[base+0x5000, base+0x5100)` covers the 160-byte case table. Both exact extents are
checked against emitted rows; SizeOfImage alone is never used as proof.

A second selected base `0x180000000` also emits/verifies and realizes; fixture
execution checks rebased binding dynamically. The checked entry signature is
`i64(ptr instance, i64 thread, i64 case, i64 guestVA)`. Release therefore has a
statically compatible observation route. The fourth allocation's supplemental
static refresh confirmed these extents and baseline/O2 objects at both bases on
the integrated compiler. Neither frozen PE is executed here; CPU2's five forms
are now qualified in accepted main, while exact Debug workload comparison remains
an A1.2 obligation. Original PEs/corpus/Windows driver
are unchanged. Whole-image CRT imports do not enter the selected zero-import graph.

## Qualification and A1.2 handoff

[Original authorized transitions](contract-transitions.json) retain all historical
objects: 19 observation successors and 24 dependent form-digest transitions. The
qualified IMUL claim, thirteen earlier ordinary claims and five managed claims keep
their obligations and reference policies. No instruction claim is added for this
harness. The new MEM/EXEC route is gated by existing ordinary case coverage plus
mandatory same-PE Windows evidence, complete workspace receipts and adverse controls.
The inventory retains its original proposal label; the subsequent authorization
and exact approved digests are in the [hosted record](evidence/hosted-run.json).
Source matching or a structural pass is not native qualification.

The [second-run record](hosted-qualification-second.md#shared-ownership-and-scheduling)
retains the original eleven overlaps with CPU2 and `.a1exec1.v1` successors.
The subsequent [main reconciliation](main-reconciliation.md) and
[authorized activation](contract-activation.md) preserve both task histories and
install exactly 29 `.a1exec1.v2` successors and 29 dependent form transitions.
All 372 predecessor objects remain; 96 active source bindings match the integrated
candidate. No instruction obligations or comparison/cleanup rules were weakened.

All five authorized ordinary allocations have settled. Their observations and
failed acceptance remain separate. CPU2 overlapped the second allocation; the
third and fourth had no overlapping workflow. The old conditional failed-job
rerun remains unconsumed and cannot qualify the integrated revision. The fourth
and fifth runs each used separately authorized fresh allocations. No further
allocation, rerun or implementation correction is authorized. Existing CI.5 grouping,
execution budgets/watchdogs, runner assignments and all 24 mandatory selections
remain intact.

A1.2 still requires successful corrective ordinary qualification and all retained
ordinary/managed acceptance. Actual native macOS ARM64 baseline/O2 observations and
independent Windows x64 fixture captures passed the first run, whose quality failure
blocks its acceptance. The second run's Release observations passed, but its failed
Sanitize stage prevented Debug and aggregate qualification. The corrected third run
has no Dev/Sanitize native observations because neither job acquired a runner. The
fourth run supplies complete native/Windows workspace observations, but its Debug
SBB process-owner failure blocks ordinary acceptance. In that fourth run,
all 19 ordinary selections failed closed and all five managed selections
qualified. The fifth run's independent timeout blocks both sets. The five
CPU2 forms remain historically qualified in main. The fourth failure stays
unresolved under Disposition D. A1.2 requires CI.6 closure and separately
authorized successful ordinary qualification. A1.2 must then build each
native product from its exact frozen PE, use the same corpus and this adapter, and
execute the original Windows PE normally under the existing reference process owner.
It must retain raw A1V1 streams, separate native reserved-byte evidence, exact
producer/configuration identities and successful settlement. All corruption/identity/
cleanup controls remain mandatory. Release checksum equivalence and Debug execution
are empirical questions for A1.2, not conclusions from static applicability.

Unsupported neighbors remain arbitrary allocations, overlapping mapping publication,
independent reuse of generated writable claims, concurrent guest calls, callbacks,
async I/O, general heap, general PE loader/CRT startup, TLS and exception recovery.
See [local validation and resource report](validation.md) for actual results and limits.
