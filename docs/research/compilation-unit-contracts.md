# Compilation identities, summaries and cross-unit contracts

## Status and scope

**BUILD.1 research proposal**, audited against `main`
`20b0d8d984ec8a35e253c034d59194d252bf93bb`. This document specifies interfaces
required before production partitioning. It changes no compiler or runtime ABI,
admission rule, supported instruction, memory policy or execution transition.

**INT.2b acceptance:** INT2-D01/D02's source/native identity and consumed startup
name requirements are accepted within the [amendment below](#int2-accepted-source-and-native-identity-amendment).
The remaining BUILD1 proposals retain their existing dispositions; acceptance
supplies neither production partitioning nor a qualified reuse mechanism.

The [architecture](compilation-unit-architecture.md) owns the stage plan and
implementation sequence; the [decision ledger](compilation-unit-decisions.md)
and [qualification plan](compilation-unit-qualification.md) own their respective
BUILD requirements; the
[resource model](compilation-resource-model.md) owns resource estimates and lifetimes.

Existing contracts remain authoritative: [program architecture](../program-architecture.md),
[runtime ownership](../runtime-architecture.md#resource-ownership-and-borrowing),
[guest memory](../guest-memory-architecture.md), and the adopted
[CPU qualification contract](../instruction-qualification.md).
[EXEC.1](guest-execution-state-research.md),
[CONC.1](concurrent-guest-execution-research.md), and unimplemented CPU/ARCH
directions remain research proposals except for requirements explicitly accepted
by their owning specifications. A proposal merged as research is not an implemented
capability. BUILD consumes the current supported profile and retains dependencies
on future state capture, concurrency, exceptions and recovery work.

## 1. Current boundaries and the proposed extraction

The current implementation already separates input, recovery, analysis, emission
and publication logically. The lifetime boundary is later than the desired unit
boundary. These are source observations, not new policies:

| Current object or operation | Ownership relevant to BUILD |
| --- | --- |
| `ParsedImage` and `AnalyzedImage` | Own input bytes, parsed records and discovery results. Mapped ranges borrow the image. [Image](../../compiler/src/pe/image.h), [analysis](../../compiler/src/analysis/analysis.h) |
| `RecoveredFunctionGroup` | Borrows the analyzed image and service catalogue; owns decoder resources, functions, CFGs and resolved calls. `Step::bytes` and `Step::opcode` borrow different owners. Incoming-call and callback-source pointers borrow group records. [Recovery](../../compiler/src/lift/recovery.h), [CFG](../../compiler/src/lift/cfg.h) |
| `GroupAnalysis` / `FunctionFlows` | Own much analysis data but retain pointers to recovered call sites in `FunctionPlan::tableInstructions` and `CallSiteEffect::site`. They cannot independently outlive the group. [Group analysis](../../compiler/src/lift/group_analysis.h), [call flow](../../compiler/src/lift/call_flow.h) |
| `ImagePlan` | Owns selected relocated bytes and accessible intervals. `functionImports` still contains service-catalogue pointers; `emitProcess` still consumes the recovered group. It is a useful partial extraction, not the complete serializable summary proposed here. [Image plan](../../compiler/src/lift/image_memory.h) |
| `emitGroup` | Chooses the group-wide execution layout, creates internal guest-body definitions, emits shared support, and translates every body into one module. [Lowering](../../compiler/src/lift/lift.cpp) |
| `ContextLayout` / `ContextView` | Realize native layouts inside one LLVM context. Managed bodies use the process-owned `forge_rt_execution`; function lifts use an activation-owned layout. [Execution context](../../compiler/src/lift/execution_context.cpp), [runtime ABI](../../runtime/include/forge/process.h) |
| `publishNativeObject` / `publishExecutable` | Borrow the completed module and parsed image through native tools and publication. Input protection uses physical identity as well as the opened directory entry. [Native output](../../compiler/src/output/executable.h), [publication](../../compiler/src/output/publication.h) |

**Proposed extraction:** publish one immutable, independently owned semantic
snapshot after recovery and analysis converge. A unit consumes a snapshot view,
immutable bytes and its membership. It reconstructs local decoded instructions,
lowers them using the published facts, and releases the local representation.
Shared-support emission consumes the same snapshot. Neither consumer repeats
whole-program recovery under a different root set.

This is an extraction of existing facts and lifetime boundaries. It does not
require a new instruction IR or replace LLVM MC decoding. A local decoder result
remains temporary; only semantic facts needed beyond that lifetime become owned
summary values. A checked immutable byte store can remain alive without retaining
the entire `AnalyzedImage` or every CFG.

## 2. Identity domains

The names below are conceptual contract names, not a committed cache format or
public C++ API. Persistent key encoding and storage belong to BUILD.3. Every
durable identity is versioned, deterministic and independent of native pointers,
physical path spelling, unordered-container iteration and worker scheduling.
A guest-visible name derived from a path is a semantic dependency of the
consumer that uses it, as specified in the accepted amendment below. Canonical
ordering preserves semantically meaningful order and edge multiplicity; sorting
must not erase either. Hashes identify retained content, not its semantic validity.

### 2.1. Guest images and occurrences

| Identity | Required meaning | Must remain separate |
| --- | --- | --- |
| Immutable image content | Exact immutable executable bytes, including metadata bytes; content digest and length; independently retained source identity | Path, display name, open descriptor and physical file identity |
| Guest image interpretation | Content identity plus executable format/parser contract, guest ISA and mode, guest ABI/platform profile, validated metadata interpretation and loader assumptions | Native target, native addresses and output object identity |
| Guest location | Image interpretation identity plus checked image-relative address/range and its address domain | File offset, process guest VA, preferred base and host pointer |
| Image configuration | Selected guest load base, relocation policy and other admission inputs that affect translation | Immutable content identity; a different chosen base does not mean different source bytes |
| Process image occurrence | Runtime-owned process/address-space association and non-reused loaded-occurrence identity, with its selected mapping/base and lifetime | Immutable image identity and compilation partition |

The content digest binds metadata too; the interpretation records which versioned
rules consumed those bytes. Preferred bases and relocation records are observed
metadata. Selected bases are compilation/runtime configuration. Current lowering
bakes selected guest addresses into generated code, so an object built for one
load-base configuration is not reusable at another merely because content matches.
Relocations-stripped admission remains with the current image policy.
[Address and relocation contracts](../program-architecture.md#pe-image-memory)

Repeated use of the same image may share immutable templates and compiled code
where the existing runtime contract permits, while each process owns its writable
occurrence. Multiple occurrences inside one guest process, independently loaded
guest libraries and dynamic guest loading are future consumers. Name their image
and occurrence domains now; do not infer that current single-image registration
supports them. A future image-set identity binds the ordered/role-named admitted
images and their binding relationships without equating a DLL basename to identity.

Physical input identity still protects publication against replacing its own input
through a hard link or changed path. It is not a substitute for immutable content
identity and must not become a reusable code-cache key.

### 2.2. Recovered code and evidence

**Accepted INT2-D01 scope:** source instructions are independent of exclusive
body membership; graph views, proof contexts and native realizations retain their
own dependencies. The [accepted source/native amendment](#int2-accepted-source-and-native-identity-amendment)
supersedes the earlier body-qualified Instruction/Region rows and the general
complete-body membership requirement in §2.4. The original proposal's rationale
and [audit-baseline text](https://github.com/RecastIR/forge/blob/9f292d082051d93e8e5ef4d34335fce8ecc363fc/docs/research/compilation-unit-contracts.md)
remain historical. This scoped acceptance does not adopt the remaining BUILD1
decision register or change current exclusive-body admission.

| Entity | Identity and evidence within the accepted source/native mapping |
| --- | --- |
| Admitted root | Guest location, selected entry kind/contract, admission origin and recovery policy; roots include actually admitted callback/lifecycle origins, not every discoverable function |
| Logical body | Image interpretation plus exact admitted entry and recovery kind. Its identity names the body; a separate revision binds instruction extents, CFG and proof dependencies |
| Region | Purpose-qualified view over the admitted graph and checked source-instruction ranges, with its entry, ABI, unwind and activation obligations. For inferred leaves, distinguish the decode window from the instruction extents actually claimed; membership is not exclusive source ownership |
| Instruction | Admitted interpretation, checked source location, exact consumed bytes/extent and decoding/semantic context. Body membership and incoming-state proofs are separate; LLVM names are optional derived diagnostics |
| Edge | Source instruction and graph/block view, transfer kind, destination identity, edge ordinal when needed, continuation where applicable, and evidence identity |
| Recovery evidence | Owned origin locations/ranges, observed metadata, decoded producer, table slot or callback registration, claimed target inventory and exact rule/version |
| Assumption or proof | Proposition and scope, prerequisites, producer/version, positive dependencies, absence/negative dependencies, and revocation state |

Parallel CFG edges and distinct table slots with the same destination must remain
distinct where emission requires them. A terminal CALL, a tail transfer and a RET
cannot share an identity just because they reach the same body. Guest continuation
locations remain guest locations, never native return addresses.

Body bytes alone are insufficient evidence. Current caller-dependent branch proofs
can be revoked by a newly admitted caller, callback origin, table target or edge
entering after a required definition. Loader-write or metadata assumptions can also
change recovery validity without changing instruction bytes. Preserve both the
proof and the reason an edge was omitted. On revocation, recovery must admit and
analyze the newly required path before republishing a snapshot.
[Branch-proof rules](../program-architecture.md#conditional-branch-evaluation-during-recovery)

### 2.3. Semantic snapshots

`SemanticSnapshotIdentity` binds a coherent publication of:

- Image interpretations and load/relocation configuration.
- Complete admitted root set and recovery closure, including callback origins,
  resolved imports, admitted indirect targets and all required transfer edges.
- Recovered body/region revisions, proof inventory and revocations.
- Converged interprocedural facts and analysis contract versions.
- Guest instruction semantics, entry/capability profile, memory assumptions,
  execution contracts and service-catalogue interpretation.
- Completeness declarations, unresolved/unsupported dependencies and diagnostics.

The producer publishes only after all interdependent analyses agree on the same
recovery graph and roots. A local analysis pass reaching a fixed point is not enough
if a later recovery iteration adds a caller and revokes its premise. Explicit
convergence epochs may support implementation, but an epoch number without the
bound content/inputs does not authorize reuse. Failed or incomplete snapshots may
be retained for diagnostics; they cannot authorize executable assembly.

**Initial compatibility rule:** every native realization, shared-support artifact
and plan in one assembly names exactly the same snapshot identity. Any mismatch rejects assembly,
even if native symbol names and LLVM types happen to match. The producer cannot
retag an old object with a new snapshot merely to make it pass.

**Future compatibility investigation:** a separately validated compatibility record
could attest that a unit's complete consumed facts and proof dependencies remain
valid under a newer snapshot. It must bind old/new snapshots and the immutable unit
artifact; revalidate both positive and negative dependencies; cover new roots,
callers, effects and omitted edges; and validate execution/support ABI agreement.
Unmentioned dependencies cannot be assumed unchanged. The mechanism is deferred,
so BUILD.2 and the first conservative BUILD.3 do not depend on it.

### 2.4. Plans, units and generated artifacts

| Domain | Proposed contract |
| --- | --- |
| Logical unit | Stable plan-local name for a compilation responsibility; its human-readable name is not proof of cache compatibility |
| Membership | Canonically ordered set of complete admitted native realizations owned by that unit; every native definition has exactly one owner. Complete exclusive bodies remain sufficient for the initial serial profile |
| Partition plan | Snapshot, policy/version, explicit parameters/resource limits and deterministic membership map; shared support has its own role |
| Consumed summaries | Complete, identified semantic records required by member realizations, including transitive proof dependencies and relevant negative dependencies |
| Execution contract | Entry profile, context-layout descriptor/fingerprint, exact realization invocation signature, guest contract revisions and service/runtime ABI identities |
| Native configuration | Host target triple/architecture, data layout, ABI, deployment target, features, relocation/code model, optimization pipeline, tool identities and relevant flags |
| Unit build request | The bound membership, consumed facts, execution contract, native configuration and toolchain/lowering identity; canonical inputs can precede LLVM emission |
| Generated unit artifact | Exact object or bitcode bytes and format, plus producing request, verification outcome, required/provided native symbols and semantic dependencies |
| Final artifact | Complete validated assembly manifest, resolved inputs and final bytes; separately records successful atomic publication |

Logical unit labels may remain stable when membership changes, while their build
request must change. Repartitioning may change symbols' owning object and native
layout without changing guest semantics. Do not make a process's image occurrence
part of an on-disk code artifact's identity; bind allowed occurrence requirements
through the execution/image contract instead.

The membership distinction above is accepted under INT2-D01. The remaining unit
and manifest mechanisms remain proposed BUILD work. Their body-oriented examples
describe the initial exclusive-body profile; they do not require exclusive source
ownership for a future qualified shared-source realization.

## 3. Semantic-summary publication

### 3.1. Ownership and fact states

Every published summary owns its records, strings, ordered collections and
evidence locations by value, or refers to separately owned immutable records by
validated stable identity. References require a lifetime-owning snapshot handle
or a checked load of a named immutable record. They must not borrow `ParsedImage`,
LLVM MC objects, `Step`, CFG, `ResolvedCallSite`, worklist, LLVM context or module
storage. Copying a vector of pointers does not satisfy this boundary.

Stable service identifiers and versioned contract records replace retained
`ServiceBinding*` values at a persistent boundary. A local compiler can resolve the
identifier back into its immutable catalogue after checking identity. Native symbol
spelling alone is insufficient because the same C adapter shape can conceal a
changed guest memory or terminal effect.

Facts require explicit state and scope:

| State | Consumer interpretation |
| --- | --- |
| Known empty effect | Producer established no relevant effect under the named scope and prerequisites |
| Unknown effect | Analysis cannot bound it sufficiently; use the current conservative rule or reject when a proof is required |
| Unsupported behavior | An admitted dependency requests behavior outside the supported profile; retain a diagnostic and reject that executable claim |
| Unreachable | A proof excludes the path within this exact closure, with omission/revocation dependencies retained |
| Nonreturning | No normal guest return is admitted under the analysis contract; managed native return may still propagate a fault or terminal result |
| Proven fact | Producer and all prerequisites establish the named proposition within its exact scope |
| Missing record | Incomplete or malformed input to a consumer; never an implicit empty effect, successful proof or nonreturning body |

Availability and origin are separate from stored bits. Zero-initialized backing
does not prove that a guest register or flag is defined. A nonreturning summary
does not justify native `noreturn` for a managed body that returns `false` to carry
terminal state. The current [call-flow model](../../compiler/src/lift/call_flow.h)
already separates `mayReturn`, written/carried bits, and entry definitions.

### 3.2. Inventory and convergence

All rows follow the owning-value rule above. The owning snapshot validates record
references, completeness and cross-record agreement. Each producer remains in its
existing component; BUILD does not become the owner of instruction, memory or
exception semantics. Serialization below is a potential boundary, not a required
file format in BUILD.1.

| Dimension | Authoritative producer and required meaning | Consumer and completeness/convergence | Invalidation and possible publication granularity |
| --- | --- | --- | --- |
| Recovery | Recovery over validated image: admitted body entries, origin, actual extents, block/instruction inventory, evidence and completeness | Unit reconstruction, planning and assembly require the entire claimed closure and all required body identities; settle admission and revocation first | Bytes, metadata, roots, callers, loader writes, decoder/admission rules; per-body record plus closure inventory |
| Control flow | Recovery/CFG: ordered successors, continuation locations, edge multiplicity, direct/tail/table distinctions, target evidence and runtime checks | Lowering needs every effective edge and every deliberately omitted edge's proof; finished-graph validation precedes publication | New incoming edges, returnability, table contents/proofs or caller facts; per-body graph topology and transfer records |
| Registers | Instruction semantics plus call-flow analysis: required input bit availability, writes/carried effects, entry definitions, nonvolatile modification/origin obligations | Lowering and invocation adapters; normal-return effects reach a fixed point and entry facts incorporate every admitted caller | Instruction semantics, entry mode, callers/callees, callbacks and ABI policy; per-body effects and necessary per-block/site records |
| Flags | Instruction semantics plus call-flow analysis: required inputs, generated/carried/invalidated bits, direction-flag rules | Lowering, cross-body calls and return checks; distinguish values a body can carry from flags proven available for consumption | Producer/consumer instructions, caller joins and call effects; per-body effects with local proof locations |
| Calls | Recovery, guest ABI and service catalogue: target set, guest signature/entry contract, returnability, side effects and terminal/callback behavior | Call lowering and complete dependency validation; returnability/effects agree with the same finished graph | Target inventory, calling convention, service contract, normal-return paths; per-site record and referenced body/service contracts |
| Stack | Existing stack/address analysis and guest ABI: frame-relative provenance, required space/accesses, RSP effects, continuation origins and protection checks | Body lowering and adapters; caller/return facts settle before stack routing and image selection | Callers, tails, callback ceiling, aliases, stack/EXEC contract; per-body/site requirements and stable continuation references |
| Memory | Compiler analysis under MEM/CPU contracts: access width/kind, routes, relevant address/provenance facts, mutation/callback effects and proof scope | Lowering and shared image planning; complete assumptions for every optimized access; address propagation reaches its fixed point | Aliasing effects, mapping services, calls/callbacks, CPU event rules, MEM/CONC policy; owned access/proof records, no retained native address |
| Image data | `ImageMemory`/image admission: selected intervals, initialized bytes/zero extents, relocations, permissions, imports and sealed-image dependencies | Shared support and unit declarations; selection follows converged addresses and validates aggregate budgets | Bytes, load base, relocation/loader rules, access facts or service requirements; owned image plan with separately stored immutable byte fragments |
| Runtime services | Shared service catalogue and recovery bindings: stable binding IDs, guest ABI, buffer/effect/error/control policy, required process resources | Service lowering and support generation; every recovered import resolves to one compatible contract | Catalogue/provider/runtime ABI or selected import changes; immutable catalogue projection keyed by contract identity |
| Callbacks | Recovery and the owning service contract: admitted entry/signature, registration or initializer origin, live target checks, frame/result propagation | Callback dispatcher, wrappers and assembly; include independently admitted roots and all registration-origin alternatives | New origins/targets, service callback behavior, recovery facts and execution contract; per-origin inventory plus body dependencies |
| Exceptions | Current admission/discovery owns unwind and handler observations; EXEC owns future dispatch/transition policy | Admission and future metadata consumers; represent observed, verified, unresolved and rejected scopes separately; no inferred dispatch support | Metadata, handlers, target admission and EXEC/CPU state contract; owned evidence only, with future schema evolution gated by its consumer |
| Proofs | The component proving the proposition: assumptions, prerequisite IDs, absence dependencies, scope, revocation and omitted-edge justification | Every specialized consumer and future reuse validator; transitive closure of proof prerequisites must be complete | Any premise or negative dependency changes; content-identified proof records with validated references |
| Diagnostics | Detecting stage owns structured category/code, owned guest location/evidence and unresolved/unsupported classification | Reports, admission and failure retention; diagnostics survive owner destruction; incomplete success must be distinguishable from completed analysis | Input or rule revision; per-record owned diagnostics plus publication completion state |

This inventory does not require full per-instruction analysis serialization for
every future consumer. BUILD.1b should first inventory the actual reads made by
`Translator`, adapters and `ImagePlan::emitProcess`, then extract the minimum
complete records for those consumers. A compact summary that omits a fact the
current lowerer reads is incomplete, even if it contains every row's heading.

### 3.3. Local reconstruction and streaming constraints

A unit may decode its member bodies again from the named immutable input store.
It must verify the body entry, instruction bytes/extents, decoder identity and
effective CFG against the published recovery record. It must bind operands and
calls to the snapshot's validated site records. Re-decoding must not independently
choose a different recovery closure, revive a rejected form, prune a different
edge, or substitute fresh caller facts. An inconsistency is an internal/stale-input
failure, not permission to fall back to a monolithic semantic policy.

Semantic summaries may describe per-block facts and proof-bearing sites while
local instructions retain the existing `MCInst` representation. This avoids a new
instruction IR. If a prototype cannot reconstruct a required fact without the
original CFG, preserve that owner temporarily and report the incomplete extraction
before claiming releasable recovery memory. A staged migration may initially
retain the group while comparing old and extracted consumer inputs.

On-demand summary loading is permissible only with complete indexed dependencies,
validated identities and owned loaded records. A streaming consumer cannot treat
an unseen record as empty or assume that the producer will never add another
caller. Publication first establishes a coherent immutable manifest; records may
then be loaded lazily. Paging, persistence and lazy loading remain downstream work.

## 4. Artifact-wide execution contract

### 4.1. Current representation and proposed agreement

`ContextLayout` varies with `origins`, `stack`, `runtime`, `process`, `callbacks`
and `tailJumps`. `emitGroup` varies body parameters further for forwarded
termination-registration origins, using a common origin parameter when tails
require it. All current bodies live in one module and share the relevant layout.
Independent repetition of that selection per unit would be unsound.
[Layout and invocation](../../compiler/src/lift/execution_context.cpp)
· [Body creation and tail lowering](../../compiler/src/lift/lift.cpp)

**Proposal:** compute one execution-contract descriptor from the whole coherent
snapshot, before partition planning. Every unit and shared-support object consumes
that descriptor. For each artifact profile it specifies:

- Guest ISA/mode, calling and entry contracts, supported state subset, and the
  relevant accepted CPU/MEM/runtime contract identities.
- Context field meanings, native types, widths, order, offsets, alignments,
  ownership/borrowing, and host data layout. Managed fields must match the existing
  `forge_rt_execution` ABI rather than introducing a second process-state owner.
- The exact native body signature, result semantics, calling convention, address
  spaces, ABI-affecting attributes and required parameter order.
- Artifact-wide selection of callback ceiling, original frame RSP and registration
  origin parameters; if selected, they occur consistently on all body signatures.
- Required shared-support interfaces and service/runtime ABI versions.
- A versioned canonical descriptor identity/fingerprint carried in all manifests.

Byte layout alone is insufficient: two contexts with identical field types but
different meaning or availability rules are incompatible. Opaque LLVM pointers
do not type-check this distinction. Each LLVM context reconstructs its own LLVM
types from the same descriptor; no `StructType*` crosses context ownership.

The first implementation should preserve two distinct current entry profiles:
managed process bodies return a native `i1` continuation indicator; function-only
bodies return native `void` with their established trap/entry behavior. Do not link
these profiles as if they were interchangeable. BUILD.2 can stage qualification
of a profile explicitly, but the one-unit migration must retain existing exposed
function and process behavior or document a narrower supported prototype scope.

Within a selected profile, use the simplest common exact signature. Optional
fields are selected once for the artifact, not independently for a unit or call
graph component. Registration origin can be present on bodies that do not inspect
it; its validity/use remains governed by the recovery proof. Do not fabricate an
origin for a forwarded registration that lacks evidence.

The proposed initial parameter order follows the current emitter:

```text
i1 managed_body(ptr execution,
                [i64 callback_ceiling],
                [i64 original_frame_rsp],
                [i64 registration_origin])
void function_body(the same artifact-selected parameter sequence)
```

Brackets mean artifact-wide selection, not optional arguments at an individual
call. Use the default LLVM C calling convention, non-variadic functions and
address space zero for the context pointer. The initial contract adds no
ABI-changing parameter/return attributes; any required attributes and exact
target realization are fingerprinted identically on declarations, definitions
and call sites. Managed true means normal guest return; false propagates the
existing pending terminal/fault outcome and does not authorize a continuation.
The process-entry adapter remains a separate runtime ABI. LLVM verification and
native target execution must qualify this private body ABI before adoption.

### 4.2. Required state versus optimization state

| State | Cross-unit obligation |
| --- | --- |
| GPR bits and availability/origins | Share the active context's required values and preserve per-bit definitions and opaque byte origins. Existing static availability proofs remain authoritative; a backing value does not create a defined input |
| Flags and direction flag | Materialize the currently required carried/generated bits at the call boundary and restore them according to the agreed effect summary; undefined bits cannot become consumable merely because backing exists |
| Stack and frame | Preserve live guest RSP, stack association, current original-frame RSP, protected return state and callback ceiling; unit identity creates no new frame |
| Process/thread/invocation | Borrow the existing runtime-owned execution view and active association. A body call does not enter a new process, thread or managed invocation |
| Memory access context | Use the existing region/mapping and access-proof contract; do not cache authority solely because caller and callee are in separate objects |
| Callback state | Preserve admitted target/signature, registration origin, active continuation and nesting constraints of the owning service |
| Pending outcome | Preserve the single tagged process result and its propagation; do not overwrite a nested fault/exit with apparent normal completion |
| Instruction identity | Retain guest image/body/instruction provenance needed by current diagnostics; future EXEC attribution/resumption metadata is a separately qualified extension |

This does not require a complete CPU-state spill on every call. Existing GPR slots,
origin tracking and flag proofs provide the current representation. LLVM may keep
values in registers while respecting published side effects and observation
boundaries. Unsupported SIMD/FP state, arbitrary register editing and asynchronous
context capture are not introduced by a larger context descriptor.

Versioned context variants and adapters are alternatives for later performance
work. An adapter must preserve all state, availability, frame and outcome semantics;
it cannot reconstruct information that a caller discarded. A tail-chain adapter
must itself satisfy the tail-transfer contract. The first serial prototype should
reject incompatible variants instead of adding adapters without a demonstrated
need. This avoids both full-state native argument lists and incompatible local
specialization.

### 4.3. Guest-body invocation

A statically resolved guest call emits a direct native call to the declared body
symbol. The linker resolves its definition in another object. No guest-address
lookup, interpreter or runtime compiler is needed merely because the target is
outside the unit. Guest argument locations remain Windows x64 registers and stack
slots in the shared execution state; the private native signature is not the
original Windows binary calling convention.

For an admitted ordinary CALL, the existing lowering sequence remains semantic:

1. Perform the currently required target checks before return-slot/RSP effects.
2. Check the guest call-frame requirements and install one protected guest
   continuation using the original guest instruction's next address.
3. Capture required nonvolatile bits/origins, make required flag values available,
   and invoke the target using the shared context and agreed frame operands.
4. Propagate managed `false`/pending terminal or fault outcomes before executing
   the guest continuation. A native return is not sufficient evidence of a guest RET.
5. On normal return, validate/pop the same guest return slot and expected RSP,
   validate nonvolatile preservation, and apply the callee's register/flag effects.

The caller activation owns expected frame and preservation values. The callee
borrows the shared context. Any complete common-signature design must preserve
this ownership even when a tail chain changes the body executing on that frame.
See `Translator::lowerCall`, `lowerTailJump`, `ExecutionChecks::propagate` and the
[guest invocation contract](../program-architecture.md#calls-returns-and-saved-registers).

| Boundary | Distinct contract retained |
| --- | --- |
| Guest body to guest body | Private artifact body ABI; guest frame/checks and architectural effects above |
| Guest body to host service | Catalogue-bound native C adapter; guest ABI marshaling, memory checks, error/last-error and terminal effects belong to that service contract |
| Host service to guest callback | Generated admitted dispatcher/thunk; live invocation borrow, protected callback return, callback ceiling, origin validation and pending-result handling |
| Native process entry | Existing managed startup/registration and `void(forge_rt_execution*)` entry adapter; initializes permitted entry state and publishes final classified result |
| Function-only external entry | Existing signatureless or typed adapter; invocation-owned state, checked runtime opt-in and established return/trap behavior |

The common body ABI will restrict cross-unit inlining at O0/O2 and can increase
loads/stores, calls and lost constant propagation relative to one module. Extra
common parameters can also consume native argument registers. These are measurable
tradeoffs, not reasons to bypass validation or force indirect dispatch. Measure
actual translated direct, recursive and tail-call workloads before specialization.

### 4.4. Tail transfers and recursion

An admitted guest tail transfer is a transfer of the current activation. It
preserves the shared context, original frame RSP, callback ceiling, protected
return behavior and recovery-defined registration provenance. Registration
origin is an incoming transfer-site identity, not the original frame identity:
current lowerCall and lowerTailJump pass their own instruction RVA, and
resolveRegistrationOrigin matches wrapper alternatives against that incoming
site. A tail chain therefore does not blindly copy its incoming origin operand.
It must not push a new guest continuation,
create a replacement logical frame, or run an extra post-transfer validation path.
The original caller remains responsible for its normal-return validation.

Use the same exact native signature and calling convention for caller and callee,
with compatible ABI attributes and an immediate return of the `musttail` result
(or `ret void` for the function profile). No surviving borrow may refer to a native
local whose lifetime ends at the tail transfer. These requirements apply across
objects as within a module. If LLVM/backend/native target cannot realize the
qualified contract, reject the build with a precise capability/resource-independent
diagnostic; do not silently replace `musttail` with an ordinary native call.
Mechanism feasibility alone does not qualify Forge frame semantics.

Current recovery rejects transfer cycles containing a cross-function tail edge.
That restriction remains. Ordinary recursive calls can form a semantic-analysis
SCC while their bodies occupy different objects. Global effects must converge
across the SCC; native declarations/linking can resolve the cyclic symbols without
putting them in one LLVM module. Semantic SCC, partition membership and native
symbol dependency graph are three different relations.
[Tail admission](../program-architecture.md#direct-tail-transfers)

### 4.5. Indirect targets and callbacks

Summary publication records every currently admitted target and the evidence and
runtime checks authorizing that site. Statically resolved register calls keep live
guest-target equality checks. Bounded tables retain their ordered slot/range
evidence and current admitted target set; live guest values select only translated
targets. Shared dispatch support can reference native symbols defined in other
units. Every referenced target must be present in the assembly.

Retained callbacks bind guest address plus registration origin, not merely a native
function pointer. Initializer and termination thunks may move to shared support
and call external body definitions using the common ABI. Their service lifetime,
same-invocation borrow, frame construction and pending-result rules do not change.
A callback reaching a body adds an admission origin that may invalidate prior
caller-dependent proofs, even when ordinary callers and code bytes are unchanged.
[Current callback contracts](../program-architecture.md#retained-termination-callbacks)

Unresolved required targets prevent successful assembly; a live unadmitted target
retains the existing runtime failure classification. No speculative admission,
address-to-code generation, JIT or interpreter fallback is introduced. A unique
native symbol is linkage evidence, not evidence that a guest target is admissible.

### 4.6. Exceptions and execution transitions

Unit records need extension points for guest location/provenance, handler/unwind
observations, code ranges, frame/continuation identities and materialization
requirements. The owning CPU/EXEC contracts determine their meaning and when they
must be captured. BUILD must be able to retain and bind future per-unit metadata to
the correct snapshot, runtime contract and artifact; it does not select a new
exception dispatcher or state owner.

Current language-handler admission restrictions, terminal fault propagation and
unsupported nonlocal transfers remain. Native unwind tables support native stack
mechanisms; they do not establish Windows handler selection, guest frame cleanup,
context editing, exception continuation or resumption. Cross-unit calls are not
automatically suspension points, memory quiescence acknowledgements or complete
guest-state snapshots. Follow [EXEC.1's distinct execution-point categories](guest-execution-state-research.md#3-four-different-execution-point-categories)
when their implementation is introduced.

## 5. Shared image and runtime support

**Proposal:** one artifact-level support role emits shared image descriptors,
templates, resolvers, entry/callback dispatch and initialization definitions.
Initially this can be one support LLVM module/object. Its logical ownership is
independent of whether a later implementation splits large immutable data into
several physical objects. Every body unit declares and references this support;
it does not independently emit another logical image.

| Resource | Owner and permitted body-unit relationship |
| --- | --- |
| Immutable descriptors and image identity | Shared support owns one definition per declared image role; units borrow/reference compatible declarations |
| Initialized image templates and zero extents | Shared support owns immutable templates/fragments and relocation metadata; units reference selected ranges through the existing access routes |
| Writable image bytes | Runtime loaded occurrence owns managed storage; function-only artifacts retain their established shared-global initialization profile. A body unit cannot allocate its own image copy |
| Guest mappings and backing identity | MEM core remains the authority. Compilation membership is unrelated to allocation, view, backing or permission identity |
| Relocations and loader writes | Image admission/planning determines guest meaning; shared support describes initialization once per applicable occurrence. Native object relocations only connect native definitions |
| Import cells and service bindings | Shared support contains the single compatible inventory and descriptors; runtime registration performs the owning loader/service operations. Units use catalogue-bound declarations |
| Callback inventory and dispatch | Snapshot owns admitted targets/origins; shared support owns their generated dispatch/thunk definitions and references unit body symbols |
| Process initialization | Existing startup/managed lifecycle owns registration and run; shared support exposes its admitted entry. Unit loading must not start another process |
| Thread initialization | Runtime and guest-platform lifecycle remain owners; unit emission/assembly creates no thread or independent TLS state |

Unit-private constants may contain compiler implementation data with no guest
address identity. A constant representing addressable guest bytes, a service cell
or mutable state must preserve the image plan's ownership and aliases. LLVM
constant merging is not permission to merge distinguishable guest locations;
duplicated guest globals must not be repaired by relying on linker coalescing.

Current managed artifacts share immutable code/templates while registration
materializes writable storage per process. The support object owns declarations
and templates, not every live process resource. Resource acquisition remains
transactional with the existing teardown order. Standalone function-entry globals
have different established lifetime behavior and must not silently adopt managed
per-process resets or vice versa.
[Process lifecycle](../runtime-architecture.md#12f--process-lifecycle-integration)
· [Image storage](../program-architecture.md#guest-addresses-and-backing)

A partition boundary adds no isolation, access authority or concurrency guarantee.
MEM's one authoritative address space, backing identity, permissions, fault
ordering and revocation/lifetime distinction apply across all units. Services and
callbacks retain their conservative effects; different object files do not justify
`noalias`, read-only annotations, hoisted validation or longer native-pointer
borrows. Future concurrent invocation remains CONC/EXEC work.

## 6. Native assembly and publication

### 6.1. Symbol and native-object contract

Use deterministic artifact-private symbol names derived from native realization
identity and execution profile, with a canonical namespace/version. The full
manifest retains the unambiguous identity; any shortened spelling must have checked
collision handling. RVA alone is insufficient once an artifact contains more than
one image. Physical paths and worker IDs do not enter native symbol identity;
consumed guest-visible startup names remain separate semantic dependencies.

Each native realization has exactly one strong definition and one owning unit.
The initial exclusive-body profile can use one realization per admitted body;
shared source can require distinct context-qualified realizations. Other units
declare the exact agreed signature and ABI attributes. Shared support likewise has one definition for each
required role. Use external linkage across LLVM modules with the target's
appropriate hidden/private visibility where compatible with the existing exported
entry ABI; internal linkage cannot satisfy another object's reference. Do not use
weak/coalesced definitions to conceal duplicate ownership.

ARM64 Mach-O object generation and the configured native linker remain the initial
target. Native relocations resolve native symbol addresses, not guest image bases
or Windows import semantics. Explicitly retain entry/descriptors/callback tables
and metadata needed by the runtime in the presence of dead stripping. Verify actual
object architecture/format and symbol inventories rather than trusting a `.o`
suffix. Native SDK/system linkage is allowed only through the selected native
configuration; it does not excuse unresolved required guest bodies or support.

### 6.2. Proposed manifest

The manifest is a typed, versioned assembly contract; BUILD.2 may implement an
in-memory form first. BUILD.3 owns durable encoding and cache keys.

| Manifest group | Minimum bound information |
| --- | --- |
| Request and input | Immutable image identities, interpretation/load configuration, exact roots/entry profile and input-publication protection identity |
| Semantic publication | Snapshot identity, complete admitted body/dependency inventory, summary/proof contract versions and completion state |
| Plan | Partition policy/version/parameters, canonical membership, support roles, oversized-unit decisions and expected unit set |
| Execution and runtime | Context descriptor/fingerprint, exact invocation ABI, runtime/artifact/service contract versions and selected resource requirements |
| Native configuration | Target/data layout/features/deployment target, optimization configuration and exact LLVM/backend/linker/runtime inputs |
| Unit receipts | Request identity, exact object digest/size/format, verification success, member realizations, provided/required symbols and consumed dependencies |
| Support receipts | Exact support artifact identity, shared image and initialization roles, callback/entry bindings and compatible execution contract |
| Assembly result | Complete ordered inputs and native tool invocation, all validation outcomes, final output identity and publication completion |

Failed, interrupted and rejected receipts retain their actual stage/outcome. They
cannot be converted to success by the presence of a partial object. Diagnostics
identify the unit/body/dependency and expected versus observed contract identity
without requiring consumers to parse native linker prose.

### 6.3. Validation order and failure closure

Before linking, the coordinator validates:

1. One complete plan for the selected immutable inputs and coherent snapshot;
   all required units/support roles are present with successful verified receipts.
2. Exact set equality between planned and provided native realization definitions;
   no missing, duplicate, unexpected or contradictory definition ownership.
3. Every required guest-body, support, callback and service dependency resolves
   through an explicitly compatible provider; unreachable claims retain their proof.
4. Identical snapshot and execution-profile identities under the initial rule;
   compatible runtime/service ABIs, context layouts, signatures and native target
   configuration, including configured optimization/toolchain restrictions.
5. Exact object bytes match their receipts, objects are valid for the target and
   contain the required definitions/declarations; partial or stale objects reject.

Then link only this validated inventory into a temporary final artifact. Validate
the resulting native artifact and the semantic assembly completion record before
publication. Successful native linking alone proves neither snapshot consistency
nor guest semantic equivalence; linkers may resolve the same symbol for mutually
incompatible meanings. Tests must exercise semantic mismatch rejection even when
a native linker would accept the inputs.

Publish by the existing checked sibling-temporary/atomic-replacement discipline,
preserving input directory-entry and physical identity protections. Detach only the
owned publication identity needed for those checks when releasing `ParsedImage`;
do not reopen the original path and assume it names the same bytes. If future
output is a multi-file bundle, its manifest becomes visible only with the complete
validated bundle under an equivalent atomic publication protocol. BUILD.1 does
not change the output format.

On a missing/failed unit, incompatible input, link failure or interrupted assembly,
preserve the prior published application and report failure. Completed work may be
retained in an unpublished staging area for future validated reuse. Its retention
does not authorize partial application publication. Preserve all cleanup/error
behavior of the current [publication component](../../compiler/src/output/publication.cpp).

## 7. Incremental reuse and interruption

Reuse is a proof that the old output still satisfies the new request. Matching
guest instructions is only one premise. The initial conservative baseline binds
the complete Forge/toolchain identity and exact semantic snapshot; any difference
invalidates reuse. This deliberately sacrifices potential cache hits until narrower
rules are demonstrated sound.

| Reusable candidate | Required dependencies and invalidation |
| --- | --- |
| Discovery | Exact bytes/metadata and parser/discovery policy, guest format/ISA; changes invalidate dependent discovery |
| Recovery | Discovery, decoder/admission identity, roots, loader assumptions and both positive/negative target/edge evidence; new callers can invalidate unchanged body bytes |
| Semantic summaries | Complete recovery closure, entry/capability profiles, global convergence, instruction/service/MEM/CPU/EXEC contracts and proof dependencies |
| Compilation plan | Compatible snapshot, policy/version/parameters and stable body cost/features; changed membership changes affected unit requests |
| Compiled unit | Member bodies, all consumed summaries/proofs, lowering implementation, execution/runtime contracts, host target/features, LLVM/passes/flags and object schema |
| Shared support | Image data/relocations/imports, callback inventory, process/thread initialization requirements, execution/runtime/service contracts and native configuration |
| Assembly inputs/result | Exact complete compatible object/support/runtime/startup inventory, linker/SDK/options, output schema and publication request |

The conservative identity includes semantic implementation changes even without a
public version bump: instruction lowering, bug fixes, capability decisions and
service effect changes can invalidate unchanged source. Changes to CPU/MEM/EXEC
contracts, guest ABI, native target, LLVM version, optimization pipeline, artifact
schema and partition policy are explicit inputs. Purely representational cache
optimizations must not remove any of these dependencies accidentally.

Negative dependencies include absence of alternate callers/targets, loader writes,
overlap, aliasing effects or newly reachable edges where a proof relied on that
absence. An index containing only positive callee edges cannot authorize fine-grained
reuse. A body with an unchanged digest can require reanalysis and recompilation
after adding a callback root elsewhere in the image.

For future interrupted compilation, record the immutable request/plan first and
publish each completed unit receipt only after its output is closed, verified and
bound to exact bytes. A restarted coordinator must validate identities, completeness
and objects again, ignoring unfinished files and retaining failed attempts as such.
It must not infer completion from a filename, timestamp or stale success marker.
Final assembly can restart from verified completed inputs, while the old published
application remains intact. This is a requirement for BUILD.3; no journal, cache or
resume implementation is added here.

## 8. Cross-track boundaries and qualification obligations

| Owning track | BUILD dependency and retained boundary |
| --- | --- |
| Recovery / REC | Current entry/body/edge admission, caller-dependent proof revocation and completeness; summary extraction must preserve them. Block-oriented recovery or expanded indirect targets remain separately qualified |
| CPU | Instruction effects, definedness and capability profile; apply CPU-D9 and the existing qualification association/evidence model to changed claims. No full-state certification follows from compiling separate objects |
| MEM | One address-space/backing authority, sealed-image assumptions, stack metadata, access scopes and fault order; unit/support extraction may not change these semantics |
| EXEC | Existing managed outcome propagation and live activation ownership; future fault attribution, state capture, nonlocal transfers and resumable transitions require EXEC's own contract |
| CONC | Current managed-chain limits and accepted memory lifetime requirements; no new execution concurrency from compilation concurrency, and no unqualified shared-stack/lease protocol |
| ARCH | Separate image format, guest ISA/mode/ABI and native target; use versioned identities without inventing a universal CPU representation or backend hierarchy |
| RTP / services | Shared catalogue, provider ABI, guest-visible effects and callback registration semantics; native object boundaries do not change which provider owns them |

The [BUILD.2 qualification plan](compilation-unit-qualification.md) must test actual
translated execution across different partitions, including carried flags,
nonvolatile origins, recursive calls, admitted tail chains, live target checks,
callbacks, shared writes and terminal/fault propagation. It also needs negative
assembly controls for missing/duplicate bodies, stale objects, conflicting input,
snapshots, runtime contracts and context descriptors. Verify O0 and O2 separately.
Handwritten LLVM/native experiments establish mechanism feasibility only.

The immediate implementation gates are independent summary ownership, a qualified
artifact-wide invocation contract and unique shared support. Native linking alone
does not satisfy any of these semantic gates. General exception handling, dynamic
guest loading, arbitrary context capture and concurrent guest execution remain
explicit downstream dependencies rather than prerequisites to compiling the
currently admitted single-image profile serially into multiple native objects.

<a id="int2-proposed-source-and-native-identity-amendment"></a>
<a id="int2-source-and-native-identity-amendment"></a>

## INT.2 accepted source and native identity amendment

**Accepted INT2-D01/D02 (INT-R001/R002/R016/R019), December 9, 2026 (EST).**
The [explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
accepts shared source identity, proof contexts, native realizations, unique native
definition ownership and consumed guest-visible startup naming. These requirements
supersede §2.2's former body-qualified source rows and §2.4's general complete-body
membership rule within this existing BUILD owner. They grant no new recovery,
reuse or emission capability and do not accept the remaining BUILD1 proposals.
The original proposal and rationale are preserved at
[the common audit baseline](https://github.com/RecastIR/forge/blob/9f292d082051d93e8e5ef4d34335fce8ecc363fc/docs/research/compilation-unit-contracts.md).
The [decision record](architecture-integration/int2/decision-register.md)
retains the conditions, exclusions, implementation and qualification obligations,
and unresolved empirical questions. No persistent identity registry, mandatory
shared recovery, byte-only native deduplication or cross-snapshot reuse is selected.

<a id="proposed-identity-and-responsibility-mapping"></a>

### Accepted identity and responsibility mapping

| Concept | Meaning and authoritative owner | What changes or invalidates it |
| --- | --- | --- |
| Original binary | PE input's exact owned bytes/metadata plus separately captured physical input protection | Changed bytes create different content; relocation of the physical file alone is not changed content |
| Derived binary | Separately owned immutable PATCH result, retaining original input protection and transformation provenance | Changed output bytes change content; a different plan can retain equal content but different provenance |
| Admitted guest interpretation | Compiler-validated image/format, guest machine/mode/platform/ABI and decoding/admission contract | Different interpretation rules, image evidence or incompatible request require new admission |
| Source instruction | Interpretation-qualified checked location, exact consumed extent/bytes and decoding/semantic context | Changed bytes, extent or interpretation; an added root alone does not rename it |
| Recovered block | REC's ordered source-instruction view and its boundary/exit definition | Splitting changes the block view; graph knowledge remains independently versioned |
| Graph membership | Root/edge/evidence relationships in a particular REC snapshot | New roots/callers/edges, changed origins, conflict or completeness status |
| Function or region projection | A purpose-qualified view over the graph with entry, ABI, unwind and activation obligations | Membership, entry contract or purpose changes; views may share source instructions |
| Semantic proof context | Analysis proposition, scope, incoming states, transitive positive and negative dependencies, convergence/revocation facts | Changed caller/entry knowledge, omitted edges, callee effects, loader writes or semantic rules, even with identical instruction bytes |
| Native realization | Source projection plus required proof context, invocation/effect contract, guest placement where consumed, lowering and native configuration | Any consumed semantic or native dependency changes; byte equality alone cannot establish interchangeability |
| Native definition owner | BUILD's single unit responsible for one emitted realization definition | A repartition can move ownership without changing source identity; duplicate definitions are rejected |
| Compilation-unit membership | Deterministic plan membership of complete admitted realizations under one coherent snapshot | Membership or partition policy changes; a unit does not create a separate recovery authority |
| Artifact dependency identity | BUILD request binding source/proofs/support/ABI/toolchain/configuration and exact output | Any required dependency change, including negative dependency or semantic startup input |
| Transformation provenance | PATCH's original input, ordered selected plan, contracts and derived output relationship | Different plan/origin/selection remains distinguishable even when output bytes agree |

These distinctions can be fields, scoped values, immutable aggregates or derived
keys. They do not require a persistent registry or independently allocated
identity object per row. Hashing an entire image once per instruction is not
required. Equal digests identify bytes, never the truth of a proof.

### Shared tails, splits and changed knowledge

For roots A and B sharing tail T, preserve one source interpretation for T.
A-context and B-context realizations may be emitted separately where their
incoming register/flag/provenance or continuation proofs differ. Sharing native
code is optional and requires a common proven entry/effect contract; do not
deduplicate by image/RVA alone. Every resulting definition has one BUILD owner.

A newly admitted root at an existing instruction boundary can split a block
without changing its instructions. Recompute affected graph membership and
entry-state/effect proofs before publishing a semantic snapshot. An entry inside
an instruction or another conflicting decoding context creates explicit
conflicting candidates. Retain both pieces of evidence; reject ambiguous
executable admission until an owning rule resolves the conflict. Never silently
choose the first/last discovered body.

Adding a caller can invalidate a branch omission or strengthen/weaken incoming
knowledge without changing bytes. Reassess both positive dependencies and
absence assumptions; an unchanged body hash cannot preserve an old summary.
Re-run the owning closure/convergence, then publish a new coherent snapshot.

### Calls, recursion, tail transfers and assembly

The first serial units may own complete current exclusive bodies. They need not
wait for production shared-block recovery. All units consume the same converged
snapshot and invocation/support ABI; no unit independently rediscovers callers.
Cross-unit calls declare the uniquely owned target realization and its exact
calling/effect contract. Recursive symbol dependencies are linkable cycles, not
a requirement that the entire strongly connected component share LLVM storage.

A guest tail transfer retains its own frame/return/continuation obligations; it
is not made equivalent to an ordinary call by object linkage. Terminal results
propagate before later guest effects across either boundary. Shared support has
one owner and consistent declarations, never a per-unit duplicate of mutable
guest state.

Assembly rejects missing/duplicate definitions, mismatched snapshot identities,
ABI/layout/feature conflicts, or unresolved required targets before publication.
The one-unit plan stays on the same path as split plans. Initial qualification
must compare both configurations for ordinary calls, recursion, tails,
alias-visible effects and terminal failures.

### Conservative reuse and transformed inputs

Preserve §2.3's exact-snapshot rule. General cross-snapshot reuse requires a
separately implemented and qualified complete consumer-dependency contract,
including roots, incoming states, negative assumptions, service/provider
effects, support and native build requirements. A changed dependency is not
waived because relinking succeeds or observed output happened to match.
There is no production persistent cache or cross-snapshot reuse implementation
at the INT.2 baseline.

PATCH passes a completed separately owned derived input through normal parsing,
admission, recovery, analysis and sealing. Preserve the original physical
publication protections. The same derived bytes may share a content identity
under equal interpretation while retaining distinct transformation provenance.
Do not reuse original semantic proofs merely because an edited function's own
instruction bytes are unchanged.

### Semantic startup name and physical publication

The current compiler emits the source basename into the named support artifact;
Win32 process parameters select explicit `startup.executablePath` or derive the
fallback `C:\\<basename>`. The selected value influences guest process inputs
including command line, argv identity and startup data. Therefore the emitted
fallback and any effective override are semantic configuration **where consumed**.

Keep three facts separate: path-independent image content, guest-visible naming,
and physical source/output publication identity. Moving identical input bytes
without changing the basename need not change the fallback; renaming a.exe to
b.exe does. An explicit override does not retroactively remove an already baked
fallback from an artifact's dependencies. More selective code/support reuse is
allowed only when the owner proves the separated consumer inputs. Current
publication still protects the original file identity and directory entry and
replaces the output transactionally.

Required future controls use identical bytes under both basenames, with/without
an override; changed roots/incoming proofs; different transformation plans with
equal output; one-/two-unit plans; and stale exact-snapshot rejection. This
amendment supplies no new execution evidence.
