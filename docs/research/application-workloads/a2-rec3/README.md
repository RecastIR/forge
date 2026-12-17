# A2.REC.3 — Writable local calls at PE entry

**[Follow-up on `argv`](argv.md)** — Under a live allocation and
preserved parser state, all three permutation sites use signed indices
`1 ≤ a < b < c ≤ argc`. Recovery still lacks the lifetime and returning
effects needed to use this result. [Replay and controls](argv-replay.md)

**[Follow-up on `getopt_long`](getopt.md)** — All 54 fixed image stores
miss the cell. The size arm also needs an unsupported `strchr` call.
[Site ledger](getopt-writes.tsv) · [Checks and replay](getopt-replay.md)

**[A2.REC.3b update](frame-stores.md)** — Debug proves the stack interval
at `0x42a8`. The call at `0x3c88` still fails on the image effects of
`getopt_long` at `0x42a3`. Release still refuses `0x17901`.
[Checks, costs and replay](frame-replay.md)

**[A2.REC.3a](atoi.md)** established the managed `atoi` effect and stopped at
`0x42a8`. [Earlier checks and replay](atoi-replay.md)

## Original A2.REC.3 result

The original candidate establishes a local pointer
initializer but cannot prove that the bytes survive the earlier `atoi` call.
The partial group contains **no edge from `0x3c88` to `0x1aa50`**. Release
still stops at `0x17901`. A small PE with a provably clean prefix does
recover its guest body and nested import.

