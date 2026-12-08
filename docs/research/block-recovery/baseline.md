# REC.1 — Current recovery architecture

**Inspected revision:** `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` (main at investigation start, 2026-12-08).
The findings below are source observations at that revision. The separate
[specimen record](specimen.md) identifies the behavior actually executed. A
merged research report is not automatically an accepted implementation contract.

## Pipeline and existing ownership

`InputFile` captures an open file's identity. `ParsedImage` owns the immutable
byte snapshot and the LLVM COFF object borrowing it; its checked `mapRva`
operation supplies file-backed bytes and section metadata. `AnalyzedImage`
owns that image, derives PE runtime-function ranges and optional debug
enrichment, marks overlapping or invalid records, and reports uncovered
executable intervals. An executable interval is not, by itself, a declaration
that all its bytes are instructions. [Input](../../../compiler/src/pe/input.h),
[image](../../../compiler/src/pe/image.h),
[analysis](../../../compiler/src/analysis/analysis.cpp)

`validateEntry` and `validateFunction` select an exact eligible recovered
function start. `RecoveredFunctionGroup` then owns decoder metadata, recovered
functions, their CFGs and resolved call records. Each `Step` borrows its bytes
from the analyzed image and its opcode name from the group's decoder. Each
function's incoming call index borrows other group-owned call records. These
lifetimes are already explicit and must survive a change in granularity.
[Recovery types](../../../compiler/src/lift/recovery.h),
[entry and group recovery](../../../compiler/src/lift/recovery.cpp),
[CFG types](../../../compiler/src/lift/cfg.h)

`analyzeGroup` derives register/flag effects, address proofs, stack checks,
memory selection and per-function plans from the completed group. `emitGroup`
creates a native LLVM body per recovered function in one module, with shared
invocation state and image support. Native output generation later optimizes
and compiles that module. Recovery grouping, proof scope, native body scope and
module scope are related today, but are already different objects.
[Group analysis](../../../compiler/src/lift/group_analysis.h),
[emission](../../../compiler/src/lift/lift.cpp),
[native output](../../../compiler/src/output/executable.cpp)

## The six questioned assumptions

| Question | Current sites and behavior | Architectural requirement or current restriction? |
| --- | --- | --- |
| Reliably identifiable function entry | `FunctionRange::eligible`; `validateFunction`/`validateEntry`; `LiftRequest.startRva`; `GroupDiscovery::validateTailTarget`; `RecoveredFunction.entry`; `FunctionFlows` and emitted `forge_guest_<rva>` bodies. Ordinary top-level lifting requires an exact, valid, unambiguous discovered start. Callees may also be inferred leaves. | The exact selected *entry and evidence* are necessary. Equating every admissible entry with an independently recorded function is a current admission restriction. Preserve explicit roots; do not infer permission from a byte address alone. |
| Known function boundaries | PE `RuntimeFunction {begin,end,unwind}` drives `discoverAmd64Functions`, `markOverlaps` and mapped extents. `RecordedCFG` stays within the recorded extent. `LeafRecovery::window` instead bounds decoding by executable bytes, maximum size and the next recorded range; its `Step` extents, not the whole window, claim code. | A checked byte/admission bound is necessary. A source-language function end is already unnecessary for a narrowly admitted leaf. The source function interval is one form of evidence, not universal ground truth. |
| Exclusive instruction/block membership | `RecoveredFunction.graph` owns its own `GuestBlock`/`Step` values. `LeafRecovery::BlockIndex` stores ranges with one function owner, and `decode` rejects an instruction overlapping another decoded function. Analysis rejects ambiguous overlapping exception ranges. `GroupAnalysis.functions`, `FunctionFlows` and `Translator` are keyed by function entry. | The single interpretation of a claimed instruction is necessary for an unambiguous execution view. Exclusive *function ownership* is a representation/admission restriction: the selected specimen has two ordinary jumps to the same RET interpretation. Conflicting metadata and genuinely overlapping instruction interpretations remain distinct cases. |
| All control-flow destinations statically resolved | `Discovery` tracks pending leaders, unresolved indirect transfers and bounded tables during construction. `finish` publishes resolved successors; `GroupDiscovery` resolves admitted calls, imports, callbacks and tail destinations. Unsupported unknown control transfers reject. `ExecutableReadiness` can retain partial facts and unresolved calls without successful recovery. | Complete admitted closure is required by today's emission/execution policy. A diagnostic recovery graph may preserve valid local facts plus unresolved edges. Existing partial readiness is precedent for separating observation from acceptance, not a generic executable fallback. |
| Recovery unit equals compilation unit | The local recovery identity is a `RecoveredFunction`; its CFG contains blocks; one `RecoveredFunctionGroup` may hold many functions. `emitGroup` emits those bodies into one LLVM module, and the output stage operates on that module. `analyzeGroup` currently keeps group-wide proof/memory state. | Literal equality is already false. The material coupling is that emission requires the completed recovered group and per-function plans, while module production is monolithic. BUILD owns any later independent partitioning; REC should supply structure and dependencies rather than a second partition plan. |
| Guest CALL/RET equals native CALL/RET | `Translator::lowerCall` and body emission use native calls; `lowerTailJump` sets LLVM `musttail`; `emitReturn` emits native returns. Guest RSP, continuation bytes, protected return origins and nonvolatile restoration are checked independently through the shared guest context and per-activation checks. Terminal outcomes may propagate through explicit results. | This is a bounded execution strategy, not identity between guest and native frames. Existing checks are material semantics. Block recovery cannot authorize an interior entry with the wrong activation, replace a guest RET with an arbitrary host return, or promise general resumption. |

