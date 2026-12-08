# Binary modification and software preservation (PATCH.0)

**Architectural research and bounded experiments; no production patch admission.**
Windows x64 → macOS ARM64 remains the sole production implementation target.
This investigation changes no compiler or runtime behavior, guest instruction
admission, public schema, supported host, required CI gate or runtime loading
policy. Every PATCH decision below is a proposal for review.

**Research baseline:** latest `main` resolved at task start on December 8, 2026,
[`800a1d745473c676c4ab978b728bf84ac67e60b2`](https://github.com/RecastIR/forge/commit/800a1d745473c676c4ab978b728bf84ac67e60b2).
It includes COMP.2/COMP.2a, HOST.0/HOST.0a and BUILD.1. Their historical captures
keep their own producer identities; their merge does not implement their proposals.

## 1. Findings and scope

**The practical first preservation boundary is an explicitly selected,
deterministic transformation of an immutable guest input, before normal loading,
recovery and lifting.** A community can distribute a recipe and independently
authored replacements while users supply the exact original executable and assets.
Forge should preserve input identity, reject inapplicable targets, produce a
distinct derived image and run the ordinary admission pipeline over that result.
It should not infer that the result is correct merely because the patch applied.
[Baseline and source audit](binary-modification-contracts.md)

The principal conclusions are:

1. **Existing modifications split at execution boundaries.** Assets and ordinary
   interpreted scripts often belong to an application profile; offline binary
   deltas can precede compilation; inline detours, ASI loaders and native script
   extenders depend on executable code and live process mechanisms. A library
   named `ddraw.dll` is a guest subsystem implementation, not automatically a
   compatible native Forge provider. The six inspected projects expose these
   differences directly. [Ecosystem assessment](binary-modification-ecosystem.md)
2. **An address is a locator, not an applicability proof.** Bind the original
   module digest, profile, stage input, exact expected bytes and target evidence.
   A missing or ambiguous selected target must fail. Recovered identities depend
   on the recovery configuration and cannot be carried unchanged through an
   arbitrary earlier patch. [Identity assessment](binary-modification-contracts.md)
3. **Function replacement needs a guest contract.** Matching a native C prototype
   does not establish guest state, stack, flags, memory, callback, allocator or
   termination compatibility. Preserve logical guest entry identity where guest
   pointers or indirect targets observe it, and bind a qualified implementation
   behind that identity. This is downstream work, not an existing extension API.
   [Substitution proposal](binary-modification-contracts.md)
4. **A native instruction-cache flush cannot repair stale translated semantics.**
   If the guest bytes change after compilation, both the admitted execution
   dependencies and their compiled representation may be stale. Recommend
   immutable admitted code initially, with edits completed before compilation.
   Current enforcement gaps remain visible; this report does not close them.
   [Coherence assessment](#6-executable-code-coherence)
5. **Preservation is a reproducible configuration plus evidence.** Keep original
   correctness cases separate from intended changes, and test preserved
   observations alongside the visible fix. BUILD remains the artifact and
   dependency authority; PATCH must not introduce another compilation cache or
   CPU qualification ledger. [Qualification](#12-modification-qualification)

### Deliverable map and evidence vocabulary

| Subject | Canonical record |
| --- | --- |
| Direction, taxonomy, placement, coherence, composition, profiles, decisions and roadmap | This report |
| Current implementation versus adopted contracts versus proposals; target identities; substitution; invalidation and ownership | [Contract assessment](binary-modification-contracts.md) |
| Six representative projects, mechanisms, versions, dependencies and licensing observations | [Ecosystem assessment](binary-modification-ecosystem.md) |
| Exact upstream revisions, inspected file identities and dated documentation | [Source register](binary-modification-sources.json) |
| Synthetic fixtures, producer contract, commands, raw observations, rejection controls and unavailable environments | [Experiment package](binary-modification/README.md) |
| Final checks, independent review findings and local environment limitations | [Validation record](binary-modification-validation.md) |

**Source-observed** identifies an inspected implementation. **Documented** refers
to an upstream claim. **Reproduced** is limited to the exact retained experiment
and environment. **Model** is an executable architectural model, not a Forge
execution. **Inference** is a reasoned consequence of those facts. **Proposed**
is future work. **Blocked/not run** never means successful or qualified. This
report reuses COMP.2/COMP.2a's existing pcrecomp evidence, including its corrected
observer and retained failures; it does not repeat that investigation.

## 2. Modification taxonomy and compatibility matrix

The following is an architectural feasibility assessment, not a support list.
"Precompile" means the effect can in principle be established before normal
Forge admission; it does not mean an arbitrary existing installer can be executed
as a compiler hook. Guest addresses and native implementation addresses remain
different even on the same OS and ISA.

| Class and examples | Modified entity, time and identity | Execution consequences | Forge relationship and present limit |
| --- | --- | --- | --- |
| **A. Assets:** textures, models, audio, localization, archives, resource/data files | Application files selected before launch; content/path/namespace identities | No additional guest machine code by itself; behavior and resource use can still change | Application-owned overlay/profile. Preserve the application's loaders and FS contract; current Forge is not a general game asset runtime. Embedded PE resources instead change the image. |
| **B. Scripts and data:** game scripts, serialized state, configuration | Files or guest data; before launch or at a defined runtime event | Ordinary scripts run through the original admitted interpreter; native script-extension components add executable requirements | Data-only distribution can remain external. Existing interpreter instructions/APIs and runtime writes must be admitted. JIT scripts are a separate dynamic-code workload. |
| **C1. Static data/constant patches** | Exact original/derived image bytes before loading | Changes executable semantics when code consumes the data; no new module required | Best first bounded PATCH candidate after identity contracts. Normal loading/recovery still apply; no public patch implementation exists. |
| **C2. Static instruction/branch patches** | Complete instruction spans in a versioned image | Changes instructions, edges, reachable instructions or state effects | Feasible before lifting, subject to fresh recovery and CPU admission. A same-length edit does not preserve control-flow proofs automatically. |
| **C3. Structural patches/deltas** | PE sections, imports, relocations, entry metadata, added code or whole file | May introduce modules, new code/data classification and different placement | A derived file is possible; supported output must pass all ordinary validation. Structural editing and delta decoding are outside the first bounded representation. |
| **D1. Inline detours/trampolines/runtime instruction edits** | Live guest executable bytes and new executable storage after loading | Requires relocated overwritten instructions, original continuation, fresh code execution and coherence | Existing hook binaries are not admitted. Translate the intended effect into an explicit static edit or substitution where possible; otherwise defer. |
| **D2. IAT/vtable/function-pointer edits** | Guest data containing code identities, at runtime | Data write may redirect execution to additional code; some accesses were already resolved or bound at compile time | Requires a live read plus an admitted target and correct dispatch. Current static service binding is not redirected by merely changing an IAT slot. No blanket compatibility claim. |
| **E. Guest plugins:** ASI/DLLs, native script extenders, callbacks | Additional guest module bytes, imports, initialization and registration | Additional guest execution, ownership, callbacks and possibly code mutation | Requires RTP module admission plus REC/CPU/MEM/EXEC/CONC contracts. General dynamic guest DLL/ASI support is absent. |
| **F. API/subsystem replacements:** graphics, audio, CRT, window/input, FS/environment | Guest API boundary or explicitly selected native provider | Provider code and guest observable behavior change, including state/resources/errors | RTP owns provider identity and semantics; HOST owns native mechanism/ABI. Original Windows wrappers are not host-native drop-ins. Graphics/audio modernization is not implemented here. |
| **G. Semantic recompilation:** recovered function/call substitution, semantic operation edit, instrumentation, explicit IR pass | Recovered or transformed semantic identity before native generation | Rewrites guest meaning or observations under state/effect contracts | Valuable later extension boundary. Recovery annotations alone cannot authorize new semantics. No general substitution, instrumentation or arbitrary LLVM plugin interface is added. |

This classification permits mixed projects: SilentPatch combines code hooks and
data fixes; xNVSE combines script-facing APIs, native plugins and game-specific
hooks. Evaluate each component of a mod set rather than assigning compatibility
to a project name. The [source assessment](binary-modification-ecosystem.md)
explains the inspected implementations and their original execution environments.

## 3. Static transformations and target applicability

### 3.1 Mechanisms and version sensitivity

| Mechanism | Required interpretation and proposed rule |
| --- | --- |
| Absolute file offset | Bind an exact file snapshot and checked extent. A disk offset is not an RVA; reject a range outside retained bytes or inside a forbidden structural area. |
| RVA | Bind module identity and validated section mapping. A mapped zero-filled tail is not necessarily backed by file bytes; an offline byte replacement needs an explicit file-backed span. |
| Guest VA | Bind the module occurrence and actual guest base; derive RVA with checked arithmetic. Do not assume preferred image base equals loaded placement. |
| Section-relative offset | Bind section identity, not merely its name, and resolve using the validated layout; reject overlapping/ambiguous section mappings. |
| Exact expected bytes | Require a uniquely resolved target, complete equality and a declared replacement extent. Byte equality alone does not prove code/data class or instruction boundaries. |
| Masked signature | Scope to an explicit module/region and bound matching work and result count. Wildcards identify candidates; final exact preconditions and recovery evidence establish applicability. Defer generic scanning in the first implementation. |
| Binary delta | Pin source and delta identities, decoder/options/limits and expected output digest. Treat decoder success as a byte-production result; validate the complete derived image afterwards. |
| Section/import/relocation addition or rewrite | Recompute and validate all affected metadata, bounds, permissions, address references and loader writes. Do not emulate structural changes through arbitrary raw writes in the initial profile. |

The file/RVA/VA distinctions follow the [PE specification][pe-format]; the
complete candidate-identity assessment, including symbols, recovered functions,
blocks, semantic operations and annotations, is in the
[contract companion](binary-modification-contracts.md). xdelta's inspected
integrity mechanisms and their configuration limits are recorded in the
[ecosystem assessment](binary-modification-ecosystem.md); a portable delta format
does not provide PE or guest semantic validation by itself. [VCDIFF][vcdiff]

Different storefront releases, official updates and localized binaries require
separate original-content applicability entries or an explicitly qualified
equivalence rule. PE timestamps, product strings, filenames and storefront labels
are useful diagnostics but insufficient identity. Already modified files are
different inputs; do not silently treat them as pristine originals. Packed inputs
need a separately admitted, reproducible derivation and ordinary downstream
validation, not an automatic unpacker or native execution fallback. Each module
has its own identity; an executable digest alone cannot identify its DLL set.

### 3.2 Proposed fail-closed resolution sequence

1. Capture authorized original inputs through the existing immutable-snapshot
   owner; retain physical identity for output-alias protection separately from
   content identity. Check the selected guest/application profile and complete
   module set.
2. Resolve selected patch identities, declared prerequisites, implementation
   identities and ordering into one immutable plan. Fix every stage's input
   identity and scope before application. An optional patch can be explicitly
   unselected; a selected patch's missing target cannot become a successful no-op.
3. Resolve locators in the named stage's image/recovery domain. Require the
   declared exact cardinality. Reject zero, multiple or partial matches, invalid
   instruction boundaries, conflicting code/data facts, wrong bytes and changed
   function boundaries. Diagnostics retain candidates and the failed predicate.
4. Check expected bytes/effects and ownership before staging a transformation.
   A later patch consumes a declared predecessor output, never a mixture of
   original coordinates and silently changed bytes. Re-resolve after changes
   unless a validated mapping contract establishes how the target survives.
5. Produce a distinct private derived image and exact changed-byte inventory;
   validate output identity and structural constraints. Admit it through normal
   parsing, recovery and instruction selection. A valid delta result or matched
   signature cannot waive any of those checks.
6. Publish the finished result and receipt only after all selected operations and
   required validation succeed. Preserve the original and previous successful
   output on failure. Classify applicability, malformed input, unsupported
   semantics, resource limit, tool failure and publication failure separately.

### 3.3 Revalidation after a static edit

Revalidate DOS/COFF/PE headers and machine/mode; file/mapped sizes, alignment and
section extents; checked file/RVA/VA mapping; entry/unwind/TLS/export/import data;
relocation types, ranges and fixups; mapped permissions and loader-owned writes;
and image limits. Recovery must reconstruct candidate eligibility, function and
instruction boundaries, code/data classification, reachable edges, indirect
targets and callback evidence. CPU admission and semantic obligations apply to
every newly reachable or changed form. MEM and EXEC proofs must be derived again
where consumed facts changed. Preserve signature/certificate provenance as
original-input evidence, not an assertion that a modified artifact retains the
original publisher's approval. BUILD owns dependency closure and publication.
[Owners and invalidation matrix](binary-modification-contracts.md)

## 4. Transformation placement in the pipeline

The preferred public direction is a small set of explicit guest-facing contracts.
Implementation convenience inside LLVM does not make internal IR a stable
application interface. All rows below are proposals or assessments, not new APIs.

| Placement | Input identity and available information | Validation, state and control consequences | Reproducibility, portability and recommendation |
| --- | --- | --- | --- |
| **A. Original binary → derived image** | Immutable original module plus transformation; byte/layout facts | Full ordinary loader/recovery/CPU validation afterwards; original guest addresses can be preserved by bounded edits but are not guaranteed by arbitrary rewriting | Strong inspectable before/after identities, stage isolation and ordered composition. Cross-host when guest profile is unchanged. **First-class first.** |
| **B. Loader interpretation transform** | Validated image plus explicit loader-policy identity | Must preserve mapping, relocation/import ownership and guest observable bytes; cannot silently disagree with the on-disk receipt | Less inspectable than a concrete derived image; bind each changed interpretation to BUILD identity. **Defer general hooks**; retain typed loader policy with its owner for a demonstrated consumer. |
| **C. Recovery annotations** | Snapshot, decoder/recovery configuration and evidence-backed candidates | REC checks entry/edge/boundary assertions and contradictions; an annotation must not bypass unsupported reachable instructions or erase effects | Portable guest facts but recovery-version dependent; invalidate dependent proofs. **REC-owned input**, separately identified from a behavioral patch. |
| **D. Guest semantic edit** | Admitted recovered operation/body and explicit semantic/effect contract | Recompute state, memory, flow and instruction obligations; define fault/termination order and original-address observations | Potentially host-independent and more stable than backend IR. **Later first-class boundary** after REC/CPU/EXEC can describe and qualify it. |
| **E. Function substitution** | Original function identity plus replacement identity and full guest ABI/state contract | Preserve entry/return authority, registers/origins, flags where required, memory/resource behavior, callbacks and logical function-pointer identity | Portable guest or semantic implementation can span hosts; native replacement needs target-specific adapters. **PATCH.3**, behind qualified contracts. |
| **F. LLVM IR pass** | Exact generated semantic snapshot, internal ABI/layout, LLVM/compiler and pass identities | Must verify IR and preserve or explicitly change guest semantics, checks, callback/continuation ownership and code metadata | Fragile across compiler/LLVM changes; invalidates affected objects and evidence. **Internal implementation mechanism**, not the initial public patch interface. |
| **G. Runtime-provider selection** | RTP provider/contract/implementation identities and resolved bindings | RTP validates guest ABI, state, allocator, callback, errors and lifecycle; HOST validates native ABI and mechanism | Reproducible explicit selection; provider may be host-specific. **RTP-owned first-class contract** consumed by a preservation profile. |
| **H. Generated native binary edit** | Exact linked artifact, native format/ISA/ABI and tool identity | Can invalidate unwind, relocations, integrity/signing, optimization assumptions and BUILD's finished artifact; guest mapping may be lost | Host/toolchain specific, poor semantic diagnostics and composition. **Outside the initial PATCH contract**; never publish the old BUILD identity for edited native bytes. |

Function substitution alternatives and the complete entry/return, state, memory,
ownership and qualification obligations are specified in the
[contract companion](binary-modification-contracts.md). Guest code replacements
remain guest code and need CPU/recovery admission. Native replacements are trusted
host code only after an explicit trust decision; a portable source language does
not remove target ABI or guest data-layout adaptation.

## 5. Existing runtime hooks and original-function continuation

| Hook mechanism | What the original implementation expects | Forge compatibility consequence |
| --- | --- | --- |
| Inline branch detour | Overwrite an executing function entry with a branch to hook code; modified instructions execute immediately | A pre-lifting edit is possible if every new target/instruction is admitted. A runtime write does not rewrite existing native translations. |
| Trampoline / call-original | Decode enough complete instructions, relocate displaced PC-relative operands/branches, execute them and jump back to the original continuation | A guest trampoline is new guest code. A compile-time substitute needs an explicit original-body or original-continuation contract; it cannot call an arbitrary native address that happens to match the original VA. |
| IAT replacement | The call reads a live guest import slot containing a callable pointer | Current Forge service lowering may bind the call without a live slot read. Supporting this needs an owning binding/dispatch contract and new qualification; native IAT patching is a separate object. |
| Vtable / function-pointer replacement | Read mutable guest data, use the new pointer with the original calling convention | The write may be data-only, but the target must already be admitted or introduced through a new explicit module/dispatch contract. Pointer equality must still observe guest identity. |
| Runtime plugin hook | OS loader maps guest DLL, performs initialization/import/TLS work, then plugin installs hooks/callbacks | Needs admitted guest module execution and lifecycle before considering hooks. ASI is not a data format that Forge can simply consume. |
| Executable allocation / generated code | Allocate, fill and execute new instructions; update caches/protections and sometimes thread PCs | Requires a separately justified dynamic execution or invalidation architecture; deferred. No implicit native execution of guest pages. |

MinHook's thread suspension, instruction relocation and native cache maintenance
are relevant source evidence for the complexity of original-process hooks. They
are not a protocol for changing an active translated invocation. Windows documents
instruction-cache coherence for newly executable regions; Forge additionally
needs coherence between guest bytes, recovery and native translation.
[MinHook assessment](binary-modification-ecosystem.md) · [VirtualProtect][virtual-protect]

A replacement that calls the original body also needs rules for recursive calls,
whether internal calls re-enter the replacement, tail transfer, faults and normal
return. Model original-body access as a distinct implementation identity with an
explicit invocation contract; keep the public guest function identity stable.
Do not invent a general interior-PC continuation from a native function pointer.
EXEC owns that capability, and its absence blocks such a substitution profile.

Running the regenerated program on Windows, even Windows x64, does not make its
native instructions, image layout, imports or stack interchangeable with the
original Windows guest. HOST.0 reaches the same conclusion for same-ISA native
execution. [HOST preservation handoff](host-platform-portability.md)

## 6. Executable-code coherence

Track at least these different objects: original file bytes; derived file bytes;
loaded occurrence bytes after declared relocations/loader writes; admitted
recovered instructions and their proofs; native code generated from that
snapshot; dispatch entries; and live invocations using a particular code version.
Content equality at one stage does not establish equality at the next. A write
through an alias can affect executable backing even when its guest VA differs
from the admitted entry's VA. MEM's backing identity, not a PATCH-private address
map, must own that relationship. [MEM/EXEC assessment](binary-modification-contracts.md)

| Policy | Requirements and implications | Assessment |
| --- | --- | --- |
| **A. Immutable admitted executable code** | Seal code after declared initialization; reject writes/protection changes or new execution that would violate it. Cover aliases, compiler-proven accesses, service buffers, embedding and every artifact mode. Active invocations retain one code version. Reuse artifacts only for the same admitted identity. | Recommended initial runtime policy. AOT-friendly, deterministic failure and no invalidation/publication protocol; excludes self-modifying code and ordinary runtime detours. Current source does not enforce it universally. |
| **B. Explicitly transformed executable image** | Complete selected transformations, validate the derived snapshot and compile it; keep runtime code immutable as in A. Changed input gets fresh recovery, BUILD dependencies and qualification identity. | Recommended initial modification workflow together with A. Compilation cost occurs before execution; works with eventual BUILD reuse when dependency closure is proven. |
| **C. Controlled invalidation and recompilation** | Detect all code-affecting writes and aliases, assign versions, invalidate transitive proofs/artifacts/dispatch, settle active invocations, compile and atomically publish new code with failure handling. Define old-frame continuations, callbacks, concurrent readers and rollback. | Deferred. Technically possible as a separate architecture, but much more than page dirtiness or a cache flush. Pausing one OS thread does not establish guest quiescence or valid continuations. No current implementation evidence. |
| **D. Restricted dynamic execution** | Explicitly admit a bounded workload and separate execution mechanism, with the same guest memory, execution, provider and observation contracts. Define transitions, state transfer and unsupported cases. | Deferred product/architecture decision. It cannot be an invisible fallback when static admission fails; no interpreter/JIT/dynamic recompilation is implemented or selected here. |

**Existing enforcement gap:** the PE executable-entry validation rejects writable
executable sections, but function lifts and embedded process artifacts can admit
paths whose translated code describes the original snapshot. Current memory
documentation records this as G10; neither the sealed-image contract nor this
proposal proves that every runtime executable write is already rejected. PATCH.1
must obtain an owner-approved coverage inventory, and production PATCH.2 admission
must be bounded to paths with the required immutability enforcement. Do not
retroactively advertise the current gaps as supported self-modification.
[Source findings and exact owners](binary-modification-contracts.md)

The E4 model demonstrates why stale compiled behavior survives a guest-byte edit
and how proposed immutable/version checks reject that mismatch. It does not
implement those checks in Forge. Under A/B, code mutation failure must be explicit
before a successful invocation is reported; it must not continue with whichever
version is convenient. Initial failure behavior can refuse the operation or
artifact profile according to the owning API, rather than promise recovery after
an already visible unsupported write.

## 7. Composition, conflicts and failure atomicity

Recommend an **explicitly ordered list with declared dependencies and conflicts**
for the first bounded profile. Dependencies form a checked acyclic relation;
the resolved list must satisfy it. This does not require an automatic patch
solver, commutativity inference or general plugin orchestration. Separate the
human-selected recipe from the immutable order that will actually execute.

Each selected operation needs a patch identity/version and implementation digest;
applicable original/module identities; its immediate stage-input identity;
target identity and expected bytes/state; owned writes or semantic targets;
prerequisites, exclusions and order; expected stage-output identity; intended
behavior changes and preserved obligations. Multi-module recipes must identify
the whole set and the module affected by every operation.

| Conflict | Initial detection and disposition |
| --- | --- |
| Overlapping byte writes | Reject in the initial profile, including coincident equal writes unless a later explicitly reviewed composition rule permits them. Ordered dependence is not blanket permission to overwrite. |
| Same function substituted twice / competing instrumentation | Reject competing ownership. A future wrapper chain needs explicit before/after order, original-body access, reentrancy and state/effect composition. |
| Stale target after an earlier edit | Re-resolve in the named predecessor output; reject wrong bytes, moved boundaries, changed classification or invalidated evidence. |
| Incompatible branch/function boundaries or ABI | REC/CPU/EXEC must re-establish reachable edges, state/effects and invocation compatibility. Disjoint byte ranges do not establish semantic independence. |
| Global data or allocator/provider conflict | Check declared read/write/dependency and provider-selection contracts; reject incompatible layout/state/ownership choices even if patch bytes are disjoint. |
| Mutually exclusive behavior / different expected results | Require an explicit application profile choice. Both patches cannot be called correct by changing an observer to ignore the disputed field. |
| Missing prerequisite, order cycle or unknown required patch | Reject resolution before publication. Preserve a diagnostic plan and failed predicate, not a successful partial result. |

Syntactic overlap detection is necessary but incomplete. A branch edit in one
function can make another patched function unreachable; changing a data-table
layout can invalidate a nonoverlapping reader; replacing an allocator can break
ownership in unrelated callers. Application declarations add useful evidence,
but only owning analysis/qualification can establish the affected dependencies.
The E5 models deliberately distinguish byte conflicts from control-flow and
application-data dependencies. [Experiment scope](binary-modification/README.md)

Apply all stages to private derived snapshots. On resolution/application/validation
failure, retain diagnostic evidence if requested and discard unpublished outputs;
leave original inputs and the previous successful product unchanged. Do not
attempt to undo arbitrary native plugin side effects and call that transactional.
For multiple outputs, BUILD must define one publication unit, such as a staged
artifact set referenced by one committed manifest, rather than assume a series
of independent file renames is atomic. Visibility, crash recovery and power-loss
durability are separate guarantees. [BUILD publication contract](compilation-unit-contracts.md)

## 8. Reproducibility, provenance and BUILD invalidation

### 8.1 Distinct records and authorities

| Record | Purpose and contents | Authority and limit |
| --- | --- | --- |
| User preservation recipe | Supported original release/module/asset set, optional choices, patch/provider requirements and application scenarios | Application-maintained intent; may contain unresolved selections. It is not executable permission or proof of a completed transformation. |
| Resolved immutable plan | Exact input digests and guest/native profiles; ordered patches, targets, implementation identities, preconditions, provider bindings, recovery annotations, limits and behavior contracts | PATCH owns selected transformation facts; other owners validate their contracts. This record fixes what is to run. |
| Compilation/execution configuration | Compiler/LLVM/toolchain, native target/layout/ABI, runtime archives, configuration, entry mode and selected observers | Existing HOST/RTP/BUILD/CPU owners. PATCH refers to these identities rather than copying their schemas. |
| Transformation receipt | Actual stage inputs/outputs, target resolution, exact changed ranges, tools/options, statuses, rejected predicates and retained artifacts | PATCH records what happened. An output digest alone does not prove the claimed transformation was applied correctly. |
| Compilation artifact records | Semantic snapshot, consumed dependencies, unit/support/object/link identities and publication completeness | BUILD remains authoritative. No separate PATCH cache, object manifest or incremental scheduler. |
| Qualification evidence | Exact original/transformed configurations, raw observations, intended differences, preserved properties, independent references and sensitivity controls | Existing CPU/runtime/application qualification owners. A patch receipt is not a qualification ledger. |

Retain original and derived module identities independently of loaded occurrence
and placement; required original asset identities; selected guest profile and
native execution target; patch identities/versions and applicability predicates;
replacement source/object/adapter identity; runtime-provider identity; recovery
annotations and configuration; all tool versions/options and consumed inputs;
derived images and BUILD artifact references; qualification configuration and
expected behavior changes. Record external decoder or compiler inputs explicitly,
including environment inputs that influence results. Avoid hidden wall-clock,
filesystem order, network fetch or machine-specific selection in resolved plans.

These are **requirements, not a public manifest schema**. Simple byte edits,
target predicates, ordering and expected observations can remain declarative.
A function implementation, decoder or compiler pass is executable code with a
separate implementation/trust identity. A recipe cannot turn that code into
harmless data merely by naming it in JSON. Reproducible outputs require stable
inputs and deterministic tools; a content digest records an output even when
bit-for-bit reproducibility has not yet been demonstrated.

### 8.2 Conservative invalidation

Initially re-run loading/recovery/analysis and regenerate the complete affected
application artifact for any executable-image, import, relocation, recovery,
function-semantic, provider-contract or instrumentation change. Recompute
qualification applicability for every consumed observation. More precise reuse
must be a BUILD dependency-closure result with evidence for both positive and
negative recovery assumptions, not a patch author's claim that "one function
changed." Current Forge emission is monolithic; BUILD.1's partitions and stable
artifact contracts remain proposals at this baseline.

An external asset change that is neither consumed by compilation nor folded into
generated metadata need not invalidate unrelated native objects; it still changes
the preservation configuration and affected application-scenario evidence.
Guest image data and application-owned external assets are different categories:
an embedded constant or table may be compiled into support storage or analysis
facts. The [complete invalidation matrix](binary-modification-contracts.md)
covers loader observations, identities, flow/memory proofs, cross-unit references,
objects, links, bindings and qualification for each requested modification class.

## 9. Instrumentation and diagnostic transformations

Instrumentation can expose function entry/exit, memory and API accesses, control
flow, resource lifetime, performance counters, assertions and unsupported
behavior. Prefer typed observation points at existing guest semantic/execution
boundaries over arbitrary generated-IR edits. Record the instrumentation version,
event contract, selected sites and observation sink in the transformed identity.
REC supplies site identity; CPU/EXEC define the meaningful state at that point;
MEM and IO define permitted data access; BUILD includes the dependencies.

Before admitting an observation, specify register bits **and origins**, defined
flags, stack/continuation protection, memory effects and access faults, event
ordering, callback/terminal behavior and resource ownership. A native logging
callback must not acquire guest continuation authority or execute guest code on
an unadmitted thread. Bound buffering and failure behavior; choose explicitly
whether overflow rejects the run, drops an identified diagnostic event or
terminates the scenario. A partial trace cannot silently certify a complete one.

| Intended use | Required qualification |
| --- | --- |
| Entry/exit or API tracing | Correct site identity and ordering; nested calls and terminal paths; preserved state/origins; exact arguments only where the ABI contract justifies interpretation |
| Memory/resource diagnostics | Correct access and lifetime attribution; no extra invalid memory access; no escaped borrowed pointers; no use after retirement |
| Assertions over guest state | A defined observation point and field semantics; assertion failure classified separately from guest failure; negative controls that deliberately violate each asserted property |
| Performance or concurrency observations | Measured overhead and buffering effects; reentrancy and synchronization policy; explicit limits on claims about timing or scheduling |
| Scenario qualification | Complete deterministic input and relevant application-state observations, with missing/truncated event rejection and a mutation demonstrating observer sensitivity |

A behavior-preserving diagnostic claim is scoped to its observed properties.
Extra calls, allocation, synchronization or I/O can alter timing and scheduling
even when the scalar result agrees. Deliberate semantic changes need a separate
changed-behavior contract; they cannot be disguised as instrumentation.
[CPU observation authority](../instruction-qualification.md) ·
[EXEC state boundaries](guest-execution-state-research.md)

## 10. Representative preservation profiles

All profiles below are architectural scenarios; none qualifies a commercial game.
The original user-supplied module and asset set must be explicit. Recompilation
does not automatically repair application defects, widen guest pointers, replace
obsolete dependencies or modernize graphics.

| Scenario | Required guest / native host / providers | Mechanism and inputs | Qualification, distribution and remaining blockers |
| --- | --- | --- | --- |
| **A. Modern Windows compatibility** | Exact old Windows guest ABI; future qualified Windows native host; selected historical API/CRT contracts | Known-version static fix or substitution, optional qualified providers; original application/modules/assets | Original Windows, unmodified translated and modified translated paths; full results and preservation scenarios. HOST implementation and application API coverage remain required. Same OS does not admit old DLL hooks. |
| **B. Cross-ISA preservation** | Windows x64 within current admitted subset to macOS ARM64; x86 guest needs separate ARCH/CPU/ABI work | Guest-addressed patches or portable semantic replacements, with host-specific adapters where required | Guest-width/layout/register/flags/memory and callback checks across native hosts. Native patch bodies do not migrate automatically. No x86 support or game compatibility is added here. |
| **C. Legacy dependency replacement** | Guest API/CRT/module contract plus qualified RTP provider and native HOST mechanism | Explicit provider selection; original module graph and replacement identity, separate allocator/state ownership | API errors, partial effects, callback and lifecycle behavior; provider notices and dependency distribution review. Modern native API availability is insufficient evidence. |
| **D. Community engine fixes** | Admitted original/replacement instructions and effects; target host and runtime already supported for the application profile | Versioned byte/branch fix, recovered-function substitution or semantic transformation | Independent expected fix plus original unaffected behavior; target-resolution and wrong-version controls. App knowledge belongs in the profile, not shared compiler rules. |
| **E. Existing asset/script mods** | Admitted original resource loaders/interpreter and required FS/data semantics | External overlays and scripts with explicit content/order; no executable plugin component presumed | Load order, serialized state, save and scenario checks; update asset identity without gratuitous object rebuild. Native script extensions and script JITs are separate blockers. |
| **F. Community-maintained project** | Complete guest/native/provider profile; reproducible selected toolchain | Distribute recipe, independently authored fixes and qualification scenarios; users supply exact originals | Fail on missing inputs, version mismatch or unavailable required patch; retain receipts and reproducible setup. Review rights for every redistributed component and generated product separately. |
| **G. Instrumented qualification** | Qualified observation boundaries, deterministic reset/input and native observation sink | Identified diagnostic transformation plus application scenario | Compare changed and preserved fields, detect dropped events and planted regressions; timing/long-duration behavior stays unqualified until separately measured. |

Forge owns general admission, identity integration, typed transformations and
diagnostics; the application project owns version maps, asset organization, fixes,
scenario inputs and expected changed behavior. RTP owns replacements of shared
OS/runtime contracts. HOST, CPU, REC, MEM, EXEC/CONC and BUILD retain the explicit
cross-track responsibilities in the [ownership matrix](binary-modification-contracts.md).

## 11. Trust, licensing and distribution boundaries

### 11.1 Proposed trust model

Treat recipes, deltas, signatures, annotations and original binaries as untrusted
data. Their syntax validity and content digests establish neither publisher trust
nor semantic correctness. Loading and resolving a recipe must not execute a build
hook, fetch arbitrary dependencies or load native extensions. User selection of a
recipe authorizes only the declared transformations and input/output scope; any
executable extension needs an explicit, separate trust and capability decision.

| Input / boundary | Architectural requirement |
| --- | --- |
| Recipe paths and output names | Resolve only within authorized input/output roots; reject traversal, unsafe absolute paths and source/output aliasing; account for links and replacement races through existing snapshot/publication owners. |
| Delta decoder and signature matching | Bound input/output size, expansion, match region/count, time and work; checked arithmetic; deterministic malformed/limit errors. An upstream decoder must run with explicit capabilities and no incidental file/process authority. |
| Recovery annotations | Treat as asserted evidence; validate against original facts and conflicts. Do not let annotation syntax grant executable admission or erase a required control-flow edge. |
| Guest replacement/plugin | Validate module/instruction/ABI identity and guest execution authority; use the same guest memory and resource owners. General plugins remain unsupported. |
| Native replacement/compiler pass | Host code execution, independent of whether it runs during compilation or at runtime. Require explicit trust, versioned ABI/effect contract and isolation/capability design; no in-process auto-loading from recipe metadata. |
| Generated artifacts | Verify identity, completeness, native format and consumed bindings before publication. Valid compiler output does not make an untrusted application safe to run. |
| Resource exhaustion and failure | Quotas and deterministic refusal before publication; terminate external work with owned process/temp lifetimes; retain failure provenance without treating partial output as success. |
| Confused deputy | A recipe cannot borrow compiler credentials, host filesystem/process access or provider authority beyond the selected operation. Shared guest ownership is not a sandbox for arbitrary native extension code. |

This is a design requirement inventory, not a complete sandbox implementation or
a claim that existing compiler execution isolates hostile input. Keep risk at the
owning boundary; do not add patch-specific memory, thread or resource authorities.

### 11.2 Distribution assessment

No upstream implementation code, commercial executable, game asset or proprietary
runtime is copied into this change. The fixtures and probe implementations are
independently authored. The [ecosystem report](binary-modification-ecosystem.md)
records exact inspected licenses and unresolved provenance; a repository label
does not settle the licenses of its dependencies or generated outputs.

| Material someone might distribute | Required provenance / unresolved review |
| --- | --- |
| Independently authored recipe or replacement | Authorship, license, target/source references, included constants/code and dependency notices; establish the rights of the actual contents. |
| Binary delta | Identity of source/target and delta generator; inspect included literal data and applicable rights. A small patch file is not an automatic legal exemption. |
| Original or modified executable | Distribution authorization and input rights; modification does not erase the original executable's ownership or applicable conditions. |
| Generated source or native executable | Original-input rights plus every incorporated runtime, replacement, library and tool-generated component; Forge's license alone is not a redistribution grant for the whole result. |
| Guest plugin or native extension | Exact component/dependency license, attribution and chosen linking/distribution arrangement; absence of an explicit upstream grant is an unresolved blocker to code reuse. |
| Original assets, configuration bundles or saves | Identify author/owner and permitted redistribution; preserve user-provided originals when rights are unresolved. |
| Third-party runtime dependencies | Existing Forge distribution policy and component-specific source/notices/relink or replacement obligations where applicable; separate review of actual packaging. |

Recommend distributing recipes, original implementation components and synthetic
tests while requiring user-supplied original software. This reduces the amount of
original material a preservation project needs to distribute; it does not settle
copyright, license, contract or jurisdiction-specific questions. Record such
questions for a separate production distribution review, following
[Forge's licensing policy](../licensing.md). DRM circumvention, anti-cheat bypass,
unauthorized online-game modifications and obsolete kernel drivers remain outside
this investigation.

## 12. Modification qualification

Preserve the unmodified reference case permanently. A new patch may deliberately
change an output, but it cannot rewrite the old qualification expectation and
thereby make an incorrect unmodified recompilation pass. Bind each observation
to its original/derived image, transformation plan, compiler/provider/native
configuration, input/reset contract and exact observer. Retain raw values before
normalization. [CPU qualification](../instruction-qualification.md) ·
[Historical evidence](evidence-revisions.md)

| Claim | Required evidence and comparison |
| --- | --- |
| Original application behavior | Independent original execution in the specified reference environment, with its own input/reset/observer identity; retain failures even if translation is unavailable. |
| Unmodified recompilation correctness | Compare admitted original and translated behavior under the existing CPU/runtime/application contract. Passing a modified case is not a substitute. |
| Correct patch application | Reconstruct target predicates, exact transformation, original/derived identities and changed ranges; reject wrong version, wrong bytes, missing/ambiguous target and partial application. |
| Intended changed behavior | Independently defined application requirement, reference model, specification or corrected implementation; the patch's own output is not its sole oracle. |
| Preserved behavior | Explicit exact state/effect fields and allowed differences: relevant registers/origins/flags, memory, calls, resource order, errors, outputs and terminal behavior. No unspecified field can be called preserved. |
| Replacement implementation | Guest ABI, state, memory, callback, allocation and termination obligations for the selected replacement and adapters; integrate with instruction/provider qualification where they apply. |
| Application compatibility | Deterministic scenarios, files/saves and relevant application state; startup or one scalar result is an appropriately bounded observation, not full compatibility. |
| Cross-host modified behavior | The same resolved guest modification with each required host/provider configuration, native execution and typed comparisons. Cross-generation alone is insufficient. |
| Long-duration behavior | Explicit sustained workloads, coverage/time bounds, memory/resource lifecycle and failure observations; not implied by synthetic probes. |

Apply the intended-change predicate and all preserved-property predicates to the
same observation. E6 includes a deliberately bad replacement whose visible fix
succeeds while a preserved state field changes. The observer must reject that
case, demonstrating why checking only the new return value is inadequate. The
experiment's explicit-state C mechanism is limited to those recorded fields; it
does not certify actual Win64 register preservation or Forge byte-origin rules.
[Experiment observations and limits](binary-modification/README.md)

Reuse COMP.2a's lessons: type observations before comparison; never suppress an
integer difference because its bits resemble a pointer; never reinterpret an
integer as a float and accept it through tolerance; scope justified float
tolerance to named floating fields with a separate policy identity. A relocated
guest pointer may be compared by an independently established logical identity
when that is the reviewed contract, but raw guest pointers and arbitrary integers
must not all be normalized away. Include controls showing the observer detects
the changed fields and preserved-property regressions.
[COMP.2/2a observer findings](pcrecomp/translation-and-certification.md)

Future gameplay replay, deterministic input streams, save-file comparisons and
application-state projections are useful downstream consumers. Each needs a
reset contract, nondeterminism policy, completion witness and sensitivity controls.
Do not declare normal completion from shell exit alone or remove fields until two
runs happen to match. Qualification remains owned by the existing authorities;
PATCH contributes transformation and changed-behavior identities, not a competing
support-status ledger.

## 13. Bounded feasibility evidence

The [experiment package](binary-modification/README.md) is the canonical record
for its producer contract, fixtures, commands, tool identities, raw observations,
negative controls, exact output inventory and blocked integration lanes. The
fixtures are independently authored and require no commercial software. Models
and host-native mechanisms are labeled separately from original Windows or
translated Darwin execution.

| Experiment | Question and retained observation requirements | Claim boundary |
| --- | --- | --- |
| **E1 — Static identity** | Original synthetic PE, exact expected bytes, deterministic edit and byte diff, original/derived digests, structural inspection, wrong-version/wrong-byte rejections and unchanged original | Offline transformation/structure feasibility. GNU PE inspection and modeled return semantics are not Windows execution or Forge admission. |
| **E2 — Target resolution** | Exact, missing, ambiguous, wrong-boundary and wrong-byte outcomes; base/placement variation with resolved module/RVA facts | Fixed-fixture resolution model, not a production signature scanner or recovery proof. |
| **E3 — Function substitution** | Independently authored original/replacement implementations, arguments/results, explicit preserved-state and memory fields, invalid state/signature contract | Host-native explicit-state mechanism/model. Does not supply a Forge substitution API or qualify a native function as a guest replacement. |
| **E4 — Executable coherence** | Original bytes/compiled meaning versus changed bytes/stale result; proposed immutable and version-validation outcomes | Executable architectural model; no production code write, recompile, invalidation or interpreter. |
| **E5 — Composition/dependencies** | Independent and overlapping edits, missing prerequisite, earlier target invalidation, control-flow dependency and application-only data, unpublished failure result | Transaction and dependency model; no actual BUILD artifact reuse claim. |
| **E6 — Changed behavior** | Original, correct replacement and deliberately bad preserved-property observations; independent intended-change and preservation predicates | Bounded observer sensitivity. Original Windows and Forge translated paths require unavailable environments/toolchain and stay explicit. |

**Observed capture:** producer
`b6b73f563a9b8921a256526b09217b259a3f64ba` on Linux x86_64, Go 1.27.4,
GCC 14.2.0 and GNU binutils 2.44; its exact history is retained in the
[producer bundle](binary-modification/producer.bundle). All eight recorded commands completed with
exit status zero. Both PE files are 2,048 bytes; only offset `0x201` changes from
`0x28` to `0x2a`. All eight target-resolution cases and the direct static-edit
rejection controls agree with the bound experiment contract. Separately, the
native C mechanism observes argument 7 producing original result 9 and
replacement result 12 with the intended memory write. The defective replacement
also returns 12 but flips one modeled RBX bit, and the full observer rejects it;
the bad-signature case records no invocation. The two mechanisms are not an
end-to-end PE recompilation. [Retained receipt](binary-modification/evidence/linux-x86_64-v1/receipt.json)
· [Raw C observations](binary-modification/evidence/linux-x86_64-v1/native-execute.stdout)

Evidence completeness is determined by the applicable producer contract's expected
case/stage inventory, not by the records that happened to succeed. Reconstruct
conclusions from retained bytes, trace events and native stdout, not a successful
collector exit or stored `passed` field. A producer-source digest, raw-log digest
or archive proves binding only when the validator also checks the selected
contract and semantic observations. Removed, duplicated, contradictory or
unobserved records must fail or remain incomplete. Preserve source identity and
historical applicability distinctions from the shared
[evidence mechanism](evidence-revisions.md).

The native macOS ARM64 and original Windows execution lanes are not available in
the local Linux environment. Forge's pinned development toolchain is also absent.
Those limitations block integrated recompilation evidence, not the explicitly
bounded offline and model questions. No production support or host qualification
is inferred from these experiments. Exact observed outcomes and validation
commands are retained in the experiment package and completion record.

## 14. Proposed decisions and unresolved questions

Existing accepted contracts retain their original owners and identifiers. The
decisions below are **PATCH proposals** and do not become adopted production
admission merely by merging this research. Each row names its alternative,
evidence, implementation owner and qualification/limitation boundary.

| ID / proposed choice | Alternatives and tradeoff | Evidence | Owner, required implementation and gate |
| --- | --- | --- | --- |
| **PATCH-D01:** first admission is bounded pre-lifting derived-image transformation | Loader mutation, runtime hooking or arbitrary IR are more powerful but hide identity/state/coherence obligations | E1; static ecosystem mechanisms; existing immutable snapshot/publication seams | PATCH.1/2 + loader/REC/CPU. Exact-image, expected-byte, ordinary admission and negative controls; no structural/dynamic generality initially. |
| **PATCH-D02:** keep original, derived, loaded, recovered, semantic and compiled identities distinct | A filename/RVA/output hash alone is simpler but cannot bind version, placement, recovery or backend configuration | Identity assessment; COMP.2 version maps; E1/E2 | PATCH/REC/MEM/BUILD. Typed stage references and provenance, wrong-domain controls; no new duplicate artifact identity authority. |
| **PATCH-D03:** selected missing/ambiguous/wrong-byte targets fail | Best-effort skips can keep a mod loader running but misreport a required preservation fix | COMP.2 E4 missing-target result; ASI loader; E2 | PATCH.1/2. Exact cardinality and stage preconditions; optional selection decided explicitly before application. |
| **PATCH-D04:** locators need independent applicability/evidence | Automatic signature matching may span releases but has ambiguity and instruction-boundary risk | PE address model; SilentPatch version/pattern behavior; E2 | PATCH + REC. Bound module/region/bytes/profile and recovery facts; no universal stable function signature promised. |
| **PATCH-D05:** recovery annotations and behavioral edits have separate identities | Treating both as overrides is convenient but can erase source facts or silently alter semantics | Existing recovery/source-fact policy; COMP.2 manual annotations | REC + PATCH. Validate assertions, record conflicts, invalidate proofs; annotations never waive CPU admission. |
| **PATCH-D06:** future substitution uses a complete guest invocation/effect contract | Matching C prototypes or replacing LLVM names is easy but omits stack/origins/flags/ownership | Existing invocation/origin contracts; E3/E6; pcrecomp substitutions | PATCH.3 + REC/CPU/EXEC/MEM/RTP. Explicit implementation/adapter identity and architectural witnesses; no general interior-PC continuation. |
| **PATCH-D07:** guest and native replacement implementations are distinct profiles | Raw same-ISA calls avoid adapters but confuse guest addresses, state and host pointers | HOST.0; service catalogue; MinHook continuation | RTP/HOST/EXEC + PATCH.3. Guest-code admission or target-qualified native bridge; every host needs its own ABI/lifetime evidence. |
| **PATCH-D08:** initial runtime uses immutable admitted code; edits precede compilation | Dynamic invalidation or alternate execution permits more mods but requires versions, quiescence and publication protocols | E4; MEM G10; runtime hook source traces | MEM/EXEC/CONC/REC + PATCH.2. Close or explicitly exclude uncovered artifact/access paths before production admission; no mutation support added here. |
| **PATCH-D09:** ordered stages with explicit dependencies/conflicts | Unordered sets or inferred commutativity reduce user configuration but can accept semantic conflicts | E5; version-specific edits and overlays | PATCH.1/4. Validate dependency DAG/order and target ownership; nonoverlap is not a semantic proof. |
| **PATCH-D10:** stage privately and publish only a complete valid result | In-place edits are simple but damage originals and expose partial results | Existing publication owner; E1/E5 | PATCH + BUILD. Failure injection and input/output-alias tests; multi-file visibility and crash durability need separate specified guarantees. |
| **PATCH-D11:** BUILD owns artifact identity/invalidation; initially conservative regeneration | PATCH-local cache or per-function assumptions appear efficient but omit interprocedural dependencies | BUILD.0/1; COMP.2 regeneration; E5 model | BUILD + REC/CPU/RTP. Complete dependency closure and stale-artifact rejection before finer reuse; no production cache in this task. |
| **PATCH-D12:** original and modified qualification remain separate; changed and preserved predicates both required | Updating old expected results or broad normalization can hide regressions | COMP.2a sensitivity controls; E6 | CPU/runtime/application qualification + PATCH. Independent oracle and negative controls; synthetic state fields do not imply full architecture/game correctness. |
| **PATCH-D13:** diagnostic instrumentation is an identified transformation | Treating observation as invisible omits callbacks, timing and event loss | CPU/EXEC state boundaries; E6 preservation principle | CPU/EXEC/CONC/MEM + application profile. State/effect/event completion and overhead witnesses; timing equivalence remains limited. |
| **PATCH-D14:** declarative recipe loading grants no native execution authority | Arbitrary install/build hooks are flexible but inherit host capabilities and side effects | ASI/native extender behavior; existing ownership boundaries | PATCH/HOST/embedding owner. Explicit executable trust, capabilities and isolation design; a hash establishes identity only. |
| **PATCH-D15:** distribute independently maintained recipes, require original user inputs | Bundled modified/original/native binaries simplify use but have distinct rights and provenance questions | Upstream licenses; Forge licensing policy; COMP.2 distribution | Application maintainer + distribution review. Exact component rights/notices; patch-only distribution is not automatic clearance. |
| **PATCH-D16:** portable guest transformations, target-qualified implementations | Native binary patches are convenient locally but depend on generated layout/ABI/toolchain | HOST.0; placement assessment; subsystem wrappers | HOST/RTP/BUILD + PATCH. Same guest plan across targets with independent native evidence; no new native host is enabled. |

### Questions requiring downstream decisions

| Question | Resolving owner and evidence |
| --- | --- |
| What exact byte-edit profile is first: data-only, complete instruction replacement, or both? | PATCH.1 selects a finite profile with REC/CPU, expected byte/length rules and pre-admission validation; PATCH.2 supplies native observations. |
| Which artifact modes and write/access routes can enforce immutable admitted executable storage? | MEM/EXEC source inventory and negative controls for aliasing, embedding and direct/proven accesses; close/exclude G10 paths explicitly. |
| How should replaced entries retain guest pointer identity while preserving original-body access? | REC/EXEC/RTP prototype covering indirect membership, recursive/reentrant calls, normal/terminal outcomes and protected continuations. |
| Which function/semantic identities can remain useful across re-recovery or a new original version? | REC identity contract and versioned application mapping evidence. Default remains exact snapshot-bound resolution; no fuzzy equivalence assumed. |
| How should relocation/import/section additions be admitted? | Loader/REC/CPU/MEM finite structural profile and malformed/overlap/overflow controls, after first bounded edits. |
| When can a provider implementation change reuse caller objects? | RTP ABI/effect descriptor plus BUILD consumed-dependency proof; changing only implementation may permit reuse only under that established contract. |
| What native-extension isolation is available on each build/execution host? | HOST/embedding threat model, capability implementation and hostile/failed-worker tests; no promise from the current recipe model. |
| Do runtime plugin compatibility or executable mutation justify a new product profile? | Application demand plus REC/MEM/EXEC/CONC architecture and bounded native experiments. Keep separate from initial PATCH delivery. |
| Which application scenarios establish useful preservation acceptance? | Application maintainers with CPU/EXEC observers; independently defined reset/input/completion and changed/preserved behavior, then sustained workload evidence. |

## 15. Implementation roadmap and completion boundary

Retain the requested decomposition with two dependency refinements: executable
immutability coverage is an explicit prerequisite to any profile that relies on
it, and qualification contracts begin in PATCH.1 rather than after feature work.
None of these rows authorizes broader production admission by itself.

| Task | Bounded outcome | Dependencies and acceptance |
| --- | --- | --- |
| **PATCH.1 — Binary identity and reproducible transformation contracts** | Specify exact original/derived/stage identity, finite byte-edit profile, target preconditions, explicit optional selection, error/provenance records and changed/preserved observation contract. Reconcile with REC/MEM/EXEC/BUILD owners; no public schema until a concrete implementation consumer is reviewed. | Current snapshot/publication contracts and this report. Resolve artifact-mode immutability scope, independent oracle and wrong-input/target controls. Model/schema examples remain explicitly proposals. |
| **PATCH.2 — Compilation-time transformations** | Implement only the selected deterministic pre-lifting profile with immutable originals, private staging and normal validation/recovery/instruction admission. Carry transformations through existing output/error ownership. | PATCH.1 and qualified immutability for selected paths. Run original/unmodified/modified native comparisons with required preserved observations, malformed/wrong-version/overlap/publication failures and unsupported neighbors. No loader rewrite framework or runtime hooks. |
| **PATCH.3 — Function substitution and semantic changes** | Introduce one qualified replacement profile behind logical guest identity and a complete ABI/state/effect/ownership contract. Establish original-body semantics before permitting call-original. | REC identities, CPU observations, EXEC authority, MEM access and RTP adapters; stable BUILD consumed contracts. Prove wrong signature/state/allocator/callback rejection and intended versus preserved behavior. Can proceed independently of rich composition once PATCH.1 identities exist. |
| **PATCH.4 — Composition and dependency-aware regeneration** | Extend ordered validated stages to declared dependencies/conflicts and transactional patch sets; integrate precise regeneration with BUILD when its artifacts are implemented. | PATCH.2, the relevant PATCH.3 consumer and BUILD dependency/identity implementation. Test semantic conflicts, changed recovery, stale artifacts, interrupted stages and complete publication. Composition can ship before incremental reuse; neither needs a PATCH cache. |
| **PATCH.5 — Application preservation profiles** | Application-owned recipes, exact original/asset maps, provider requirements, distribution records and deterministic scenarios | Initial profile may use PATCH.2 alone; substitution/runtime/provider requirements gated separately. Qualification begins with openly distributable/synthetic inputs; commercial games are not this task's acceptance. |
| **Deferred — Runtime mod compatibility** | Separately investigate admitted dynamic guest modules, callback/plugin lifecycle and, only if justified, code versioning/invalidation or restricted dynamic execution | RTP/REC/CPU/MEM/EXEC/CONC/HOST contracts and native evidence. Never infer support from a same-OS output or plugin loader process exit. |

PATCH.0 is complete as research when the linked assessments and retained bounded
experiments establish these distinctions, failure modes and implementation gates,
including truthful unavailable environments. It is not a claim that Forge can now
apply community patches or run a modded game. Production compiler/runtime and
support admission remain unchanged.

[pe-format]: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
[virtual-protect]: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect
[vcdiff]: https://www.rfc-editor.org/rfc/rfc3284
