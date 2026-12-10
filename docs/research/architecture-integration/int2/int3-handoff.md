# INT.3 architectural handoff

## Handoff from integrated main

The [December 10 integration record](integration-readiness.md#acceptance-by-dimension)
closes the audit publication and architecture reconciliation steps at `9e85c348`.
The [INT.3 roadmap](../int3/README.md) selects zlib 1.3.1 Adler-32 and carries this
document's 132 dispositions and six bounded delivery choices forward. The next
implementation deliverables are a reproducible PE inventory and an independent
selected-computation comparison. CI.5 and qualification of the implementation
baseline gate their start. Earlier INT.2b readiness statements below describe
the pre-integration checkpoint.

## Readiness and authority

INT.2 supplies accepted architectural contracts in the existing owners and a
disposition for every original finding. **INT2-D01–D12 are explicitly accepted
within their documented scopes, conditions and exclusions** by the
[maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576) dated December 9, 2026 (EST).
All fifteen canonical amendments are finalized. The
[decision register](decision-register.md) records that approval and the remaining
implementation, qualification and empirical obligations; the
[reconciliation register](reconciliation.md) supplies analytical traceability.
INT.3 must use the canonical owners and preserve broader unselected-profile gates.

Preserve the assignment's eight authorized constraints: the sole Windows x64 to
macOS ARM64 production target; immutable executable admission; present managed
concurrency restrictions; independent fail-closed qualification; restrained
abstraction; application-driven delivery inside correctness boundaries; no more
than two active project tasks; and no reduction of correctness or qualification
requirements to reduce cost. INT.2b and BUILD.0d occupy the two current task
slots; BUILD.0d has hosted macOS priority. No final implementation sequence,
dates or speculative task identifiers are assigned here.

### INT.2b handoff state

**Accepted handoff prepared; INT.3 is not ready to start.** Architectural
approval and canonical finalization are complete. All 132 capability IDs, their
ordering and their conditional implementation/qualification boundaries remain;
the acceptance-dependent updates below discharge only the approved decision
scope. They establish no implemented or qualified capability.
The [current integration sequence](integration-readiness.md#controlled-integration-sequence)
still requires BUILD.0d's validated and separately authorized integration,
audit publication disposition and separately authorized audit merges, reconciliation
against actual resulting main, and final-head publication checks before separate
#97 merge authorization. No roadmap or candidate build was started.

The six independently deliverable slices and every condition in
[dependency analysis](dependency-analysis.md) remain: serial units with sufficient
exclusive-body admission before shared recovery; synchronous files before general
async I/O; frozen two-image composition before dynamic loading; real compiled-C
qualification before general CPU coverage; single-threaded applications before
guest concurrency; and a selected graphical workload before a general graphics
layer. Upstream zlib `adler32_z` remains only the recommended first candidate,
subject to INT.3 selection and actual compiled-binary inventory.

## Inputs the roadmap must consume

| Input | Required use |
| --- | --- |
| [Baseline](baseline.md) | Retain the shared audit baseline, both exact reviewed audit revisions, current main and CI.4c delta. Reconcile again against resulting main after audit integration. |
| [Qualification reconciliation](qualification-reconciliation.md) | Use exact run/producer/claim/configuration applicability. Do not repeat historical “blocked” language where applicable later evidence closed a bounded claim; do not generalize that evidence to omitted profiles. |
| [Decision register](decision-register.md) | Carry exact accepted scope, alternatives, consequences and remaining obligations into each prospective consumer. |
| [Canonical amendments](architecture-amendments.md) | Consume the fifteen finalized amendments in their existing owners; preserve pending status for broader prior proposals and unselected mechanisms. |
| [Dependency analysis](dependency-analysis.md) | Schedule the smallest real handoff; distinguish correctness, decision, implementation, qualification, conditional, consumer and preference edges. |
| [Application selection](application-driven-delivery.md) | Select a frozen workload/build/observer and record actual closure before assuming which horizontal capability matters first. |
| [Simplification](simplification.md) | Keep concepts necessary for ownership and evidence while deferring registries, schedulers, caches and broad compatibility machinery without a consumer. |
| [Scenario validation](scenario-validation.md) | Preserve earliest unsupported boundaries and required failure/retirement observations, including the eight added integration scenarios. |

## Significant foundational capability dispositions

This table specifies the kind of remaining work, not its delivery order. Existing
architecture can be adequate even while implementation or production evidence
is absent. A future profile can require a decision without blocking the current
profile. Each row links to the reconciliation item that retains original-finding
provenance and confidence.

| Capability / reconciliation | Architecture and implementation disposition | Empirical and qualification boundary | Consumer condition |
| --- | --- | --- | --- |
| Commitment/decommitment — INT-R014 | Existing MEM allocation/backing/page-state authority is sufficient for a bounded private-memory implementation. Complete transactional commit, zeroing, decommit/recommit and public adapter only for the selected profile. | Native Windows transition/error behavior and ARM64 rollback/clearing/access observations; residency and retained-backing accounts remain distinct. | First workload needing dynamic committed pages; not a prerequisite for a fixed bounded static-buffer workload. |
| Guest stack growth/probing — INT-R014 | Existing target stack ownership is sufficient direction; the instruction-specific retry/partial-effect contract needs acceptance before implementation. | Guard transition, probes, exactly-once prior effects, exhaustion and reference/native outcomes. | Actual compiled-C stack demand, not an assumption that all C requires growth. |
| Native stack exhaustion — INT-R014/R015 | Preserve ordinary native calls. A supported depth/headroom policy needs targeted qualification; a universal dispatcher is not selected. | Bounded native recursion/headroom and orderly terminal/cleanup observations; guest stack success cannot discharge it. | Deeper-call or recursive workload beyond existing bounds. |
| Recovery closure and indirect control — INT-R001/R012 | Preserve sound finite closure and conflict rejection. Source/realization mapping is accepted under D01; implement only the shared-tail or target pattern demanded by the chosen binary. | Independent realistic compiler specimen, both traversal/call orders, unknown/forged targets, incoming-state proof changes and native effects. | A binary requiring the shape. No promise of arbitrary whole-binary recovery. |
| Floating/vector/x87 state — INT-R003/R013 | Select a bounded feature/state/ABI/effect contract before adding demanded forms. No general FP/vector implementation exists. | Defined result, rounding/status, lanes/preservation, faults and baseline/optimized comparisons against independent reference. | An actual reachable instruction/provider or query requirement; scalar A1 can exclude it explicitly. |
| Guest exceptions and continuation — INT-R006/R015 | Terminal execution is distinct from SEH/unwind/resumption. A concrete consumer requires a coherent state/handler/borrow-retirement design. | Windows handler order, state restoration, partial effects and native abandoned-scope cleanup; no generic host-fault recovery assumed. | Selected exception, nonlocal transfer, callback or retry profile. |
| Guest thread lifecycle — INT-R004/R005/R020 | Existing primary-chain identity does not implement guest creation/scheduling. Complete shared-access, state, wait and retirement contracts first. | Complete all-alias/access-population and native lifecycle evidence, then actual translated thread observations. | First concurrent workload; single-chain applications remain independent. |
| Startup and termination — INT-R006/R007/R020 | Existing bounded CRT and selected-root behavior remain. Resolve consumer-specific runtime closure and preserve full-width selected results. | CI.4c process-lifecycle hypotheses remain empirical until retained native observations establish them; do not manufacture a DWORD/cleanup policy. | A2 or a raw PE-entry completion claim, not a reason to narrow every embedding result. |
| Static versus dynamic TLS — INT-R020 | Primary-thread dynamic TLS exists in a bounded profile. Loader TLS templates/index/callbacks and multiple-thread state are separate missing contracts/implementation. | Native loader order, identity, failure and retirement observations for the exact build; old dynamic TLS evidence cannot qualify loader TLS. | Exact PE/TLS inventory of the chosen compiler/runtime. |
| Multi-image/provider closure — INT-R007 | Use the accepted coherent domain/cardinality and frozen two-image plan; implement callable/data binding, initialization/rollback and occurrence retirement. | Translate provider-pair against its independent reference; observe rebase, shared state, decoys and failed construction/publication. | Frozen composition may precede dynamic loading, packages and general registries. |
| Synchronous files — INT-R008 | D08 accepts the FS-P1 portions of IO.2a MD01–07/11–13. Implement typed owner/domain/cursor/scoped adapter; No scheduler or async engine is required. | Prove whole-call memory stability A or require B/reject; qualify sharing from first open, independent outputs, partial effects, actual translated Windows/native behavior and terminal settlement. | Selected FS-P1 local ordinary-file profile; no general namespace or bounded cancellation claim. |
| Networking — INT-R008/R020 | Retain existing NET/IO proposed owner boundaries. Select one controlled peer and exact startup/socket/error/readiness contract before production adapter work. | Windows/native partial progress, close/shutdown, consumed errors, epochs, independent buffers and applicable refusal controls. | Networked consumer; files are a delivery preference, not a universal TCP correctness dependency. |
| Window/event/callback processing — INT-R015/R017 | Missing consumer-specific integration contract. Choose API/provider, native thread affinity, guest admission, buffer/handle ownership and quit policy. | Deterministic event/input trace, callback identity and reentry, shutdown and repeated resource retirement. | First one-window program; independent of broad graphics compatibility. |
| Graphics/audio — INT-R017 | External mechanisms can be evaluated for a selected bridge; no provider is accepted as a drop-in implementation. | Rendering/state or sample observations, resource/synchronization/failure semantics and native deployment for the exact provider. | Actual selected workload; broad D3D or universal audio abstraction remains deferred. |
| Resource exhaustion — INT-R005/R018 | Existing owner-local failure rules remain; compose limits through the real consumer and preserve primary outcome plus cleanup/integrity under the accepted D05 policy. | Fault injection at owned acquisition/publication/retirement boundaries, counts/RSS with limits and cleanup to baseline. | Every newly owned resource has bounded negatives; large-scale budgets wait for a meaningful workload. |
| Long-duration correctness — INT-R018 | Application observation principles are specified; no new general automation framework. | Named late checkpoints, deliberate late-error detection, repeated lifecycle, resource drift and full-history versus save replay as applicable. | A runnable consumer with meaningful long-lived state. |
| Packaging/deployment — INT-R017/R020 | Current native product checks remain. A specific distributable application needs an exact package/dependency/resource and deployment contract. | Clean-environment launch and load/signing/dependency failure separation; selected provider notices and asset identities. | Distribution, not initial local controlled A1 execution. |
| Executable-content immutability — INT-R021 | Authorized invariant retained. Reject JIT/unpacking/self-modifying requirements outside the profile; precompile PATCH cannot bypass it. | Existing bounded G10 evidence only within actual admission scope; any later strategic expansion needs new explicit architecture and independent coherence evidence. | Every admitted artifact; a mutation-dependent priority application demands a maintainer strategy decision, not a permissive local fix. |

## Reconciliation of disagreements inside the capability inventory

The audit snapshots remain unchanged. Two matrix statements need a narrower
reading when used for planning:

1. **CPU-19 versus MEM-08:** CPU-19 describes separately implemented managed
   crossing loads. Current
   [scalar resolution](../../../runtime-architecture.md)
   is checked directly in
   [guest_memory.cpp at the reconciliation baseline](https://github.com/RecastIR/forge/blob/cc591629aa864ebe3d7fdba9ea71fc079ccfc401/runtime/src/core/guest_memory.cpp#L307-L401):
   the fast pointer requires one segment of the full scalar size, and an
   otherwise accessible nonstack crossing returns `FORGE_RT_UNSUPPORTED`.
   Therefore CPU-19's broader implementation statement is not used to claim
   positive crossing-load support. MEM-08's restriction remains; qualifying
   crossing **rejection** does not qualify crossing success. INT-R014 retains
   implementation and qualification work for the positive expansion, and store,
   RMW and atomic expansions remain separate.
2. **BIN-02's second-profile advice versus INT-A-F002:** additional targets remain
   deferred, but a native-only default cannot attest image admission today. The
   accepted bounded admitted-guest handoff (INT-R003/INT2-D03) addresses the current
   provenance seam without requiring another guest or host. Existing valid
   sole-profile execution need not wait for a general platform framework.

The original severity/confidence and evidence limitations remain in their
immutable audit records. These reconciliations do not retroactively edit the
authors' conclusions or infer a newly demonstrated production miscompilation.

## Complete capability-matrix handoff

All **132 original INT.1b capability IDs** are mapped below. IDs and titles refer
to the [immutable reviewed matrix](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/capability-matrix.md).
This analytical mapping adds no capability authority or support percentage.

Disposition vocabulary: **Keep** means the current bounded architecture is
sufficient; **Implement** means a named implementation gap remains; **Decide**
means a material consumer contract or expansion still requires separate acceptance;
+**Accepted design** means only the recorded D01–D12 scope has approval;
**Accepted investigation** authorizes only the stated precision investigation,
without selecting or performing a dependency narrowing;
**Investigate** identifies a remaining empirical/semantic question; **Defer**
keeps the capability excluded until a consumer justifies it; **Qualify** requires
applicable observations for the stated new/expanded claim. Several may apply to
different parts of a capability. “Keep” is not blanket qualification. For current
named observations, [qualification reconciliation](qualification-reconciliation.md)
controls historical result, current source applicability and remaining evidence;
the table does not declare all broad matrix rows qualified from ordinary CI.

<!-- Capability handoff rows are analytical records, not new test associations. -->

| Capability | Reconciliation | Disposition | Scope and remaining requirement |
| --- | --- | --- | --- |
| BIN-01 — PE loading and validation | INT-R009/INT-R012 | Keep; Qualify expansion | Retain AMD64 PE32+ validation; add only demanded loader shapes and intended-gate negative observations. |
| BIN-02 — Guest machine, platform and ABI selection | INT-R003 | Keep; Accepted design; Implement | Preserve sole guest profile; implement the accepted image-admitted interpretation through recovery without native TargetMachine or a second target. |
| BIN-03 — Image identity and byte authority | INT-R001/INT-R002/INT-R022 | Keep; Accepted design | Current snapshot/physical protection remains; D01/D02 accept source/proof/native distinctions and consumed guest startup naming as explicit dependencies. Future consumers still must implement and qualify them. |
| BIN-04 — Relocations | INT-R007/INT-R012 | Keep; Qualify expansion | Current admitted DIR64 scope; additional relocation/module shapes require checked footprint and independent rebase observations. |
| BIN-05 — Imports and imported function binding | INT-R007/INT-R020 | Keep; Accepted design; Decide expansion; Implement | All eager imports must bind; D07 accepts only the frozen EXE/provider composition. Implement exact guest callable/data binding; broader runtime or loader closure needs its own consumer contract. |
| BIN-06 — Executable regions and content stability | INT-R021 | Keep; Qualify | Immutable code for the full applicable lifetime; current named G10 scope only, no runtime mutation support. |
| BIN-07 — Architecture feature admission | INT-R003/INT-R009 | Keep; Decide; Qualify expansion | Decoder recognition remains separate from support; guest query/state promises need an actual consumer contract. |
| BIN-08 — Unsupported-profile rejection and diagnostics | INT-R009/INT-R012 | Keep; Qualify expansion | Preserve distinct malformed/unsupported/conflicting outcomes and no partial successful publication at each new boundary. |
| BIN-09 — Binary transformations | INT-R019 | Accepted design; Decide consumer; Defer; Implement; Qualify | D01/D02/D12 accept the bounded original/derived/provenance and identity distinctions. A specific precompile edit still needs its exact applicability contract; no general engine or blanket PATCH register acceptance. |
| BIN-10 — Multiple images and module composition | INT-R007 | Accepted design; Implement; Qualify | D07 accepts the frozen EXE plus import-/entry-/TLS-free provider plan; callable/data identity, shared state and rollback still require implementation and independent observations. |
| BIN-11 — Loader metadata, resource directories and startup policy | INT-R020 | Keep; Decide expansion; Implement | Current loader policy remains; real PE inventory selects TLS/load-config/manifest needs and their evidence. |
| BIN-12 — Large PE input and adversarial metadata budgets | INT-R016/INT-R018 | Keep; Investigate | Keep explicit parser/recovery budgets; measure actual input/graph/global memory before raising them. |
| REC-01 — Instruction decoding | INT-R003/INT-R009 | Keep; Qualify expansion | Keep pinned decoder and independent admission checks; recognition alone never supplies form qualification. |
| REC-02 — Entry discovery | INT-R012 | Keep; Decide expansion; Implement | Current exact eligible roots remain; new root evidence must be explicit and independently rejected when invalid. |
| REC-03 — Function recovery | INT-R012 | Keep; Implement; Qualify | Preserve bounded inferred leaves; implement only demanded new recovery shape with frame/effect closure. |
| REC-04 — Shared blocks across function views | INT-R001/INT-R012 | Accepted design; Decide mechanism; Implement; Qualify | D01 accepts source identity distinct from graph/proof contexts and native realizations. Shared-tail recovery remains absent; select the actual mechanism and qualify both call orders and incoming-state effects. |
| REC-05 — Overlapping instruction interpretations | INT-R001/INT-R012 | Keep; Qualify expansion | Continue conflicting-interpretation rejection; shared identical bytes do not authorize overlapping decodes. |
| REC-06 — Control-flow recovery | INT-R012 | Keep; Implement; Qualify | Demand actual missing edges; retain unknown remainder and fail-closed publication until closure exists. |
| REC-07 — Direct calls and direct tail transfers | INT-R001/INT-R012 | Keep; Qualify expansion | Admitted calls/tails remain; cross-unit or broader recursive-tail shapes require shared ABI/frame/effect evidence. |
| REC-08 — Indirect calls | INT-R012 | Keep; Decide expansion; Qualify | Only sound finite indirect target sets; observed traces do not prove excluded targets unreachable. |
| REC-09 — Indirect branches | INT-R012 | Keep; Decide expansion; Qualify | Keep bounded table policy; unresolved computed jumps remain unsupported pending a sound selected mechanism. |
| REC-10 — Jump tables | INT-R012 | Keep; Implement; Qualify | Extend only actual compiler table pattern; retain high-bit, bounds, duplicate-target and mutation negatives. |
| REC-11 — Function pointers and pointer identity | INT-R001/INT-R007/INT-R012 | Keep; Decide expansion | Guest pointer identity persists; cross-image/address-taken inventories need occurrence and target closure. |
| REC-12 — Guest callbacks | INT-R015/INT-R020 | Keep; Decide; Implement; Qualify | Existing same-chain callbacks remain; new retained/foreign-thread/cross-image bridge has separate lifecycle gates. |
| REC-13 — Unwind metadata interpretation | INT-R015 | Keep; Defer expansion | Metadata can support recovery; executing unwind or handlers needs a separate consumer contract. |
| REC-14 — Exception-related control flow | INT-R015 | Defer; Decide; Investigate; Implement; Qualify | SEH/unwind/continuation remains absent; select one consumer before defining execution and cleanup. |
| REC-15 — Recovery completeness and rejection | INT-R012 | Keep; Qualify | Require exact admitted root/import/code/data/callback closure; never promote partial readiness to executable success. |
| REC-16 — Persistent recovered-code identity and invalidation | INT-R001/INT-R016 | Accepted design; Defer implementation | The source/graph/proof/realization mapping is accepted; persistent graph/artifact reuse waits for a real consumer and complete reviewed compatibility/invalidation obligations. |
| CPU-01 — Architectural registers | INT-R013/INT-R015 | Keep; Decide expansion | Keep bounded GPR/origin model; materialize only state needed by a named FP/retry/exception consumer. |
| CPU-02 — Subregister behavior | INT-R009 | Keep; Qualify expansion | Current named subregister observations are bounded; add actual encoding/register neighbors per demanded form. |
| CPU-03 — Arithmetic flags and direction flag | INT-R009/INT-R013 | Keep; Qualify expansion | Preserve definedness and retained raw excluded bits; broader RFLAGS or new consumers need exact obligations. |
| CPU-04 — Integer operations | INT-R009 | Keep; Implement; Qualify | Use real workload forms; more samples or a mnemonic inventory cannot qualify all widths/operands. |
| CPU-05 — Floating-point operations and environment | INT-R003/INT-R013 | Defer; Decide; Investigate; Implement; Qualify | Select strict scalar FP environment/ABI/effects; result bits alone do not cover flags or rounding. |
| CPU-06 — SIMD and vector operations | INT-R003/INT-R013 | Defer; Decide; Investigate; Implement; Qualify | Choose only demanded vector state/feature/lane/memory profile and independent optimized observations. |
| CPU-07 — x87 | INT-R013 | Defer; Decide; Investigate | Keep x87 excluded unless actual runtime demand justifies precision/control/tag and exception work. |
| CPU-08 — Address calculation | INT-R009/INT-R014 | Keep; Qualify expansion | Separate numeric guest address calculation from MEM authority; wider forms remain separately admitted. |
| CPU-09 — Stack operations | INT-R014/INT-R015 | Keep; Decide; Implement; Qualify | Existing terminal stack forms remain; guard retry needs effect-phase/progress and stack ownership contract. |
| CPU-10 — Control transfer | INT-R001/INT-R012/INT-R015 | Keep; Qualify expansion | Current transfer closure remains; new indirect/exception/unit shapes need exact frame/result observations. |
| CPU-11 — String instructions | INT-R009/INT-R014 | Keep; Qualify expansion | Preserve exact REP STOSQ scope and zero-count/progress behavior; no general string or restart claim. |
| CPU-12 — Partial effects | INT-R005/INT-R014/INT-R015 | Keep; Decide expansion; Qualify | Terminal partial effects remain; retained observations grant no continuation authority. |
| CPU-13 — Fault behavior | INT-R005/INT-R015 | Keep; Decide expansion; Qualify | Keep terminal faults distinct from Windows exception delivery and arbitrary host-fault recovery. |
| CPU-14 — Atomic operations | INT-R004 | Keep; Defer expansion; Qualify | Bounded aligned atomic forms do not unlock general mixed-width/shared access or guest concurrency. |
| CPU-15 — Memory ordering | INT-R004 | Decide; Investigate; Defer implementation | No complete all-alias shared-memory mechanism selected; retain single-chain admission. |
| CPU-16 — Guest-visible CPU identification and feature queries | INT-R003/INT-R013 | Defer; Decide; Implement; Qualify | A probing consumer needs coherent guest queries, enabled state, instructions and provider requirements. |
| CPU-17 — Instruction-sequence correctness | INT-R009 | Keep; Qualify expansion | Named sequence projections remain separate from constituent full-form and whole-application claims. |
| CPU-18 — Architectural definedness versus LLVM poison/undef | INT-R009/INT-R013 | Keep; Qualify expansion | Retain explicit guest definedness and LLVM semantics review; verifier success is insufficient. |
| CPU-19 — Scalar memory extent and instruction access semantics | INT-R014 | Keep restriction; Implement; Qualify | Correct audit wording: accessible multirow scalar loads currently reject; positive crossing needs separate implementation/evidence. |
| CPU-20 — Privileged/system-call instructions and machine environment | INT-R020 | Defer; Decide | Kernel/privileged/syscall transitions remain excluded; any user-mode service adapter needs a versioned semantic boundary. |
| MEM-01 — Address-space identity and allocation/backing/view incarnation | INT-R004/INT-R008/INT-R014 | Keep; Qualify expansion | One MEM authority and incarnation IDs; new commit/retained/concurrent users must preserve identity and rollback. |
| MEM-02 — Reservation and address-space placement | INT-R014 | Keep; Implement; Qualify | Internal sparse reserve/release is not public Windows VM; guest adapters and commitment remain missing. |
| MEM-03 — Commitment and commitment accounting | INT-R014 | Keep architecture; Implement; Qualify | Transactional commit and zero-fill of reserved backing remain missing despite existing accounting. |
| MEM-04 — Decommitment and recommitment | INT-R014 | Keep architecture; Implement; Qualify | Implement after commit/borrow rules; recommit clearing and failure rollback need native/reference evidence. |
| MEM-05 — Page protection and memory query | INT-R014 | Keep; Implement; Qualify expansion | Current selected image protection/query scope; private allocation classes require state transitions first. |
| MEM-06 — Guard pages and stack-fault retry | INT-R014/INT-R015 | Decide; Implement; Qualify | Guard growth requires exact retry/effect policy and commitment, not a universal continuation framework. |
| MEM-07 — Native backing ownership and host-page independence | INT-R014/INT-R018 | Keep; Implement; Qualify expansion | Darwin backing and guest/host page independence remain; commitment/residency claims need actual path observations. |
| MEM-08 — Guest-to-host address translation and scalar access | INT-R014 | Keep restriction; Implement; Qualify | Preserve current single-row scalar requirement; crossing-load success is missing, distinct from refusal evidence. |
| MEM-09 — Aliasing and canonical byte state | INT-R004/INT-R014/INT-R021 | Keep; Qualify expansion | Canonical bytes and per-view authority remain; external physical alias truth and broader congruence are explicit limits. |
| MEM-10 — Shared memory and interprocess mappings | INT-R004 | Defer; Decide; Investigate; Implement; Qualify | Shared/interprocess mapping needs all-access participation, object lifetime and complete native evidence. |
| MEM-11 — Mapped files and file-backed views | INT-R008/INT-R014 | Defer; Decide; Investigate | File mappings need selected file/view/truncation/flush semantics; not a prerequisite for ordinary read/write. |
| MEM-12 — Stack geometry, stack growth and uninitialized-byte profile | INT-R014/INT-R015 | Keep bounded profile; Decide; Implement; Qualify | Fixed stack remains; growth/probes and native-depth policy are separate demanded expansions. |
| MEM-13 — Heap allocation and reuse | INT-R014/INT-R018/INT-R020 | Keep; Implement expansion; Investigate | Current heap budget/ownership remains; measure actual allocator demand before arena redesign or new API. |
| MEM-14 — Executable-content stability | INT-R021 | Keep; Qualify | Preserve executable stability and trusted-host limits; use exact G10 claim applicability, not a general mutation promise. |
| MEM-15 — Fault attribution and partial effects | INT-R005/INT-R014/INT-R015 | Keep; Decide expansion; Qualify | Terminal fault/effect facts are not restart snapshots; extend diagnostics only with producer-bound evidence. |
| MEM-16 — Concurrent memory access and Windows ordering | INT-R004 | Defer; Decide; Investigate; Qualify | All generated/runtime/provider routes, metadata and revocation must compose before sharing is enabled. |
| MEM-17 — Resource exhaustion and runtime memory scalability | INT-R005/INT-R018 | Keep; Investigate; Qualify expansion | Owner failure rules exist; application RSS/resource/retained-state bounds remain unmeasured. |
| EXEC-01 — Managed process creation and guest child processes | INT-R005/INT-R020 | Keep; Defer expansion | Preserve one-shot managed occurrence; guest child processes need a separate selected consumer contract. |
| EXEC-02 — Guest entry and entry-return result semantics | INT-R006 | Keep; Investigate; Decide expansion | Full-width selected-root result retained; raw PE-entry/process completion awaits actual lifecycle evidence. |
| EXEC-03 — Runtime initialization | INT-R007/INT-R020 | Keep; Decide; Implement; Qualify | Existing bounded initialization remains; provider/loader/TLS initialization needs exact selected closure. |
| EXEC-04 — Activation admission and invocation identity | INT-R005/INT-R009 | Keep; Qualify expansion | Activation identities and primary-chain restriction remain; exact integrated retirement claims are reconciled separately. |
| EXEC-05 — Calls, returns and native/guest stack correspondence | INT-R001/INT-R005/INT-R009/INT-R014 | Keep; Qualify expansion | Preserve native calls and return obligations; current integrated evidence cannot prove unbounded native depth. |
| EXEC-06 — Guest thread identity and per-thread architectural state | INT-R004/INT-R020 | Keep bounded identity; Defer expansion | Guest thread execution requires complete per-thread state/lifecycle and qualified shared access. |
| EXEC-07 — TLS and guest TEB/TIB | INT-R020 | Keep; Decide; Implement; Qualify | Dynamic primary TLS is distinct from static loader TLS, callbacks, fiber state and new guest threads. |
| EXEC-08 — Synchronization and waits | INT-R004/INT-R020 | Keep bounded profile; Decide expansion | Same-owner critical sections/Sleep remain; contention and new wait objects require lifecycle/progress contract. |
| EXEC-09 — Process termination and CRT cleanup | INT-R005/INT-R006/INT-R020 | Keep; Decide expansion; Qualify | Retain existing termination order; raw entry research, loader detach and future retained settlement are separate. |
| EXEC-10 — Fault propagation and primary-outcome retention | INT-R005 | Accepted design; Implement; Qualify | D05 accepts primary outcome separate from settlement, cleanup and integrity; implement and qualify compound failures with compatible public access. An ABI extension needs separate versioned acceptance. |
| EXEC-11 — Structured exception handling and exception delivery | INT-R015 | Defer; Decide; Investigate; Implement; Qualify | Filter-address exchange is not SEH; complete one consumer's state/dispatch/cleanup contract first. |
| EXEC-12 — Stack unwinding and nonlocal transfers | INT-R015 | Defer; Decide; Investigate; Implement; Qualify | Unwind/nonlocal transfer needs optimized-frame and abandoned-borrow mapping; native metadata alone is insufficient. |
| EXEC-13 — Callbacks and reentry | INT-R015/INT-R017 | Keep; Decide expansion; Qualify | Existing same-chain callbacks remain; each new bridge needs provenance, thread, lifetime and terminal boundaries. |
| EXEC-14 — Concurrent guest execution | INT-R004 | Defer; Decide; Investigate; Implement; Qualify | Concurrent guest execution stays rejected until complete shared discipline and thread lifecycle qualify. |
| EXEC-15 — Resource retirement and occurrence close | INT-R005/INT-R008 | Keep; Decide expansion; Qualify | Current owners retire in order; retained IO and cleanup-integrity policy cannot create a second terminal authority. |
| OS-01 — CRT startup and termination compatibility | INT-R006/INT-R007/INT-R020 | Keep; Implement; Qualify | Select one real CRT build's startup/allocator/stream/termination closure; no full runtime claim. |
| OS-02 — Runtime provider selection and composition | INT-R007 | Accepted design; Implement; Qualify | D07 accepts coherent state-domain selection and frozen composition. Implement the bounded binding/initialization/retirement path; current catalogue remains authoritative and package/Blueprint systems stay deferred. |
| OS-03 — Imported function and data binding | INT-R007/INT-R020 | Keep; Implement; Qualify expansion | Current native callable/CRT cells remain; guest-image callable/data exports need exact binding and identity. |
| OS-04 — Guest resource handles and native resources | INT-R008 | Accepted design; Decide expansion; Implement; Qualify | D08 accepts only first-file portions of typed resource/grant/native ownership and last-reference rules. Implement that slice; generic duplication and broader resource families retain their own contracts. |
| OS-05 — Dynamic modules and loader services | INT-R007/INT-R020 | Defer; Decide; Investigate | Dynamic loading/unloading is separate from frozen composition; TLS/DllMain/active-use gates remain. |
| OS-06 — Filesystem operations and path namespace | INT-R008 | Accepted design; Implement; Qualify | D08 accepts IO.2a FS-P1 read-only ordinary-file scope: sharing, cursor, staged bounded transfers, partial effects and settlement. Prove whole-call stability A for every operand or require B/reject; no general filesystem or async support. |
| OS-07 — Networking and Winsock | INT-R008/INT-R020 | Decide; Implement; Qualify | Select controlled loopback socket profile; DNS/TLS/async are separate demands, not inferred support. |
| OS-08 — Time and clocks | INT-R020 | Defer; Decide; Investigate; Implement; Qualify | Sleep is not a guest clock model; select units/epoch/wrap/monotonic policy with consumer. |
| OS-09 — Randomness and entropy services | INT-R020 | Defer; Decide; Implement; Qualify | Selected entropy API can use a native provider through checked buffers and exact error/effect policy. |
| OS-10 — Environment, command line and encoding | INT-R002/INT-R020 | Keep; Decide expansion; Qualify | Keep bounded startup encoding; guest-visible naming is semantic input; Unicode/mutation requires new evidence. |
| OS-11 — Console and standard streams | INT-R005/INT-R008/INT-R020 | Keep; Implement expansion; Qualify | Existing output/finishing remains; redirected input/console modes and partial effects need selected API closure. |
| OS-12 — Registry | INT-R020 | Defer; Decide; Investigate | Registry remains excluded until a bounded key/value/persistence consumer establishes its contract. |
| OS-13 — Process and thread APIs | INT-R004/INT-R020 | Keep bounded services; Defer expansion | Guest creation/suspend/context APIs need real execution/handle/lifecycle semantics, not stubs. |
| OS-14 — Asynchronous I/O and retained operations | INT-R005/INT-R008 | Defer; Decide; Implement; Qualify | Only first escaping obligation requires retained operations; preserve cancellation versus settlement and original bindings. |
| OS-15 — Timers and wait objects | INT-R004/INT-R017/INT-R020 | Defer; Decide; Implement; Qualify | Timers/waits depend on clock, wake/cancel/close and callback-cutoff contract of actual consumer. |
| OS-16 — Other guest OS services, COM and security/process environment | INT-R020 | Defer; Decide; Investigate | Inventory actual COM/RPC/device/environment needs; avoid broad compatibility implementation without a boundary. |
| OS-17 — Error, status and result conventions | INT-R005/INT-R008/INT-R020 | Keep; Decide expansion; Qualify | Per-family error/effect and LastError/errno rules remain; no generic native errno passthrough. |
| APP-01 — Windowing | INT-R017 | Defer; Decide; Implement; Qualify | First window provider needs guest/native object, event, callback and shutdown ownership. |
| APP-02 — Input | INT-R017 | Defer; Decide; Implement; Qualify | Input focus/order/replay belongs to selected event/window profile. |
| APP-03 — Graphics | INT-R017 | Defer; Decide; Implement; Qualify | Selected renderer/resource/submit boundary before general graphics layer; require independent image/state observations. |
| APP-04 — Audio | INT-R017 | Defer; Decide; Implement; Qualify | Audio buffer/sample/thread and retirement contract must precede actual callback/native integration. |
| APP-05 — Display management | INT-R017 | Defer; Decide; Implement; Qualify | Choose only demanded display/scaling/mode policy and explicit unsupported neighbors. |
| APP-06 — Application event processing | INT-R015/INT-R017 | Defer; Decide; Implement; Qualify | A real event loop needs affinity/reentry/pump/quit semantics; CRT callbacks are insufficient. |
| APP-07 — Graphics API translation/provider integration | INT-R017/INT-R020 | Defer; Decide; Investigate; Qualify | External graphics provider suitability includes ABI/lifetime/platform/deployment; no inherited support. |
| APP-08 — Media and resource loading | INT-R008/INT-R017/INT-R020 | Defer; Decide; Implement; Qualify | Select asset/resource/codec format and filesystem/provider lifetime; PE inspection is not media support. |
| APP-09 — Long-duration execution and bounded shutdown | INT-R005/INT-R018 | Keep bounded termination; Investigate; Qualify | After a runnable consumer, add late checkpoints, resource drift and repeated shutdown; timeouts alone are not correctness. |
| APP-10 — Multi-threaded application behavior | INT-R004/INT-R017 | Defer; Decide; Implement; Qualify | A real thread workload needs all-access discipline, thread/TLS/state and terminal lifecycle together. |
| BUILD-01 — LLVM IR generation | INT-R009/INT-R012/INT-R016 | Keep; Implement expansion; Qualify | Current monolithic IR remains valid route for A1; unit implementation is optional until needed. |
| BUILD-02 — Native target lowering | INT-R003/INT-R009 | Keep; Qualify expansion | Keep exact Darwin ARM64 target/ABI/deployment validation and current ordinary evidence scope. |
| BUILD-03 — Optimization correctness | INT-R009 | Keep; Qualify expansion | Independent baseline/optimized outcomes remain per claim; LLVM verification does not prove application semantics. |
| BUILD-04 — Compilation-unit decomposition | INT-R001/INT-R016 | Accepted design; Decide consumer; Implement; Qualify | D01 settles source/proof/native ownership. Serial exclusive-body units can precede shared recovery; select the bounded unit consumer and provide owned summaries/ABI/support plus real translated equivalence. |
| BUILD-05 — Native object generation | INT-R009/INT-R016 | Keep; Qualify expansion | Validate real native object/provenance; compilation is not execution qualification. |
| BUILD-06 — Native linking | INT-R003/INT-R009/INT-R016 | Keep; Implement expansion; Qualify | Selected archive/member/deployment checks remain; multi-unit assembly needs compatible manifests and effects. |
| BUILD-07 — Artifact and input publication identity | INT-R001/INT-R002 | Keep; Accepted design; Decide expansion | D01/D02 retain physical publication protection separately from semantic dependencies, including consumed guest naming. No cache or default-name behavior change is implemented; broader publication promises need a consumer. |
| BUILD-08 — Dependency tracking | INT-R001/INT-R002/INT-R016 | Accepted design; Implement | D01/D02 require owned complete positive/negative dependencies and consumed naming before reuse; current whole-request regeneration remains conservative. |
| BUILD-09 — Partial recompilation | INT-R016 | Defer; Decide; Implement; Qualify | Persistent partial recompilation waits for correct measured units and complete exact-snapshot products. |
| BUILD-10 — Artifact invalidation | INT-R001/INT-R002/INT-R019 | Accepted design; Defer implementation; Decide expansion | The source/proof/transformation and naming dependency distinctions are accepted. No cache exists; reject cross-snapshot reuse until a separately accepted complete compatibility relation qualifies. |
| BUILD-11 — Reproducible publication | INT-R016/INT-R020 | Keep; Decide expansion; Qualify | Atomic visibility remains bounded; durability, resume and distributable packages are separate consumer contracts. |
| BUILD-12 — Memory-budgeted compilation | INT-R016/INT-R018 | Investigate; Implement when justified | Measure whole pipeline and failure bounds before adding memory scheduler; unit size alone cannot bound it. |
| BUILD-13 — Large-binary scalability | INT-R012/INT-R016/INT-R018 | Investigate; Qualify | Historical synthetic compile frontier is not large-application execution/capacity evidence. |
| CPU-21 — Instruction-form obligation accounting | INT-R009 | Keep; Qualify expansion | Owner-derived named claims remain; no full ISA denominator or automatic constituent promotion. |
| CPU-22 — Independent reference execution and exact provenance | INT-R009/INT-R010 | Keep; Qualify expansion | Keep independent references/exact producer chain and required-stage availability; add oracle only for missing obligation. |
| CPU-23 — Deterministic and seeded campaign generation | INT-R009 | Keep bounded prototype; Qualify expansion | Seeded deterministic methodology is not a complete native campaign; require exact admitted scope and configurations. |
| CPU-24 — Failure reproduction and reduction | INT-R009 | Keep bounded prototype; Defer expansion | Use retained category-preserving reduction on actual failures; original failure and unavailable backend remain explicit. |
| CPU-25 — Observation contracts, historical replay and source invalidation | INT-R010/INT-R011 | Keep; Accepted investigation; Decide narrowing | D09/D10 retain immutable history, reviewed successors and existing evidence authorities. Precision investigation is accepted; any narrowing still needs separate complete-scope review and negative controls for semantic/build/observer dependencies. |
| CPU-26 — Qualification scalability and evidence retention | INT-R011 | Keep; Investigate | Measure fan-out, reviewer time, renewal cost and storage alongside evaluator performance before redesign. |
| INT-01 — Guest/native/build-host composition and future extensibility | INT-R003 | Accepted design; Implement current seam; Defer targets | D03 accepts authoritative image-admitted guest interpretation separate from native configuration. Implement and qualify the current seam; another host/guest and registries remain excluded. |
| INT-02 — Reproducible precompilation binary transformation | INT-R019/INT-R021 | Accepted design; Decide consumer; Defer; Implement; Qualify | D01/D02/D12 accept bounded content/transformation identity and provenance. A finite immutable precompile consumer still needs exact applicability, ordinary admission and independent effects; no general framework. |
| INT-03 — Application observation, checkpoints and failure diagnosis | INT-R009/INT-R018 | Implement; Qualify | Select first real frozen workload and independent outputs; later checkpoints detect actual late effects. |
| INT-04 — Application distribution and native dependency packaging | INT-R017/INT-R020 | Defer; Decide; Implement; Qualify | Exact deployable package/provider/resource profile when distribution is needed; Mach-O publication is not turnkey packaging. |
| INT-05 — Provider reuse suitability and supply identity | INT-R007/INT-R020 | Keep; Decide consumer; Qualify | Existing catalogue/archive identity remains; each external component needs exact supply, ABI/effect/lifetime closure. |
| INT-06 — Qualification closure and runner operation | INT-R009/INT-R010/INT-R011 | Keep; Qualify; Investigate cost | Respect current named evidence, source applicability and runner constraints; green ordinary CI is not every research gate. |

## Evidence and empirical work remain different inputs

No new native experiment is authorized by this handoff. Proposed experiments
must state the exact unresolved question, decision prerequisite, required
platform/toolchain/observer, complete input inventory, success/refusal criterion,
expected runner-time bound and what competing alternatives the result can
actually distinguish. The existing owner records should retain the observations;
a new central experiment store is unnecessary.

The first application inventory can produce an admission failure and still be
useful planning evidence. It must not become a qualified application claim. An
unqualified broad capability can remain deliberately excluded while an independent
bounded application path proceeds. Conversely, a genuine hard correctness
prerequisite cannot be removed because it is expensive or blocks a desired demo.

## Integration conditions before the final roadmap

These were the conditions at INT.2b. See the [integrated handoff](#handoff-from-integrated-main) for their disposition.

The [eleven-step controlled sequence](integration-readiness.md#controlled-integration-sequence)
is authoritative for integration status. Its first two steps—explicit D01–D12
approval and scoped canonical finalization—are complete. BUILD.0d validation and
authorized integration remain ahead of audit publication disposition and separate
#95/#96 merge authorization. Preserve the reviewed audit trees when those merges
are authorized, reconcile #97 against actual resulting main, recheck both tree
identities and owner consistency, complete applicable final-head publication,
then obtain separate authorization for #97. No merge or INT.3 start is authorized
by the architectural approval.

The final plan should carry bounded task scope, acceptance obligations and runner
cost as explicit fields and respect the maximum of two active tasks. It must not
invent immediate work for every deferred row, freeze delivery until all horizontal
tracks finish, or reinterpret a delivery preference as a hard dependency.

## INT.2a handoff verification

**Historical checkpoint at reviewed INT.2a; its pending-decision status is
superseded by the INT.2b acceptance record above.** The following records what
INT.2a preserved before explicit approval.

All **132 capability rows** retain exactly their reviewed IDs, dispositions,
conditional consumers and restrictions. No row is removed, reordered, silently
qualified or converted from a proposal to accepted architecture. The new evidence
preservation and exact-main CI addendum refine evidence availability only; they
do not erase implementation debt, targeted research, deliberate restrictions or
deferred capabilities. All twelve material decisions remain proposed pending
explicit acceptance, separately from already authorized constraints.

The six independent bounded slices and every attached condition remain:

1. Serial compilation units with exclusive-body admission can precede shared-block
   recovery; complete owned summaries, ABI/dependencies and equivalence remain.
2. Synchronous filesystem operations can precede general async I/O; FS-P1 sharing,
   operand lifetime, partial-effect and settlement obligations remain.
3. Frozen two-image composition can precede dynamic loading; explicit binding,
   domain coherence, one shared data instance, rollback and retirement remain.
4. A real compiled-C workload can precede general ISA coverage; its exact binary
   inventory and independent bounded qualification are mandatory.
5. Single-threaded applications can proceed with managed guest concurrency
   restricted; every admitted memory/lifetime/callback boundary still applies.
6. Selected graphical workloads can precede a general graphics layer; their
   concrete provider, affinity, resources, events and shutdown must qualify.

Upstream zlib `adler32_z` remains the recommended first candidate, conditional on
INT.3 selection and actual source/toolchain/binary inventory. It was not built.
No final roadmap, implementation task or additional native experiment is launched.
At the INT.2a cutoff, the nine-step sequence in baseline.md was the handoff
prerequisite. INT.2b now follows the eleven-step sequence linked above, including
BUILD.0d integration. Accepted handoff readiness is not completed integration.

## INT.2b acceptance-dependent capability updates

The eighteen capability rows listed here change only their decision disposition
or clarify its exact accepted scope. Their IDs/order, unresolved implementation,
qualification, empirical work and unsupported-profile conditions remain explicit.
All other capability rows retain their prior text. This is analytical handoff
metadata, not a qualification registry or support promotion.

| Accepted scope | Capability rows |
| --- | --- |
| D01–D03 identity and admitted interpretation | BIN-02, BIN-03, REC-04, REC-16, BUILD-04, BUILD-07, BUILD-08, BUILD-10, INT-01 |
| D01/D02/D12 bounded transformation identity | BIN-09, INT-02 |
| D05 primary outcome and cleanup/integrity | EXEC-10 |
| D07 coherent provider domains and frozen pair | BIN-05, BIN-10, OS-02 |
| D08 bounded synchronous first-file scope | OS-04, OS-06 |
| D09/D10 existing evidence authorities and precision investigation | CPU-25 |
