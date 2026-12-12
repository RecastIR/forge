# A1.EXEC.1 — integrated ordinary allocation

**Disposition: blocked by unconfirmed process retirement in the Debug SBB control.**
The one authorized fresh ordinary run
[48877853344, attempt 1](https://github.com/RecastIR/forge/actions/runs/48877853344)
finished with 14 successful jobs and two failed jobs: Sanitize and the regression
gate. No retry, correction, further allocation, merge or A1.2 execution followed.
All four focused workspace variants passed, but they do not replace the failed
mandatory ordinary acceptance gate.

## Exact producer and scope

| Identity | Value |
| --- | --- |
| Original inspected baseline | `d180526b10b5eab2ec470d9bc9688802b03aa2af` |
| Accepted CPU2 integration base | `4f6690db7b742966c0aa8b4ab2b79e0f8349161c` |
| Merge implementation | `978695b8a2eb50f0e1d2e79f16d8a76666d33ed4` |
| Approved contract activation | `8d038db5bdd504132e47ae6a51f88024e6efe111` |
| Approved publication | `f5b326de778de1007ae3b81f990d97e8edb4b1a7` |
| Empty ordinary-CI trigger | `9738ae910e0be5d226c0e8e817189868d438ecf6` |
| Actual tested merge producer | `28aba557c6a698d7d8940e580544a0a6fefa8b88` |
| Approved/trigger/tested tree | `a53e1857f6c3844693ca15ff30a69fc7ace4df54` |
| Owner run identity | `48877853344-1-28aba557c6a698d7d8940e580544a0a6fefa8b88` |
| Windows fixture artifact | `16570876376` |

The tested merge has the exact main and trigger parents above. The approved tree
was unchanged by the empty trigger. All 29 approved `.a1exec1.v2` contracts, 29
dependent form transitions and 96 source bindings remain applicable. All 372
predecessor objects and historical transitions remain retained; no contracts were
regenerated for this allocation. The exact shared test import still has Git blob
`2edb7d5a838e1f22af4ef0337f7a49328ac05360` from CPU2 commit
`617634ed6cfe74433b3f05ec23661dcac71be663`.

The [activation record](contract-activation.md) retains successful pre-allocation
validation: 596 passed tests, eight optional capture-replay skips, structural and
historical replay, and formatting. Its historical statement that no run had yet
been allocated remains unchanged; this document records the later authorization.

## Actual observations and failed acceptance

| Required observation | This attempt |
| --- | --- |
| Native Dev CTest | 88/88 passed; zero failures/skips |
| Native Sanitize CTest | 88/88 passed; zero failures/skips |
| Presets/quality | Passed; complete 157-unit analysis; Release CTest 7/7 |
| Release differential | 82/82 required cases passed; 100 references validated |
| Debug differential | 81 passed, one infrastructure error; 100 references validated |
| Focused workspace | Debug/Release × baseline/O2 all passed |
| Independent Windows workspace | Both exact fixture configurations passed |
| Same-PE workspace comparison | Four actual native streams match corresponding Windows streams |
| Mandatory negative suite | 26/26 passed |
| Selected ordinary claims | All 19 fail closed with the failed ordinary acceptance gate |
| Selected managed claims | All five qualified; no managed validation failures |

The ordinary failure is **`arithmetic/flag_sbb`, Debug, O2**, in
`tests/differential/process_owner.py:ProcessOwner.close`. The direct child exited
with native status **0**, was reaped, and had an observed exit. The subsequent
`os.killpg(83659, 0)` group-absence probe raised
`[Errno 1] Operation not permitted`. The receipt therefore records
`cleanup.status = unconfirmed`, `group_empty = false` and `CleanupFailure`.
Native compilation passed; comparison was **not run**. The result remains
`infrastructure_failure`, and aggregate qualification correctly fails.

This evidence does not establish whether runner policy/state, process identity
behavior or a process-owner defect caused the denied probe. It does not prove a
guest semantic mismatch or successful group retirement. Neither a zero child exit
nor workflow completion repairs that missing ownership observation. The original
result, streams, native product, cleanup facts and source identities are retained.
No signal recovery, owner change, assertion reduction or additional execution was
attempted. Investigation belongs to the existing differential process owner and
requires a separately authorized next step.

The Dev compilation-summary test also passed all 257 controls in 14.20 seconds
(13.360 seconds reported by its inner suite). Existing inventories, watchdogs,
budgets and failure/settlement controls were preserved.

## Bounded workspace evidence

The route remains generated image registration, a bounded checked-copy observation
activation, the generated entry's own execution activation, a fresh observation
activation for readback, and explicit registration/thread/instance retirement.
Each native product retains one admitted writable occurrence across four distinct
complete initializations. No observer token spans guest execution or survives
leave. Separate host buffers retain input, initialization readback and final
readback; the actual full64 return is captured independently.

| Fixture | PE SHA-256 | Selected root / workspace RVA |
| --- | --- | --- |
| Debug | `d0b6a4b03640eb652622cef11c7b1b0b54f681deee2ae04886798772ddf4f4f7` | `0x1810` / `0xd040` |
| Release | `5b96e534e4add490284c2f2b7902d586b11453968c87d8e4dfc657131712dadf` | `0x1580` / `0xe040` |

Both bind workspace VA to actual descriptor base `0x140000000` plus the fixture
RVA. Each realization executes four cases, totaling 16 normal guest invocations
and 16 adverse-control processes across the four variants. Actual checked
readback includes every one of the 11,184 bytes: stored fields, guards, consumed
and unused payload, and reserved byte. Baseline/O2 preserve initialized-data
dependence, independent returned/stored values, changed result fields and all
remaining bytes. Raw WSV1 input/readback streams are 179,048 bytes per variant,
SHA-256 `42d45c8deb226fb429f849cf8a010a61842de61e7d1acc6d8c9c4ef537173ccc`.

The existing coverage/workspace owners reopened both native configurations,
including permission/range/association/claim controls, failed-input and alignment
rejections, and terminal guard traps. Normal calls retain successful in-process
teardown and confirmed outer process retirement. Each deliberate trap reports
native status **-5**, stops at `invoke_begin`, publishes no semantic result and
retains only the observed outer process termination. It does not fabricate
in-process teardown.

The actual independent Windows owner validated both configurations' producer,
artifact, PE, manifest, streams and Job-object settlement. The existing comparison
owner then compared the four actual native streams against their corresponding
Windows captures. Wine observations were also reopened through their existing
owner. No earlier run supplies any observation in these joins.

Tested Forge product SHA-256 values are
`8016c44d58011d6986459dc74b914695e97ea431e5b4cfa475562591fbb1c691`
(Dev/Release) and
`412e75e021314e9cd7b8144d12667e81079da7640bf8a2337a95b6e9d967582a`
(Sanitize/Debug). Actual downloaded Forge and both contract-helper products were
hashed against their receipts. Dev ran on Darwin ARM64 26.7.2; Sanitize and Presets
on 26.7.3. Full compiler, SDK, runner, product and observer identities are retained.

## Frozen Release applicability and A1.2 handoff

A supplemental static refresh on trigger revision `9738ae9` used the integrated
production lowering via the existing `lift_contract` and `a1_static_observer`
helpers. Their build was up to date. The exact frozen Release PE still lowers at
RVA `0x1530` with zero reachable imports and the existing checked signature
`i64(ptr, i64, i64, i64)`. Its 12 descriptor rows publish writable
`[base+0x8000, base+0xac4c)` backed by the zero-initialized 11,616-byte
`@image_8000`, covering the complete workspace
`[base+0x8040, base+0xabf0)` and reserved byte. The immutable row at
`[base+0x5000, base+0x5100)` covers the 160-byte case table.

LLVM verification and baseline/O2 ARM64 object realization passed at bases
`0x140000000` and `0x180000000`. This generated four objects and invoked the
workload zero times. Both frozen PE hashes and the original corpus hash match the
[exact contract](README.md#frozen-release-applicability). The original Windows
driver and A1V1 wire format remain unchanged; the native reserved byte remains a
separate integrity observation. No A1.2 comparison has begun.

CPU2's five forms are available through accepted main. A1.2 remains blocked by
this ordinary qualification failure. Once the existing process-owner blocker is
resolved and the required qualification is authorized and accepted, A1.2 must
build native products from each exact frozen PE, use the original corpus and
workspace adapter, run the original Windows binaries through the established
reference owner, and retain separate returned/stored/checksum/memory/retirement
observations. Static applicability and passing fixture observations do not settle
either workload's checksum equivalence.

## Memory and Resource Safety

No production code, runtime ABI, compiler memory policy, process owner, validator,
qualification contract or runner policy changed after the allocation. The
generated module still owns backing; runtime registration and observation tokens
borrow it under their existing lifetimes. Normal workspace receipts settle every
borrow and resource. The unrelated SBB occurrence remains explicitly unconfirmed.

Hosted Sanitize exercised the instrumented Forge/test/runtime build. Generated
guest objects and prebuilt LLVM are not claimed as instrumented. The separate
Debug differential harness build is not called sanitizer-instrumented merely
because its Forge producer came from Sanitize. Earlier explicit local runtime and
observer sanitizer observations retain their original producers.

This allocation requested and received exactly three macOS jobs. Workflow elapsed
time was **2,558 seconds (42m38s)**; aggregate assigned job time was **5,549 seconds
(92m29s)**, including **4,480 seconds (74m40s)** on macOS. Dev and Sanitize waited
603 and 602 seconds before assignment, totaling **1,205 seconds** of observed queue
time, excluded from assigned execution totals. No job remained unassigned.
All **37 artifact ZIPs**, totaling **192,779,265 bytes**, match GitHub's digests.
Job intervals overlap and are not CPU time or billed minutes; whole-job CPU,
peak RSS and monetary cost were not measured.

Across the four historical allocations, resource accounting totals four runs,
12 requested/10 assigned macOS jobs, 19,355 assigned job seconds, 15,469 assigned
macOS seconds and 9,620 summed workflow seconds. The third run's 1,802 unassigned
queue seconds remain separate. These totals combine resource accounting only.
There were zero workflow reruns and zero dedicated experiments.

The local Release refresh took 1.940 seconds wall, 0.912 child-user seconds,
0.299 child-system seconds and 55,140 KiB maximum child RSS for 16 commands. Its
initial helper import-path failure is retained separately. The local archive
collector initially rejected the 302,781,139-byte Sanitize payload at its 256 MiB
cap; extraction was then bounded to 320 MiB for that exact verified digest and
405-member inventory, with an 8 MiB member cap and unchanged traversal/symlink
checks. This local collection adjustment changed no qualification validator.
Receipt archive construction took 101.525 seconds wall and produced 15,801,100
bytes. Total local collection CPU, peak RSS and monetary cost were not measured.

## Retention and publication

The [machine-readable record](evidence/fourth-hosted-run.json),
[raw receipts](evidence/fourth-hosted-receipts.tar.xz),
[archive inventory](evidence/fourth-hosted-archive.json) and
[checksum](evidence/fourth-hosted-receipts.sha256) retain this attempt separately.
The [publication validation record](evidence/fourth-publication-validation.json)
lists exact replay commands and final source/history/archive checks.
The archive contains all extracted owner evidence, complete job logs, polling and
settlement metadata, replay helpers/results, failure facts and the static refresh.
Downloaded ZIP wrappers and the two tested-tool bundles remain identified by
artifact IDs/digests; their wrappers are not duplicated in the committed archive.
Actual workspace products and failed SBB products remain in the extracted receipts.

All 75 previously checked historical files remain byte-identical, including the
three earlier allocations and both tasks' original evidence. Main remained at
`4f6690d` before launch and at settlement. No other workflow began during this
exclusive allocation. Draft PR #108 appeared during the run; its research/Go JUnit
reader files do not overlap this branch's changed paths, and no unmerged change
was consumed. PR #106 remains draft and unmerged. Evidence publication uses
`[skip ci]`; it does not replace tested producer `28aba557` or authorize a retry.
