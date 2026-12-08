# Compilation-unit architecture (BUILD.1)

## Status, scope and recommendation

**Architectural proposal and source investigation; no production partitioning.**
The audited baseline is main at
[20b0d8d984ec8a35e253c034d59194d252bf93bb](https://github.com/RecastIR/forge/commit/20b0d8d984ec8a35e253c034d59194d252bf93bb),
December 8, 2026. It contains BUILD.0/BUILD.0a
([merged #63](https://github.com/RecastIR/forge/pull/63), merge
4726d08f9c27431ac1067423f9a8346ac30bc6c6) and BUILD.0b
([merged #69](https://github.com/RecastIR/forge/pull/69), reviewed head
566047cd16986b8fd2e1fe5ab5c164b1b8264b0e). The historical producer identities
inside those investigations remain authoritative for their measurements.

**Recommendation:** retain one coherent guest analysis domain, publish its
independently owned semantic summaries, and compile deterministic groups of
admitted bodies in separate LLVM contexts and modules. Use one artifact-wide
invocation contract, direct native symbol references where the guest target is
statically proved, one shared image/support owner, and a validated assembly
manifest. Start with serial native object generation without LTO. Express the
one-unit case through the same plan and assembly contracts.

This separates a semantic dependency from a physical compilation boundary.
Mutual recursion may require a semantic fixed point; it need not put the
participating bodies in one LLVM module. Conversely, reducing LLVM module size
does not bound global recovery, analysis, summaries, image support or linking.
The [resource model](compilation-resource-model.md) retains those obligations.
There is no JIT, interpreter fallback, new instruction IR, changed guest
admission, production cache or production scheduler in this proposal.

Windows x64 to macOS ARM64 remains the sole implementation target. The first
partitioned **application** profile is the current managed process artifact.
Existing function-entry modes retain their own invocation and memory contracts;
they must pass one-unit regression checks and may supply focused experiments,
but partitioning does not silently migrate their storage to managed processes.
[Execution modes](../guest-memory-architecture.md#execution-modes-in-scope)

The [BUILD.1-V mechanism qualification](compilation-units/README.md) now owns
the complete native experiment inventory, actual-object tail evidence,
source-bound producer build and independent retained-evidence replay. These
corrections preserve the proposed architecture. Native qualification remains
separate from production integration and guest semantic qualification.

### Document ownership

| Document | Owns |
| --- | --- |
| This architecture | Stage boundaries, integration direction, platform separation, dependencies and implementation sequence |
| [Compilation-unit contracts](compilation-unit-contracts.md) | Identity domains, semantic summaries, invocation, shared support, assembly and reuse requirements |
| [Compilation resource model](compilation-resource-model.md) | Partition alternatives, cost estimates, lifetimes, end-to-end accounting and analysis scalability |
| [Decision and invariant ledger](compilation-unit-decisions.md) | Uniquely identified BUILD.1 proposals, alternatives, evidence and qualification obligations |
| [BUILD.2 qualification](compilation-unit-qualification.md) | Translated-execution matrix, negative assembly controls and comparison measurements |
| [LLVM mechanism investigation](compilation-units/README.md) | Isolated inputs, reproduction, upstream mechanism assessment and experiment outcomes or outstanding obligations |

These documents do not supersede the program, memory, runtime or CPU contracts.
**Current** means source-observed at the audit baseline; a cited historical test
is not a new execution. **Accepted input** means an explicitly adopted owner
contract, including its unimplemented requirements. **Proposed BUILD.1** means
the designs and future gates here. **Deferred/needs evidence** retains an
unresolved consumer, mechanism or qualification obligation. A merged research
document does not automatically make all of its recommendations accepted.

## 1. Accepted inputs and architectural consequences

The canonical BUILD.0 series reported a largest successful connected workload
of **99,995 recovered guest instructions** and approximately **1,189.7 MiB
sampled process-group RSS** for wide O0. Dense graphs amplified LLVM IR much
more than wide, deep or recursive graphs; several roughly 10,000-instruction
O2 cells exceeded the **30-second experimental cutoff**. Wide group analysis
grew from approximately 0.0233 to 3.0737 seconds for approximately ten times the
instructions, about **132 times the observed time**. No connected
million-instruction compilation was qualified.
[Canonical measurements](compilation-scalability.md#observed-compilation-costs)

These are synthetic observations at the recorded tools, host, limits and
sampling conditions. They are neither commercial-game requirements nor
asymptotic complexity proofs or memory guarantees. BUILD.0b validated the
historical configuration and ledger; it did not change the canonical numbers
or convert the two failed observer captures into successful measurements.
The final successful observer qualification is separate from the canonical
performance series.
[Evidence validation](compilation-scalability/evidence-validation.md) ·
[Execution ledger](compilation-scalability/execution-ledger.json)

| Input owner | Preserved authority | BUILD.1 consequence |
| --- | --- | --- |
| [Program architecture](../program-architecture.md) and production recovery | Selected roots, exact admitted bodies and transfers, caller-dependent evidence, precise unsupported outcomes | Planning consumes the settled admitted closure. It neither discovers extra bodies nor declares unknown effects empty. |
| [CPU qualification](../instruction-qualification.md) | Adopted CPU-QD1–CPU-QD12 and CPU-D9; scoped architectural observations; production selectors still own admission | A split artifact requires translated observations. Passing LLVM verification or a scalar return comparison cannot certify unobserved registers or flags. |
| [MEM specification](../guest-memory-architecture.md) | One process address space, allocation/backing/view identity, authority versus lifetime, fault/effect order, scoped direct proofs | A compilation partition creates no new memory authority, isolation boundary or pointer-borrow lifetime. |
| [Runtime architecture](../runtime-architecture.md) and service catalogue | Process/thread ownership, versioned native service ABI, imports, callback registration and terminal results | All objects use the same support/runtime contracts and one process initialization path. |
| [EXEC.1](guest-execution-state-research.md) and [EXEC.2a](managed-fault-effect-qualification.md) | Existing invocation/activation behavior and bounded terminal-effect evidence; larger EXEC state/continuation proposals remain proposals | Preserve the existing result and frame discipline; leave context capture, guest exceptions and resumption to EXEC. |
| [CONC.1](concurrent-guest-execution-research.md), as incorporated by MEM | Accepted memory/concurrency obligations; detailed leases, carriers and shared-event protocols remain proposed | Compiler worker concurrency is independent of guest execution concurrency. No unit-private alias or race assumption follows from partitioning. |
| [ARCH.1](guest-architecture-extensibility.md) | Audited guest/native address and policy distinctions; its proposed clarifications retain that status | Keep guest ISA/ABI/format identity separate from host triple, data layout and object format. |
| [RTP architecture](../runtime-provider-architecture.md) | Accepted A1–A11 direction; current catalogue and occurrence ownership; proposed composition mechanisms remain proposed | Link the currently selected support and runtime archives. Future guest providers add identities and dependencies through RTP, not a second BUILD provider resolver. |

## 2. Logical pipeline and stage contracts

The sequence below describes responsibilities, not new services, executables or
libraries. The CLI continues to select options and render results; compiler
algorithms and publication remain in the compiler. Ordinary owning values and
functions are sufficient for the first implementation.
[Component design guide](../design-guide.md)

### 2.1 Semantic frontend and summary publication

| Stage and authoritative owner | Inputs and owned outputs | Validation and failure |
| --- | --- | --- |
| **Input admission — input/parser boundary** | An opened source and requested guest profile produce an immutable content snapshot, observed executable metadata, and captured file/directory identity for publication protection. The snapshot owns bytes; parsers may borrow only while it lives. | Validate format/machine/mode, checked extents, source stability and current entry policy. Preserve malformed, unsupported, inaccessible and conflicting inputs as distinct failures. Paths and native pointers are not durable content identities. |
| **Discovery — existing analysis boundary** | The admitted image and executable metadata produce a detached, deterministically ordered candidate catalogue with ranges, provenance, overlaps and eligibility. It owns its records; any convenience view explicitly borrows the image. | Preserve contradictory rows and unknown ranges. Candidate status is not recovery admission, and an unrelated unsupported candidate must not reject the selected root. |
| **Recovery — existing recovered-group boundary** | The snapshot, root contracts, catalogue, loader assumptions and admitted evidence produce bodies, regions, instruction extents, transfers, recovery provenance and unresolved requirements. The current recovered group owns CFGs and call sites. | Establish complete admitted execution dependencies, including bounded indirect targets, callbacks, tails and their evidence. Revoke and replay caller-dependent proofs before declaring closure. Unknown targets or unsupported reachable behavior block affected compilation. |
| **Semantic analysis — group/call-flow analysis** | A settled recovery closure and entry/guest contracts produce converged input/effect, flag, address, stack, service, callback and image facts. Temporary analyzers borrow recovery objects during this stage. | Complete return-effect and incoming-state convergence; account for caller aliases and omitted-edge proofs. An incomplete, contradictory or revoked analysis cannot be published as complete. A valid nonreturning body is distinct from missing return information. |
| **Summary publication — compiler-owned freeze boundary** | The recovery and analysis owners produce immutable value-owned summaries plus one coherent snapshot identity, dependency inventory, completeness state and diagnostics. The snapshot owns all exported records and referenced immutable byte identities. | Validate references, closure, proof dependencies, versions, range bounds and explicit absent-fact meanings. Freeze only after convergence; reject dangling references, unresolved required facts or mixed epochs. This is an in-memory consistency boundary initially, not filesystem publication. |

The existing source boundaries are
[input](../../compiler/src/pe/input.h),
[parsed image](../../compiler/src/pe/image.h),
[analysis](../../compiler/src/analysis/analysis.h),
[recovery](../../compiler/src/lift/recovery.h),
[group analysis](../../compiler/src/lift/group_analysis.h) and
[call flow](../../compiler/src/lift/call_flow.cpp). The freeze boundary is new.
It must replace borrowed semantic links with identities and owned records;
renaming GroupAnalysis to a summary is insufficient.

### 2.2 Planning, generation, assembly and publication

| Stage and authoritative owner | Inputs and owned outputs | Validation and failure |
| --- | --- | --- |
| **Unit planning — compiler planning boundary** | One complete summary snapshot, explicit partition policy, compilation profile and resource policy produce an immutable unit plan and total body-to-unit assignment. The plan owns memberships, required summaries, ABI/configuration identities, support references and estimates. | Each admitted body has exactly one definition owner; each required transfer has a declared target; membership is deterministic. An oversized admissible body produces a resource-policy outcome, never a semantic rejection or weaker recovery. |
| **Unit compilation — isolated compiler/backend job** | One planned membership, immutable bytes and consumed summaries produce verified unit IR, optional bitcode and one validated native object with its completion record. The job owns its local decoding, LLVMContext, module, backend temporaries and diagnostics. | Reconstruct exactly the admitted instructions/edges; validate the consumed ABI and snapshot; verify before/after optimization; check backend exit and object identity. Failure leaves no completed unit record and cannot publish an application. |
| **Shared support generation — compiler artifact support emitter** | The coherent image plan, common execution contract, entry profile, service bindings and callback inventory produce one support artifact and its manifest entry. It owns static descriptors/templates and generated adapters; the runtime remains owner of live process resources. | Validate canonical image storage, relocation/import inventories, entry initialization and required callback symbols. Missing or contradictory support rejects assembly. Support has its own measured resource cost and may be oversized. |
| **Artifact assembly — compiler native-output boundary** | The plan, complete set of qualified unit records, support record and exact runtime/toolchain inputs produce a private linked candidate and validated final manifest. The assembler owns its link process and staging. | Check semantic/ABI/configuration compatibility before linking; validate symbols and object formats; resolve required dependencies; inspect the final native output. Link success cannot override a failed manifest check. |
| **Publication — existing output publication owner** | A validated candidate, complete manifest, destination and preserved input identity produce one visible finished application. The publisher owns the sibling temporary and replacement operation. | Recheck input aliases and destination, finish and validate bytes before rename, preserve the prior result on ordinary failure. Publish neither a partial unit set nor a semantically mixed artifact. Atomic visibility does not imply power-loss durability. |

The current [generation interface](../../compiler/src/lift/lift.h) and
[native publication](../../compiler/src/output/executable.cpp) remain the
integration points. BUILD.1 proposes no alternate CLI compilation engine.
The [assembly contract](compilation-unit-contracts.md) owns the detailed
manifest requirements and the distinction between logical and generated
artifact identity.

### 2.3 Lifetimes, dependencies and independent execution

| Stage | Dependency and lifetime rule | Independence, persistence and platform boundary |
| --- | --- | --- |
| Admission | Capture input once; keep content and publication identity valid independently of the pathname. | Immutable content is a future persisted input. Generic content identity is reusable; executable parsing and admission are guest-specific, file identity checks host-specific. |
| Discovery | Borrow admitted bytes/metadata; keep the catalogue while recovery and summary publication need it. | A detached catalogue could be persisted by input/parser identity. No independent entry recovery is authorized merely by splitting candidate enumeration. |
| Recovery | Retain required decoder/image/CFG owners through global closure and analysis. | Partial results are diagnostic progress, not independently reusable admitted units. Future persistent recovery needs the complete positive and negative evidence scope. Guest-specific. |
| Analysis | Retain interprocedural owners through a common convergence epoch; invalidate affected facts before export. | Worklist scheduling can evolve independently of native partitioning. No parallel publication of incompatible partial fixed points. Guest semantics are host-independent where layout assumptions permit. |
| Summary publication | Own all exported facts before releasing recovery/analyzer storage; retain or re-open only content-verified immutable input. | Value-owned records are a serialization boundary. BUILD.2 first uses in-memory snapshots; BUILD.3 may persist them after integrity and version checks. |
| Planning | Consume one immutable snapshot; keep assignments and expected manifests until assembly completes. | Pure deterministic planning is host-independent except for explicit target cost/configuration inputs. Cache-key construction is deferred. |
| Unit compilation | Borrow immutable input/summaries only; release local decoding after emission and module before context. Backend output survives the job. | Jobs can eventually run independently; start serial. Host-specific LLVM layouts/tools realize a guest-defined invocation contract. No mutable IR crosses jobs. |
| Shared support | Uses the same snapshot and execution descriptor as body jobs. Retain its completed object through link. | Can eventually run independently after the common barrier. Guest-specific image rules and host-specific descriptors are confined to this emitter. |
| Assembly | Requires all unit/support successes; retain objects and link input identity through final verification. | It is an artifact-level join, not a semantic-analysis pass. Host-specific linker/object inspection; generic compatibility validation. |
| Publication | Requires successful complete assembly and source-identity checks. Own candidate until atomic replacement/cleanup. | Persist only a validated product. BUILD.3 separately owns crash-resume records and durability policy; host filesystem mechanics stay here. |

Stage errors carry owned provenance after upstream objects are released.
Unsupported guest behavior, resource refusal, missing tool, failed compilation,
invalid object, incompatible manifest, failed link and publication I/O failure
remain distinct. An error in one stage prevents its dependent stages; the
coordinator may retain already completed independent products only under an
explicit staging/retention policy. BUILD.2 does not claim they survive a process
restart.

## 3. Source findings that determine implementation order

1. **Current summaries borrow recovery.** Incoming sites and analysis plans
   reference recovered records; decoded steps reference snapshot bytes and
   decoder-owned metadata. Extract owning summaries before releasing those
   owners. There must be no hidden LLVM or CFG pointer in a persisted record.
   [Recovery types](../../compiler/src/lift/recovery.h) ·
   [Group analysis types](../../compiler/src/lift/group_analysis.h)
2. **The body ABI is group-dependent.** ContextLayout and emitGroup choose
   fields/signatures from origins, stack/runtime/process usage, callbacks and
   tail requirements. Merely giving existing internal functions external
   linkage is unsafe when independently emitted groups choose different
   layouts. Choose the artifact descriptor before planning or emission and
   reconstruct it exactly in every context.
   [Execution context](../../compiler/src/lift/execution_context.cpp) ·
   [emitGroup](../../compiler/src/lift/lift.cpp)
3. **Image emission and bodies are coupled today.** The image plan contains
   owned data but some service references remain catalogue borrows, and
   process/callback generation consumes recovered-group details. Extract
   canonical support inputs; do not duplicate emitProcess into every unit.
   [Image plan](../../compiler/src/lift/image_memory.h) ·
   [ImagePlan::emitProcess](../../compiler/src/lift/image_memory.cpp) ·
   [emitProcessEntry](../../compiler/src/lift/execution_context.cpp)
4. **Publication still retains expensive input owners.** The CLI owns the
   analyzed image and LLVM module while external optimization, code generation
   and linking run. A narrow captured-publication-identity value can allow
   earlier release while preserving descriptor-based identity and the original
   directory-entry check. This needs its own failure/alias regressions.
   [Lift execution](../../cli/src/commands/lift_execution.cpp) ·
   [Publication](../../compiler/src/output/publication.cpp)
5. **Interprocedural facts remain global.** Caller-sensitive recovery and
   return/input/address propagation cannot be replaced by per-unit analysis.
   The wide-graph observation warrants a separate attribution investigation,
   not a performance claim based on the new partition plan.
   [BUILD.0 ownership audit](compilation-scalability-architecture.md#13-topology-and-convergence)

### Reconstructing unit-local decoding

**Proposed:** after summary publication, a job may decode the exact admitted
byte extents from the immutable snapshot using the selected decoder identity.
It reconstructs the existing local CFG/LLVM MC representation and resolves
references by stable instruction/edge/body identities. It checks instruction
boundaries, bytes, opcodes/operands under that decoder, selected edges and proof
references against the snapshot. A mismatch invalidates the job; it does not
expand recovery or quietly update the summary.

Recovery remains one authoritative closure computation. Re-decoding is a
reconstruction of an already admitted representation, with measurable cost.
Do not make every unit re-run whole-program recovery. BUILD.1b must demonstrate
an emitter can consume detached summaries after the original recovery owners
are destroyed before claiming this lifetime boundary. Streaming or paging may
be introduced later if measured global summary/input retention warrants it.
There is no demonstrated need for a second instruction IR.

## 4. Minimum native compilation design

For BUILD.2, emit each planned unit into its own LLVMContext and module,
construct declarations from the common descriptor, verify locally and emit an
ARM64 Mach-O object with the selected LLVM toolchain. Stage IR/bitcode only as
needed for the existing external optimization/code-generation route. Run O0
and O2 as explicit independent configurations. Native linking resolves body
symbols and one support object against the existing runtime and startup
archives.
[Current native output](../../compiler/src/output/executable.cpp) ·
[LLVM assessment and mechanism obligations](compilation-units/README.md)

No runtime address lookup is needed solely because a statically resolved guest
call crosses a unit. A resolved symbol can be declared in the caller and
defined exactly once elsewhere. Admitted indirect transfers retain their
guest-VA comparisons and target inventories; their dispatch cases refer to
those same symbols. Recursive symbol edges are legal assembly dependencies.
Tail transfers preserve the exact invocation signature and original activation;
they must not become ordinary calls or use an adapter that adds a returning
frame.

External linkage for body symbols should be artifact-scoped through hidden
visibility where the native target permits. Required metadata, dispatchers and
body targets need explicit references/retention roots that survive dead
stripping. Definition ownership, LLVM linkage and native visibility are
different concepts. The assembler must reject duplicate ownership even if a
weak/coalesced symbol would let the linker accept it.

Separate modules may lose inlining and propagate more state through memory at
calls; they also add file/tool/link overhead. Those are measurements for
BUILD.2, not reasons to weaken validation. Profile-selected optional context
fields avoid demanding a complete CPU register file at every native call.
All units select the same profile. Private optimization state may stay local
only when required values remain available under the existing effect and
observation contracts. Static definedness/flag proofs stay distinct from
stored values; stale backing slots do not become consumable inputs. This
requires no complete runtime definedness record or coherent fault-state
snapshot that the current EXEC contract does not supply.

LLVM supplies separate modules, declarations, verification, bitcode, object
emission and native linking mechanisms. Forge supplies guest closure,
semantic snapshots, invocation/effect meaning, image identity and admission.
ThinLTO summaries describe emitted native IR, not recovery proofs or omitted
guest edges. Whole-program llvm-link before optimization would restore a
monolithic live IR stage. ThinLTO importing, cache integration and backend
parallelism remain BUILD.5, after measuring their additional live IR, index and
linker costs.
[Historical LLVM audit](compilation-scalability-llvm.md)

### One production architecture, including one unit

The migration introduces plan/summary/support interfaces while initially
keeping one body unit. The existing public generation/publication APIs can
adapt to this internal plan, with caller ownership preserved. Temporary
comparison with an archived pre-migration build is a qualification tool,
not a permanent second implementation.

The one-unit plan uses the same body assignment, shared support owner and ABI
descriptor as a multi-unit plan. For existing complete-module APIs and text-IR
CLI output, invoke the same body and support emitters into one LLVM module,
with the plan recording both logical roles. The core publishNativeObject API
continues to receive a complete module and emit its complete native object.
For a partitioned application, the plan places the support role in a separate
object and uses complete multi-object assembly validation. These are physical
packaging choices over one lowering architecture. A body-only unit module
must not silently replace an existing complete process module or object.
BUILD.2a must preserve those API and CLI meanings; it introduces no new object
CLI option by implication.

## 5. Platform and cross-track boundaries

| Responsibility | Reusable part | Current guest/host realization and future test |
| --- | --- | --- |
| Input/body/summary identity | Canonical typed domains, immutable content references, graph references and schemas | PE metadata and x64 instruction RVAs are guest facts. A PE32 x86 image needs distinct machine/mode/ABI identity and guest-width arithmetic; no native-pointer-sized guest address. |
| Unit planning and lifecycle | Deterministic assignment, dependencies, cost records, progress and failure propagation | Guest frontend supplies admissible indivisible bodies; the host cost profile supplies estimates. A different executable format supplies its own regions and loader evidence. |
| Semantic summaries | Owned facts, explicit unknown/unsupported states, dependency and convergence identities | Register/flag/stack/exception schemas belong to the guest CPU/platform. Another CPU changes these schemas; generic unit bookkeeping does not invent a universal register layout. |
| Invocation | Artifact-wide agreement and signature/layout compatibility checks | Windows x64 guest semantics are realized through a Darwin ARM64 native ABI. Another host must qualify its own calling convention, object relocation and tail legality. |
| Shared image support | One support-definition inventory per admitted image role; one runtime owner per live occurrence | PE relocation/import/TLS and initialization rules remain with the Windows frontend/runtime. Immutable templates can serve several occurrences. Other formats/modules require their owning loader/RTP contracts. |
| Assembly/publication | Complete manifest, integrity, compatibility and atomic-result requirements | Mach-O inspection, xcrun/link invocation and filesystem replacement are host mechanisms. ELF/COFF output or Windows host publication requires its own qualification. |

These are responsibilities exposed by a current unit consumer. BUILD.1 does not
add frontend/backend factories, guest plugins or generic execution machinery.
A future second guest or host can test the separation without pre-implementing
it. An artifact manifest carries guest format, ISA/mode/ABI and host target
separately; file extension or native pointer width never supplies an omitted
guest identity.

### Outstanding dependencies and effect on BUILD.2

| Owner | Required from the current contract | Unresolved or future consumer | Initial serial gate |
| --- | --- | --- | --- |
| Recovery | Complete admitted root/edge/callback closure, byte extents, proof revocation and negative dependencies | Incremental closure compatibility and finer invalidation | **Required now:** detach current evidence without weakening admission. Cross-snapshot reuse deferred. |
| CPU | Current instruction admission and effects; CPU-QD observation/qualification rules | CPU.3c broader observers, complete definedness/control/FP state | Existing admitted cases can start now. A claim needing an unavailable observer remains blocked; no instruction expansion. |
| MEM | Current address-space/backing/view authority and accepted proof/borrow/fault contracts | MEM.2b realization and MEM.3 managed stacks may alter consumed schemas | Preserve current behavior and explicit contract identities; requalify changed consumers, do not wait for every future MEM feature. |
| EXEC | Current activation, return validation and terminal-result propagation | Stable broader execution-point/state schema, guest exception/unwind/resume support | Agree on representation of current fields in BUILD.1c; leave extension points, preserve unsupported transitions. |
| CONC | Current single-managed-execution restrictions and accepted MEM concurrency obligations | Shared-event semantics, leases, rendezvous and foreign-thread callbacks | No guest-concurrency enablement. Parallel compilation later shares immutable summaries only. |
| ARCH | Distinct guest arithmetic/identity versus native layout and policy | A concrete second guest/host and qualified adapters | No new platform needed; no PE/x64/Darwin constants in generic membership identity. |
| RTP | Catalogue signatures, one runtime state owner, current startup/runtime archives | Multi-image occurrence/binding manifests and additional provider execution | Single-image support now. Cross-image unit calls wait for RTP/recovery admission. |
| IO/FS/NET | Existing admitted service effects, buffer/retention ownership | New async/network services and richer lifecycle contracts | Not prerequisites for arithmetic units. Artifacts using new services consume their reviewed contracts. |
| CI.4 | Existing independent reference and regression gates | Tracked reference-capture reliability failures | No launcher, expected result, timeout or gate changes in BUILD.1. Unavailable references stay unavailable. |

## 6. Revised implementation sequence

The names below are **proposed task boundaries**. Each row should be an
independently reviewed PR with its own production-equivalence gate. BUILD.2
should not absorb all foundational refactors in one change. They refine the
BUILD.0 roadmap; they do not rename another track's work.

| Task | Concrete change and completion evidence | Dependencies |
| --- | --- | --- |
| **BUILD.1a — publication identity and backend lifetimes** | Extract the minimal owned publication/source-identity record; stage verified IR and release module/context before external compilation where callers permit. Preserve path/hard-link/symlink/replacement protection and previous output on failure. Measure actual retained-parent/resource change. | Accepted BUILD.1 lifetime direction; existing publication tests. Independent of partition planner. |
| **BUILD.1b — coherent owned semantic summaries** | Define versioned value-owned body/edge/proof/image/service summaries and snapshot validation. Adapt one-unit emission; destroy original recovery/analysis owners before the local reconstruction/emission control. Cover unknown effects, caller-origin revocation, changed roots and snapshot mismatch. | Recovery/CPU/MEM current semantics; exact dependency inventory. No persistent serialization requirement yet. |
| **BUILD.1c — artifact-wide guest-body ABI** | Compute one profile/layout/signature descriptor for the full snapshot; use it in one-unit lowering, direct/recursive/tail and callback/service boundaries. Compare current admitted results, traps and terminal propagation. Reject mismatched layout/signature. | BUILD.1b model; current EXEC/runtime agreement. No general context capture or new public runtime ABI without its owner. |
| **BUILD.1d — shared support emission** | Detach canonical image templates/descriptors, runtime bindings, process-entry and callback adapters from body definition emission. One support owner, correct process isolation, imports/relocations and startup order. | BUILD.1b/1c; MEM and runtime ownership; current RTP bindings. |
| **BUILD.2a — deterministic unit plans and assembly contracts** | Introduce sorted sequential packing with explicit instruction/shape ceilings, one-unit compatibility mode and default oversized-body rejection. Validate total membership and manifests before any multi-unit native publication. Preserve existing complete module/core-object and CLI output meanings. | BUILD.1b–1d; resource policy and manifest contract. |
| **BUILD.2b — serial independent object generation** | Compile planned bodies in separate contexts/modules, keep external declarations exact, release each job's owners, link all objects plus support through the existing output owner. Retain failure evidence and atomic publication. | BUILD.1a and BUILD.2a; native LLVM mechanism obligations qualified on macOS ARM64. |
| **BUILD.2c — partitioned translated-execution qualification** | Execute the [full applicable matrix](compilation-unit-qualification.md), vary partition plans, run O0/O2 independently, exercise negative assembly/publication cases and collect comparison measurements. | BUILD.2b; existing differential/CPU references plus specific missing observers. Starts alongside small implementation slices; closes the BUILD.2 milestone. |
| **BUILD.A1 — global analysis attribution** | Instrument worklist/revisit counts and phase/lifetime ownership on bounded wide/deep/recursive controls; separate return, input, address and proof-replay work. Retain semantic output equivalence. Produce evidence for a separately reviewed algorithm change if warranted. | BUILD.0 wide observation and current recovery analysis; can run alongside BUILD.1a–2c. |
| **BUILD.3 — persistent artifacts and conservative invalidation** | Verified immutable products/receipts, whole-toolchain invalidation, interruption/resume, complete final transaction, cache integrity/concurrent writers/quota policy. | BUILD.2 identities, manifests and lifetimes. Fine-grained cross-snapshot compatibility remains separate. |
| **BUILD.4 — resource-budgeted parallel compilation** | Account for global/support/link costs and overlapping jobs; use measured estimates, headroom and underestimate/cancellation policies. Qualify isolation and recovery from a failed worker. | Measured BUILD.2 working sets; BUILD.3-style completion/integrity contracts, not necessarily a persistent cache implementation. |
| **BUILD.5 — cross-unit optimization and ThinLTO** | Bound and measure importing, combined summaries, cache dependencies and backend/link concurrency; preserve guest contracts and compare no-import baseline. | Stable ABI and BUILD.4 accounting; LLVM/native semantic qualification. |
| **BUILD.6 — large-application qualification** | Licensed pinned corpus, progressively larger connected workloads, interruption/resource experiments and host budgets with measured headroom. | Earlier BUILD gates plus sufficient CPU, recovery, RTP and service admission for each corpus input. |

BUILD.1a's lifetime improvement is useful independently, but its benefit must be
measured rather than added as a hypothetical saving to BUILD.0. BUILD.A1 may
identify a limiting global term before any LLVM unit is emitted. No schedule
promises bounded-memory million-instruction compilation or commercial-game
compatibility before BUILD.6 evidence.

## 7. Validation and completion boundaries

The [qualification plan](compilation-unit-qualification.md) distinguishes
implemented scenarios from newly required partition observations and deferred
guest capabilities. The [mechanism record](compilation-units/README.md) records
what could run in this environment; a prepared experiment is not a successful
native execution. Any outstanding native mechanism check is an explicit gate
for BUILD.2b.

This PR changes research documents and isolated experiment material only.
No production compiler/runtime behavior, reference capture, admission selector,
expected guest observation, CI timeout or qualification gate changes. Ordinary
validation results and environment limitations are retained with the PR and
the [validation record](compilation-units/validation.md).

### Memory and Resource Safety

The reviewed ownership chains are input snapshot to parser/decoder views,
recovered call sites to analysis facts, context to LLVM module, support template
to runtime occurrence, and staging to final publication. The proposal gives
each a release boundary and forbids retained semantic borrows across it.
Implementation of those boundaries still requires destruction/failure tests
and applicable sanitizer execution. This research performs no production
lifetime refactor and claims no new sanitizer or guest-memory qualification.
