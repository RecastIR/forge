# A1.CPU.2 — qualified exact memory operands

**CPU-D9 passed for all five instruction claims** in
[ordinary run 48860423553](https://github.com/RecastIR/forge/actions/runs/48860423553),
attempt 1. All 16 jobs passed. The existing qualification owners report all 24
required selections qualified: these five forms, the exact IMUL claim, thirteen
prior ordinary claims and five prior managed claims. This qualifies the declared
instruction scope, not the zlib application or general memory arithmetic.

## Producer and maintainer update

The maintainer merged current main into the published task branch and triggered
this third ordinary run, then reported that all checks passed. The agent did not
dispatch this run, retry an earlier attempt, or request another native allocation.

- Inspected base: `d180526b10b5eab2ec470d9bc9688802b03aa2af`.
- Current main: `699f6fab47661722377cbd0d5a6c012d49cde258`.
- Initial implementation: `5e3f94165321bb267db0ddc40a7d5255fa4d47a5`.
- Corrected source: `617634ed6cfe74433b3f05ec23661dcac71be663`.
- Previous records head: `933e82952a75e6c735780c05aee186c8bf167aa8`.
- Maintainer's merge/trigger: `b525d26583142db1126f88bd7ae0f0af5abcdfd6`.
- Actual tested merge: `290427658748eb547a7c3d1cd7c9d675f8d0250a`.
- Identical candidate and tested tree: `58882fdea31572251d8cb642d7c140e45507719c`.

The maintainer merge adds only fifteen existing TOOL.2a research files. It changes
no production code, fixture, observer, qualification contract, workflow, test
inventory or watchdog. All 93 active source bindings remain unchanged. No contract
successor is required for this merge or the subsequent records-only publication.
Both earlier failed runs remain immutable and independently attributable.

## Exact CPU-D9 results

| Instruction claim | Required obligations | Passed configuration cells | Result |
| --- | ---: | ---: | --- |
| `x86-64.and.m32-imm32` | 10 | 68 | qualified |
| `x86-64.cmp.m32-r32` | 10 | 68 | qualified |
| `x86-64.cmp.m32-imm32` | 10 | 68 | qualified |
| `x86-64.cmp.m64-imm32` | 10 | 68 | qualified |
| `x86-64.or.r32-m32` | 10 | 68 | qualified |

Each form has six ordinary obligations across Debug/Release native Windows x64,
Wine and macOS ARM64 baseline/O2, plus four managed obligations across Dev/Sanitize
baseline/O2 and the independent memory reference. The combined ordinary CPU-D9
owner reopens both evidence owners and qualifies the instruction claims. The
standalone managed report supplies memory obligations; it is not a replacement
instruction claim. Both owners have zero validation failures.

All original required selections remain in the hosted gate. The original
nineteen successors, ten new contracts and ten separately approved managed
successors remain as recorded in the immutable [original](contract-transitions.json)
and [follow-up](followup-transitions.json) inventories. All 353 contract objects
are preserved; no semantic input, obligation, reference strength or association
was changed to obtain this result.

## Native observations

| Owner / configuration | Actual result |
| --- | --- |
| Dev CTest | 86/86 passed; no skipped or disabled CTests |
| Sanitize CTest | 86/86 passed; no skipped or disabled CTests |
| Native Windows Debug/Release | 5,720/5,720 scalar projections matched |
| Wine Debug/Release | 5,720/5,720 scalar projections matched |
| macOS ARM64 Debug/Release baseline/O2 | 11,440/11,440 scalar projections matched |
| Managed Dev baseline/O2 | 206/206 observations matched, including 130 new-form observations |
| Managed Sanitize baseline/O2 | 206/206 observations matched, including 130 new-form observations |
| Independent memory reference | passed for both native configurations |
| Mandatory differential negatives | 26/26 passed |
| Deliberate CPU failure-control | instruction claim failed as intended; validator passed |

All ten linked fixture PE hashes equal the approved exact-encoding inventory,
preserving attribution of all 260 linked instruction sites. The retained reader
checks complete output/error streams, expected exit outcomes, fixture hashes and
settled native Windows lifecycles; macOS cleanup facts remain separate from primary
execution outcomes. Full ordinary and memory owner reports retain exact case and
configuration associations.

Dev `guest_process` completed in 60.1439 seconds and Sanitize in 103.375 seconds,
both under the unchanged 120-second limit. The prior Sanitize timeout remains a
failed observation whose cause is not established. This successful run fills the
missing evidence; it neither proves a timeout fix nor retroactively changes that
failure.

The 257 compilation-summary controls passed in 20.0733 seconds for Dev and
20.6807 seconds for Sanitize, under the unchanged 30-second watchdog. CI.5 lift
groups, cumulative budget, original inventory and mandatory negatives remain
unchanged. Release and Xcode Debug/Release preset checks passed. Native macOS lint
completed across all 156 first-party units. Linux quality passed.

## Memory and resource safety

AND uses the existing checked read/modify/write owner, comparisons perform no
stores, and OR reads its previous dword destination and uses the architectural
writer that clears its upper parent half. Logical AF remains unavailable. The
existing stack/image address, permission, initialized-byte, protected-slot and
fault owners remain authoritative. There is no second arithmetic emitter, memory
resolver, flag implementation or backing owner.

The managed matrix independently observes memory effects and fault outcomes;
scalar success alone does not establish access behavior. Runtime failure and
cleanup remain distinct. No generated guard trap is resumed and no inaccessible
post-fault state is claimed. Sanitize exercised the instrumented compiler,
harness/adapters and runtime; generated instruction objects are explicitly not
sanitizer-instrumented. The admitted routes and bounded observer limitations in
the five [acceptance records](README.md#exact-scope-and-original-sites) still apply.

This third workflow elapsed **50m23s**, with three acquired macOS jobs totaling
**83m24s** of overlapping job intervals and **99m36s** across all assigned jobs.
Across the three runs, eight of nine requested macOS jobs acquired runners:
**220m07s** of macOS intervals and **270m06s** across assigned jobs. Workflow elapsed
intervals sum to **129m39s**. These are not CPU time or billed minutes; whole-job
CPU, peak RSS and monetary cost were not measured. There were two agent-requested
authorized runs and one subsequent maintainer-triggered run, no dedicated native
experiments and no automatic retries. The first-run overlap remains disclosed in
its historical record. The latest A1.EXEC.1 run had completed before this run.

## Frozen workload and remaining application work

Debug remains SHA-256
`bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f`;
Release remains
`cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f`.
Both roots remain RVA `0x1530`, and all 724 original sites and graph relationships
are preserved. Debug classifier gaps are 9 → 0 and Release remains 0 → 0. The
original source-bound checked IR construction, LLVM verification/O2 and ARM64
object-generation observations remain valid; no workload bytes or lifting sources
changed in the maintainer merge. Application execution is not inferred from them.

A1.EXEC.1 continues to own workspace initialization, backing identity, invocation
and readback. Its PR #106 was open and unmerged at
`a0d7607411b1f438874011faa9c2bb638a9f17e7` when inspected. No working changes from
that task were copied or merged. A1.2 and end-to-end application qualification were
not started. Instruction qualification removes the CPU classifier/semantic blocker
within this exact scope; remaining application execution/integration work stays
with its existing owners.

## Evidence retention and publication

Final local record checks passed: structural qualification validation and
historical evidence replay against main `699f6fab47661722377cbd0d5a6c012d49cde258`,
`make format-check`, `git diff --check`, the 93 active source-binding comparisons,
and byte-for-byte checks of both historical records/archives and both transition
inventories. Exact commands and outputs are retained. No native execution was
repeated for this records-only update.

The [third-run fact record](evidence/hosted-third-run.json) is derived from the
existing owner reports and records all 24 required claims, every required cell of
the five forms, exact source applicability, job/resource intervals and artifact
identities. The [third receipt archive](evidence/hosted-third-receipts.tar.xz)
retains all 16 job logs and 34 digest-verified extracted artifacts, including the
complete qualification reports, raw streams, native receipts, timing/inventory
records and read-only collection helpers. The two large tested-tool archives are
identified by GitHub digests without duplicating their binaries. An internal
SHA-256 manifest covers retained files; [external checksums](evidence/hosted-third-receipts.sha256)
cover the archive and derived record.
The archive is 15,489,632 bytes and contains 6,066 retained files plus the manifest
(592,391,866 uncompressed bytes). Every member was streamed back through SHA-256
and matched the manifest before publication.

The [first failure](hosted-qualification.md) and [second failure](second-qualification.md)
and their archives remain byte-identical. Current status and five acceptance
records are updated separately. This publication changes records only, uses
`[skip ci]`, and schedules no additional workflow. The PR's readiness state was
already non-draft when the maintainer update was inspected; that user-controlled
state is preserved. PR #107 remains unmerged.
