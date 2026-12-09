# PATCH.0 — Existing contracts, target identity and substitution boundaries

**Status: source audit and architectural proposals; no production patch admission.**
This companion to the [preservation investigation](binary-modification-preservation.md)
records which Forge boundaries a future transformation may use and which contracts
it must preserve. All source observations below refer to Forge `main` at
[`800a1d745473c676c4ab978b728bf84ac67e60b2`](https://github.com/RecastIR/forge/commit/800a1d745473c676c4ab978b728bf84ac67e60b2).
Repository-relative source links identify files at that baseline when this report
is read at its publication revision. Historical research keeps its own pins and
evidence. Reading a test or a prior result here is not a new execution.

**Current** means implemented source behavior. **Adopted** means an authoritative
owner contract, including requirements whose implementation is incomplete.
**Proposed PATCH** means a recommendation of this investigation. **Proposed owner
work** retains the status of the named track; a merged research document does not
make every proposal an accepted contract.

## 1. Baseline reconciliation

| Owner / input | Established boundary at this baseline | Consequence for PATCH |
| --- | --- | --- |
| [Program architecture](../program-architecture.md), [design guide](../design-guide.md) | Current input, analysis, recovered-group, lowering and publication owners. Compatibility transformations preserve defined observables; modernization declares intended differences and an independent oracle. | Retain the canonical input and source evidence. Transformation is a separate stage; neither generated names nor successful LLVM verification establish its semantic correctness. |
| [COMP.2 / COMP.2a](pcrecomp-comparative-investigation.md) | Pinned source assessment and corrected bounded evidence of application substitutions, generated-source patches, overlays, observer sensitivity and coarse invalidation. | Reuse those conclusions below; PATCH.0 does not rerun the pcrecomp investigation. |
| [HOST.0 / HOST.0a](host-platform-portability.md) | Host source audit and bounded mechanism evidence. Windows x64 native output remains proposed; Windows x64 → macOS ARM64 is the production target. | A patch has separate guest and native target dependencies. Same OS/ISA does not authorize original DLLs to hook generated code. Preserve the HOST preservation handoff. |
| [ARCH.1](guest-architecture-extensibility.md) | Source audit and recommendations distinguishing guest width, ISA/mode, ABI, format and host mechanisms. No second guest profile is admitted. | A 64-bit internal carrier or ARM64 output does not widen a 32-bit guest pointer. Address operands and replacement ABI declarations must name the guest profile. |
| [CPU qualification](../instruction-qualification.md) | Adopted CPU-QD1–CPU-QD12 and CPU-D9; bounded associations, reviewed observation contracts and evidence-derived accounting. Production selectors/recovery/proofs remain admission authority. | Changed bytes still require ordinary instruction admission. A patch cannot waive a semantic obligation or redefine the original case to hide a mismatch. Complete architectural observation is not available merely because a register slot exists. |
| [MEM architecture](../guest-memory-architecture.md) | Adopted address-space/sealed-image contracts; MEM.2a.1–4 implement allocation, backing/view identity, sparse page state, transactional publication and accounting. Native VM and broader access/stack stages remain downstream. | Use one memory authority. Keep content, mapping, permission and execution validity distinct. The implementation caveat in §3 is material. |
| [EXEC.1](guest-execution-state-research.md), [EXEC.2a](managed-fault-effect-qualification.md) | Current managed invocation/frame and tagged terminal-effect behavior; research proposals for broader published state, safe points, exceptions and resumption. | Preserve return authority and failure propagation. Neither a host callback nor a matching C function signature may manufacture a guest continuation. |
| [CONC.1](concurrent-guest-execution-research.md) | Detailed concurrent protocols remain proposed. MEM incorporates its bounded ownership requirements. The current managed execution restriction remains. | Runtime invalidation would need coordinated admission, active invocation settlement and publication. A mutex or mapping generation alone does not supply these capabilities. |
| [RTP architecture](../runtime-provider-architecture.md) | Adopted A1–A11 direction; current shared service catalogue, native Win32/MSVCRT implementations and one managed occurrence. General provider composition is proposed. DLL inspection is not DLL execution. | Runtime replacement resolves coherent state domains through RTP. PATCH must not introduce a competing provider registry or bypass native service signatures. |
| [BUILD.1 architecture](compilation-unit-architecture.md), [contracts](compilation-unit-contracts.md), [decisions](compilation-unit-decisions.md) | Merged research; BUILD1-D designs remain explicitly **Proposed**. Current emission is monolithic. No production partitioning, persistent cache or incremental patch regeneration is implemented. | Reuse BUILD's proposed identity/dependency domains and existing publication owner. Do not call a proposed manifest a current API or create a PATCH cache. |
| Recovery / REC | Current recorded-function and bounded inferred-leaf recovery is in the compiler. REC.1 is a downstream investigation proposed by [COMP.1](daisy-comparative-investigation.md) and reused by COMP.2; no standalone REC.1 implementation is established by this audit. | Treat annotations as evidence to an owning recovery rule, not an admission override. An exported name or pattern hit is a candidate until recovery validates it. |

Older ARCH, RTP, HOST and COMP documents describe their historical MEM/BUILD
status. Their statements that MEM.2a or BUILD.1 were absent do not override the
newer source and owner documents at the PATCH baseline. The reverse also holds:
newer source does not retroactively requalify their historical executions.
[Evidence revision policy](evidence-revisions.md)

### Inherited COMP.2 findings

The [modification assessment](pcrecomp/ecosystem-preservation-build.md#3-modification-and-preservation-mechanisms)
already identifies version-specific address maps, recovered-function replacement,
generated-C insertion/replacement, guest-stack-aware native adapters and data
overlays. These are application-owned mechanisms, not interchangeable generic
patch interfaces. Its RA2 diagnostic substitution is also applied to the original
execution oracle: shared instrumentation changes the reference configuration.

COMP.2a's retained [E4 observation](pcrecomp/evidence/E4.patch-targets.log) records
a present synthetic target being patched and an absent target leaving source
unchanged without an error. That is evidence for a **fail-closed applicability
requirement**, not a Forge implementation: a requested required patch must report
missing-target failure, and an optional unselected patch must be represented as
unselected rather than applied. The report's E5 reconstruction shows full ordinary
rebuild after identical regeneration and after a one-immediate change. Function
chunking alone therefore does not establish fine-grained invalidation.

COMP.2a also retains the corrected SSE observer and executed negative controls.
Reference/target agreement hid the original fixture's failure to observe XMM0;
its separate comparator controls expose untyped float tolerance and suppression
of pointer-shaped integers. PATCH qualification must bind typed observations to
the intended objective and preserved state, not accept agreement or a plausible
visual result alone. These are historical bounded findings, not claims about
every game or every comparator. [Corrected evidence and limitations](pcrecomp/README.md)

## 2. Current pipeline audit

| Boundary / inspected source | Current behavior | Permissible future insertion and outstanding work |
| --- | --- | --- |
| [InputFile](../../compiler/src/pe/input.h), [input implementation](../../compiler/src/pe/input.cpp) | File identity, regular-file validation and reads use the same open descriptor. The read returns an owning snapshot; reopening a path is not equivalent. | Proposed PATCH: capture the original once, transform a private copy and pass a distinct derived input through the existing parser. A reusable content digest/receipt is additional work; current physical identity is not a content-cache key. |
| [ParsedImage](../../compiler/src/pe/image.h), [PE parser](../../compiler/src/pe/pe.cpp) | Owns bytes, the borrowing LLVM COFF object, observed sections/imports/relocations and checked RVA mapping. PE executable admission has additional startup/layout constraints. | Reparse derived bytes. Revalidate structure, extents, permissions, imports/relocations, entry/unwind/TLS/loader facts as applicable. Mutation of a parsed byte buffer behind existing metadata is invalid. |
| [AnalyzedImage](../../compiler/src/analysis/analysis.h), [analysis](../../compiler/src/analysis/analysis.cpp) | Owns the parsed image and function records, defects, overlaps, unknown ranges and optional debug enrichment. Eligibility is separate from a convenient symbol name. | Recovery annotations need explicit origin, scope and conflict handling; changed bytes or metadata invalidate dependent analysis. Debug names alone cannot authorize replacement. |
| [RecoveredFunctionGroup](../../compiler/src/lift/recovery.h), [recovery](../../compiler/src/lift/recovery.cpp) | Validates selected roots, calls, instruction extents, continuations and bounded indirect/callback evidence. Guest entries are exact RVAs in the same snapshot. `validateEntry` rejects DLL lifting. | A function substitute needs a new explicit binding at this semantic boundary and validated incoming transfers. New guest code still needs recovery and CPU admission; native code needs a qualified adapter. |
| [CFG](../../compiler/src/lift/cfg.cpp), [call inputs](../../compiler/src/lift/call_inputs.cpp), [group analysis](../../compiler/src/lift/group_analysis.h) | Some branch proofs depend on callers, complete recovered edges and absence of conflicting entries. Recovery can revoke proofs as its graph grows. Group summaries retain borrowed call-site pointers. | Change a call edge, root or function effect before convergence and regenerate affected proofs. Do not mutate a finished group or serialize borrowed pointers as stable substitution metadata. |
| [Lowering](../../compiler/src/lift/lift.cpp), [execution context](../../compiler/src/lift/execution_context.cpp) | Emits internal guest bodies plus entry/support into one LLVM module, using shared guest state and per-activation return/preservation checks. LLVM names are derived output. | Proposed semantic replacements must state effects before analysis/emission. Arbitrary post-emission IR edits cannot automatically preserve recovery assumptions or provenance. |
| [Image memory](../../compiler/src/lift/image_memory.cpp) | Selects relocated bytes, writable data and read-only executable snapshots for data reads. Guest VAs are not native backing pointers. | Derived instruction bytes and code-as-data observations must agree. Replacing behavior while leaving original readable code bytes is an explicit profile choice requiring changed-behavior qualification. |
| [Executable startup](../../compiler/src/lift/executable.cpp), [service catalogue](../../runtime/include/forge/service_signature.h) | Startup validates eager imports and reachable handlers. Services bind from admitted DLL/export identity through a typed catalogue. | Import modifications re-enter these gates. A native replacement must satisfy the existing ABI/effect ownership or add a separately qualified catalogue consumer. |
| [Publication](../../compiler/src/output/publication.cpp), [native executable output](../../compiler/src/output/executable.cpp) | Publication protects source physical/path identity and prepares completed output before replacement; native output is ARM64/macOS. | Derived inputs do not remove original-input protection obligations. Future multi-artifact staging belongs to BUILD; application output cannot become visible after a partially applied patch set. |

This audit identifies usable ownership boundaries; it does not claim these
interfaces presently accept a patch plan. The first minimal integration can feed a
validated derived PE through the unchanged pipeline. A richer semantic extension
requires a consumer-specific contract before compiler implementation.

## 3. Executable coherence: adopted rule and enforcement limits

The [MEM sealed-image contract](../guest-memory-architecture.md#sealed-image-contract)
is the relevant existing rule. Content stability, mapping stability, current
readability and execute validity are separate. Guest executable bytes are data
in Forge's backing; translated native code lives elsewhere. Altering the data
cannot alter already emitted native instructions.

Current bounded enforcement is concrete:

- PE-entry executable admission rejects writable executable sections in
  `ParsedImage::validateExecutableLayout`, called by `validateExecutableStartup`.
- Fixed writes to immutable image bytes are rejected by image planning; published
  immutable executable rows have read/execute ceilings, not write permission.
- [VirtualProtect](../../runtime/src/compat/win32/virtual_protect.cpp) supports
  bounded read-only/read-write changes over admitted private non-executable data;
  other supported-looking protection requests can return the tagged
  `FORGE_RT_UNSUPPORTED_PAGE_PROTECTION` result. This is not general Windows VM.
- Direct imported CALL/JMP forms bind services from stable import metadata. They
  do not reread an arbitrary newly patched IAT target. Register-held import calls
  and admitted guest table calls have their own live-value checks. Writable data
  containing a pointer is therefore not automatically a general hook mechanism.

**Known gap G10 remains:** function lifts and embedded process artifacts can
accept recorded entries or direct callees in writable executable sections and
translate their file snapshot without reflecting later code writes. The PE-entry
rejection is not applied universally. This is documented as a soundness gap in
the [current MEM implementation gaps](../guest-memory-architecture.md#current-implementation-gaps)
and is visible in [`validateEntry` / `validateCallee`](../../compiler/src/lift/recovery.cpp).
Some specific tail/indirect paths impose stronger immutability checks; those do
not close the broader gap. PATCH.0 changes no enforcement.

**Later status:** MEM.G10 closed this gap after the PATCH.0 review, for every current
artifact and registration mode. The findings above describe the PATCH.0 revision.
[Executable-content stability contract](../guest-memory-architecture.md#executable-content-stability-contract)

Consequently the proposed initial immutable-code/pre-lifting policy must be
described as **aligned with the adopted contract**, not as proof that every
current entry mode enforces it. Initial production patch admission should use a
profile with validated sealed-code enforcement, or make closing the relevant
gap an explicit prerequisite. Do not silently count accepting RWX metadata as
runtime mod compatibility.

IAT entries, immutable pointer cells, unwind metadata and caller-dependent branch
facts also support compiled assumptions. A future mutation policy must cover
these dependencies as well as instruction bytes. Instruction-fetch permission
applies to sequential execution and instructions spanning pages; checking only a
branch's destination is insufficient. Mapping generations, backing ownership and
code-version identity cannot be collapsed into one counter. [MEM assumption inventory](../guest-memory-architecture.md#inventory-of-image-assumptions)

## 4. Identity domains

The following is a **Proposed PATCH** application of BUILD's conceptual
[identity domains](compilation-unit-contracts.md#2-identity-domains), not a public
schema or new cache owner.

| Domain | Required identity and supporting evidence | Must not be substituted for it |
| --- | --- | --- |
| Original image / module | Digest and length of every immutable user-provided executable/module; independent role/name association and source provenance | Filename, PE timestamp, storefront label, path or a version string |
| Derived image | Exact output bytes and length; ordered transformation provenance binding the original and every stage input/output | Original digest with a “patched” flag; an overwritten original file |
| Guest interpretation | Image content plus parser/admission contract, format, ISA/mode, guest ABI/platform profile and observed loader metadata | A digest alone; host object format |
| Loaded guest address | Image interpretation, selected load-base configuration, checked RVA and, when applicable, process/image occurrence | Preferred base, file offset, unqualified VA or host pointer |
| Recovered code | Interpretation plus admitted root/entry kind, instruction ranges, CFG/transfer kind, recovery evidence and revision | A numeric function start alone, source symbol, generated function name or hash of just body bytes |
| Transformed semantic configuration | Original recovered identity, exact replacement/annotation/instrumentation identity, effect contract, incoming/outgoing evidence and resulting coherent recovery/analysis revision | A patched LLVM module name; changed-output scalar |
| Native artifacts | BUILD-owned request/snapshot/target/runtime/toolchain/dependency identities, exact native objects and final publication identity | Patch ID, guest VA, modification timestamp or a PATCH-owned cache key |

Image placement is configuration. The same source bytes at another selected
guest base have the same content identity and a different address configuration;
current lowering embeds selected guest VAs. A pointer comparison or guest return
address must observe the selected guest identity. The same bytes in separate
runtime occurrences have distinct writable-state/lifetime identities even if
their immutable template can be shared. [Guest address configuration](../../compiler/src/lift/recovery.cpp)
· [Runtime occurrence ownership](../runtime-architecture.md#resource-ownership-and-borrowing)

### Target mechanisms and their limitations

“Before” and “after” below refer to a declared transformation stage. A target must
say which stage's bytes/semantic facts it names. Cross-version matching is an
explicit compatibility claim; none of these mechanisms independently proves it.

| Mechanism | Version / placement / recovery stability | Ambiguity, false positives and required evidence | Stage and incremental consequence |
| --- | --- | --- | --- |
| Whole-image content identity | Exact across copies; deliberately changes with any byte, including metadata. Independent of selected runtime placement. | Strong identity, not a location, publisher trust or semantic proof. Bind full length and digest; reject an unknown original unless a separate reviewed profile admits it. | Before/after both useful; each derived stage gets a new identity. Initially invalidates the whole dependent compilation request. |
| Module content identity | Exact module version; independent of a basename or occurrence/base. | Same basename can identify different DLLs; identical modules can occupy different roles. Bind content, role and required module graph. | Names the owning module at every stage; changed bindings can invalidate callers elsewhere. Multi-image execution remains downstream. |
| Absolute file offset | Stable only within the exact file layout; independent of runtime base and recovery. | May address headers, padding, compressed data or the middle of an instruction. Require checked bounds, expected bytes and validated mapping/role. | Useful before parsing; after section edits re-resolve against that derived layout. Reparse image on change. |
| RVA | Independent of selected image base; unstable across relayout/version changes; not inherently a function boundary. | File-backed bytes, zero-fill and overlapping/invalid mappings differ. Require image identity, unique checked mapping, extent and expected bytes. | Useful before/after with stage identity. Code uses need validated boundaries; loader/layout dependencies propagate. |
| Guest VA | Depends on selected base, occurrence and guest-width arithmetic; ASLR/rebase sensitive. | An integer can refer to another image, freed occurrence or non-code data. Require occurrence/configuration plus checked conversion to owner location. | Runtime evidence or resolved compile configuration; never persist as an unqualified reusable target/cache key. |
| Section-relative offset | Tolerates moving the section as a whole, not internal changes. Independent of recovery. | Names may repeat or be untrusted. Bind an unambiguous section record, attributes, range, bytes and mapping. | Useful for stage-local layout changes; section identity and loader observations must be recomputed. |
| Exact expected bytes | Survive unrelated edits but may repeat; placement independent only when searched. | A match can occur in data or inside an instruction. Bind bounded search domain, exact match cardinality, architecture, role and boundary evidence. | Preconditions at each stage; retain actual matched range. Pattern success does not preserve old recovery proofs. |
| Masked signature | Can tolerate chosen differences such as relocatable operands; stability is empirical and profile-specific. | Masking weakens evidence and can hide incompatible operands/versions. Bound work and matches; validate every unmasked/masked semantic constraint separately. | Candidate discovery only; retain mask, all candidates and independent predicates. New matches or changed masked operands invalidate resolution. |
| Imported function identity | DLL/export or ordinal may survive relayout; API/version/forwarder and contract differences remain. | Multiple slots can import the same function. Bind owning module, descriptor/slot, lookup evidence, exact binding and selection cardinality. | Resolve after import validation; import/provider changes invalidate service summaries, support and relevant call closure. |
| Exported symbol / ordinal | Can be stable across versions, but name presence does not fix implementation or ABI; ordinals can change meaning. | Aliases, forwarding, duplicate roles and address-taken data are possible. Bind module identity, export kind, target evidence and caller contract. | Candidate input to recovery. Existing export inspection is not general DLL admission. Changes invalidate resolution and callers. |
| Recovered function identity | Depends on exact input, entry contract, recovery policy and root graph; address may remain while meaning changes. | Prologue guesses or equal start addresses are insufficient. Require admitted range/instructions, incoming transfers, proof dependencies and explicit body revision. | After recovery only; any affected positive/negative dependency requires recovery/analysis again before substitution. |
| Recovered basic block | Depends on function/CFG revision; split/merge and new edges change boundaries. | Byte-identical blocks can have distinct predecessors, flag availability and effects. Bind parent function, instruction extents, edges and role. | After recovery only. Recompute reaching definitions, dominance, liveness, continuations and affected callers. |
| Semantic operation identity | Potentially portable across native targets; depends on semantic representation and its version. | A textual opcode is not an effect contract. Bind source origins, operation widths, state/memory effects and unique occurrence. LLVM optimization may erase or combine origins. | Future semantic boundary; transformation consumes and emits a versioned contract. No public stable operation API exists today. |
| Explicit annotation | Authored intent can describe otherwise missing seeds/ranges/targets; not independently true or version-stable. | Untrusted assertion may conflict with bytes, unwind data or other annotations. Bind authoring provenance, original/stage identity, scope and independently checked evidence. | Enters the owning REC analysis before freeze. Rejected or unresolved annotations cannot silently become admitted code. |

Combining mechanisms improves evidence only if they constrain independent facts.
An RVA and a VA computed from that RVA do not provide independent validation.
A content digest establishes the specimen; expected bytes establish a local
precondition; decoded boundary and control-flow evidence establish whether the
requested semantic operation is admissible. The [main report](binary-modification-preservation.md)
owns the fail-closed resolution algorithm and outcome taxonomy.

## 5. Function substitution proposal

**Proposed PATCH.3 boundary:** resolve the admitted logical guest entry and its
transfers to exactly one explicit implementation before final analysis/emission.
Keep the original guest address as logical identity. The implementation can
change while guest pointer equality, registered callback values and call-site
membership continue to use that identity. An actual address relocation is a
different transformation with all references and expected comparisons accounted
for. No current API installs such a general substitution.

Guest identity is distinct from the replacement's private native symbol and from
any “call original” capability. A wrapper that needs original behavior must name
the retained original implementation explicitly; recursively dispatching the
same guest identity would otherwise call the replacement again. A future
original-continuation route must preserve the current activation and validated
guest return, not expose a trampoline's host address.

### Replacement forms

| Form | Required integration | Qualification / limitation |
| --- | --- | --- |
| Additional guest machine code | Admit its exact image/ranges, entry ABI, relocations, dependencies and outgoing targets through REC/CPU; bind it to the original logical entry | Instruction support and callable effects remain mandatory. Adding another module needs RTP's multi-image consumer; appended bytes alone do not establish a callable function. |
| Independently compiled source supplied as guest code | Pin source, build toolchain/flags and resulting guest image, then use the same guest-code route | A successful C/C++ compilation proves neither guest contract matching nor absence of extra CRT/TLS/exception dependencies. |
| Portable native source | Compile for selected HOST, expose an explicitly qualified adapter, marshal guest state and use checked MEM/RTP operations | Source portability does not establish guest ABI equivalence. Host pointers, allocators, errno and exceptions cannot cross implicitly. |
| Host-specific native implementation | Same adapter/effect obligations plus exact host/ISA/ABI/features and native dependency identity | Separate qualification per host configuration. Preserve the guest profile; no portability claim from one successful host. |
| LLVM IR implementation | Verify exact native layout and invocation ABI; retain IR/toolchain identity and declared source/effect contract | Structural verification is necessary, not sufficient. Keep this an expert/private mechanism until a concrete stable public consumer justifies it. |
| Runtime-provider implementation | Resolve through RTP's callable target/state-domain contract and the shared service catalogue where native | Do not relabel a CRT-family replacement as an isolated function if allocation, tables, streams, errno or cleanup share state. |
| Declarative semantic replacement | Restrict to a defined operation/effect vocabulary with independently validated inputs/outputs and resource bounds | Most auditable future route for small fixes, but no production vocabulary or schema is selected by PATCH.0. |

### Required substitution contract

| Obligation | Required facts and observation | Existing owner / source |
| --- | --- | --- |
| Entry identity and callers | Exact original/derived/recovered entry; direct, indirect, callback, tail and address-taken uses; replacement implementation and original-body availability | REC and PATCH applicability; [recovery](../../compiler/src/lift/recovery.h) |
| Arguments and result | Guest widths, signedness, bit availability, pointer provenance, stack arguments, aggregates/varargs if admitted; exact result bits and definedness | CPU/guest ABI and RTP adapter; [entry adapters](../program-architecture.md#invocation-adapters) |
| Stack and return | Incoming/outgoing RSP, shadow space, alignment, protected return slot, ordinary return versus tail/terminal result and caller continuation | EXEC; [calls/returns](../program-architecture.md#calls-returns-and-saved-registers) |
| Registers and flags | Preserve each required nonvolatile value **and opaque byte origin**; declare volatile effects and defined/undefined flag obligations. Do not read unavailable entry state | CPU/EXEC; [proofs](../program-architecture.md#register-and-flag-proofs), [execution record](../../runtime/include/forge/process.h) |
| Guest memory and globals | Checked guest ranges, width/order/fault/partial effects, module globals, code-as-data reads and aliasing; no native pointer substitution | MEM; [image memory](../program-architecture.md#pe-image-memory) |
| Callbacks and indirect calls | Admitted guest target inventory, registration origin, live-value checks, nesting and current thread/invocation association | REC/EXEC/RTP; [retained callbacks](../program-architecture.md#retained-termination-callbacks) |
| Errors and termination | Guest-visible return/error/last-error/errno semantics; tagged faults/runtime failures/unsupported results; no continuation after terminal publication | RTP/EXEC; [runtime ABI](../runtime-architecture.md), [managed effects](managed-fault-effect-qualification.md) |
| Resources and allocation | Owner, acquisition/release family, retained borrows, callback lifetime and teardown; one coherent mutable state domain | RTP/MEM; [provider state ownership](../runtime-provider-architecture.md#state-ownership-matrix) |
| Thread and execution context | Supported synchronous managed chain, TLS/environment and allowed reentrancy/blocking; no implicit guest concurrency | EXEC/CONC; [execution audit](guest-execution-state-research.md) |
| Exceptions and nonlocal control | Declared supported effect or explicit rejection; no C++ exception, native signal, `longjmp` or guest unwind through an unqualified adapter | EXEC/RTP; current general guest exception/resumption mechanisms are absent |
| Compilation dependencies | Replacement body/effect and adapter identities, consumed summaries, caller/callback evidence, provider/native target/toolchain and changed assumptions | BUILD; [artifact contracts](compilation-unit-contracts.md) |
| Behavioral objective | Independent intended change plus preserved observations and negative controls under every claimed configuration | Application profile/CPU/RTP evidence owners; no replacement of original qualification history |

A typed `int64_t(int64_t,int64_t)` entry in current Forge is an explicitly chosen
test/embedding contract, not recovery of the original function's source prototype.
Likewise the managed execution record is not a continuously complete CPU context:
some flags and frame expectations remain compiler/native-activation state, and
general RIP/FP/SIMD state and asynchronous editing are absent. Instrumentation or
substitution can observe only a boundary whose publication contract actually
provides the required state. [Current invocation rules](../program-architecture.md#guest-stack-memory)
· [EXEC state categories](guest-execution-state-research.md)

## 6. Dependency invalidation handed to BUILD

**Proposed PATCH requirement:** export what changed and the exact before/after
identities to the existing owners. BUILD decides dependency closure and artifact
reuse. The table identifies conservative consequences; it is not an implemented
cache algorithm. Existing CPU/owner evidence must be reassessed for applicability
without destroying historical receipts.

| Modification | Facts potentially invalidated | Conservative initial action / eventual precision gate |
| --- | --- | --- |
| Original/derived executable bytes | Parser observations, discovery, instruction boundaries/semantics, code-as-data, proof dependencies and image identity | Reparse, recover, analyze and regenerate the entire affected application request. Narrowing requires a complete dependency account. |
| Sections, imports/exports, relocations, load-base configuration | File/RVA/VA maps, loader writes, IAT bindings, entry metadata, data initialization, support descriptors and constants | Rebuild image interpretation and all dependent modules/callers/support; reject stale target receipts. Same body bytes do not preserve addresses or bindings. |
| Function discovery or annotations | Root set, admitted extents, overlaps, edges, callback inventory, negative dependencies and caller-input proofs | Recompute recovery to convergence and replace the coherent semantic snapshot. Never patch one cached body inside an incompatible snapshot. |
| Call/branch/control-flow edge | Reachability, continuation/terminal classification, dominance, definitions/flags, stack/effect proofs and dependent callees/callers | Reanalyze transitive consumers, initially whole recovered group. Include proofs depending on absence of another caller or edge. |
| Function body with unchanged ABI | Instruction obligations, memory/global effects, nonreturning behavior, address-taken bytes and inlining/import decisions | Initially full affected snapshot/request. Only later reuse units whose positive and negative dependencies are demonstrably unchanged. |
| Function signature, state or ABI contract | All incoming adapters/callers, stack/return assumptions, callback dispatch, execution descriptor, support and qualification | Rebuild every consumer; incompatible unresolved consumers reject publication. Native linker symbol compatibility cannot validate this. |
| Runtime-provider choice or implementation | Import binding, shared state domains, allocator and cleanup family, data imports, ABI/effects and provider support | Resolve again in RTP; propagate its identities/closure to BUILD. Requalify provider and application observations. |
| Global data layout or initialization | Relocated pointers, tables, constants, code/data classification, alias/proof assumptions, code-as-data and runtime backing | Rebuild image plan and all consumers, including otherwise unchanged functions whose proofs read those data. |
| Instrumentation | Observed state publication, callback/effect summaries, memory access, timing/order, native dependencies and object contents | Distinct instrumented configuration; regenerate affected snapshot/support and qualification. No semantically invisible annotation assumption. |
| Native target / ABI / toolchain / optimization | Native execution layout, every object, runtime/startup archive, link/unwind/output validation and host observations | Invalidate the target-specific request and evidence applicability. Guest input/transform identities can remain unchanged. |
| Pure application-owned external asset | Asset resolution and scenario/save/output expectations; potentially compiler input if embedded or analyzed | If proven outside compiler/provider inputs, retain native compilation artifacts but create new profile/scenario identity and rerun relevant application qualification. Otherwise conservatively include the dependency. |
| Recipe selection without byte changes | Declared optionality, provenance and qualification scope; possibly no native semantic change | Retain different recipe/receipt identity. Artifact reuse may later be justified by unchanged resolved semantic inputs; a changed receipt is not automatically changed machine code. |

The [BUILD.1 reuse proposal](compilation-unit-contracts.md#7-incremental-reuse-and-interruption)
initially binds the complete Forge/toolchain identity and exact semantic snapshot.
It explicitly includes negative dependencies such as absent alternate callers,
loader writes and overlapping/aliasing effects. PATCH.4 should consume that work;
it must not promise one-function recompilation merely because the patch touches
one function. Fine-grained invalidation is a later proof obligation.

## 7. Shared ownership and implementation handoffs

| Boundary | PATCH supplies | Existing authority supplies / remains responsible for | First implementation gate |
| --- | --- | --- | --- |
| Input transformation → PE parser | Immutable original/derived bytes, stage chain, applicability and exact changed extents | Checked executable interpretation, loader/startup constraints and source protection | PATCH.1 identity/receipt contract; PATCH.2 always reparses and reapplies ordinary admission |
| Target resolution → REC | Candidate location, expected evidence, annotations and conflicts | Function/instruction identities, admissible extents/edges and proof validity | Qualified unique targets; missing/ambiguous/boundary conflicts reject before mutation |
| Semantic replacement → CPU | Declared changed effect and preserved architectural observations | Instruction/form obligations and admissible defined/undefined state | No support expansion via substitution; use the adopted CPU-D9 gate when support actually changes |
| Transformed code → MEM | Required byte/metadata seals and executable dependencies | Backing/view identity, permissions and access/mutation enforcement | Account for G10 and every code/data alias in the admitted profile; no new executable-write capability |
| Replacement/invalidation → EXEC / CONC | Logical target/code-version identity and allowed call/effect contract | Invocation/continuation authority, active lifetime, result propagation and safe mutation/publication | Synchronous existing execution initially; runtime invalidation remains a separately qualified future task |
| Provider selection → RTP | Requested replacement identity and application compatibility objective | Coherent provider resolution, native adapter catalogue, state/allocator/resource ownership | Do not accept an unresolved import or mix incompatible state domains |
| Native implementation → HOST | Portable or host-specific replacement constraints and dependencies | Native target/ABI/layout, mechanism integration and output qualification | Exact target-specific adapter/layout and execution evidence |
| Transformation plan → BUILD | Original/derived/semantic identities, changed dependency facts, expected output/provenance | Compilation request, closure, units/support, cache/reuse, linking and atomic publication | Whole-request conservative regeneration first; no PATCH cache |
| Runtime asset overlay → FS / IO / NET | Application-owned overlay/configuration policy and scenario needs | Namespace/resource/socket semantics, ownership and completion | These tracks must admit the concrete operations; an asset-only classification is not present game compatibility |
| Preservation recipe → application owner | Mechanism contracts, diagnostic receipts and qualified integration points | Original version/assets, target maps, changed behavior, scenario expectations and distribution decisions | Separate original and modified qualification identities; bounded supported profile |

The shared contracts are explicit handoffs, not duplicate implementations.
PATCH owns applicability, transformation planning/provenance, composition and
declared changed behavior. It does not own an alternate loader, recovery engine,
memory manager, guest dispatcher, provider registry or compilation cache.

### Remaining integration questions

1. Which initial PE-entry transformation extent is useful while keeping loader
   layout and instruction admission unchanged: exact same-length bytes, a smaller
   data-only subset, or explicitly qualified section/import edits? The main
   decision register recommends a bounded sequence; PATCH.1 must freeze the first
   actual consumer's contract.
2. When a replacement preserves guest entry identity, which original code bytes
   remain readable as data, and what does an application hash/disassembler observe?
   Preserve or deliberately change those observations explicitly; neither answer
   follows solely from indirect-call compatibility.
3. What is the first concrete consumer for versioned semantic operation identity?
   Use REC/BUILD-owned source and summary identities until one exists; do not expose
   internal LLVM instructions merely to fill this gap.
4. Which current entry profiles close every sealed-code assumption, including G10,
   before they admit a patch? Track the production enforcement change with its
   actual owner instead of treating this research as a fix.
5. Can a specific replacement contract express all required register origins,
   flags, faults, partial memory effects and callbacks with the current observer?
   Missing observations block that claim, even when the visible fix succeeds.

These questions constrain future admission. They do not block review of PATCH.0's
bounded experiments or silently broaden its research scope into production work.