[Recovery rule](../../../program-architecture.md#writable-local-pointer-cells) ·
[Memory contract](../../../guest-memory-architecture.md) ·
[Replay and costs](replay.md) ·
[Prior measurement](../a2-int1/README.md#a2adm1--static-recovery-at-qrencodes-pe-entry)

## Measured revisions

| Snapshot | Commit | Tree |
| --- | --- | --- |
| [#146](https://github.com/RecastIR/forge/pull/146) | `fab92031d5f4a6d3765a818e89fe86d8411b059b` | `5e9df846534a93c2418b14cf4cc6da8c85668f2a` |
| [Recovery implementation](https://github.com/RecastIR/forge/commit/0d69ff1e711ddd318d2c518af95763c6efb8a055) | `0d69ff1e711ddd318d2c518af95763c6efb8a055` | `d07e552d68d9a2d23478eb821a63cddb82a63b67` |

The baseline adds only the A2.ADM.1 note to `cba2cf75`. The implementation
is its direct child. The archived inputs matched all 83 baseline and 85
candidate Git blobs. The compiler dependency files identified 40 and 42
first-party sources and headers, respectively. The candidate adds
`lift/local_call.cpp` and its header. Neither archive uses #129 or #133.

## What the observers saw

Both [private inputs](../../../../tests/differential/workloads/qrencode/images.json)
matched length and SHA-256 before and after read-only observation. Both are
AMD64 images with header entry RVA `0x14d0` and preferred base `0x140000000`.
Every invocation returned **1**, stage `lifting`, code
`LIFT_UNSUPPORTED_CONTROL_FLOW`. These are first refusals in recovery order.
No branch was executed.

| Image and site | Baseline | Candidate |
| --- | --- | --- |
| Debug, caller `0x3b7e`, block `0x3c76` | `CALL64r` at `0x3c88` has no complete validated IAT slot at `0x1c1e0`. | Same instruction. The local proof stops on unproved returning call effects at `0x3c5d`. Import slot and branch target are absent from the error context. |
| Release, caller `0x17400`, block `0x178eb` | `CALL64r` at `0x17901` lacks a same-block RIP-relative LEA or guarded read-only chain. | Byte-identical diagnostic. The reload at `0x178fc` reads `[RSP+0x38]` into RAX. This rule does not recover saved pointers. |

The [original observer](../a2-crt1/binding.cpp) records successful import
callbacks. A disposable second observer also traversed `fn.calls` in
`onFailure` or after completion and checked each site against its decoded
instruction. The original stream was an exact prefix and diagnostics agreed
for each pair. Streams repeated byte for byte. The group rows after the
failure context matched across revisions.

| Both revisions | Discovery events | Functions in partial group | Single-target guest records | External records |
| --- | ---: | ---: | ---: | ---: |
| Debug | 48 | 5 | 15 | 17 |
| Release | 4 | 18 | 16 | 17 |

* **Debug** — The ordered external record at `0x3c5d` binds
  `msvcrt.dll!atoi` via thunk `0x1aff8` and IAT `0x293c8` to
  `forge_rt_msvcrt_atoi`. This direct thunk bypasses the callback.
  Neither observer reports an import at `0x3c88`. No single-target guest
  record appears there, and the nested call at `0x1aa57` was not published.
* **Release** — The callback at `0x174dd` binds `msvcrt.dll!_stricmp`
  through slot `0x253b0` to `forge_rt_msvcrt_stricmp` with
  `ReadOnlyInputsExceptErrno`. This site had not reached the ordered call
  table when recovery stopped. There is no resolved call at `0x17901`.

Both [Debug](../a2-rec2b/evidence/candidate/Debug.jsonl) and
[Release](../a2-rec2b/evidence/candidate/Release.jsonl) ledgers matched
`llvm-readobj --coff-imports` for all 74 eager slots each. On each revision
35 matched active services, 5 matched CRT data cells and 34 had no match.
This static count is separate from discovered or published calls.

## Why the Debug proof stops

On the [invalid `-s` size path](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L1269-L1274),
the store of EAX at `0x3c62` covers `[0x1c014,0x1c018)`, disjoint from
`[0x1c1e0,0x1c1e8)`. ECX receives 2 at `0x3c7c`. The `MOV64rm` at
`0x3c81` and `CALL64r` at `0x3c88` use RAX. The complete, aligned writable
field has one DIR64 fixup and initial value `0x14001aa50`. The local body
at `0x1aa50` calls `__iob_func` through thunk `0x1af98` and slot `0x29350`.
These are independently checked file facts. The [inventory](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)
contains 37 such Debug candidates. Each needs its own proof.

Walking back through the disjoint store reaches the returning `atoi` call.
Its [original catalogue entry](https://github.com/RecastIR/forge/blob/a9bb72f80d12cb50c8a89451b5daa2da6dbd51aa/runtime/include/forge/service_signature.h#L436-L442)
has default `Unknown` effects. A resolved import and an input-only signature
cannot certify preservation. The runtime equality check remains a separate
fault boundary. Recovery leaves this site unresolved.

**Minimal reproducer.** `LocalCall.test_unknown_import_before_disjoint_store` in
[the original suite](https://github.com/RecastIR/forge/blob/a9bb72f80d12cb50c8a89451b5daa2da6dbd51aa/tests/integration/test_local_call.py#L165-L172) prepends
a direct `atoi` thunk with an input string to the [small PE](../../../../tests/fixtures/executable-local-call.s),
stores EAX to a disjoint global, and reaches the same adjacent pair. It requires
the earlier binding, refusal for unproved effects and absence of the guest
edge. Controls accept a clean prefix and a validated `_stricmp` return.

**Original follow-up, [completed in A2.REC.3a](atoi.md).** The open
question was whether `atoi` preserves private image bytes. The
[adapter](../../../../runtime/src/compat/crt/msvcrt.cpp#L338-L347) supplies
no end pointer. Its [shared helper](../../../../runtime/src/compat/crt/msvcrt.cpp#L188-L250)
can publish mapped errno on overflow. The
[original validator](https://github.com/RecastIR/forge/blob/a9bb72f80d12cb50c8a89451b5daa2da6dbd51aa/runtime/include/forge/service_signature.h#L189-L224)
required nullable inputs for the errno exception. Simply assigning that
declaration would fail validation.
Earlier calls, aliases, the proof budget and [pre-entry TLS callbacks](../a2-1/inventory.md#from-loader-to-process-completion)
remain independent obstacles. This observation does not predict a later stop.

## Synthetic proof and CPU-D9

The [support gate](../../../instruction-qualification.md#cpu-d9-instruction-support-pr-acceptance-gate)
applies to new or materially expanded instruction forms. This change expands
**source recovery** at the original PE entry. It composes the already decoded
x86-64 `MOV r64,[RIP+disp32]` and `CALL r64` with an existing
`RipRelativeRegister` guest site. It changes no instruction encoding,
operand or address width, prefix, ISA feature, lowering, ABI, oracle or
qualification claim. All 24 existing [gate selections](../../../../.github/workflows/ci.yml)
remain intact. None supplies an exact end-to-end claim for this sequence.

| Obligation | Executed evidence |
| --- | --- |
| Target, predecessor state and return | On the standalone fixture the baseline rejects `0x101a` as an absent IAT slot. The candidate records caller `0x1000`, MOV `0x1013`, CALL `0x101a`, guest `0x1021`, continuation `0x101c` and a present body. Its `0x1028` call resolves via `0x1040` and `0x20e8` to `forge_rt_msvcrt_iob_func`. A terminal variant never resumes. |
| Initial state, checked load and permissions | [The C++ contract](../../../../tests/unit/local_call.cpp) reads actual `imageBytes` at RVA `0x3008` for bases `0x140000000` and `0x240000000`. The qwords equal `0x140001021` and `0x240001021` respectively, checked against the exported entry. The Python test independently reads the raw qword, fixup and import thunk. The observer’s base argument alone only validates the base. |
| Live control and frame order | At both bases, verified unoptimized IR retains a writable range, checked eight-byte address resolution, a load into RAX, ECX = 2, a shared context, an argument read in the body and the nested adapter. The full-width equality’s match edge dominates the return-slot store, RSP write and guest call. Changing bit 32 of the live operand and folding the emitted comparison selects the failure block. That block writes only the result, reports `FORGE_RT_FAULT_CONTROL` and returns false. |
| Negative evidence | The suite checks bypasses, clobbers, other roots, stack reloads, unknown and overlapping writes, loops, late calls, callbacks, table edges, budgets, malformed cells, fixups and targets, loader writes and IAT priority. It also checks disjoint writes, another GPR, and the same result without export metadata. |

The [unchanged lowering](../../../../compiler/src/lift/lift.cpp#L815-L842)
owns register, flag, stack, continuation and fault semantics. No new
arithmetic, flag definition or target-dependent instruction behavior is
claimed. The predicate check is static. Neither a guest fault nor a successful
guest return was executed. No optimized, native, independent CPU or Windows
comparison was performed. Any future semantic expansion still requires the
applicable baseline, optimized and independent reference executions, defined
register and flag observations, memory and fault comparisons, case associations
and exact gate selections. No historical observation or comparison was removed.

## Memory and resource safety

The analyzed image owns the snapshot and import index. An attempt owns its
decoded graphs, prefix worklists and origin maps. Predecessor and caller
views last only for the synchronous walk. Replay retains site RVAs and
diagnostics, destroys the old discovery indices before clearing their records,
and rebuilds returns and incoming edges. The settled group owns the resolved
sites borrowed by its incoming index. The failure observer reads them in
scope. Checked section extents and widened interval ends protect qword and
store overlap checks. The cell stays writable throughout.

Each proof permits 256 positions and 256 predecessor edges. Eight lost-proof
replays disable further local admissions. Tests exercise both graph limits,
replay, failed construction paths, malformed backing and late invalidation.
ASan and UBSan covered the host compiler subset and contract driver exercised
by the synthetic cases. Prebuilt LLVM, the runtime and guest code were outside
that instrumentation. No allocation-failure or concurrency campaign ran.

This is author self-review. The [replay](replay.md) records checks and
limitations. We skipped provisioning, a full Forge build, native product
creation, guest execution, hosted workflows and qualification.
All execution and redistribution holds, quarantines, failed #132, frozen
#129 and #133, and existing claims remain in force.