Source sites for the table: [analysis model](../../../compiler/src/analysis/analysis.h),
[function discovery](../../../compiler/src/analysis/analysis.cpp),
[entry and call recovery](../../../compiler/src/lift/recovery.cpp),
[leaf recovery](../../../compiler/src/lift/leaf_recovery.cpp),
[CFG discovery](../../../compiler/src/lift/cfg.cpp),
[call-flow analysis](../../../compiler/src/lift/call_flow.cpp),
[group analysis](../../../compiler/src/lift/group_analysis.cpp),
[emission](../../../compiler/src/lift/lift.cpp),
[execution context](../../../compiler/src/lift/execution_context.cpp),
[execution checks](../../../compiler/src/lift/execution_checks.cpp),
[readiness model](../../../compiler/src/lift/lift.h).

### Existing capabilities that prevent an overly broad conclusion

Recovery already discovers basic-block leaders, splits provisional paths after
later edges, and avoids unvisited gaps. Multiple calls can share one recovered
callee. Inferred leaves may lack unwind metadata, but must remain inside a
bounded executable window, preserve the restricted frame/effect rules, and reach
a normal return. Bounded indirect branches preserve one successor per table
index, including duplicate destinations. Calls retain their precise source
instruction, continuation and target evidence. REC.1 therefore investigates
identity and admission *across current function ownership*, not whether Forge
can represent basic blocks at all.
[CFG discovery](../../../compiler/src/lift/cfg.cpp),
[leaf policy](../../../compiler/src/lift/leaf_recovery.cpp),
[call records](../../../compiler/src/lift/recovery.h),
[existing architecture](../../program-architecture.md)

The publication path does not simply omit inconvenient outgoing edges. Recovery
temporarily lets failed guest-call discovery fall through so it can collect
earlier ordered sites, but retains the exception and rethrows it when required.
Special return-evidence paths explicitly disallow inferring a return from that
temporary fallthrough. This internal construction state must not be confused
with successful, complete recovery.
`GroupDiscovery::guestCallFlow`, `schedule`, and the return-evidence traversal in
[recovery.cpp](../../../compiler/src/lift/recovery.cpp).

## Identity and byte authority already available

The current group has one source snapshot, so an RVA is unambiguous inside that
group. It does not provide a persistent, cross-image recovery identity. Physical
file identity detects publication/input aliasing; it is not a content-version
identity or a loaded occurrence identity. A future reusable REC record must
refer to the existing image/snapshot and guest-address authorities. It should
not create another executable memory map.
[Parsed-image lifetime](../../../compiler/src/pe/image.h),
[publication](../../../compiler/src/output/publication.cpp),
[BUILD identity proposal](../compilation-unit-contracts.md#2-identity-domains)

The distinction between recorded range and actually decoded extents is especially
useful: a leaf's broad window deliberately does not claim every intervening byte.
The existing negative specimen fails because a reached instruction has already
been claimed by another leaf, even when both decodings agree exactly. An
instruction-anchor identity shared by several derived function views could
represent that case; it would not, on its own, supply the incoming register,
flag, guest-frame or continuation proof required to execute either view.
[Leaf recovery](../../../compiler/src/lift/leaf_recovery.cpp),
[selected specimen](specimen.md)

## Reconciliation with the baseline's track status

| Owner | Established boundary or status at this baseline | REC consequence |
| --- | --- | --- |
| ARCH | Architecture extensibility is a research direction; production remains PE/AMD64 with a Darwin ARM64 output target. Source mode, guest platform ABI and generated-code target are distinct. | Carry architecture/mode with decode evidence. Do not generalize the production decoder or invent support for another ISA. [ARCH research](../guest-architecture-extensibility.md) |
| MEM | The address space owns mappings and access authority; executable coherence and sealed-image rules constrain reuse. Byte lifetime and permission to execute are separate. | Borrow immutable image content for AOT recovery and bind evidence to the content version. A decoder result cannot grant execution authority. [Memory architecture](../../guest-memory-architecture.md) |
| CPU | CPU-QD1–QD12 and CPU-D9 are adopted qualification requirements; production selectors and proof checks remain admission authority. | Local structural recovery never upgrades instruction semantic qualification or authorizes unsupported neighbors. [Qualification contract](../../instruction-qualification.md) |
| EXEC | Current native call chains, shared guest context, frame checks and terminal outcome propagation exist. General suspended/resumable execution remains proposed. | An unresolved edge has no automatic continuation mechanism. Any later non-function entry must satisfy the execution owner's entry contract. [EXEC research](../guest-execution-state-research.md) |
| BUILD | Compilation-unit identities, semantic snapshots and manifests remain proposed; the baseline still emits one module. | Recovery evidence may be reused as a dependency input; BUILD retains partitioning, artifact compatibility and transitive invalidation authority. [BUILD contracts](../compilation-unit-contracts.md) |
| PATCH | Controlled modification and annotation contracts remain research proposals; no production patch admission is implied. | Annotation provenance may refine roots or flow evidence, but conflicting bytes, semantics or execution claims cannot be overridden by an unchecked annotation. [PATCH contracts](../binary-modification-contracts.md) |
| COMP | Comparative investigations identify useful implementation patterns without qualifying their safety or semantic fidelity for Forge. | Do not inherit another lifter's completeness or performance claims. [Daisy comparison](../daisy-comparative-investigation.md), [PCRecomp comparison](../pcrecomp-comparative-investigation.md) |

No production ownership boundary, admitted instruction, executable region or
call/return behavior changes in REC.1. The selected experiment calls unchanged
production recovery through a research driver and separately evaluates the
proposed representation.
