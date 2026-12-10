# Reconciled architectural walkthroughs

These are analytical validations of the scoped accepted contracts, not newly executed
experiments. They revisit every scenario in the immutable
[INT.1a walkthrough at its reviewed revision](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/scenario-walkthroughs.md),
against current main `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`, and add the eight
required INT.2 cases. The original descriptions, evidence and verdicts are not
rewritten. Decision IDs below refer to the [decision register](decision-register.md);
reconciliation IDs refer to [the findings register](reconciliation.md).

**Status rule.** The [explicit D01–D12 approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
dated December 9, 2026 (EST) accepts the recorded architectural scopes. These
26 walkthroughs check consistency, ownership and earliest unsupported boundaries;
they do not execute a scenario or establish implementation or qualification.
Unselected mechanisms and broader prior proposals retain their separate gates.
The [qualification reconciliation](qualification-reconciliation.md) separately
records later ordinary CI observations, exact source applicability and remaining
obligations; no scenario silently inherits another producer or profile.

## Scenario index

| ID | Original or added scenario | Result and earliest production boundary |
| --- | --- | --- |
| S01 | A-S01: load, admit, recover and compile a Windows x64 PE | Bounded path implemented; admitted-guest proof handoff still requires implementation. |
| S02 | A-S02: managed normal termination | Current one-shot chain permitted; compound completion reporting needs D05. |
| S03 | A-S03: reserve, commit, access and retire | Stops at missing commitment/decommitment consumer. |
| S04 | A-S04: stack growth and fault attribution | Fixed-stack exhaustion remains explicit; grow/retry and native-stack limits are separate. |
| S05 | A-S05: nested guest fault | Terminal propagation is current; continuation remains excluded. |
| S06 | A-S06: termination during initialization | Bounded callback chain permitted; nonzero terminal kind stops provider loops. |
| S07 | A-S07: shared memory between guest threads | Rejected; complete participant discipline and thread prerequisites remain open. |
| S08 | A-S08: synchronous file I/O | Architecturally bounded by D08; services and qualifying observations absent. |
| S09 | A-S09: termination with outstanding I/O | Current calls settle synchronously; future retained path needs a concrete consumer. |
| S10 | A-S10: duplicate resource and close concurrently | Generic guest duplication absent; original-resource/pending-publication contract retained. |
| S11 | A-S11: shared instruction/block recovery | D01 reconciles source and realization identities; production shared-body admission absent. |
| S12 | A-S12: partitioned compilation and calls | Serial exclusive-body units are independent; owned summary and unit implementation absent. |
| S13 | A-S13: precompilation transformation | Bounded identity/provenance scope accepted; specific edit contract and derived-input production seam remain absent. |
| S14 | A-S14: partial recompilation after change | Exact-snapshot assembly remains conservative; cross-snapshot reuse deferred. |
| S15 | A-S15: executable mutation rejection | Existing immutable-content admission retained; qualification remains scope-specific. |
| S16 | A-S16: Windows x86 guest | Rejected and deliberately deferred. |
| S17 | A-S17: alternative native host | Rejected and deliberately deferred. |
| S18 | A-S18: large multi-image application | Frozen two-image slice can precede general loading; large application closure unestablished. |
| S19 | Added: primary success then cleanup failure | Preserve primary observation and secondary error; implementation and controlled failure evidence required. |
| S20 | Added: guest fault then cleanup failure | Preserve guest cause; no guest reentry or invented successful retirement. |
| S21 | Added: shared source with different incoming proofs | One source identity, distinct proof-qualified native realizations unless equivalence is proved. |
| S22 | Added: new entry after semantic summary | Invalidate affected closure/proofs and dependent realizations despite unchanged bytes. |
| S23 | Added: stateless plus stateful providers | Multiple services permitted within accepted D07 scope; coherent shared state domains remain unique. |
| S24 | Added: source relocation changes executable name | Content can stay equal; consumed default startup/support identity changes. |
| S25 | Added: unrelated build edit changes observation scope | Preserve historical integrity; conservative current inapplicability until reviewed discharge or fresh evidence. |
| S26 | Added: real workload requires executable mutation | Reject incompatible profile; no local bypass or implied new execution architecture. |

## S01 — Loading, admitting, recovering and compiling a Windows x64 PE

**Decisions and identities:** D01, D02 and D03; INT-R001–R003/R022.
The descriptor-bound input owner supplies immutable bytes and observed PE facts.
Guest admission validates those same bytes against the requested interpretation;
REC should consume its immutable admitted value. Native configuration independently
supplies target, layout, ABI and deployment facts. A native-only result or default
guest tuple never proves image admission.

**Ownership and failure:** REC owns discovery and proof closure; CPU owns semantic
admission; BUILD consumes the frozen facts. `NativeCompilation` owns serialized
backend inputs after frontend/LLVM owners expire. Publication checks actual
native products and source protection before replacement; a failed stage keeps
the previous destination. Naming configuration invalidates only its semantic
consumers, independently of physical publication protection.

**Boundary and evidence:** The fixed Windows x64 choices currently agree, but the
admitted-value handoff is unimplemented. It is a provenance weakness, not an
established wrong-ISA compilation. Unsupported imports, startup or instructions
still reject. Qualification needs applicable per-case native/reference results
and negative admission controls, not merely verified LLVM IR.
[Owning contracts](../../../guest-architecture.md) · [HOST](../../../host-architecture.md)

## S02 — Managed execution through normal termination

**Decisions and identities:** D05–D07; INT-R005–R007. Registration stages one
occurrence with private writable storage, stable borrowed immutable artifacts,
Windows state and one core memory/execution authority. READY is published only
after acquisition succeeds. RUNNING pins the occurrence without holding the
lifecycle mutex over guest execution.

**Ownership and failure:** Generated activations and admitted callbacks share one
root invocation and terminal result. Root leave removes stack authority and
restores routing. Allowed native CRT finishing retains its owned state/endpoints
before descriptor retirement and public publication. Failed registration unwinds
only acquired resources; competing managed run/close remains refused while RUNNING.

**Boundary and evidence:** Ordinary one-shot completion remains supported within
its profile. D05's primary/cleanup/integrity dimensions still need implementation
and controlled compound-failure observations; ordinary success does not supply
them. CI.4c's raw PE return question is separately empirical and cannot globally
narrow the selected-root result. The retained completion copy grants no new run.
[Current lifecycle](../../../runtime-architecture.md#12f--process-lifecycle-integration)

## S03 — Reservation, commitment, access and retirement

**Decisions and identities:** D04/D05; INT-R014. MEM owns guest allocation,
backing, view and page-state identities; HOST owns native mapping mechanisms.
Reservation publishes logically inaccessible guest pages even when the native
mapping is readable/writable. Physical residency and guest commitment remain
different facts.

**Ownership and failure:** Existing reservation acquisition prepares storage and
records before publication; release removes authority before native storage
retirement. New allocation/backing identity is required when the same guest VA
is reused. A failed native release is reported under its ownership contract and
does not reopen the range or authorize blind retry.

**Boundary and evidence:** General reservation commit/decommit and guest VM service
consumers are absent. Existing architecture supplies most ownership/transaction
requirements; this is principally a bounded implementation obligation. Commit
introduces accessible borrowers, so it cannot inherit the reservation-only
release proof. Qualification must include permission/accounting/zeroing,
rollback, partial failure, alias and stale-access cases under applicable native
and independent Windows observations.
[MEM contract](../../../guest-memory-architecture.md#memory-state-transitions)

## S04 — Guest stack growth and fault attribution

**Decisions and identities:** D05/D06; INT-R014/R015. The current fixed 4 KiB
stack has root-invocation ownership, byte-origin marks and protected continuations.
Future growth belongs to a stable stack incarnation plus MEM allocation/page
authority; TIB bounds remain a projection and cannot authorize native pointers.

**Ownership and failure:** A growable-stack implementation must identify the
pending instruction phase, completed effects and valid retry state. PUSH/LEAVE
may already have changed RSP; REP may have completed iterations. A guard event
cannot simply repeat the whole instruction. After transition, stale borrows must
expire and access be revalidated. An exhausted growth path preserves defined
prior effects and terminates under the selected fault contract.

**Boundary and evidence:** Growth/probe support is absent; probe/helper recovery,
machine-defined stack-byte policy and exact Windows guard behavior remain
consumer-specific prerequisites. Native recursion consumes a separate stack;
a larger guest reservation does not remove its limit. Require independent guard
and probe observations plus separate controlled native-depth/exhaustion evidence;
do not infer SEH or universal continuation support.
[Managed stacks](../../../guest-memory-architecture.md#managed-guest-stacks)

## S05 — A fault during nested guest execution

**Decisions and identities:** D05/D06; INT-R005/R009/R015. A→B→C shares one
root result while each logical guest activation retains its continuation,
origin and saved-state obligations. C's checked fault seals execution; failure
returns prevent subsequent guest effects in B and A. Completed stores stay
completed. Native inlining does not change the logical obligation to expose the
fault at the nearest surviving observed activation.

**Ownership and failure:** Ordinary native returns retire local owners and
restore routing; root retirement removes stack access. Public fault observation
can outlive execution as owned data. It cannot resume an activation or authorize
another access through retired stack authority.

**Boundary and evidence:** The integrated retirement stage and its exact claim
scope are reconciled separately in qualification-reconciliation.md. That evidence
does not establish selective unwind, SEH, general resumability, or combined
cleanup failure. D05/D06 acceptance preserves the gates for an actual consumer,
state/effect mapping and new independent observations.
[EXEC qualification owner](../../managed-fault-retirement-qualification.md)

## S06 — Guest termination during initialization

**Decisions and identities:** D05–D07; INT-R006/R007/R023. A permitted initializer
table is read through MEM; each borrow ends before an admitted callback enters
the existing guest chain. The target plus its registration origin and checked
continuation authorize dispatch. The callback does not mint another process,
thread or root invocation.

**Ownership and failure:** A terminal result stops iteration and callers before
later initializers or guest instructions. The correct predicate is nonzero
terminal result kind; pending means no terminal outcome. Native return restores
callback routing, after which the existing root/provider retirement applies.
Guest cleanup is invoked only when the selected API explicitly authorizes it.

**Boundary and evidence:** Correcting the provider-loop sentence changes no
working loop. Current bounded initializer cases remain applicable only under
their observer/producer contract. General multi-provider startup needs D07 and
acquisition rollback; arbitrary loader notifications, nonlocal unwind and
post-seal callbacks remain excluded.
[Provider loops](../../../runtime-provider-architecture.md#terminal-outcomes-and-provider-loops)

## S07 — Multiple guest threads accessing shared memory

**Decisions and identities:** D04/D05; INT-R004. Production rejects a second
managed guest chain. Separate occurrences with private writable backing do not
establish same-process guest concurrency. A future thread needs guest identity,
CPU state, stack/TLS/error ownership and admitted carrier access to one AddressSpace.

**Ownership and failure:** Every conflicting direct instruction, helper, copy,
alias, callback and native participant must obey the same selected discipline.
MEM owns authority and backing; CPU owns event semantics; CONC owns complete
participation; EXEC owns quiescence. Shared stack data additionally needs coherent
return/origin metadata. Revocation closes admission and drains old authority
before publication; storage survival alone cannot authorize a stale access.

**Boundary and evidence:** No complete general representation is selected.
Homogeneous scalar evidence cannot settle mixed-width overlap, runtime copies,
object lifetime, alias transitions or external native participation. The smallest
distinguishing candidate experiments are proposed in D04. Single-chain admission
remains until all relevant contracts, implementations and native/reference
obligations qualify; removing RUNNING checks would not establish them.
[Accepted MEM amendment](../../../guest-memory-architecture.md#int2-accepted-shared-access-boundary)

## S08 — Synchronous filesystem I/O through guest memory

**Decisions and identities:** D08; INT-R008. General file services are absent;
standard-output `WriteFile` is a different current consumer. The accepted bounded first-file contract
captures a path into owned staging, reserves capacity/publication authority,
immediately owns a native open, admits pinned object identity/share claims and
publishes a typed guest binding. Path spelling and fd numbers are not resource
incarnations.

**Ownership and failure:** An operation retains the original open/cursor and
establishes MEM's stable invocation-scoped operand contract. Per-open serialization
orders native progress and cursor update. Late output publication failure keeps
the consumed prefix and cannot replay the native read. Binding removal blocks
new use while admitted grants settle; sharing remains until effect-capable use
ends, then native ownership retires.

**Boundary and evidence:** D08 accepts the FS-P1 portions of IO.2a MD01–07/11–13;
implementation/qualification of that read-only regular-file slice remain. Prove
whole-call stability A for all operands or require B/reject. With no
escaping work, callbacks or conflicting authority mutation, no general scheduler,
async engine, cancellation manager or provider framework is prerequisite.
Shared-domain synchronization and actual translated buffer/error/partial-effect
controls remain mandatory even with one guest thread.
[Synchronous operations](../../../guest-io-architecture.md#synchronous-operations)

## S09 — Termination while I/O remains outstanding

**Decisions and identities:** D05/D08; INT-R005/R008. Current calls settle in
their invoking frame; they may block and promise neither cancellation nor a hard
shutdown deadline. RUNNING prevents concurrent managed close. Moving that work
to a detached worker would create a new unsupported lifetime.

**Ownership and failure:** A future retained operation must own its original
resource, native request, staging, MEM output binding and carrier contract before
the initiating frame returns. Cutoff closes new admission; cancellation only
requests settlement. Handle/VA reuse cannot retarget the operation. Completion,
guest-output disposition and notification each require their own applicable
authority. Sealed guest execution is not reopened.

**Boundary and evidence:** The concrete retained consumer, original-binding
memory mechanism and delivery/settlement protocol are absent. Drain must preserve
provider finish-only endpoint grants until finishing consumes them; waiting for
those grants first creates a cycle. Require causal completion/cancel/cutoff,
partial-effect, stale-delivery and failed-drain observations before expansion.
[Terminal sequence](../../../guest-io-architecture.md#terminal-sequence)

## S10 — Resource duplication and concurrent close

**Decisions and identities:** D08; INT-R008. General guest duplication remains
unimplemented. Host descriptor duplication during standard-stream capture does
not qualify guest handle-table semantics. A pending duplicate retains the
original resource incarnation and publication authority, separately from the
numeric source binding.

**Ownership and failure:** Under the proposal, source close removes its live
binding but cannot destroy a resource held by a pending duplicate. Commit creates
the target's live reference before consuming the pending one; target cutoff
instead aborts the reservation without resurrection. An already admitted native
use survives binding removal only until its scoped grant settles. Same-open
duplicates share the intended cursor/domain; independent opens remain distinct.

**Boundary and evidence:** IO's existing model supplies obligations, not production
native synchronization. Qualify last-close versus pending duplicate, target
cutoff, stale generation/incarnation, capacity exhaustion and consuming native
close behavior. Historical evidence restoration cannot turn a retained failed
observation into a passing current capability.
[Publication and cutoff](../../../guest-io-architecture.md#publication-versus-cutoff)

## S11 — Multiple functions sharing instructions or blocks

**Decisions and identities:** D01; INT-R001/R012. The existing specimen's two
entries share a RET; current exclusive-body recovery conservatively rejects it.
The accepted D01 model gives the unchanged instruction one admitted source identity,
with graph membership and function/region views over it. A block split changes
graph projection, not unchanged instruction bytes.

**Ownership and failure:** REC owns boundaries/conflicts and root evidence;
analysis owns incoming-state and positive/negative proof premises. BUILD assigns
one owner to each native realization. Distinct contexts may clone the tail;
source equality alone never establishes native interchangeability. An entry
inside another instruction is a decode conflict, not an ordinary block split.
New roots revoke affected proofs and downstream realization eligibility.

**Boundary and evidence:** The accepted mapping resolves the identity contradiction
at contract level but does not implement shared recovery. Require both call orders,
distinct incoming-state controls, contradictory decode rejection, correct native
definition ownership and baseline/O2 reference equivalence. Serial units retaining
the current exclusive-body restriction need not wait for this capability.
[REC owner](../../block-oriented-code-recovery.md#43-build-identity-reconciliation)

## S12 — Serial compilation units with cross-unit calls

**Decisions and identities:** D01/D12; INT-R001/R016. Global recovery/analysis
must converge before a detached semantic summary freezes facts and negative
dependencies. A unit plan partitions context-qualified native definitions,
not guest process or memory ownership. Serial exclusive-body units may be the
first consumer; shared-tail admission is conditional, not a hard prerequisite.

**Ownership and failure:** Calls, recursion and tails retain the artifact-wide
invocation/result/continuation contract. Definitions have one owner and callers
use matching declarations. Shared mutable state/support is not duplicated per
unit. Reconstruction checks frozen facts instead of independently recovering a
weaker graph. Final assembly rejects missing/duplicate definitions, ABI or snapshot
mismatch and incomplete publication, preserving the previous output.

**Boundary and evidence:** Owned complete summaries, unit emission and final
assembly are absent. Actual translated cross-unit call/tail/fault/effect tests
and independent O0/O2 observations are required; handwritten link success is
insufficient. Recursion forms call-graph cycles without requiring parallel
scheduling, ThinLTO, persistent caching or general cross-snapshot reuse.
[BUILD contracts](../../compilation-unit-contracts.md)

## S13 — Admissible precompilation transformation

**Decisions and identities:** D01/D12; INT-R019/R021. A bounded same-form,
whole-instruction replacement binds the original bytes, plan, stage and intended
effect. PATCH owns a private candidate and provenance; PE input must own the
derived immutable snapshot. Equal final bytes can have equal content identity
while different plans retain different provenance.

**Ownership and failure:** Derived content traverses normal PE/guest/REC/CPU/MEM
admission. Original physical publication protection remains independently live.
No annotation or receipt grants instruction support. Failure discards the private
candidate and preserves original/prior output. Changed bytes or interpretation
invalidate consumed source/proof identities; unchanged bytes do not erase changed
semantic knowledge or plan provenance.

**Boundary and evidence:** The research transaction model is not the production
owned-derived-input API. Implementation can wait for a specific workload. Qualify
the intended changed effect and preserved unrelated effects against independent
original/derived references, plus stale-plan, wrong-input and admission negatives.
Existing executable-immutability evidence is only one dependency and does not
qualify PATCH execution.
[PATCH owner](../../../binary-transformation.md)

## S14 — Partial recompilation after changed input

**Decisions and identities:** D01/D02/D12; INT-R001/R002/R016/R019. Initial
assembly requires exact semantic-snapshot agreement. A changed root/caller set,
provider plan, startup name, ABI or proof premise may invalidate a product even
when its instruction bytes are identical.

**Ownership and failure:** BUILD consumes complete dependencies and verifies
actual artifact bytes/configuration. Cache location or filename does not prove
eligibility. Changed negative premises, such as a newly discovered callback
root, require reconsidering incoming-state proofs. Failed/interrupted artifacts
never become completed units, and final publication preserves the old output
until a complete compatible assembly exists.

**Boundary and evidence:** Production units/cache are absent; general cross-snapshot
reuse remains deferred. An exact-snapshot implementation may conservatively
regenerate after change without solving a general dependency-equivalence theorem.
Any later stronger relation needs positive and negative mutation controls,
including unchanged-body/new-root, changed naming/provider/layout and stale
receipts, plus the same semantic qualification as fresh compilation.
[Reuse contract](../../compilation-unit-contracts.md#7-incremental-reuse-and-interruption)

## S15 — Rejection of unsupported executable mutation

**Decisions and identities:** Authorized immutable-content requirement;
INT-R021. Compiler admission covers each translated instruction's immutable
source and runtime MEM admission covers its stable executable backing for the
entire module/registration lifetime, including inactive intervals. Physical
storage identity, view permissions and stability are not interchangeable.

**Ownership and failure:** Tracked writable overlap, mutable executable backing
and incompatible representation reject before publication. PE-entry retains its
stricter whole-image startup rule; function/artifact mode need not reject an
untranslated section that receives no accessible row. Trusted native lenders
must prevent external physical aliases or writes beyond the runtime's tracked
scope. Retirement drains borrowers before storage ends.

**Boundary and evidence:** The old audit's pending ordinary G10 evidence is
reconciled in the qualification document, not rewritten here. No applicable pass
licenses runtime mutation/JIT or proves arbitrary host interference impossible.
Specialized recovery admission controls retain their own execution inventory;
PATCH's independent native equivalence remains an additional gate.
[Executable stability](../../../guest-memory-architecture.md#executable-content-stability-contract)

## S16 — Future Windows x86 guest

**Decisions and identities:** Authorized sole production target; D03;
INT-R003/R013. A PE32/x86 request remains rejected. Future parsing could observe
its machine/layout separately from native ARM64 configuration, but only an
explicitly admitted guest interpretation could select decoder, arithmetic,
calling convention, state and provider compatibility.

**Ownership and failure:** CPU owns architectural wrapping; MEM receives checked
guest ranges whose extents must not wrap. A 64-bit internal address carrier does
not implement x86 semantics or require native storage below 4 GiB. ABI adapters
must decode guest fields, TLS/stack and handles explicitly. Interpretation or
layout changes invalidate artifacts; failed admission publishes no occurrence.

**Boundary and evidence:** This capability is deliberately deferred, not a
prerequisite for current Windows x64 work. A new decoder option alone would not
qualify execution. A later authorized consumer would need independent state/ABI,
pointer/range, callback/provider and native execution observations under its
actual selected profile.
[Guest architecture](../../../guest-architecture.md)

## S17 — Alternative native host

**Decisions and identities:** Authorized sole production target; D03/D12.
The current native resolver admits macOS ARM64 only. Guest Windows x64 semantics
remain independent of a future native target's machine, ABI, object format,
deployment rules and host memory/I/O mechanisms.

**Ownership and failure:** HOST validates target-sensitive IR, target-C layout,
actual runtime/archive members and final products. MEM keeps guest authority;
native mappings/handles are private mechanism identities. Target changes invalidate
dependent ABI/products; failed compile/link/publication preserves the old result.
Acquisition failure and retirement retain the selected native owner's contract.

**Boundary and evidence:** A port is deliberately deferred. Generating an object
or executing Windows as an independent guest reference does not qualify a Forge
native Windows host. Actual calls/layout, runtime effects, deployment, page geometry
and release behavior need native evidence. No new guest architecture, registry
or host-class hierarchy is required merely to retain the separation.
[HOST owner](../../../host-architecture.md)

## S18 — Large multi-image application

**Decisions and identities:** D01/D03/D05/D07/D11/D12; INT-R007/R012/R016–R020.
Current production stops at absent cross-image binding/execution. The accepted bounded
frozen two-image plan binds image roles/content, bases, callable/data imports,
provider requirements and state domains before native generation. Runtime
occurrences own distinct mutable storage; live occurrence tokens are not cache keys.

**Ownership and failure:** One process/core retains memory and terminal authority;
providers own coherent semantic domains. Initialization tracks acquired phases
and rolls them back in dependency order; retirement waits for admitted borrowers
without replaying guest callbacks after seal. Unit partitioning creates neither
another process nor another writable image.

**Boundary and evidence:** The provider-pair remains a candidate first bounded
consumer; it does not require dynamic lookup, unload or arbitrary loader callbacks.
Its reference success is not translated Forge support. A large application adds
separate recovery closure, stack/state/services, event/graphics and whole-pipeline
resource obligations. Only a runnable selected workload can establish long-run
capacity and late correctness; no commercial-scale feasibility claim follows.
[Provider composition](../../../runtime-provider-architecture.md#the-first-additional-image)

## S19 — Primary success followed by native cleanup failure

**Decisions and identities:** D05; INT-R005. At a valid trusted boundary, preserve
the complete guest success result as an owned primary observation before
fallible retirement. A subsequent provider finish/release error is a secondary
cleanup fact from that owner, not a new guest terminal event.

**Ownership and failure:** Preserve one seal and prohibit reentry. The public
legacy projection can retain its current runtime-failure behavior; the richer
diagnostic observation must distinguish successful guest work from failed overall
completion. Known-consumed release and unknown retirement have different resource
consequences. Do not reuse an affected environment whose integrity is unknown.

**Boundary and evidence:** Current code can replace the guest result, so this
policy is accepted under D05 and unimplemented. A controlled owner-seam failure must verify
the primary snapshot, secondary error, public projection, no later guest effects
and safe ownership/readmission refusal. An ordinary passing finish cannot close
this scenario; no in-place public ABI expansion is authorized.
[Existing limitation](../../managed-fault-retirement-qualification.md#cleanup-errors-and-host-integrity)

## S20 — Guest fault followed by cleanup failure

**Decisions and identities:** D05/D06; INT-R005/R015. Preserve the first valid
guest fault and its completed effects before attempting applicable retirement.
Secondary failure records what cleanup could not establish. It does not replace
the guest cause, clear terminal state or turn a native failure into Windows SEH.

**Ownership and failure:** Current faults skip ordinary CRT stream finishing;
this scenario must not add that behavior. Retire only owners whose preconditions
remain valid. Unknown routing/borrow retirement requires refusal of subsequent
admission and retention/quarantine of potentially borrowed storage. A prior
trusted detached observation can remain readable; potentially corrupted mutable
state cannot be declared trustworthy by copying it afterward.

**Boundary and evidence:** No safe admitted root-leave corruption producer was
established. A later bounded implementation must distinguish controlled release
failure from violation of trusted invariants, and qualify both reporting and
readmission refusal. Successful nested-fault propagation alone does not demonstrate
safe recovery from a compromised native environment.
[EXEC owner](../../../runtime-architecture.md)

## S21 — One source instruction with distinct incoming-state proofs

**Decisions and identities:** D01; INT-R001/R012. Roots A and B reach unchanged
source instruction T. A proves a flag/register origin that B does not. Image,
admitted interpretation, position and bytes can identify the same T while graph
membership and proof contexts remain distinct.

**Ownership and failure:** REC owns T and its membership; analysis owns each
context's assumptions/effects; BUILD owns each realization's definition. Emit
distinct native realizations unless the required semantics and proof premises
are demonstrably equivalent. Unique native ownership applies per realization,
not per source address. Joining knowledge must conservatively lose unsupported
facts rather than import A's guarantee into B.

**Boundary and evidence:** Current exclusive-body admission may reject the shape;
the accepted mapping does not bypass that. Qualify both entries/call orders,
different defined/opaque state, shared-tail effects and rejection when B needs
an unproved value. Native deduplication is optional; cloning preserves the
conceptual distinction without a persistent identity registry.
[BUILD identity owner](../../compilation-unit-contracts.md#22-recovered-code-and-evidence)

## S22 — New recovery entry after semantic-summary publication

**Decisions and identities:** D01; INT-R001/R012/R016. A new entry root can split
a block and add callers while instruction bytes remain unchanged. REC publishes
new graph membership; analysis revisits incoming-state, reachability, omitted-edge
and other absence premises. Source identity and semantic-snapshot identity need
not change together.

**Ownership and failure:** BUILD may consume only a complete compatible summary.
Affected proof contexts and their realizations/support invalidate; an old unit
cannot retain an assumption merely because it still decodes identical bytes.
Exact-snapshot assembly refuses mixed old/new summary products. Failure to reach
closure is an explicit admission/incompleteness result, not a guessed graph.

**Boundary and evidence:** Detached production summaries and general shared
recovery remain absent. A future bounded test establishes a summary, adds a new
root that invalidates a prior fact, and requires rejection/regeneration with
correct native/reference effects. A digest-only cache check would miss the
semantic dependency; general cross-snapshot reuse remains deferred.
[Semantic summaries](../../compilation-unit-contracts.md#3-semantic-summary-publication)

## S23 — Stateless and stateful provider composition

**Decisions and identities:** D07; INT-R007/R020/R022. A single occurrence can
select several stateless services and several stateful services sharing one
explicit guest-visible state domain. Provider implementation, selected binding,
instantiated owner and domain identity are distinct. Multiple independent domains
are allowed only when the guest semantics actually isolate them.

**Ownership and failure:** Stateful allocate/free or FILE operations consuming
one domain must agree on its one coherent state authority; incompatible per-call
overrides reject before initialization. Independent stateless services need not
create duplicate process state. A failed initializer unwinds acquired resources
without retiring an uncreated instance or running post-seal guest code. Finishing
retains only its declared endpoint dependencies before final retirement.

**Boundary and evidence:** D07 repairs cardinality at the accepted contract level;
production composition remains absent. Qualify mixed services,
cross-service state identity, independent-domain isolation, incompatible overrides,
partial-init rollback and last-user retirement. A global provider package registry
or blueprint system is unnecessary for a frozen explicit two-image plan.
[Provider selection](../../../runtime-provider-architecture.md#component-selection)

## S24 — Source relocation changes default guest executable naming

**Decisions and identities:** D02; INT-R002. Reading equal PE bytes under a new
basename can change generated default guest executable identity and therefore
startup command line/title/argv. Binary content can be equal while the consumed
semantic startup configuration differs. Physical source identity still serves
publication protection; output path is a separate publication choice.

**Ownership and failure:** The support/startup consumer binds the resolved default
or explicit override policy it actually consumes. Relocation invalidates that
consumer when it changes the selected guest value; it does not rename source
instructions or turn every path into a universal code key. An override does not
retroactively make an artifact's embedded default irrelevant unless its contract
guarantees that behavior.

**Boundary and evidence:** There is no current stale-cache defect because no
production reuse mechanism exists. Before support reuse, compare equal bytes
under two names and with explicit startup overrides; observe guest values and
reject an incompatible support artifact while preserving publication safety.
[Name producer](../../../../compiler/src/lift/image_memory.cpp)

## S25 — Unrelated build edit affects an observation source scope

**Decisions and identities:** D09/D10; INT-R010/R011. A whole-file contract
legitimately includes a shared build or generator file. An unrelated edit changes
the digest, so historical capture integrity and its original result remain
unchanged while current-source applicability changes.

**Ownership and failure:** The original observation owner retains its exact
producer and contract. The applicability assessor reports changed/unknown as
appropriate, not historical failure and not current success. A derived adapter
must preserve that distinction and expose unsupported assessment explicitly.
Only a reviewed dependency/compatibility contract or new applicable evidence can
discharge the current obligation; new matching expected values are insufficient.

**Boundary and evidence:** CI.4c supplies an actual cross-track transition to
reconcile. A future narrower recipe/dependency inventory needs both irrelevant
edit controls and relevant semantic/observer/compiler/configuration/build edits
that still invalidate. Measure fan-out and maintainer/native renewal cost before
infrastructure work; no registry, validator or gate changes occur in INT.2.
[Applicability reconciliation](qualification-reconciliation.md)

## S26 — Representative application requires executable mutation

**Decisions and identities:** Authorized immutability/sole target constraints;
D11/D12; INT-R021. A candidate with a required JIT, runtime unpacking or self-editing
path violates the stable executable-content dependency. More instruction forms,
a permissive loader or a precompile patch receipt cannot make that runtime
behavior compatible with the current AOT profile.

**Ownership and failure:** The application inventory records the precise mutation
requirement and rejects the incompatible selected profile before claiming support.
An independently reproducible static build variant may be considered only with
its own binary/dependency identity and explicit scope. It does not establish
support for the original mutating application. No live invalidation or native
recompilation authority is introduced.

**Boundary and evidence:** Preserve existing rejection controls and collect only
the application-specific evidence needed to explain incompatibility. Any strategic
expansion requires separate maintainer authorization and a complete execution,
coherence, lifetime and qualification design. Until then the application path
is deliberately deferred or replaced by another bounded workload.
[Application selection](application-driven-delivery.md)

## Validation result and limits

All eighteen original scenarios and all eight additional scenarios have a
disposition, named decisions/owners, identity and invalidation behavior, failure
or retirement boundaries, earliest missing production mechanism and remaining
qualification obligation. The scoped accepted contracts reveal no necessary cycle
between serial units and shared recovery, synchronous files and asynchronous
operations, frozen composition and general loading, or terminal execution and a
universal continuation framework. Their conditions remain explicit above and in
[dependency-analysis.md](dependency-analysis.md).

The strongest unresolved architectural mechanism is still complete shared-access
representation/participation. The strongest lifecycle uncertainty is the safely
observable treatment of unknown or unsafe native retirement. Raw Windows entry
completion also remains empirical until the retained CI.4c observations exist.
These scenarios are consistently restricted; none is represented as solved by
document publication. No new native execution, hosted workflow dispatch, rerun,
randomized campaign or application build was performed for these walkthroughs.
