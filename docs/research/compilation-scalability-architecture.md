# Compilation scalability: ownership and compilation boundaries

## Status and evidence

This is the source-audit companion to [BUILD.0](compilation-scalability.md).
Its implementation baseline is
[`2f27727a35f56a1d9977e38c3af7a4a58bffe594`](https://github.com/RecastIR/forge/commit/2f27727a35f56a1d9977e38c3af7a4a58bffe594).
Relative source links identify that baseline's paths and the named symbols.
The main report owns measurements, environment identification, source inventory,
reproduction instructions and verification status. This companion does not
attribute a measured percentage of memory or time to an object from its source
layout alone.

[BUILD.0a evidence validation](compilation-scalability/evidence-validation.md)
strengthens the measurement, experiment-inventory and observer qualifications.
The canonical numeric findings and the decisions and BUILD sequence below are
unchanged; the final observer capture remains separate from performance models.

**Source-observed** statements describe that revision. **Derived** statements are
consequences of those lifetimes or dependencies. **Proposed** statements are
future work, subject to review. No partitioning, cache, recovery-policy change,
additional guest or additional host is implemented by this investigation.

The central distinction is between an **analysis domain** and an **LLVM
compilation unit**. Correctness may require facts from an entire reachable graph
without requiring all its LLVM bodies, optimizer state and native backend state
to coexist. Conversely, dividing LLVM emission alone does not bound the memory
of today's recovery and group analysis.

## 1. Current data flow and ownership

The CLI selects one entry. Candidate function discovery covers the image's
recorded AMD64 ranges; recovery decodes the selected entry and admitted reachable
callees. A catalogue count therefore differs from a recovered-function count.
Unreachable candidates remain catalogue overhead and do not automatically
become LLVM functions. This preserves the existing rule that an unrelated
unsupported body must not reject an otherwise supported entry.
[Program architecture](../program-architecture.md) ·
[`AnalyzedImage::discoverAmd64Functions`](../../compiler/src/analysis/analysis.cpp) ·
[`generateIR` and `generateExecutableIR`](../../compiler/src/lift/lift.cpp)

For the table below, `S` is physical input bytes, `R` recorded function rows,
`F` recovered functions, `I` distinct recovered instructions, `B` recovered
blocks, `E` resolved call-target edges, `D` selected initialized image bytes and
`L` emitted LLVM instructions. These are separate dimensions; `S` is not an
instruction-count proxy, and `E` includes each target of a bounded call.

| Stage / component | Owner and borrowers | Scaling inputs and actual release boundary | Barrier to independent processing |
| --- | --- | --- | --- |
| File input | `InputFile` owns its descriptor. `read()` allocates an owned `WritableMemoryBuffer` and reads the entire regular file in 1 MiB slices. | Snapshot bytes scale with `S`, including unreferenced data and debug sections. `analyzeInput` closes the descriptor after constructing `ParsedImage`; the snapshot survives. | The snapshot binds parsing and later code-byte proofs to one observed file. Reopening the path later is not equivalent. [`input.cpp`](../../compiler/src/pe/input.cpp), [`analysis_input.cpp`](../../cli/src/analysis_input.cpp) |
| PE parsing | `ParsedImage` owns the snapshot, a COFF object borrowing it, detached section/relocation/TLS/exception metadata and lazy validated import bindings. Destruction order destroys COFF before bytes. | Metadata scales with PE record counts and names; the full snapshot stays until `AnalyzedImage` dies. Function-analysis policy omits eager inspection imports/exports; do not count a second complete import catalogue in this path. | `MappedRange` and `Step::bytes` borrow snapshot storage; section references borrow metadata. [`image.h`](../../compiler/src/pe/image.h), `ImageParser::inspect` and `ParsedImage::importBindings` in [`pe.cpp`](../../compiler/src/pe/pe.cpp) |
| Function discovery | `AnalyzedImage` owns `ParsedImage`, sorted `FunctionRange` values, per-record indices, unknown ranges and findings. | Catalogue storage scales with `R`; deduplicated ranges still retain original-record indices. Sorting uses a temporary index vector. Range/finding storage survives through publication in the current CLI. Debug enrichment is omitted for lift. | Eligibility, overlap and stable unwind evidence authorize exact entries; a partition cannot invent a function boundary or discard contrary records. [`analysis.h`](../../compiler/src/analysis/analysis.h), [`analysis.cpp`](../../compiler/src/analysis/analysis.cpp) |
| Recovery | `RecoveredFunctionGroup` owns LLVM MC decoder metadata and recovered functions. Each body owns its CFG, decoded `MCInst` steps, call sites and incoming-site pointers. `GroupDiscovery` owns attempt-local staging, worklists and dependency/proof maps. | Retained graphs scale with `I`, `B`, `F`, `E` and proof records. `Discovery::partition` moves steps from the decoded map into block vectors; temporary map nodes coexist during a body's conversion. Staging and dependency maps die when recovery finishes. The final group survives through IR verification. | Calls, incoming pointers, opcode names, byte views and proof evidence refer to group/image owners. Recovery can revoke caller-dependent branch proofs and replay the entire group. [`recovery.h`](../../compiler/src/lift/recovery.h), [`recovery.cpp`](../../compiler/src/lift/recovery.cpp), [`cfg.cpp`](../../compiler/src/lift/cfg.cpp) |
| Register/flag and address analysis | `GroupAnalysis` owns function/block effects, per-function plans and an `ImagePlan`. Effects and table plans borrow group call sites. `analyzeGroup` owns temporary `FunctionAnalyzer` objects, per-block address states, suspended cursors and interprocedural call-address worklists. | Fixed-size register masks are repeated per block/call prefix. Address and spill states scale with blocks, edges, tracked locations and convergence. Temporary analyzers/worklists die on return; returned proofs stay through emission and verification. | Normal-return effects, actual incoming definitions, callback origins and address facts depend on other bodies. Compact summaries are possible; current objects are not a serializable summary API. [`group_analysis.h`](../../compiler/src/lift/group_analysis.h), [`group_analysis.cpp`](../../compiler/src/lift/group_analysis.cpp), [`call_flow.cpp`](../../compiler/src/lift/call_flow.cpp) |
| Image selection | `ImageMemory` borrows source sections, steps and relocation evidence. `finish()` produces owned relocated initialized prefixes/fragments and accessible intervals in `ImagePlan`. Service bindings remain catalogue borrows. | Selected bytes scale with `D`; virtual zero tails are represented separately. Plan bytes overlap source bytes and later LLVM constants. The plan dies with `GroupAnalysis` before native publication. | One logical process image must retain canonical backing, exclusions, import cells and initialization. Emitting the complete plan independently into every unit would duplicate storage/identity. [`image_memory.h`](../../compiler/src/lift/image_memory.h), `ImageMemory::finish` in [`image_memory.cpp`](../../compiler/src/lift/image_memory.cpp) |
| LLVM construction | The caller owns `LLVMContext`; the returned `unique_ptr<llvm::Module>` owns functions, blocks, globals and instructions associated with it. `emitGroup` declares all bodies before translating them. Per-body `Translator` and `BlockStates` die after that body is emitted. | The complete module grows with `L`, generated blocks, declarations and initialized constants. Context-owned uniqued data shares the context lifetime. Recovery and proofs coexist with the growing module. | Internal-linkage body references, conditional context layouts, image resolver and callback dispatchers currently assume one module. [`emitGroup` and `Translator::translate`](../../compiler/src/lift/lift.cpp), [`ContextLayout`](../../compiler/src/lift/execution_context.cpp) |
| Verification and IR publication | `verifyLiftedIR` borrows the module and owns a diagnostic buffer. `publishIR` borrows module/image and owns a sibling temporary until successful close/rename. | Verification needs the complete emitted module. Text serialization streams to a file rather than retaining an additional full IR string in normal success. The module/context remain alive afterward. | Verification is an LLVM structural check, not a proof of guest correctness. Publication's alias checks depend on captured input identity and original directory entry. [`lift.cpp`](../../compiler/src/lift/lift.cpp), [`publication.cpp`](../../compiler/src/output/publication.cpp) |
| Optimization | `publishExecutable` calls external `opt -passes=default<O2> -verify-each`; the child owns its parsed IR, pass analyses and temporary transformed IR. | Child memory and time depend on IR shape and the pass pipeline. The waiting Forge process still owns its input analysis and original module/context. `guest.ll` and optimized `guest.bc` coexist on disk. | This is a complete-module backend input today. Parent-only RSS omits the optimizer; summing unrelated process peaks does not measure simultaneous usage. [`emitObject` and `runTool`](../../compiler/src/output/executable.cpp) |
| Native code generation | External `llc` owns backend analyses and machine instructions. It consumes baseline IR or optimized bitcode and emits an ARM64 Mach-O object. | `llc` has its own peak and overlaps retained parent data. It runs after `opt` exits, so the two child peaks do not occur simultaneously in this path. | Target layout, LLVM tool identity, relocation model and optimization level must agree with unit metadata. [`emitObject`](../../compiler/src/output/executable.cpp) |
| Linking and final publication | `xcrun ... clang++ -arch arm64` invokes native linking with the object, startup archive and runtime archive. Forge owns a private staging directory, verifies output, then renames the result. | Linker state scales with input objects/symbols/relocations; the parent module/image remain resident. Staging retains `.ll`, optional `.bc`, `.o`, logs and executable until cleanup. Ordinary exceptions clean up; an uncatchable process death can leave staging behind. | Current final executable linking requires native macOS ARM64. Symbol identity, one process descriptor, relocation resolution and atomic publication remain global assembly concerns. [`publish`, `linkExecutable`, `verifyMachO`](../../compiler/src/output/executable.cpp) |
| Diagnostics | Analysis findings own strings and record lists. Recovery owns branch proof/revocation evidence. Executable readiness collects detached diagnostic records. Failure contexts own the values needed after unwinding. | Evidence scales with findings, functions, calls and proofs rather than only input bytes. Readiness survives generation/publication; transient error text is not representative successful-path storage. | Future compact summaries must retain enough provenance to reject unsupported/conflicting evidence without keeping every decoded body. [`diagnostic.h`](../../compiler/src/diagnostic.h), [`lift/executable.h`](../../compiler/src/lift/executable.h), [`lift/executable.cpp`](../../compiler/src/lift/executable.cpp) |

### 1.1 Demonstrated representation overlap

These are ownership facts, not established allocation defects:

1. The input snapshot, decoded instruction objects and emitted IR coexist during
   emission. `Step` borrows instruction bytes; it does **not** copy the raw byte
   sequence for every instruction. Its decoded operands and control-flow facts
   are a separate representation with a separate purpose.
2. Selected image bytes are copied into the independently owned `ImagePlan`,
   then into LLVM constants while the plan and source snapshot are alive.
   Relocation and exclusion handling make replacing those copies with arbitrary
   source views incorrect. The initialized-byte and virtual-extent metrics must
   remain separate.
3. `Discovery::partition` moves each decoded step into its final block vector;
   the now-moved map nodes survive until the discovery object is destroyed.
   This is a per-body conversion overlap, not proof of two permanently retained
   instruction graphs.
4. The CLI retains the full analysed input and final LLVM module through
   external optimization, code generation and linking. After serialization,
   the backend's IR is independent of the parent module. Source bytes are not
   consumed by `opt` or `llc`; publication still needs the input identity/path
   guard. Separating that small guard from byte ownership and releasing the
   completed module before subprocesses is a candidate for a separately
   reviewed lifetime change.

No leak, double ownership or invalid borrow was demonstrated by this audit.
Likewise, an RSS plateau after object destruction would not alone prove that
those objects remain live: allocators and the OS can retain pages. Allocation
profiling is needed before labelling an observed plateau unnecessary retention.
The source boundaries above explain what a stage-boundary measurement can and
cannot attribute.

### 1.2 Existing limits are part of the experiment

| Boundary | Source-observed rule | Benchmark consequence |
| --- | --- | --- |
| PE metadata | The parser has an aggregate 1,000,000-record budget and 64 MiB name budget; different metadata families consume these budgets. | A million tiny-function catalogue is not guaranteed admissible just because instruction count is small. Retain parser rejection independently of recovery. [`ImageParser::count`](../../compiler/src/pe/pe.cpp) |
| Recorded function body | `maxFunctionBytes = 64 * 1024`; `Discovery::advance` rejects larger windows. | A 100,000-instruction single body cannot be an accepted baseline even with one-byte encodings. Retain the rejection; a many-body case is a different workload. [`cfg.h`](../../compiler/src/lift/cfg.h), [`cfg.cpp`](../../compiler/src/lift/cfg.cpp) |
| Inferred leaf | Up to 4,096 decoded instructions inside a bounded window; no nested calls or unsupported control transfers. | Use explicit unwind-backed functions for call-graph families; do not silently turn rejected leaves into another recovery mode. [`cfg.cpp`](../../compiler/src/lift/cfg.cpp), [`leaf_recovery.cpp`](../../compiler/src/lift/leaf_recovery.cpp) |
| Bounded tables | Per-function table budgets are 4,096 entries in CFG/discovery paths. | Table-entry saturation is not a general direct-call edge limit. Record which mechanism rejects. [`cfg.cpp`](../../compiler/src/lift/cfg.cpp), `FunctionDiscovery::remainingTableEntries` in [`recovery.cpp`](../../compiler/src/lift/recovery.cpp) |
| Caller-dependent proofs | Evidence walks have a 256-edge budget; eight invalidated attempts exhaust caller-dependent pruning and recovery then runs conservatively. | Dense/deep graphs can change proof precision and decode more code, not merely consume more time on the same graph. Count actual recovered instructions and proof outcomes. [`call_inputs.h`](../../compiler/src/lift/call_inputs.h), [`recovery.cpp`](../../compiler/src/lift/recovery.cpp) |
| Address alternatives | `AddressFact::limit = 8`; widening conservatively loses precision. Spill maps are shared snapshots copied on mutation. | Topology can change selected image spans and dynamic checks. Do not equate a smaller static fact set with less guest behavior. [`address_fact.h`](../../compiler/src/lift/address_fact.h), [`address_fact.cpp`](../../compiler/src/lift/address_fact.cpp) |
| Image plan | Selected immutable extent and embedded initialized bytes have a 32 MiB module budget; selected writable virtual extent has a 256 MiB budget. | Unreferenced data isolates snapshot cost. Referenced data additionally tests selection/emission and may reject at a different boundary. [`image_memory.cpp`](../../compiler/src/lift/image_memory.cpp) |
| Recursive transfers | Ordinary calls participate in return/effect fixed points. A strongly connected transfer component containing a cross-function tail edge is rejected. | Ordinary recursive-call and tail-recursive-transfer workloads must have distinct outcomes. Do not rename a rejected tail cycle as a successful recursion test. [`indexTransfers`](../../compiler/src/lift/recovery.cpp), [`proveCallFlow`](../../compiler/src/lift/call_flow.cpp) |

### 1.3 Topology and convergence

`GroupDiscovery` uses ordered containers and explicit worklists. The SCC
traversals use vector stacks. A deep guest call chain is therefore not evidence
that these specific traversals recurse on the compiler's native stack. Runtime
guest recursion and the host stack used by translated calls are a separate
EXEC/MEM concern.
[`GroupDiscovery::run`, `incomingFinishOrder`, `transferComponents`](../../compiler/src/lift/recovery.cpp)

`proveCallFlow` first recomputes normal-return effects until stable, notifying
incoming callers when a result changes, and then propagates actual entry
definitions to callees. `returnEffect` resets a function's block input effects
and walks its CFG on a revisit. Address analysis can restart callers when entry
or return facts widen and can suspend blocks awaiting a first return. These are
concrete paths by which a dense or long graph can require repeated work over
the same body. They justify measuring revisions/worklist traffic in a follow-up
if the stage timing identifies a bottleneck; they do not establish an empirical
quadratic curve by themselves.
[`call_flow.cpp`](../../compiler/src/lift/call_flow.cpp) ·
[`CallAddresses` and `FunctionAnalyzer::analyzeAddresses`](../../compiler/src/lift/group_analysis.cpp)

Recovery also has a semantic feedback loop: a late call origin can invalidate
an earlier branch proof and force a fresh discovery from the root. A benchmark
that scales generator parameters but stops recording recovery outcomes may
confuse greater code reachability with a slower implementation of the same
analysis. All function, instruction and edge counts must describe the final
accepted recovery, or an explicitly labelled partial failure.

### 1.4 Available nonsynthetic corpus

This audit found no repository-qualified complete third-party application at
the baseline. That is a statement about available evidence, not a claim that
every possible open-source executable would fail. Keep these categories separate:

| Existing corpus | Evidence usable by BUILD | Qualification limit |
| --- | --- | --- |
| Conventional MinGW C startup matrix | Sixteen pinned Debug/Release inputs exercise actual compiler startup around small Forge-owned C fixtures. Their expected admission results can be repeated as compatibility controls. | The current regression expects all sixteen to fail translation: fifteen at the inferred stack-probe leaf that modifies RSP; Release `argv_edges` at the unsupported MOVQ prefix. The retained startup report records 0/16 native comparisons. This is neither successful scalability evidence nor a third-party application corpus. [`test_native_differential.py`](../../tests/differential/test_native_differential.py), [startup report](../../tests/differential/fixtures/startup/README.md#persistent-destructor-cursor) |
| Pinned musl scalar `strcmp` body in O0/O2 Windows executables | An upstream implementation plus explicit source/toolchain hashes, mutable image input and retained real calls provides a useful component workload. | The custom-entry, single-image specimen is intentionally small and bypasses conventional CRT startup by construction. Label it an upstream component probe; it cannot stand in for an ordinary application. [Specimen scope](runtime-leaf-qualification/strcmp-findings.md#independent-windows-executable) |
| MinGW onexit-table provider specimen | Pinned stateful upstream implementation and measured native source behavior supply a future dependency-heavy candidate. | The recorded three-export guest DLL probe fails `ENTRY_DLL`; native source execution is not guest DLL translation. [RTP.2b guest admission](runtime-stateful-qualification.md) |
| Default C, C++ and Go bootstrap samples | Their pinned producer recipes and PE inventories identify startup/runtime dependencies for a later corpus. | Existing bootstrap evidence explicitly records cross-build/inspection, not successful Forge translation. [Bootstrap scope](runtime-provider-bootstrap/bootstrap.md#scope-and-evidence) |

The main BUILD receipt must state which of these it actually rebuilt or reran.
Historical RTP/CI observations retain their original revisions and are not fresh
BUILD measurements. Complete third-party application qualification remains an
obligation until compatibility permits it; changing entry points or stripping
startup to make a benchmark pass would change that workload category.

## 2. Alternative AOT unit boundaries

All estimates below are **Derived/Proposed**, not measured implementations.
Every strategy keeps closed-world admission: unresolved required execution
remains a diagnostic. None implies a JIT, interpreter or runtime speculative
fallback.

| Strategy | Peak memory and parallelism | Optimization and transfer cost | Incrementality, determinism and difficult groups |
| --- | --- | --- | --- |
| Monolithic | Retains all emitted IR; one optimizer/backend consumes the complete module. Parallelism is limited to whatever those tools perform internally. Current recovery and summaries remain global. | Maximum in-module visibility; native guest bodies can inline or optimize together. Existing context/image conventions already agree. | Any IR-level change rebuilds the module. Sorted RVAs aid deterministic traversal. Large bodies and dense groups remain bounded only by admission/tool resources. Baseline control, not a permanent constraint. |
| Function-based | Can bound backend input to one function plus declarations/support. Many independent backend tasks are available after summaries settle; declaration and context overhead repeat. | Ordinary cross-unit calls can resolve directly through native linking under a stable ABI; unit boundaries need not imply an indirect dispatcher. Lost inlining and context specialization may increase runtime cost. | Fine reuse granularity and stable image/entry identities. Tiny functions incur high tool/object/link overhead. A single large admitted function remains indivisible unless a later task defines intra-function splitting. Recursive calls may cross objects. |
| Dependency-based | Clustering related bodies reduces edges crossing units, but graph topology can create a very large cluster. Independent clusters allow parallel backends. | Retains optimization within groups; boundary summaries and ABI still required. | Groups can change widely after a new edge. SCCs are useful analysis components but are not mandatory object boundaries. A resource cap needs an explicit way to split an oversized cluster. |
| Size-budgeted | Packs estimated IR/backend cost into bounded units; predictable scheduling if estimates are calibrated. Recovery/summary memory and fixed worker costs remain outside the cap. | More cross-unit boundaries; resource estimate should include block complexity and selected data, not only guest instruction count. | Stable ordering and a versioned packing algorithm make decisions reproducible. A small edit near a packing boundary can move many functions; stable buckets reduce churn at the cost of slack. Oversized functions must produce an explicit over-budget decision. |
| Guest-module-based | Provides natural image ownership and loader metadata boundaries, but one executable may still contain nearly all the code. Parallelism is limited by guest-module structure. | Cross-library binding and guest identity are natural, while dynamic loading/interposition policy still needs its own proof. | Guest-module changes invalidate a natural artifact. Does not solve a single huge executable. Current single-image recovery does not establish cross-image execution support. |
| Hybrid | Separate immutable analysis summaries from bounded, dependency-aware backend units. Admit only as many workers as the memory budget permits. | Group tightly related hot/small bodies when beneficial; keep stable direct-call contracts across remaining boundaries. Optional bounded importing can be studied later. | Recommended evaluation direction, not an accepted production algorithm. Deterministic tie-breaks, explicit oversize handling and partition-version identity are required. Recursion need not defeat a size cap. |

### 2.1 Why SCCs do not require one module

A recursive component requires jointly sound returnability and effect facts.
Today's worklists already compute graph facts before emitting code. With a
stable guest-body signature, independently emitted LLVM modules can declare
each other's bodies, and native linking can resolve a cycle of direct calls.
The cycle requires agreed summaries and symbol resolution; it does not require
physical co-residence of all bodies in one optimizer invocation.

This is an architectural deduction, not a demonstration that Forge already
supports externalizing its internal bodies. BUILD.1 must define the ABI and
BUILD.2 must execute a split recursive-call fixture at O0 and O2. The existing
ban on recursive cross-function tail transfers remains in force. Splitting
modules cannot bypass it, and an SCC containing one enormous function still
requires oversize handling.

### 2.2 What partitioning does not bound

Even ideal backend units leave shared costs: the complete input snapshot,
candidate catalogue, recovered call graph, converged summary graph, image
metadata, publication manifest and final link. A credible bounded-memory claim
must specify which of these grow with total input and which can be paged or
streamed. Parallel workers multiply context/tool startup and per-unit working
sets. The scheduler must reserve memory for the coordinator, linker, OS and
other applications before starting workers; installed RAM is not the budget.

Exceptionally large functions should initially fail a declared resource budget
or run alone if they are within semantic admission and the available budget.
Automatically splitting them would require a new continuation/state contract
and is outside the first function-boundary prototype.

## 3. Cross-unit correctness contracts

Changing `InternalLinkage` to an externally visible symbol is insufficient.
`emitGroup` derives body parameters and `ContextLayout` from group-wide facts.
Managed process bodies return a success bit; function-mode bodies return void.
Callback ceilings, original frame RSP and registration origins add parameters.
Legacy context storage also conditionally includes register marks, stack and
runtime state. Per-unit recomputation could therefore produce incompatible
calls even when source guest bytes match.
[`emitGroup`](../../compiler/src/lift/lift.cpp) ·
[`ContextLayout::ContextLayout` and `ContextLayout::callBody`](../../compiler/src/lift/execution_context.cpp)

| Semantic dimension | Required cross-unit contract | Compact information versus global work |
| --- | --- | --- |
| Registers and flags | Preserve value bits, definedness, nonvolatile origin marks and physically carried flags. A successful native call does not authorize reading undefined guest bits. | A versioned entry/return effect summary can express modified registers, generated/carried flags and required inputs. Computing valid summaries still joins all admitted callers and normal-return paths. |
| Calling conventions | Specify the guest-body native signature, target layout, success/terminal representation and all ABI-affecting options. An entry adapter remains distinct from an internal guest body. | Select one artifact ABI or an explicit adapter scheme globally; consume its identifier per unit. Independently pruning signature arguments is unsafe. |
| Guest stack and context | Every unit borrows the same invocation, stack bytes/marks, thread and process image. Retain protected return markers, expected RSP and nonvolatile checks. | Export context layout and frame contract, not host pointers captured during compilation. Per-call expected frame values remain activation-owned. |
| Guest address identity | Preserve image identity plus guest RVA/VA; host function addresses are not guest pointers. Rebased guest continuations still refer to the original guest byte locations. | Stable symbols can include artifact/image identity and entry RVA. A central mapping/descriptor resolves identities; do not key solely by a native symbol name or preferred base. |
| Direct and indirect calls | Direct calls may link directly. Resolved-register and bounded-table transfers retain their original evidence and live guest-target checks. Unknown targets remain unsupported. | Summaries describe admitted targets, source/evidence locations, returnability and prerequisites. Recovery must establish the complete target set before publishing affected units. |
| Tail transfers | Preserve original frame RSP, callback ceiling, registration origin, exact signature compatibility and `musttail` legality. Terminal outcomes must bypass normal continuation. | Tail-write closure and signature requirements are graph facts. The unit consumes a settled closure; an object boundary must not introduce a wrapper that defeats the tail contract. |
| Shared image storage | Publish one canonical backing/descriptor per guest image occurrence, including writable data, import cells and initialization. | Units can declare shared support symbols or use process-owned descriptors. Separate support emission from body emission; do not repeat process allocation or writable globals per unit. |
| Relocations and loader evidence | Preserve selected guest base, relocation results, immutable-field assumptions, exclusions and loader-written regions. | Byte/relocation digests and interval summaries can travel independently. Global selection/overlap validation must precede a coherent image artifact. |
| Runtime services and callbacks | Keep the versioned runtime ABI and shared service catalogue, argument effects, pending-result checks and admitted callback origins. | Per-unit required-service and callback summaries can feed one artifact manifest. All units agree on result/cleanup semantics and service binding identities. |
| Exceptions and unwinding | Preserve current admission failures and native/guest frame distinction. A native linker successfully producing unwind records does not implement Windows guest exception dispatch. | Current scope/handler evidence can be indexed by guest identity. Future EXEC metadata needs explicit unit ownership and link-time retention; it is not available merely because LLVM supports debug/unwind sections. |
| Memory and concurrency | Preserve MEM's access intent, provenance, fault/effect order and scoped backing/authority rules across every call. Cross-unit optimization cannot invent privacy or extend a native-pointer borrow. | Unit manifests identify the memory-event and execution-contract versions. Any proof of stable/private access must state its dependencies. CONC's future protocols are not enabled by a parallel compiler. |

These constraints derive from
[guest invocation and memory](../program-architecture.md#guest-invocation-and-memory),
[`Translator::lowerCall` and `lowerTailJump`](../../compiler/src/lift/lift.cpp),
[`GuestMemory`](../../compiler/src/lift/memory.h),
[MEM compiler/runtime contracts](../guest-memory-architecture.md#compiler-and-runtime-contracts),
[EXEC](guest-execution-state-research.md) and
[CONC](concurrent-guest-execution-research.md). Their current and proposed
capabilities remain distinguished in those authoritative documents.

### 3.1 Proposed summary boundary

A summary should be an owned value with no pointers into `Step`, LLVMContext,
`ResolvedCallSite` or parser storage. At minimum it identifies source image and
entry, recovered code/evidence digests, accepted and omitted edges with their
proof dependencies, returnability, entry/return effects, memory effects and
selected data dependencies, callbacks/services, diagnostics/provenance, and the
contract versions required by emission. The coordinator resolves global facts;
emission consumes an immutable, verified snapshot of those facts.

This does not prescribe a new semantic instruction IR. Existing LLVM MC steps
can remain the decoding representation for one body or bounded group while
summary ownership is separated. The existing decision to avoid a duplicate
instruction representation remains appropriate absent a demonstrated consumer.
[Program decision log](../program-architecture.md#decision-log)

Recovery completeness is part of each summary's validity. New call origins,
callbacks, relocation evidence or loader assumptions can invalidate an omitted
branch even when the callee's bytes did not change. A missing dependency is not
an empty effect. Summary APIs must distinguish unknown, unsupported,
unreachable, nonreturning and successfully proved results.

## 4. Incremental artifacts and interrupted work

### 4.1 Conservative baseline

**Proposed:** begin with whole-toolchain invalidation. An artifact key includes
the exact guest snapshot identity/digest, entry selection, compiler build or
semantic version, recovery/configuration inputs, guest and host contract
versions, LLVM tool identities, optimization pipeline and artifact format.
This sacrifices reuse after unrelated compiler changes but is reviewable and
does not require an unsound claim that dependency tracking is complete.

| Invalidation input | Why it matters | Possible later refinement |
| --- | --- | --- |
| Guest bytes and container metadata | Instructions, tables, unwind extents, imports and relocation fields all supply recovery evidence. | Track consulted byte ranges/metadata plus negative evidence; distinguish image identity from path. |
| Recovery results and root set | Reachability and caller-dependent branch proofs can change with new callers or callbacks. | Digest settled graphs, incoming-origin summaries, omitted-edge proofs and their scopes. |
| Interprocedural summaries | Register/flag availability, returnability, address/image selection and callback origins change generated behavior. | Rebuild dependants only when the consumed summary meaning changes, after convergence. |
| Guest instruction semantics and lowering | Fixes may change flags, widths, memory events, exceptions or emitted helper calls. | A complete per-semantics dependency inventory is required before a narrower key is safe. A mnemonic list alone is insufficient. |
| Runtime ABI and services | Context layout, result propagation, callback signatures and service effects must match all objects. | Independently version reviewed ABI/effect contracts, with explicit compatibility rules. |
| MEM, EXEC and CPU contracts | Access assumptions, execution state, CPU feature advertisement and instruction admission define the accepted program. | Consume versioned contract digests and proof preconditions; never reuse under a changed guest capability model implicitly. |
| Host architecture/capabilities | Triple, layout, CPU features, relocation model and object ABI affect validity. | Keep portable recovery separate from host-specific bitcode/object products where the dependency audit permits. |
| LLVM and optimization | Parser, optimizer and backend behavior or formats can change. | Pin exact tools/build identity initially; compatible upgrades require qualification, not a filename comparison. |
| Artifact/compiler format | A reader must know how to interpret summaries, evidence, keys and products. | Explicit schema/semantic versions with rejected unknown versions; no best-effort cache interpretation. |

Fine-grained invalidation is a second correctness problem, not a small cache
optimization. It requires both positive dependencies and assumptions about the
absence of other origins or edges. For example, a shared callee currently pruned
under one constant caller input may need a previously omitted branch when a new
caller arrives. A cache keyed by that callee's bytes and outgoing calls would
miss the invalidation. The same concern applies to image bytes selected by
address facts and to runtime service effects.

Cycles should not be represented by recursively hashing an artifact key that
contains itself. A later design can key a converged summary epoch/component by
its sorted source and contract inputs, then key each independently emitted unit
by the resulting immutable summary digests. Analysis component and object
partition remain separate choices. Changes that alter convergence inputs must
settle before any affected native object is reused.

### 4.2 Publication and recovery after interruption

Current publication is atomic replacement after a fully written/verified
product. It is not a persistent cache or crash-resumption protocol. The private
native staging directory is cleaned on ordinary failure, but process death can
leave it behind. No partially written object should be inferred valid from its
filename or nonzero length.
[`publication.cpp`](../../compiler/src/output/publication.cpp) ·
[`output/executable.cpp`](../../compiler/src/output/executable.cpp)

A proposed resumable build should use immutable, content-identified products,
per-stage completion records containing command/tool/input/output digests and a
verified manifest. Write into private staging, close and validate, then publish
the product and completion record in a defined order. Interrupted work is
reusable only if the recorded product and all dependencies validate. Final
link/publication should be a separate transaction over a complete unit set;
mixing old and new ABI objects must fail before replacement.

Atomic visibility and power-loss durability are different promises. If durable
resume is required, filesystem flush/directory persistence rules must be
specified for the supported host. BUILD.3 should also define concurrent writers,
abandoned temporary cleanup, quota/eviction and whether a cache is trusted or
requires integrity checks. None of those mechanisms is implemented here.

## 5. Reusable mechanisms and platform policies

| Boundary | Reusable mechanism | Platform-specific policy supplied by the current target |
| --- | --- | --- |
| Compilation units | Stable identities, manifests, deterministic packing, dependency edges and oversize decisions | Which guest functions/regions exist and which transfers are admissible |
| Analysis scheduling | Immutable summary snapshots, worklist orchestration and dependency invalidation | Windows x64 register/flag facts, entry modes, PE evidence and x86 recovery |
| Resource management | Budget accounting, bounded worker admission, cancellation and progress | Native memory counters, process-tree accounting, SDK/tool invocation |
| Persistent products | Digest validation, stage receipts, atomic publication and resume | Guest/host semantic and ABI versions, LLVM/object formats, platform signing/linking |
| Shared support | One canonical artifact manifest and symbols for shared resources | PE image layout/relocations/imports, guest execution ABI and Darwin runtime linkage |

These are ownership and interface requirements for future consumers, not a
request for factories, guest plugins or extra targets. Keep Windows x64 recovery
and service policy explicit. Keep Darwin ARM64 codegen/link/publication explicit.
An artifact identity must include both guest and host namespaces so that later
platform work cannot accidentally reuse incompatible products. No current
consumer warrants implementing generalized platform registries in BUILD.0.

## 6. Decision ledger and roadmap

| Decision | Status | Reason and next evidence |
| --- | --- | --- |
| Retain one-entry semantic admission while measuring multiple workload shapes | Established baseline | Avoids making unreachable unsupported code an execution requirement. Measure catalogue and recovered counts separately. |
| Separate analysis domain from backend unit | Proposed for BUILD.1 | Correctness dependencies do not establish physical LLVM-module co-residence. Validate independently owned summaries and ABI agreements. |
| Evaluate hybrid resource-bounded units | Proposed | Pure SCC or guest-module grouping lacks a useful worst-case size bound; per-function objects may be too expensive. Compare against monolithic and per-function controls. |
| Preserve direct native calls where possible | Proposed | Partitioning alone does not require runtime dispatch. Measure call/optimization effects and verify relocation/tail legality. |
| Use conservative toolchain invalidation first | Proposed for BUILD.3 | Fine-grained semantic and negative dependencies are not established. Correctness precedes hit rate. |
| Keep shared image ownership canonical | Required invariant | Duplicate per-unit writable image initialization would change guest identity and observable state. |
| Treat release-before-backend as a separate measured change | Proposed follow-up | The wide 100k O0 capture enters codegen with about 554 MiB parent RSS and reaches a 1,190 MiB group estimate. Source proves owner overlap; RSS changes do not attribute allocations. Preserve publication alias protection and measure the actual effect. |
| Defer ThinLTO importing and aggressive parallelism until unit correctness | Proposed sequencing | Optimizer importing can erase a naive unit-size bound; more workers can increase peak memory. |

### 6.1 Recommended sequence

The [completed native series](compilation-scalability.md#observed-compilation-costs)
changes the priorities within this sequence. O2 wide/deep/dense workloads already
time out at the 10k target, while O0 wide/deep/recursive complete near 100k.
Dense O0 produces about 84 LLVM instructions per guest instruction compared with
about 22–26 in the latter workloads. BUILD.1 therefore needs a cost vocabulary
including estimated LLVM expansion, call edges, blocks and optimization mode;
a guest-instruction cap alone is inadequate. BUILD.2 should start with serial
O0 units and retain O2 as a separately measured configuration, including tiny
units where optimization already dominates.

The wide-root group-analysis time grows from 0.0233 s near 10k to 3.074 s near
100k in this capture. Attribute worklist and revisit costs in a separate recovery
investigation before assuming LLVM partitioning removes the first scaling
constraint. Do not bundle a production optimization into this baseline. The
resource scenarios retain globally growing frontend state and unmodelled final
link costs; BUILD.4 depends on measured unit ownership and peak behavior, not a
memory budget inferred from guest instruction count alone. The illustrative
10k unit size is not a qualified production budget. Improve observer overhead,
external-tool CPU accounting and phase receipts that survive termination
alongside BUILD.1/2 so those experiments can identify costs more precisely.

| Milestone | Concrete result and gate | Dependencies |
| --- | --- | --- |
| BUILD.1 — unit and summary contracts | Specify artifact/body ABI, owned summary format, shared-support owner, stable symbols, completeness and deterministic partition rules. Set an explicit oversize policy. Prove paper invariants against the current root/caller-sensitive recovery. | Current recovery/CPU admission, MEM memory contracts, EXEC call/result/frame contracts, CONC boundaries and runtime ABI. These tracks inform the contract; implementing all their future features is not a prerequisite. |
| BUILD.2 — serial partitioned AOT prototype | Emit a small admitted group into independent contexts/modules and objects with one shared image artifact. Compare monolithic and partitioned behavior at O0/O2, including ordinary recursion, caller aliases, flags, tail transfers, callbacks and terminal propagation. Measure process-tree resources through the full final link. | Accepted BUILD.1. Start serially to isolate ownership/correctness from scheduling. Existing instruction and executable admission remains unchanged. |
| BUILD.3 — persistent artifacts and invalidation | Add immutable products, conservative exact-toolchain keys, verified stage receipts, safe interruption/restart and atomic final publication. Test stale/mixed summaries and objects as failures. | BUILD.2 artifact boundaries; exact toolchain/version inventory; CPU/MEM/EXEC/runtime contract identifiers. Fine-grained invalidation is a later subtask. |
| BUILD.4 — memory-budgeted parallel work | Schedule bounded backend tasks against measured estimates, shared costs and OS reserve; handle underestimated tasks, cancellation and failures without publishing partial results. | BUILD.2 measured units and artifact ownership/receipt contracts developed with BUILD.3; a persistent cache implementation is not intrinsically required. Compilation concurrency is independent of enabling concurrent guest execution. |
| BUILD.5 — cross-unit optimization and ThinLTO | Qualify summaries/imports/cache/backend jobs under the guest contracts and a memory budget. Compare runtime effects and compile resources with no importing. | Stable BUILD.1/2 ABI, BUILD.4 resource accounting and relevant MEM/CONC LLVM-semantic qualification. Upstream features do not supply Forge's recovery proofs. |
| BUILD.6 — application-scale qualification | Run a licensed, pinned open-source corpus and large synthetic matrices on native Darwin ARM64 with repeated measurements, admission accounting and interrupted builds. Evaluate 8–128 GiB budgets using available memory, not installed capacity. | Earlier BUILD results and sufficient CPU/recovery/RTP/IO compatibility for the selected corpus. Start smaller corpus expansion in parallel rather than waiting to discover all compatibility barriers at this milestone. |

IO/FS research does not gate the first split arithmetic/function fixtures.
Their service effects and retained-operation rules do become dependencies of
artifacts using those services. RTP broadens representative startup/callback
workloads but is not necessary to prove a split no-import call graph. MEM and
EXEC changes can alter the generated ABI/proof contracts and therefore require
explicit invalidation. CONC is relevant to semantic assumptions in optimized
guest code, not permission to share a mutable LLVMContext between compiler
workers.

### 6.2 Decisions to settle now, work to defer

Settle the measurement vocabulary, source/contract identity, distinction between
catalogue and recovered code, real versus hypothetical memory bounds, and
analysis-versus-emission ownership now. BUILD.1 should settle the stable body
ABI, shared-image owner and summary completeness before a prototype can claim
correct partitioning.

Defer persistent cache implementation, distributed workers, fine-grained
compiler-fix invalidation, intra-function splitting, general guest plugins and
automatic resource-driven recovery changes. Preserve the current admission
limits and record them as obstacles. A resource benchmark is not authority to
weaken the proof that a guest instruction, call target or memory access is
supported.

## 7. Outstanding architectural verification

The main report's execution ledger determines which BUILD.0 measurements ran.
The following architectural questions require later experiments regardless of
how successful the synthetic baseline is:

- Native Darwin memory attribution for parent IR retention, optimizer/backend
  temporary structures and final linker growth; include allocator behavior and
  an instrumentation-overhead control.
- Allocation profiles that distinguish decoded nodes, analysis facts, image
  constants and LLVM-owned objects before proposing a production optimization.
- A split ordinary recursive-call group and a legal nonrecursive tail chain,
  with ABI mismatch/undefined-input/terminal-result negative tests.
- One writable image observed and modified across units, guest VA rebasing,
  callbacks crossing units and canonical service/import identity.
- A caller-origin change that restores a previously omitted branch and
  invalidates every dependent recovered/body artifact.
- Oversized-unit, dense-graph and under-estimated-worker cases that remain
  explicit failures without publishing an incomplete executable.
- Large licensed real applications after compatibility permits; no synthetic
  instruction count establishes that a specific commercial game can compile.

This audit adds documentation only. Its memory-safety review traced the
snapshot/COFF borrow, decoder/step names, group/call-site proof borrows,
image-plan ownership, context/module destruction order and publication
temporaries. It identifies future release opportunities without changing those
lifetimes or asserting unrun sanitizer coverage.
