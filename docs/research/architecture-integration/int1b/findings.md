# Findings and proposed dispositions

**Pinned baseline:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`. The machine-readable companion is [findings.json](findings.json). These stable IDs belong to this audit snapshot; INT.2 owns reconciliation with INT.1a and any later decisions.

## Classification and severity

There are **20 findings: 0 Critical, 12 High, 7 Medium and 1 Low**. No Critical finding was manufactured. This does not prove the absence of undiscovered critical defects; the investigation was a bounded architectural/evidence audit, not exhaustive execution or formal verification.

High severity marks a major missing mechanism, prerequisite, material qualification gap or explicit conditional feasibility risk for the stated application class. A deferred capability can be important without being a defect in the admitted profile. Medium findings are bounded evidence, semantics or operational gaps. Low denotes reproducibility friction. Confidence applies to the stated observation/classification, not a promise that a proposed alternative will succeed.

Several constraints are deliberate and should remain: immutable executable content, unsupported instruction/profile rejection, checked memory bounds, independent source-bound observation contracts and incremental CPU-D9 gates. A missing broader feature is not a reason to weaken those boundaries.

## Register

| ID | Severity | Classification | Finding | Proposed owner |
|---|---|---|---|---|
| [INT-B-F001](#int-b-f001) | High | Demonstrated evidence-scope and applicability gap | Existing CPU qualification is a bounded claim system; historical support inventory and campaign success cannot establish current ISA coverage. | CPU qualification with CI and affected semantic owners |
| [INT-B-F002](#int-b-f002) | High | Demonstrated current restriction and known deferred production mechanism | Production recovery still requires a much narrower closed world than ordinary binary composition. | REC with RTP/CPU/EXEC/BUILD |
| [INT-B-F003](#int-b-f003) | High | Known deferred capabilities requiring additional consumer-specific research | FP/vector/state and exception semantics remain a design and implementation prerequisite for broad application classes. | CPU.2/CPU semantics with EXEC/RTP |
| [INT-B-F004](#int-b-f004) | High | Demonstrated bounded implementation gap, not a defect in the admitted fixture profile. | The ordinary-application memory profile is still blocked by stack and commitment mechanics. | MEM with CPU/EXEC |
| [INT-B-F005](#int-b-f005) | High | Known deferred capability with an incompletely qualified mechanism. | Concurrent guest execution cannot be unlocked by the aligned scalar experiment alone. | CONC with MEM/CPU/EXEC |
| [INT-B-F006](#int-b-f006) | High | Known deferred mechanisms requiring additional research and implementation. | SEH, unwinding and callback continuation need a complete consumer-specific execution architecture. | EXEC with CPU/REC/RTP |
| [INT-B-F007](#int-b-f007) | High | Demonstrated missing production capability with an established first reference fixture. | Provider composition and multi-image execution are still proposed despite completed reference work. | RTP with REC/MEM/EXEC |
| [INT-B-F008](#int-b-f008) | High | Demonstrated production gap; architectural acceptance remains pending. | File and socket architecture is researched but has no production consumer. | IO/FS then NET |
| [INT-B-F009](#int-b-f009) | High | Architecture completeness gap identified by source/catalogue search; optional for console-only profiles. | The application event/provider boundary is an underdeveloped fundamental mechanism. | RTP/EXEC/HOST with an application owner assigned during INT.2; no new active task is opened here. |
| [INT-B-F010](#int-b-f010) | High | Demonstrated implementation frontier and measured cost; commercial-scale projection unresolved. | Compilation remains monolithic and measured scaling does not establish large-application feasibility. | BUILD with REC/CPU/HOST |
| [INT-B-F011](#int-b-f011) | Medium | Demonstrated maintenance coupling; future cost projection explicitly uncertain | Whole-file observation scopes create material metadata and review churn despite faster accounting. | CPU qualification with BUILD/CI |
| [INT-B-F012](#int-b-f012) | Medium | Measured-source limits plus unmeasured scalability risk. | Runtime resource bounds and long-duration application correctness remain unmeasured at useful application scale. | MEM/EXEC/BUILD with application owner |
| [INT-B-F013](#int-b-f013) | Medium | Known deferred prerequisite, not a present misadvertisement defect | Guest feature-query support has no implemented coherent capability promise. | CPU.1 with ARCH/RTP |
| [INT-B-F014](#int-b-f014) | Medium | Unresolved semantic question; no Windows process-status mismatch has been demonstrated. | PE-entry completion and full-width selected-root results need a profile-specific status contract. | EXEC with CI/RTP |
| [INT-B-F015](#int-b-f015) | Medium | Demonstrated optional-profile implementation and qualification gap. | Proposed binary-transformation contracts have no production transformation or native equivalence pipeline. | PATCH with REC/MEM/BUILD |
| [INT-B-F016](#int-b-f016) | Low | Demonstrated operational friction with correct fail-closed behavior. | Historical producer restoration creates repeatable evidence-portability work in fresh clones. | CI/evidence owners |
| [INT-B-F017](#int-b-f017) | High | Demonstrated qualification/applicability gap; no current production semantic failure inferred. | Current integrated terminal-execution acceptance remains open; historical replay is now conservatively invalidated. | EXEC with CPU/CI |
| [INT-B-F018](#int-b-f018) | Medium | Known architectural diagnostic boundary, not a reproduced ordinary successful-path defect. | Cleanup-error reporting can discard the primary guest outcome. | EXEC/HOST |
| [INT-B-F019](#int-b-f019) | Medium | Missing prerequisites identified by inventory, not blanket obligations for every application. | Time, input/environment and selected OS services require workload-driven discovery beyond the current catalogue. | RTP/IO/HOST with application owner |
| [INT-B-F020](#int-b-f020) | High | Conditional strategic risk, not a present admission defect or a demonstrated requirement of an inspected application. | Immutable executable admission is a deliberate compatibility boundary that some future applications may invalidate. | Architecture maintainer with MEM/REC/EXEC/CPU/RTP |

## Detailed findings

### INT-B-F001

**Existing CPU qualification is a bounded claim system; historical support inventory and campaign success cannot establish current ISA coverage.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated evidence-scope and applicability gap |
| Affected tracks | CPU; MEM; EXEC; CI |
| Capability category | Qualification completeness |
| Applicable profile | Current production subset and future instruction expansion |
| Application relevance | Foundational |
| Architectural impact | Applicable execution evidence and reviewed full semantic obligations for the wider admitted form space; no complete encoding/context denominator. |
| Implementation impact | Calling the project broadly instruction-qualified from counts, merge state, Linux campaigns or fresh digests would overstate evidence.; This is not a finding that current hosted bounded claims fail: structural mode does not consume execution. |
| Qualification impact | Actual named claim acceptance with fresh independent v3 and ordinary/managed receipts; missing evidence remains explicit; native claims cannot be replaced by supplemental Linux counts. |
| Resolution dependency | Exact current observation contracts; Required tested-native producer/reference environments; Application-demanded semantic scope |
| Estimated complexity | Medium for current bounded evidence closure; unknown for entire ISA |

**Existing claims.** CPU-D9 is incremental and explicitly retains preexisting debt; CPU.3f.1 contributes no qualified cells and reports outstanding native/hosted work

**Observed state.** Baseline JSON: 26 claims, 139 obligations, 207 retained contracts, 18 active; six claims are instruction forms; All 18 active contracts are source-applicable in the current structural check. CPU.3a support inventory fails current applicability in 11 scoped files; Four CPU.3f.1 raw reports show zero macOS comparisons; their historical source set differs from baseline in 10 dependencies

**Missing capability or evidence.** Applicable execution evidence and reviewed full semantic obligations for the wider admitted form space; no complete encoding/context denominator

**Consequences.** Calling the project broadly instruction-qualified from counts, merge state, Linux campaigns or fresh digests would overstate evidence; This is not a finding that current hosted bounded claims fail: structural mode does not consume execution

**Recommended next action.** Publish per-profile admission/claim/evidence distinctions; use fresh existing CI owner receipts to close selected claims, and refresh only the relevant source inventory when implementation changes

**Proposed owner.** CPU qualification with CI and affected semantic owners

**Prerequisites.** Exact current observation contracts; Required tested-native producer/reference environments; Application-demanded semantic scope

**Required validation.** Actual named claim acceptance with fresh independent v3 and ordinary/managed receipts; missing evidence remains explicit; native claims cannot be replaced by supplemental Linux counts

**Supporting references.** [docs/instruction-qualification.md](../../../instruction-qualification.md); [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json); [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json); [docs/research/guest-instruction-qualification/inventory.py](../../guest-instruction-qualification/inventory.py); [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz); [.github/workflows/ci.yml#L1119](../../../../.github/workflows/ci.yml#L1119).

### INT-B-F002

**Production recovery still requires a much narrower closed world than ordinary binary composition.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated current restriction and known deferred production mechanism |
| Affected tracks | REC; RTP; CPU; EXEC; BUILD |
| Capability category | Code recovery and binary composition |
| Applicable profile | Current single-image production profile; selected ordinary/complex application expansion |
| Application relevance | Required for ordinary applications |
| Architectural impact | Production shared-block entry-state integration, cross-image binding/root closure and selected general indirect-dispatch policy. |
| Implementation impact | More CPU opcodes alone cannot make applications with these shapes executable.; Requiring static completeness for all arbitrary future binaries without a bounded supported-profile policy would be an unestablished feasibility assumption. |
| Qualification impact | Retained real compiler-emitted specimen plus current production translation/execution, both call orders, outside-target negative controls, baseline/O2 and correct reference output. |
| Resolution dependency | Stable source/image identity; Chosen application root/import inventory; Incoming-state and continuation contract |
| Estimated complexity | High for general capability; medium for a single shared-tail or two-image slice |

**Existing claims.** REC.1a accepts the shared-instruction direction but explicitly changes no production recovery; RTP multi-image guest binding is proposed; current instruction/entry proofs remain authoritative

**Observed state.** validateEntry rejects DLLs. Top-level entries require eligible unwind ranges; inferred leaves are bounded; arbitrary indirect targets fail; LeafRecovery rejects identical shared RET ownership across inferred functions. The REC pilot accepts external candidate evidence but retains unknown remainder and emits no LLVM

**Missing capability or evidence.** Production shared-block entry-state integration, cross-image binding/root closure and selected general indirect-dispatch policy

**Consequences.** More CPU opcodes alone cannot make applications with these shapes executable; Requiring static completeness for all arbitrary future binaries without a bounded supported-profile policy would be an unestablished feasibility assumption

**Recommended next action.** Use the first source-available application to choose a closed-world REC slice, such as shared identical tails with entry/return proofs. Coordinate two-image binding through INT-B-F007; record unsupported indirect remainder rather than inferring completeness from traces

**Proposed owner.** REC with RTP/CPU/EXEC/BUILD

**Prerequisites.** Stable source/image identity; Chosen application root/import inventory; Incoming-state and continuation contract

**Required validation.** Retained real compiler-emitted specimen plus current production translation/execution, both call orders, outside-target negative controls, baseline/O2 and correct reference output

**Supporting references.** [compiler/src/lift/recovery.cpp#L1430](../../../../compiler/src/lift/recovery.cpp#L1430); [compiler/src/lift/leaf_recovery.cpp#L246](../../../../compiler/src/lift/leaf_recovery.cpp#L246); [compiler/src/lift/cfg.h#L115](../../../../compiler/src/lift/cfg.h#L115); [docs/research/block-recovery/rec1a.md](../../block-recovery/rec1a.md); [docs/runtime-provider-architecture.md#binding-and-dependency-resolution](../../../runtime-provider-architecture.md#binding-and-dependency-resolution).

### INT-B-F003

**FP/vector/state and exception semantics remain a design and implementation prerequisite for broad application classes.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Known deferred capabilities requiring additional consumer-specific research |
| Affected tracks | CPU; EXEC; RTP; MEM |
| Capability category | CPU semantics and ABI |
| Applicable profile | Future expansion of Windows x64 application profile |
| Application relevance | Required for selected application classes |
| Architectural impact | A selected FP/vector feature/state/ABI/effect contract; precise exception/unwind state and control-transfer contract when required. |
| Implementation impact | An imported provider with matching name/return values can still violate observable FP effects.; Adding individual vector/FP operations without state/feature/memory-fault rules risks incoherent future compatibility. |
| Qualification impact | Rounding, flags/status, NaNs/signed zero, lane/preservation/memory fault effects, strict baseline/O2 native target comparisons and independent reference. |
| Resolution dependency | Reachable workload requirements; Pinned ISA/LLVM semantics; Feature policy; Selected native or translated provider ownership |
| Estimated complexity | High for full profile; bounded research for chosen slice |

**Existing claims.** CPU.0 explicitly excludes general x87/XMM/YMM/FP control state and proposes CPU.2/CPU.4 consumers; Current service signatures reject broad float/vector/aggregate/unwind conventions

**Observed state.** Production execution layout contains GPRs/origins/six flags/DF, not a complete architectural FP/vector or continuation state; Lowering is bounded integer/scalar; no general FP/SIMD/x87 implementation. Retained musl fmax comparison documents same result bits with different exception flags

**Missing capability or evidence.** A selected FP/vector feature/state/ABI/effect contract; precise exception/unwind state and control-transfer contract when required

**Consequences.** An imported provider with matching name/return values can still violate observable FP effects; Adding individual vector/FP operations without state/feature/memory-fault rules risks incoherent future compatibility

**Recommended next action.** Select the next real workload before designing all states; investigate minimal scalar FP or vector slice with effect-aware references. Leave x87/SEH excluded unless that workload requires them

**Proposed owner.** CPU.2/CPU semantics with EXEC/RTP

**Prerequisites.** Reachable workload requirements; Pinned ISA/LLVM semantics; Feature policy; Selected native or translated provider ownership

**Required validation.** Rounding, flags/status, NaNs/signed zero, lane/preservation/memory fault effects, strict baseline/O2 native target comparisons and independent reference

**Supporting references.** [compiler/src/lift/execution_context.h](../../../../compiler/src/lift/execution_context.h); [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [docs/research/guest-cpu-architecture.md#L164](../../guest-cpu-architecture.md#L164); [docs/research/runtime-leaf-qualification/fp-findings.md](../../runtime-leaf-qualification/fp-findings.md).

### INT-B-F004

**The ordinary-application memory profile is still blocked by stack and commitment mechanics.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated bounded implementation gap, not a defect in the admitted fixture profile. |
| Affected tracks | MEM; EXEC; CPU; BUILD |
| Capability category | MEM |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for ordinary applications |
| Architectural impact | A guest-visible reservation/commit/decommit lifecycle and growable/probed stacks remain missing; bounded image, stack and CRT heap memory already exists. |
| Implementation impact | Ordinary compiled-C workloads can fail before meaningful runtime/API testing; successful huge sparse reservation says nothing about accessible application memory. |
| Qualification impact | Native Windows probe plus translated ARM64 baseline/O2/sanitizer evidence; deep stack and allocation-failure negatives. |
| Resolution dependency | Reviewed commitment and bounded retry contracts |
| Estimated complexity | Medium to high; changes depend on already defined memory contracts. |

**Existing claims.** Memory ownership migration and native sparse reservations are implemented; long-term Windows virtual memory and dynamic stacks are planned

**Observed state.** Fixed 4 KiB guest stack; no reserved-page commit/decommit; no VirtualAlloc/VirtualFree; private CRT heap has a 64 MiB budget including a 256-byte accounting charge per allocation. BUILD records deep guest-stack failures

**Missing capability or evidence.** A guest-visible reservation/commit/decommit lifecycle and growable/probed stacks remain missing; bounded image, stack and CRT heap memory already exists

**Consequences.** Ordinary compiled-C workloads can fail before meaningful runtime/API testing; successful huge sparse reservation says nothing about accessible application memory

**Recommended next action.** Choose the smallest commitment/stack-growth consumer from the existing MEM roadmap, preserve current rejection and explicit bounds, and qualify it against the selected ordinary C workload

**Proposed owner.** MEM with CPU/EXEC

**Prerequisites.** Reviewed commitment and bounded retry contracts

**Required validation.** Native Windows probe plus translated ARM64 baseline/O2/sanitizer evidence; deep stack and allocation-failure negatives

**Supporting references.** [runtime/include/forge/process.h#L25](../../../../runtime/include/forge/process.h#L25); [runtime/src/compat/crt/process_heap.cpp#L11](../../../../runtime/src/compat/crt/process_heap.cpp#L11); [docs/guest-memory-architecture.md#L1967](../../../guest-memory-architecture.md#L1967); [docs/guest-memory-architecture.md#L2135](../../../guest-memory-architecture.md#L2135); [docs/research/compilation-backend-lifetimes/followup-validation.md](../../compilation-backend-lifetimes/followup-validation.md).

### INT-B-F005

**Concurrent guest execution cannot be unlocked by the aligned scalar experiment alone.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Known deferred capability with an incompletely qualified mechanism. |
| Affected tracks | CONC; MEM; CPU; EXEC |
| Capability category | CONC |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for complex applications |
| Architectural impact | Native same-width qualification, mixed-width/unaligned/alias/helper/metadata integration and revocation rules remain missing. |
| Implementation impact | Enabling guest threads prematurely risks LLVM race semantics, ordering divergence and stale memory authority even if scalar litmus tests pass. |
| Qualification impact | Native ARM64 observations plus independent x64 references; mixed routes, revocation, shared metadata and long-loop progress. |
| Resolution dependency | Native runner; explicit population and thread-state contracts |
| Estimated complexity | High; architectural cross-cutting work. |

**Existing claims.** CONC recommends a coherent event-preserving shared-access representation, conditional on qualification

**Observed state.** All 21 experiment sources match baseline;153 artifact hashes and 96 raw atomicity traces verified; actual native execution is Linux, not Darwin. Production ordinary loads/stores and memcpy helpers remain unchanged

**Missing capability or evidence.** Native same-width qualification, mixed-width/unaligned/alias/helper/metadata integration and revocation rules remain missing

**Consequences.** Enabling guest threads prematurely risks LLVM race semantics, ordering divergence and stale memory authority even if scalar litmus tests pass

**Recommended next action.** Complete the narrow native CONC capture, retain admission restriction, then qualify each actual shared population and mutation owner

**Proposed owner.** CONC with MEM/CPU/EXEC

**Prerequisites.** Native runner; explicit population and thread-state contracts

**Required validation.** Native ARM64 observations plus independent x64 references; mixed routes, revocation, shared metadata and long-loop progress

**Supporting references.** [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp); [docs/research/shared-scalar-memory/evidence/summary-v2.json](../../shared-scalar-memory/evidence/summary-v2.json); [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md).

### INT-B-F006

**SEH, unwinding and callback continuation need a complete consumer-specific execution architecture.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Known deferred mechanisms requiring additional research and implementation. |
| Affected tracks | EXEC; CPU; REC; RTP |
| Capability category | EXEC |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for selected application classes |
| Architectural impact | Mechanism mapping optimized guest/native frames, state, abandoned borrows, guest cleanup and continuation authority. |
| Implementation impact | Exception-using C++ programs, many runtimes and GUI/provider callbacks cannot be supported merely by expanding opcode or import counts. |
| Qualification impact | Independent Windows handler order/state/effects and native ARM64 optimized execution; negative cleanup and fault-domain controls. |
| Resolution dependency | A concrete exception/continuation workload |
| Estimated complexity | High. |

**Existing claims.** EXEC separates reconstruction, dispatch and cleanup and explicitly does not claim resumability

**Observed state.** Metadata can be parsed and a top-level filter VA stored, but reachable handlers reject executable publication; no exception dispatch, unwind bridge or general restart state exists

**Missing capability or evidence.** Mechanism mapping optimized guest/native frames, state, abandoned borrows, guest cleanup and continuation authority

**Consequences.** Exception-using C++ programs, many runtimes and GUI/provider callbacks cannot be supported merely by expanding opcode or import counts

**Recommended next action.** Research one minimal Windows SEH/unwind consumer end to end before general exception APIs; keep non-exception profiles useful meanwhile

**Proposed owner.** EXEC with CPU/REC/RTP

**Prerequisites.** A concrete exception/continuation workload

**Required validation.** Independent Windows handler order/state/effects and native ARM64 optimized execution; negative cleanup and fault-domain controls

**Supporting references.** [docs/research/guest-execution-state-research.md#L205](../../guest-execution-state-research.md#L205); [compiler/src/lift/executable.cpp#L302](../../../../compiler/src/lift/executable.cpp#L302); [runtime/src/compat/win32/services.cpp#L58](../../../../runtime/src/compat/win32/services.cpp#L58); [runtime/include/forge/process.h#L48](../../../../runtime/include/forge/process.h#L48).

### INT-B-F007

**Provider composition and multi-image execution are still proposed despite completed reference work.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated missing production capability with an established first reference fixture. |
| Affected tracks | RTP; REC; MEM; EXEC |
| Capability category | RTP |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for ordinary applications |
| Architectural impact | First immutable resolved two-image artifact, callable/data binding and occurrence initialization/retirement. |
| Implementation impact | Large CRT/DLL reuse cannot be credited as application readiness; loader TLS/DllMain/dynamic lookup exceed even the first proposed slice. |
| Qualification impact | Translated ARM64 provider-pair matches independent Windows observations, rebasing/data identity/decoys and failed publication. |
| Resolution dependency | Accepted first composition contract; existing reference fixture |
| Estimated complexity | Medium to high. |

**Existing claims.** Provider architecture defines state and binding contracts; provider-pair reference qualification is complete for its bounded profile

**Observed state.** Production binds43 native function services/four CRT data cells; provider-pair still rejects its cross-image call; DLL lifting rejects; dynamic loader absent

**Missing capability or evidence.** First immutable resolved two-image artifact, callable/data binding and occurrence initialization/retirement

**Consequences.** Large CRT/DLL reuse cannot be credited as application readiness; loader TLS/DllMain/dynamic lookup exceed even the first proposed slice

**Recommended next action.** Implement existing provider-pair as the smallest real composition; defer provider package/Blueprint generalization until demanded

**Proposed owner.** RTP with REC/MEM/EXEC

**Prerequisites.** Accepted first composition contract; existing reference fixture

**Required validation.** Translated ARM64 provider-pair matches independent Windows observations, rebasing/data identity/decoys and failed publication

**Supporting references.** [docs/runtime-provider-architecture.md#L41](../../../runtime-provider-architecture.md#L41); [docs/runtime-provider-architecture.md#L93](../../../runtime-provider-architecture.md#L93); [docs/research/multi-image-reference-qualification.md#L3](../../multi-image-reference-qualification.md#L3); [runtime/include/forge/service_signature.h#L538](../../../../runtime/include/forge/service_signature.h#L538).

### INT-B-F008

**File and socket architecture is researched but has no production consumer.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated production gap; architectural acceptance remains pending. |
| Affected tracks | IO; FS; NET; MEM; EXEC |
| Capability category | IO |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for ordinary applications |
| Architectural impact | Accepted bounded filesystem policy, typed resource implementation and original-binding memory behavior for one real call chain. |
| Implementation impact | Filesystem-dependent utilities and networked applications remain unavailable; additional abstract models alone do not move that boundary. |
| Qualification impact | Windows reference vs actual translated native file effects, error precedence, partial transfer, alias/output order and cleanup. |
| Resolution dependency | IO.2a decision acceptance; MEM deferred-output contract |
| Estimated complexity | Medium per bounded slice. |

**Existing claims.** IO.2a recommends typed resources, scoped synchronous operations, first ordinary file then nonblocking TCP

**Observed state.** Historical resource/operation validators pass their full retained inventories after exact history restoration; current runtime exposes standard outputs but no general file open/read/seek or Winsock service

**Missing capability or evidence.** Accepted bounded filesystem policy, typed resource implementation and original-binding memory behavior for one real call chain

**Consequences.** Filesystem-dependent utilities and networked applications remain unavailable; additional abstract models alone do not move that boundary

**Recommended next action.** After acceptance, implement the minimal owned-file and translated consumer; avoid making a general async engine prerequisite

**Proposed owner.** IO/FS then NET

**Prerequisites.** IO.2a decision acceptance; MEM deferred-output contract

**Required validation.** Windows reference vs actual translated native file effects, error precedence, partial transfer, alias/output order and cleanup

**Supporting references.** [docs/guest-io-architecture.md#L5](../../../guest-io-architecture.md#L5); [docs/guest-io-architecture.md#L18](../../../guest-io-architecture.md#L18); [runtime/include/forge/service_signature.h#L538](../../../../runtime/include/forge/service_signature.h#L538); [docs/research/guest-io-qualification/captures.json](../../guest-io-qualification/captures.json).

### INT-B-F009

**The application event/provider boundary is an underdeveloped fundamental mechanism.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Architecture completeness gap identified by source/catalogue search; optional for console-only profiles. |
| Affected tracks | RTP; EXEC; HOST; IO |
| Capability category | RTP |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for selected application classes |
| Architectural impact | Selected native event-loop/guest-callback thread policy, resource lifetime, pointer/handle translation and provider ABI boundary. |
| Implementation impact | A graphics translation library alone cannot make small GUI apps or games runnable; callback and event lifecycle work is a prerequisite. |
| Qualification impact | Deterministic input/event trace, render/readback or audio observation, callback identity/reentry, shutdown and resource-retirement negatives. |
| Resolution dependency | Chosen application/API/provider and licensing/platform constraints |
| Estimated complexity | High for broad scope; bounded pilot may be medium. |

**Existing claims.** Existing provider/callback/retained-operation contracts preserve ownership but enable no application event subsystem

**Observed state.** No window/input/graphics/audio/event-loop implementation; synchronous same-image CRT callbacks do not cover foreign native threads, guest window procedures or audio timing

**Missing capability or evidence.** Selected native event-loop/guest-callback thread policy, resource lifetime, pointer/handle translation and provider ABI boundary

**Consequences.** A graphics translation library alone cannot make small GUI apps or games runnable; callback and event lifecycle work is a prerequisite

**Recommended next action.** Choose one tiny graphics/window workload and provider; investigate that concrete bridge together with input and shutdown, without building a broad UI framework

**Proposed owner.** RTP/EXEC/HOST with an application owner assigned during INT.2; no new active task is opened here

**Prerequisites.** Chosen application/API/provider and licensing/platform constraints

**Required validation.** Deterministic input/event trace, render/readback or audio observation, callback identity/reentry, shutdown and resource-retirement negatives

**Supporting references.** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [docs/research/guest-execution-state-research.md#L274](../../guest-execution-state-research.md#L274); [docs/guest-io-architecture.md#L360](../../../guest-io-architecture.md#L360); [docs/runtime-provider-architecture.md#L532](../../../runtime-provider-architecture.md#L532).

### INT-B-F010

**Compilation remains monolithic and measured scaling does not establish large-application feasibility.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated implementation frontier and measured cost; commercial-scale projection unresolved. |
| Affected tracks | BUILD; REC; CPU; HOST |
| Capability category | Compilation scalability |
| Applicable profile | Current Windows x64 → macOS ARM64 implementation and larger selected immutable binaries |
| Application relevance | Required for complex applications |
| Architectural impact | Global semantic convergence and cross-unit dependencies constrain decomposition. |
| Implementation impact | Current monolithic code generation limits independent budgeting/rebuild. |
| Qualification impact | Synthetic compilation and object equivalence do not certify application semantics or capacity. |
| Resolution dependency | Selected workload and observable behavior; Owned summary and shared-state/ABI contract; Reproducible tools and dependency identity |
| Estimated complexity | High for complete scalable pipeline; medium for a bounded owned-summary/unit experiment. |

**Existing claims.** BUILD.1 proposes owned summaries, an artifact-wide ABI, unit planning and dependency-safe publication. BUILD.1a corrects LLVM owner lifetime before backend work

**Observed state.** emitGroup still constructs one LLVM module for the recovered group; no production partition planner, partial recompilation cache or memory-budget scheduler exists; Historical BUILD.0 reaches 99,995 synthetic connected instructions at O0 with a 1,189.7 MiB sampled aggregate RSS estimate; connected O2 cases near 10k hit the experimental cutoff; All 60 Linux BUILD.1a retained cells replayed; native follow-up compiled 40 cells but deep guest-stack execution failures keep full completion failed

**Missing capability or evidence.** Owned semantic summaries and global-analysis attribution; a correct shared ABI/support boundary and measured unit planner; exact invalidation only when reuse is introduced

**Consequences.** Lifetime cleanup cannot be represented as bounded total memory or ordinary-application execution readiness. Parallel backends may increase peak memory before the global frontend is bounded

**Recommended next action.** Keep the ownership correction; measure the selected real workload and implement the smallest semantics-preserving unit boundary. Defer ThinLTO, persistent caches and broad parallelism until their bottleneck is measured

**Proposed owner.** BUILD with REC/CPU/HOST

**Prerequisites.** Selected workload and observable behavior; Owned summary and shared-state/ABI contract; Reproducible tools and dependency identity

**Required validation.** One-unit/two-unit native ARM64 equivalence for calls/tails/aliases/faults; Clean-versus-reused output and stale-dependency negatives if caching is added; Separate frontend/backend and native execution resource measurements

**Supporting references.** [compiler/src/lift/lift.cpp#L1148](../../../../compiler/src/lift/lift.cpp#L1148); [cli/src/commands/lift_execution.cpp](../../../../cli/src/commands/lift_execution.cpp); [compiler/src/output/executable.h](../../../../compiler/src/output/executable.h); [docs/research/compilation-scalability.md#largest-successful-connected-workloads](../../compilation-scalability.md#largest-successful-connected-workloads); [docs/research/compilation-unit-architecture.md](../../compilation-unit-architecture.md); [docs/research/compilation-backend-lifetimes/followup-validation.md#completed-bounded-native-run--failed-deep-execution-applicability](../../compilation-backend-lifetimes/followup-validation.md#completed-bounded-native-run--failed-deep-execution-applicability).

### INT-B-F011

**Whole-file observation scopes create material metadata and review churn despite faster accounting.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | High |
| Nature | Demonstrated maintenance coupling; future cost projection explicitly uncertain |
| Affected tracks | CPU; CI; BUILD; EXEC; MEM |
| Capability category | Qualification sustainability |
| Applicable profile | Current qualification infrastructure and larger inventories |
| Application relevance | Foundational |
| Architectural impact | Measured reviewer/contract-recapture cost and a reviewed consumer dependency boundary that avoids unrelated invalidation without hiding a real observer/build dependency. |
| Implementation impact | Broader concurrency across tracks can amplify manual transitions and obscure meaningful semantic review.; Fast evaluator timing does not demonstrate sustainable metadata or runner demand at larger scope. |
| Qualification impact | Relevant edits still invalidate; proven unrelated edits do not; all historical contracts replay; no change to semantic coverage or native obligations. |
| Resolution dependency | Per-owner dependency analysis; Historical preservation; Same source-change controls and mandatory observations |
| Estimated complexity | Medium focused investigation; avoid general framework without data |

**Existing claims.** CPU.3f uses invocation-local source snapshots and batch historical reads; scopes remain deliberately conservative

**Observed state.** Associations: 1, 549, 183 bytes; baseline: 944, 066 bytes.207 contracts repeat6, 685 source-digest entries over 68 unique source paths; All 18 active contracts pin whole root/tests CMake and other shared files; scope size30–39 files. Baseline has 468 claim changes and 354 observation transitions; Final memg10ci transition reasons include exclusive scheduling of a summary test alongside actual observer changes; all ordinary observers receive successors; The EXEC.2b.2 historical replay also rejects a whole generate.py change that textually adds unrelated executable-stability fixtures; this is correct conservative invalidation, not a semantic failure

**Missing capability or evidence.** Measured reviewer/contract-recapture cost and a reviewed consumer dependency boundary that avoids unrelated invalidation without hiding a real observer/build dependency

**Consequences.** Broader concurrency across tracks can amplify manual transitions and obscure meaningful semantic review; Fast evaluator timing does not demonstrate sustainable metadata or runner demand at larger scope

**Recommended next action.** Measure transition frequency, review effort and unnecessary recapture on several real changes; consider narrower stable owner recipes only with dependency-preservation controls. Do not simply remove hashes or add cached success

**Proposed owner.** CPU qualification with BUILD/CI

**Prerequisites.** Per-owner dependency analysis; Historical preservation; Same source-change controls and mandatory observations

**Required validation.** Relevant edits still invalidate; proven unrelated edits do not; all historical contracts replay; no change to semantic coverage or native obligations

**Supporting references.** [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json); [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json); [tests/differential/qualification_observations.py#L30](../../../../tests/differential/qualification_observations.py#L30); [tests/integration/memory_events.py#L65](../../../../tests/integration/memory_events.py#L65); [docs/research/cpu3f-scalability/accounting/README.md](../../cpu3f-scalability/accounting/README.md); [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md).

### INT-B-F012

**Runtime resource bounds and long-duration application correctness remain unmeasured at useful application scale.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | High |
| Nature | Measured-source limits plus unmeasured scalability risk. |
| Affected tracks | MEM; EXEC; BUILD; IO |
| Capability category | MEM |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for complex applications |
| Architectural impact | Actual host RSS/metadata/fragmentation, transition cost, resource-count and sustained cleanup measurements. |
| Implementation impact | Commit/extent counters cannot predict host memory exhaustion; one-shot fixtures do not establish hours-long stability or cancellation of blocked operations. |
| Qualification impact | Time/RSS/resource counts with independent correct output, controlled failure injection and cleanup to baseline. |
| Resolution dependency | A runnable selected workload and precise correctness observations |
| Estimated complexity | Medium instrumentation; workload dependent. |

**Existing claims.** Current resources have explicit local bounds and memory accounting; long-term architecture targets larger applications

**Observed state.** 64 MiB CRT heap budget, 256-byte allocation charge, 4096 critical-section objects, 1088 dynamic TLS indices and 16 GiB commit ceiling; no production long-duration or real large-resource workload measured

**Missing capability or evidence.** Actual host RSS/metadata/fragmentation, transition cost, resource-count and sustained cleanup measurements; Application checkpoint/input/save/restart observations with late failure controls and repeated resource cleanup

**Consequences.** Commit/extent counters cannot predict host memory exhaustion; one-shot fixtures do not establish hours-long stability or cancellation of blocked operations

**Recommended next action.** Measure the next real application at increasing input sizes/durations before choosing arenas, caches or global runtime frameworks

**Proposed owner.** MEM/EXEC/BUILD with application owner

**Prerequisites.** A runnable selected workload and precise correctness observations

**Required validation.** Time/RSS/resource counts with independent correct output, controlled failure injection and cleanup to baseline

**Supporting references.** [runtime/src/compat/crt/process_heap.cpp#L11](../../../../runtime/src/compat/crt/process_heap.cpp#L11); [runtime/src/compat/process_state.h#L21](../../../../runtime/src/compat/process_state.h#L21); [runtime/src/compat/process_state.h#L44](../../../../runtime/src/compat/process_state.h#L44); [runtime/src/compat/process_state.h#L51](../../../../runtime/src/compat/process_state.h#L51); [docs/guest-memory-architecture.md#L2030](../../../guest-memory-architecture.md#L2030); [docs/research/daisy-comparative-investigation.md](../../daisy-comparative-investigation.md).

### INT-B-F013

**Guest feature-query support has no implemented coherent capability promise.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | High |
| Nature | Known deferred prerequisite, not a present misadvertisement defect |
| Affected tracks | CPU; ARCH; RTP |
| Capability category | CPU feature advertisement |
| Applicable profile | Expansion to runtime libraries that probe CPUID/XGETBV or OS processor facilities |
| Application relevance | Required for selected application classes |
| Architectural impact | A profile that agrees across CPUID, OS feature queries, state enablement, supported instructions and every guest module. |
| Implementation impact | A library may reject startup or dispatch into an unsupported path even when its basic arithmetic is supported. |
| Qualification impact | Independent Windows query behavior, consistency across query APIs and positive/negative dispatch branches; no host capability passthrough. |
| Resolution dependency | Actual probing consumer; Admitted instruction/state semantics; Profile-compatible module composition |
| Estimated complexity | Medium bounded profile investigation; high broad compatibility |

**Existing claims.** CPU.0 separates recognition, admission, qualification and guest-visible capability; CPU.1 is the proposed owning work

**Observed state.** Source search finds CPUID negative fixtures and no guest CPUID/XGETBV/query implementation; LLVM generic decode/target features do not define a guest enabled-state policy

**Missing capability or evidence.** A profile that agrees across CPUID, OS feature queries, state enablement, supported instructions and every guest module

**Consequences.** A library may reject startup or dispatch into an unsupported path even when its basic arithmetic is supported

**Recommended next action.** Complete CPU.1 only for a selected library consumer, with conservative feature exposure and explicit refusal of unavailable selectors

**Proposed owner.** CPU.1 with ARCH/RTP

**Prerequisites.** Actual probing consumer; Admitted instruction/state semantics; Profile-compatible module composition

**Required validation.** Independent Windows query behavior, consistency across query APIs and positive/negative dispatch branches; no host capability passthrough

**Supporting references.** [tests/integration/test_imports.py#L241](../../../../tests/integration/test_imports.py#L241); [tests/integration/test_executable.py#L2036](../../../../tests/integration/test_executable.py#L2036); [docs/research/guest-cpu-architecture.md#L423](../../guest-cpu-architecture.md#L423); [compiler/src/target/configuration.cpp](../../../../compiler/src/target/configuration.cpp).

### INT-B-F014

**PE-entry completion and full-width selected-root results need a profile-specific status contract.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | Medium |
| Nature | Unresolved semantic question; no Windows process-status mismatch has been demonstrated. |
| Affected tracks | EXEC; RTP; CI |
| Capability category | Process entry and termination |
| Applicable profile | Current selected-function embedding versus PE-entry standalone process behavior |
| Application relevance | Required for ordinary applications |
| Architectural impact | The API needs profile-specific result meaning. |
| Implementation impact | No production change justified solely by full RAX source inspection. |
| Qualification impact | No retained CI.4c execution closes the question. |
| Resolution dependency | Exact reference wrapper and entry profile; Pinned fixtures/toolchains; Independent Windows environment |
| Estimated complexity | Medium bounded semantics investigation. |

**Existing claims.** The public result ABI deliberately returns full 64-bit guest RAX for RETURNED and a zero-extended DWORD for EXIT_PROCESS. Standalone Darwin status is separately narrowed; Provisional CI.4c discusses PE-entry return width, but its inspected run ledger has no observations

**Observed state.** emitProcessEntry completes with an i64 guest RAX. checkedResult range-checks the terminal service DWORD, not arbitrary RETURNED values; Artifact entryRva may differ from PE entryRva; treating every full-width return as a process-status bug would discard valid selected-root behavior

**Missing capability or evidence.** An explicit distinction between selected-root result, raw PE-entry return and complete Windows process termination, with observed width and cleanup behavior

**Consequences.** A CRT-dependent command-line support claim could otherwise conflate function results with process exit status; a global narrowing fix could break embedding

**Recommended next action.** Preserve the existing selected-root ABI. Complete the bounded CI.4c Windows/Wine reference observations and decide the PE-entry/process-completion policy before changing production behavior

**Proposed owner.** EXEC with CI/RTP

**Prerequisites.** Exact reference wrapper and entry profile; Pinned fixtures/toolchains; Independent Windows environment

**Required validation.** Observe values with distinct upper/lower 32 bits, explicit ExitProcess, normal return, cleanup and faults; Compare full structured embedding result and separately normalized Darwin process status; Keep no-run/provisional evidence explicit

**Supporting references.** [runtime/include/forge/process.h#L48](../../../../runtime/include/forge/process.h#L48); [runtime/include/forge/process.h#L132](../../../../runtime/include/forge/process.h#L132); [compiler/src/lift/execution_context.cpp#L339](../../../../compiler/src/lift/execution_context.cpp#L339); [runtime/src/core/process.cpp#L107](../../../../runtime/src/core/process.cpp#L107); [runtime/src/startup.cpp](../../../../runtime/src/startup.cpp); [docs/research/entry-lifecycle-semantics.md at `2412343fa01da3f052721af02fcefd1df05ff212`](https://github.com/RecastIR/forge/blob/2412343fa01da3f052721af02fcefd1df05ff212/docs/research/entry-lifecycle-semantics.md) (provisional, outside baseline).

### INT-B-F015

**Proposed binary-transformation contracts have no production transformation or native equivalence pipeline.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | High |
| Nature | Demonstrated optional-profile implementation and qualification gap. |
| Affected tracks | PATCH; REC; MEM; BUILD |
| Capability category | Precompilation binary modification |
| Applicable profile | Selected reproducible data/whole-instruction precompile transformations; no runtime mutation |
| Application relevance | Required for selected application classes |
| Architectural impact | Adoption status needs explicit maintainer reconciliation; no new general transformation authority is needed. |
| Implementation impact | Production transformation stage remains absent. |
| Qualification impact | Model provenance/rejection checks are not native semantic equivalence. |
| Resolution dependency | Selected transformation and independent expected effect; Current immutable executable admission; Artifact invalidation identity |
| Estimated complexity | Medium for an existing bounded consumer; high for arbitrary binary modification. |

**Existing claims.** PATCH proposes a bounded original/derived/plan/provenance contract and retains model evidence. The header remains proposed for adoption, while body adoption language is explicitly subject to review; this audit does not infer adoption from merge status. Runtime executable stability remains authoritative

**Observed state.** PATCH.1/1a are research models and validators. There is no production PATCH.2 stage or native unchanged/changed guest comparison; The baseline includes MEM.G10 admission corrections; an older PATCH table about writable-callee admission is not evidence of a still-unfixed defect

**Missing capability or evidence.** One production transformation consumer with exact original/derived identity, reanalysis, provenance and applicable native observations

**Consequences.** Model success cannot be claimed as reproducible binary modification support. This gap need not block the first unmodified application

**Recommended next action.** Reconcile explicit adoption during INT.2; wait for a specific transformation consumer, then implement the bounded contract and compare unmodified/modified behavior. Keep runtime executable mutation excluded

**Proposed owner.** PATCH with REC/MEM/BUILD

**Prerequisites.** Selected transformation and independent expected effect; Current immutable executable admission; Artifact invalidation identity

**Required validation.** Different plans yielding equal bytes remain distinguishable; Stale input/plan/dependency rejection; Native changed effect plus preserved unrelated effects and negative admission controls

**Supporting references.** [docs/binary-transformation.md](../../../binary-transformation.md); [docs/research/binary-modification/patch1/validation-patch1a.md](../../binary-modification/patch1/validation-patch1a.md); [docs/research/binary-modification/patch1/README.md](../../binary-modification/patch1/README.md); [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md).

### INT-B-F016

**Historical producer restoration creates repeatable evidence-portability work in fresh clones.**

| Classification field | Assessment |
|---|---|
| Severity | Low |
| Confidence | High |
| Nature | Demonstrated operational friction with correct fail-closed behavior. |
| Affected tracks | CI; IO |
| Capability category | CI |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Foundational |
| Architectural impact | A reproducible documented minimal restoration inventory or retained bundles for otherwise non-reachable producer objects. |
| Implementation impact | Fresh review/CI environments can appear blocked despite intact receipts; repeated ad hoc restoration adds maintenance cost and depends on remote object retention. |
| Qualification impact | Fresh-clone historical replay with missing-history negative and reproducible object restoration. |
| Resolution dependency | No change to evidence acceptance predicates |
| Estimated complexity | Low; avoid a second evidence framework. |

**Existing claims.** Historical validation requires exact producer objects and never substitutes current sources

**Observed state.** Resource replay initially lacks three historical producer objects; IO replay requires the committed local-producer.bundle. Restoring exact objects yields valid full historical checks

**Missing capability or evidence.** A reproducible documented minimal restoration inventory or retained bundles for otherwise non-reachable producer objects

**Consequences.** Fresh review/CI environments can appear blocked despite intact receipts; repeated ad hoc restoration adds maintenance cost and depends on remote object retention

**Recommended next action.** Retain explicit history prerequisites and consider a small derived restoration manifest using the existing evidence mechanism

**Proposed owner.** CI/evidence owners

**Prerequisites.** No change to evidence acceptance predicates

**Required validation.** Fresh-clone historical replay with missing-history negative and reproducible object restoration

**Supporting references.** [docs/research/guest-resource-qualification/captures.json](../../guest-resource-qualification/captures.json); [docs/research/guest-io-qualification/README.md#L98](../../guest-io-qualification/README.md#L98); [docs/research/evidence_revisions.py](../../evidence_revisions.py).

### INT-B-F017

**Current integrated terminal-execution acceptance remains open; historical replay is now conservatively invalidated.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Demonstrated qualification/applicability gap; no current production semantic failure inferred. |
| Affected tracks | EXEC; CPU; CI |
| Capability category | EXEC |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Foundational |
| Architectural impact | Reviewed output/source applicability discharge or new integrated v3 observation; independent Windows/Wine comparison remains absent in retained acceptance report. |
| Implementation impact | A historical196-occurrence pass cannot be promoted to current readiness. Whole-generator scope can force unrelated evidence reassessment and consume scarce native capacity. |
| Qualification impact | Same strengthened scenario obligations, paired observed/unobserved output, relevant configuration identities and real reference-to-native comparison. |
| Resolution dependency | Preserved historical artifacts; owner-reviewed observation contracts |
| Estimated complexity | Medium for scoped applicability; native qualification remains resource-dependent. |

**Existing claims.** EXEC.2b.2 historical Release/sanitizer observations retrospectively satisfy stronger return obligations, but fresh integrated native/reference comparison is still required

**Observed state.** At pinned baseline documented Release replay exits1 on changed tests/fixtures/generate.py before semantic replay. Diff adds writable-code/stable-target fixture generation; retirement emission is unchanged by textual comparison

**Missing capability or evidence.** Reviewed output/source applicability discharge or new integrated v3 observation; independent Windows/Wine comparison remains absent in retained acceptance report

**Consequences.** A historical196-occurrence pass cannot be promoted to current readiness. Whole-generator scope can force unrelated evidence reassessment and consume scarce native capacity

**Recommended next action.** Keep the rejection; separately review whether exact retirement fixture outputs and relevant owners can discharge this change, then close genuine missing integrated/reference evidence

**Proposed owner.** EXEC with CPU/CI

**Prerequisites.** Preserved historical artifacts; owner-reviewed observation contracts

**Required validation.** Same strengthened scenario obligations, paired observed/unobserved output, relevant configuration identities and real reference-to-native comparison

**Supporting references.** [docs/research/managed-fault-retirement-qualification.md#L933](../../managed-fault-retirement-qualification.md#L933); [docs/research/managed-fault-retirement-qualification/replay_outcome_contracts.py#L146](../../managed-fault-retirement-qualification/replay_outcome_contracts.py#L146); [tests/fixtures/generate.py#L118](../../../../tests/fixtures/generate.py#L118).

### INT-B-F018

**Cleanup-error reporting can discard the primary guest outcome.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | High |
| Nature | Known architectural diagnostic boundary, not a reproduced ordinary successful-path defect. |
| Affected tracks | EXEC; HOST; IO |
| Capability category | EXEC |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Foundational |
| Architectural impact | A specified policy preserving guest outcome while separately reporting host cleanup failure or poisoning a carrier. |
| Implementation impact | Future async/native failure paths could lose the diagnostic that explains earlier guest termination; swallowing cleanup failure would also be wrong. |
| Qualification impact | Controlled cleanup failure, preserved original observation, explicit infrastructure failure and no resumed guest work. |
| Resolution dependency | Decision on host-integrity and terminal publication semantics |
| Estimated complexity | Medium. |

**Existing claims.** Terminal outcome propagation and retirement are distinct; report already records unresolved primary-outcome/host-integrity policy

**Observed state.** ProcessImage::run returns runtimeFailure(leave) when leave fails; stream finish failure replaces returned/exited result. Public result has one discriminant

**Missing capability or evidence.** A specified policy preserving guest outcome while separately reporting host cleanup failure or poisoning a carrier

**Consequences.** Future async/native failure paths could lose the diagnostic that explains earlier guest termination; swallowing cleanup failure would also be wrong

**Recommended next action.** Resolve result/lifecycle policy with named failing cleanup fixtures before broad reentry/async execution

**Proposed owner.** EXEC/HOST

**Prerequisites.** Decision on host-integrity and terminal publication semantics

**Required validation.** Controlled cleanup failure, preserved original observation, explicit infrastructure failure and no resumed guest work

**Supporting references.** [runtime/src/core/process.cpp#L475](../../../../runtime/src/core/process.cpp#L475); [runtime/src/managed_process.cpp#L392](../../../../runtime/src/managed_process.cpp#L392); [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md).

### INT-B-F019

**Time, input/environment and selected OS services require workload-driven discovery beyond the current catalogue.**

| Classification field | Assessment |
|---|---|
| Severity | Medium |
| Confidence | High |
| Nature | Missing prerequisites identified by inventory, not blanket obligations for every application. |
| Affected tracks | RTP; IO; HOST |
| Capability category | RTP |
| Applicable profile | Windows x64 → native macOS ARM64 |
| Application relevance | Required for selected application classes |
| Architectural impact | Dependency-led prioritization and explicit per-family observable contracts. |
| Implementation impact | A nominally simple console or game workload may need prerequisites not visible in a top-level API plan; broad compatibility reimplementation would be expensive. |
| Qualification impact | Independent Windows outputs/state/error/effects for each required API family; rejection for excluded neighbors. |
| Resolution dependency | Pinned candidate binary/source/toolchain |
| Estimated complexity | Medium per selected service; unknown for broad compatibility. |

**Existing claims.** The current runtime documents a bounded legacy MSVCRT/Win32 profile

**Observed state.** Sleep is implemented but guest clocks/timers/randomness/registry/COM/thread creation and general stdin/Unicode environment support are absent or uninvestigated

**Missing capability or evidence.** Dependency-led prioritization and explicit per-family observable contracts

**Consequences.** A nominally simple console or game workload may need prerequisites not visible in a top-level API plan; broad compatibility reimplementation would be expensive

**Recommended next action.** Extract imports plus reachable internal/runtime requirements for one pinned real workload and map them to bounded adapters or suitable providers

**Proposed owner.** RTP/IO/HOST with application owner

**Prerequisites.** Pinned candidate binary/source/toolchain

**Required validation.** Independent Windows outputs/state/error/effects for each required API family; rejection for excluded neighbors

**Supporting references.** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [runtime/include/forge/process.h#L239](../../../../runtime/include/forge/process.h#L239); [runtime/src/compat/win32/services.cpp#L82](../../../../runtime/src/compat/win32/services.cpp#L82).

### INT-B-F020

**Immutable executable admission is a deliberate compatibility boundary that some future applications may invalidate.**

| Classification field | Assessment |
|---|---|
| Severity | High |
| Confidence | High |
| Nature | Conditional strategic risk, not a present admission defect or a demonstrated requirement of an inspected application. |
| Affected tracks | MEM; REC; EXEC; CPU; RTP |
| Capability category | Executable-content stability and application feasibility |
| Applicable profile | Current immutable AOT profile versus future applications requiring JIT, unpacking or self-modification |
| Application relevance | Required for selected application classes |
| Architectural impact | The fundamental AOT content-stability premise may exclude selected applications. |
| Implementation impact | No permissive patch or alternate execution mode is authorized by this audit. |
| Qualification impact | A rejected incompatible profile is not qualified support; evidence must remain scope-specific. |
| Resolution dependency | Specific application and lawful reproducible artifact; Observed mutation/loading requirements; Agreed production profile |
| Estimated complexity | Low to retain the current restriction; potentially very high and strategically different to expand it. |

**Existing claims.** Every admitted compiled instruction depends on stable executable content for its applicable execution lifetime; unsupported mutable backing must reject

**Observed state.** MEM.G10 enforces immutable executable backing and checked writable-alias restrictions within its supported ownership scope. Dynamic executable mutation/recompilation is not implemented; No selected real application in this audit establishes whether it requires incompatible executable behavior. External physical alias control remains a trusted-host contract

**Missing capability or evidence.** Application-specific executable-content inventory and an explicit strategic decision if a priority binary cannot satisfy immutability

**Consequences.** More instruction support or a permissive loader cannot make a mutation-dependent binary sound under the current contract. Compatibility expectations may need narrowing, a static build variant, or a separately authorized execution architecture

**Recommended next action.** Keep rejection and qualify its existing scopes. Inventory executable behavior when selecting applications; treat any required expansion as an explicit architectural decision, not a local workaround

**Proposed owner.** Architecture maintainer with MEM/REC/EXEC/CPU/RTP

**Prerequisites.** Specific application and lawful reproducible artifact; Observed mutation/loading requirements; Agreed production profile

**Required validation.** Current admission negatives and specialized recovery paths on applicable native producers; For any proposed expansion, independent coherence, invalidation, fault and lifetime evidence across the complete execution interval

**Supporting references.** [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [runtime/src/core/registration.cpp](../../../../runtime/src/core/registration.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp).

## Suggested INT.2 order

1. Reconcile evidence applicability and profile meaning first: F001, F017, F014 and the relevant MEM/HOST executable-stability observations. Do not repair a legitimate selected-root ABI or grant a source-applicability waiver from an unrun hypothesis.
2. Select one real finite Windows x64 consumer. Let its exact binary determine the ordering of F004 stack/VM, F002 recovery, F019 runtime services and F007 provider composition. F008 file I/O is a concrete follow-on when the selected program needs it.
3. Preserve the immutability boundary in F020 and the single-thread restriction behind F005. If the consumer demands incompatible semantics, make that decision before adding more implementation surface.
4. Measure compile/runtime/evidence cost through F010, F011 and F012. Defer new hosts, broad graphics stacks, persistent compilation caches and optional PATCH implementation until a consumer or measurement justifies them.

These are proposed dispositions, not additional active investigations. No production behavior, acceptance rule, canonical document, registry or workflow changed in INT.1b.
