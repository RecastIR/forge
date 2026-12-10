# Capability maturity matrix

**Baseline:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`. **Inventory:** 132 significant capabilities. This is a review snapshot; canonical architecture, production admission and evidence-derived registries retain authority.

## Reading the dimensions

Architecture status uses **Not investigated / Investigated / Proposed / Accepted / Deferred / Contradictory or incomplete**. Acceptance refers to the explicit bounded contract in the cited source, not acceptance of every future capability named in the row.

Implementation uses **Absent / Research model only / Prototype / Partial implementation / Implemented for a bounded profile / Implemented for the required profile**. The required profile is never silently expanded to all Windows applications. A model under `docs/research` is not production code.

Qualification uses the task's independent evidence categories. A row can contain several categories because historical native evidence, model evidence and an unresolved current or broader profile coexist. The retained-evidence and limitation fields state that scope. **Native production-target evidence** is not automatically **Qualified for an explicit profile**. Source-current contracts are not executions; baseline/O2 comparisons are not automatically independent references.

Application relevance states the reason the capability matters, not its implementation priority. **Not investigated** means no adequate contract for that specific facet was found in the bounded source search; related COMP or platform discussion may still exist. An empty production location means absence, not an undisclosed implementation.

## Index by lifecycle

### Binary admission and interpretation

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [BIN-01 — PE loading and validation](#bin-01) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-02 — Guest machine, platform and ABI selection](#bin-02) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-03 — Image identity and byte authority](#bin-03) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-04 — Relocations](#bin-04) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-05 — Imports and imported function binding](#bin-05) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [BIN-06 — Executable regions and content stability](#bin-06) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-07 — Architecture feature admission](#bin-07) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-08 — Unsupported-profile rejection and diagnostics](#bin-08) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [BIN-09 — Binary transformations](#bin-09) | Proposed | Research model only | Model or reference evidence; Evidence applicability unresolved | Required for selected application classes |
| [BIN-10 — Multiple images and module composition](#bin-10) | Proposed | Absent | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [BIN-11 — Loader metadata, resource directories and startup policy](#bin-11) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [BIN-12 — Large PE input and adversarial metadata budgets](#bin-12) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for complex applications |

### Code recovery

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [REC-01 — Instruction decoding](#rec-01) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [REC-02 — Entry discovery](#rec-02) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [REC-03 — Function recovery](#rec-03) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [REC-04 — Shared blocks across function views](#rec-04) | Accepted | Research model only | Model or reference evidence; Supplemental host evidence; Evidence applicability unresolved | Required for ordinary applications |
| [REC-05 — Overlapping instruction interpretations](#rec-05) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-06 — Control-flow recovery](#rec-06) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [REC-07 — Direct calls and direct tail transfers](#rec-07) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-08 — Indirect calls](#rec-08) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-09 — Indirect branches](#rec-09) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-10 — Jump tables](#rec-10) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-11 — Function pointers and pointer identity](#rec-11) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-12 — Guest callbacks](#rec-12) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-13 — Unwind metadata interpretation](#rec-13) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [REC-14 — Exception-related control flow](#rec-14) | Deferred | Absent | No applicable evidence | Required for ordinary applications |
| [REC-15 — Recovery completeness and rejection](#rec-15) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [REC-16 — Persistent recovered-code identity and invalidation](#rec-16) | Accepted | Research model only | Model or reference evidence; Evidence applicability unresolved | Foundational |

### CPU semantics

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [CPU-01 — Architectural registers](#cpu-01) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-02 — Subregister behavior](#cpu-02) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [CPU-03 — Arithmetic flags and direction flag](#cpu-03) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [CPU-04 — Integer operations](#cpu-04) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Required for ordinary applications |
| [CPU-05 — Floating-point operations and environment](#cpu-05) | Deferred | Absent | No applicable evidence | Required for ordinary applications |
| [CPU-06 — SIMD and vector operations](#cpu-06) | Deferred | Absent | No applicable evidence | Required for selected application classes |
| [CPU-07 — x87](#cpu-07) | Deferred | Absent | No applicable evidence | Required for selected application classes |
| [CPU-08 — Address calculation](#cpu-08) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-09 — Stack operations](#cpu-09) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-10 — Control transfer](#cpu-10) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-11 — String instructions](#cpu-11) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for ordinary applications |
| [CPU-12 — Partial effects](#cpu-12) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-13 — Fault behavior](#cpu-13) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-14 — Atomic operations](#cpu-14) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Required for selected application classes |
| [CPU-15 — Memory ordering](#cpu-15) | Proposed | Research model only | Model or reference evidence; Supplemental host evidence; Blocked | Required for complex applications |
| [CPU-16 — Guest-visible CPU identification and feature queries](#cpu-16) | Deferred | Absent | No applicable evidence | Required for ordinary applications |
| [CPU-17 — Instruction-sequence correctness](#cpu-17) | Accepted | Implemented for a bounded profile | Supplemental host evidence; Independent differential evidence; Evidence applicability unresolved | Required for ordinary applications |
| [CPU-18 — Architectural definedness versus LLVM poison/undef](#cpu-18) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-19 — Scalar memory extent and instruction access semantics](#cpu-19) | Accepted | Implemented for a bounded profile | Evidence applicability unresolved | Foundational |
| [CPU-20 — Privileged/system-call instructions and machine environment](#cpu-20) | Deferred | Absent | No applicable evidence | Required for selected application classes |

### Guest memory

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [MEM-01 — Address-space identity and allocation/backing/view incarnation](#mem-01) | Accepted | Implemented for a bounded profile | Structural checks only; Evidence applicability unresolved | Foundational |
| [MEM-02 — Reservation and address-space placement](#mem-02) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [MEM-03 — Commitment and commitment accounting](#mem-03) | Accepted | Partial implementation | Structural checks only; Evidence applicability unresolved | Foundational |
| [MEM-04 — Decommitment and recommitment](#mem-04) | Accepted | Absent | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [MEM-05 — Page protection and memory query](#mem-05) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [MEM-06 — Guard pages and stack-fault retry](#mem-06) | Accepted | Absent | No applicable evidence | Required for ordinary applications |
| [MEM-07 — Native backing ownership and host-page independence](#mem-07) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [MEM-08 — Guest-to-host address translation and scalar access](#mem-08) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [MEM-09 — Aliasing and canonical byte state](#mem-09) | Accepted | Implemented for a bounded profile | Structural checks only; Evidence applicability unresolved | Foundational |
| [MEM-10 — Shared memory and interprocess mappings](#mem-10) | Proposed | Research model only | Supplemental host evidence; Blocked | Required for selected application classes |
| [MEM-11 — Mapped files and file-backed views](#mem-11) | Deferred | Absent | No applicable evidence | Required for selected application classes |
| [MEM-12 — Stack geometry, stack growth and uninitialized-byte profile](#mem-12) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Required for ordinary applications |
| [MEM-13 — Heap allocation and reuse](#mem-13) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [MEM-14 — Executable-content stability](#mem-14) | Accepted | Implemented for a bounded profile | Structural checks only; Native production-target evidence; Blocked | Foundational |
| [MEM-15 — Fault attribution and partial effects](#mem-15) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [MEM-16 — Concurrent memory access and Windows ordering](#mem-16) | Proposed | Research model only | Supplemental host evidence; Blocked | Required for complex applications |
| [MEM-17 — Resource exhaustion and runtime memory scalability](#mem-17) | Accepted | Implemented for a bounded profile | Structural checks only; Evidence applicability unresolved | Foundational |

### Guest execution

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [EXEC-01 — Managed process creation and guest child processes](#exec-01) | Accepted | Implemented for a bounded profile | Structural checks only; Evidence applicability unresolved | Foundational |
| [EXEC-02 — Guest entry and entry-return result semantics](#exec-02) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [EXEC-03 — Runtime initialization](#exec-03) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [EXEC-04 — Activation admission and invocation identity](#exec-04) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [EXEC-05 — Calls, returns and native/guest stack correspondence](#exec-05) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [EXEC-06 — Guest thread identity and per-thread architectural state](#exec-06) | Accepted | Partial implementation | Structural checks only; Evidence applicability unresolved | Foundational |
| [EXEC-07 — TLS and guest TEB/TIB](#exec-07) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [EXEC-08 — Synchronization and waits](#exec-08) | Proposed | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for complex applications |
| [EXEC-09 — Process termination and CRT cleanup](#exec-09) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Required for ordinary applications |
| [EXEC-10 — Fault propagation and primary-outcome retention](#exec-10) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [EXEC-11 — Structured exception handling and exception delivery](#exec-11) | Deferred | Absent | No applicable evidence | Required for selected application classes |
| [EXEC-12 — Stack unwinding and nonlocal transfers](#exec-12) | Investigated | Absent | No applicable evidence | Required for selected application classes |
| [EXEC-13 — Callbacks and reentry](#exec-13) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Required for ordinary applications |
| [EXEC-14 — Concurrent guest execution](#exec-14) | Proposed | Absent | Supplemental host evidence; Blocked | Required for complex applications |
| [EXEC-15 — Resource retirement and occurrence close](#exec-15) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |

### Runtime and operating-system compatibility

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [OS-01 — CRT startup and termination compatibility](#os-01) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [OS-02 — Runtime provider selection and composition](#os-02) | Proposed | Absent | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [OS-03 — Imported function and data binding](#os-03) | Accepted | Implemented for a bounded profile | Structural checks only; Evidence applicability unresolved | Foundational |
| [OS-04 — Guest resource handles and native resources](#os-04) | Proposed | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [OS-05 — Dynamic modules and loader services](#os-05) | Deferred | Absent | Model or reference evidence; Evidence applicability unresolved | Required for selected application classes |
| [OS-06 — Filesystem operations and path namespace](#os-06) | Proposed | Research model only | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [OS-07 — Networking and Winsock](#os-07) | Proposed | Research model only | Model or reference evidence; Evidence applicability unresolved | Required for selected application classes |
| [OS-08 — Time and clocks](#os-08) | Not investigated | Partial implementation | Structural checks only; Evidence applicability unresolved | Required for ordinary applications |
| [OS-09 — Randomness and entropy services](#os-09) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [OS-10 — Environment, command line and encoding](#os-10) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [OS-11 — Console and standard streams](#os-11) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Required for ordinary applications |
| [OS-12 — Registry](#os-12) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [OS-13 — Process and thread APIs](#os-13) | Deferred | Partial implementation | Structural checks only; Evidence applicability unresolved | Required for complex applications |
| [OS-14 — Asynchronous I/O and retained operations](#os-14) | Proposed | Research model only | Model or reference evidence; Evidence applicability unresolved | Required for selected application classes |
| [OS-15 — Timers and wait objects](#os-15) | Proposed | Partial implementation | Model or reference evidence; Evidence applicability unresolved | Required for complex applications |
| [OS-16 — Other guest OS services, COM and security/process environment](#os-16) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [OS-17 — Error, status and result conventions](#os-17) | Accepted | Implemented for a bounded profile | Model or reference evidence; Evidence applicability unresolved | Foundational |

### Application-facing capabilities

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [APP-01 — Windowing](#app-01) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-02 — Input](#app-02) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-03 — Graphics](#app-03) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-04 — Audio](#app-04) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-05 — Display management](#app-05) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-06 — Application event processing](#app-06) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-07 — Graphics API translation/provider integration](#app-07) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-08 — Media and resource loading](#app-08) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [APP-09 — Long-duration execution and bounded shutdown](#app-09) | Investigated | Partial implementation | Structural checks only; Evidence applicability unresolved | Required for complex applications |
| [APP-10 — Multi-threaded application behavior](#app-10) | Proposed | Absent | Supplemental host evidence; Blocked | Required for complex applications |

### Compilation and publication

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [BUILD-01 — LLVM IR generation](#build-01) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [BUILD-02 — Native target lowering](#build-02) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [BUILD-03 — Optimization correctness](#build-03) | Accepted | Implemented for a bounded profile | Independent differential evidence; Evidence applicability unresolved | Foundational |
| [BUILD-04 — Compilation-unit decomposition](#build-04) | Proposed | Research model only | Structural checks only; Blocked | Required for complex applications |
| [BUILD-05 — Native object generation](#build-05) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [BUILD-06 — Native linking](#build-06) | Accepted | Implemented for a bounded profile | Native production-target evidence; Evidence applicability unresolved | Foundational |
| [BUILD-07 — Artifact and input publication identity](#build-07) | Accepted | Partial implementation | Structural checks only; Supplemental host evidence; Native production-target evidence | Foundational |
| [BUILD-08 — Dependency tracking](#build-08) | Proposed | Partial implementation | Structural checks only; Model or reference evidence | Required for complex applications |
| [BUILD-09 — Partial recompilation](#build-09) | Proposed | Absent | No applicable evidence | Required for complex applications |
| [BUILD-10 — Artifact invalidation](#build-10) | Proposed | Absent | Model or reference evidence | Required for complex applications |
| [BUILD-11 — Reproducible publication](#build-11) | Accepted | Implemented for a bounded profile | Supplemental host evidence; Native production-target evidence; Evidence applicability unresolved | Foundational |
| [BUILD-12 — Memory-budgeted compilation](#build-12) | Proposed | Research model only | Native production-target evidence; Evidence applicability unresolved | Required for complex applications |
| [BUILD-13 — Large-binary scalability](#build-13) | Investigated | Partial implementation | Native production-target evidence; Evidence applicability unresolved | Required for complex applications |

### Cross-cutting qualification

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [CPU-21 — Instruction-form obligation accounting](#cpu-21) | Accepted | Implemented for a bounded profile | Structural checks only | Foundational |
| [CPU-22 — Independent reference execution and exact provenance](#cpu-22) | Accepted | Implemented for a bounded profile | Supplemental host evidence; Evidence applicability unresolved | Foundational |
| [CPU-23 — Deterministic and seeded campaign generation](#cpu-23) | Accepted | Prototype | Supplemental host evidence; Evidence applicability unresolved | Foundational |
| [CPU-24 — Failure reproduction and reduction](#cpu-24) | Accepted | Prototype | Supplemental host evidence; Evidence applicability unresolved | Foundational |
| [CPU-25 — Observation contracts, historical replay and source invalidation](#cpu-25) | Accepted | Implemented for a bounded profile | Structural checks only; Evidence applicability unresolved | Foundational |
| [CPU-26 — Qualification scalability and evidence retention](#cpu-26) | Accepted | Implemented for a bounded profile | Supplemental host evidence; Structural checks only | Foundational |

### Composition and operational requirements

| Capability | Architecture | Implementation | Qualification | Relevance |
|---|---|---|---|---|
| [INT-01 — Guest/native/build-host composition and future extensibility](#int-01) | Proposed | Partial implementation | Structural checks only; Supplemental host evidence | Future extensibility |
| [INT-02 — Reproducible precompilation binary transformation](#int-02) | Proposed | Research model only | Model or reference evidence; Supplemental host evidence | Required for selected application classes |
| [INT-03 — Application observation, checkpoints and failure diagnosis](#int-03) | Investigated | Partial implementation | Independent differential evidence; No applicable evidence | Required for ordinary applications |
| [INT-04 — Application distribution and native dependency packaging](#int-04) | Not investigated | Absent | No applicable evidence | Required for selected application classes |
| [INT-05 — Provider reuse suitability and supply identity](#int-05) | Accepted | Partial implementation | Model or reference evidence; Supplemental host evidence | Foundational |
| [INT-06 — Qualification closure and runner operation](#int-06) | Accepted | Partial implementation | Structural checks only; Native production-target evidence; Evidence applicability unresolved | Foundational |

## Detailed capability records

## Binary admission and interpretation

### BIN-01

**PE loading and validation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#pe-snapshot-and-stage-policies](../../../program-architecture.md#pe-snapshot-and-stage-policies); [docs/lifting.md#standalone-executables](../../../lifting.md#standalone-executables)
- **Production location or explicit absence:** [compiler/src/pe/input.cpp](../../../../compiler/src/pe/input.cpp); [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/pe/image.h](../../../../compiler/src/pe/image.h)
- **Supported profile:** Owned byte snapshot of an AMD64 PE32+ executable; checked ranges, bounded record/name parsing, distinct inspection/function/startup policies
- **Explicit exclusions:** PE32, non-AMD64, ARM64EC and unsupported startup features
- **Prerequisites:** LLVM COFF parser and validated input snapshot
- **Qualification obligations:** Malformed/truncated metadata and overflow rejection; parser-policy consistency; no consumption of unvalidated ranges
- **Retained evidence:** [tests/unit/input.cpp](../../../../tests/unit/input.cpp); [tests/integration/test_inspect.py](../../../../tests/integration/test_inspect.py); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** General Windows loader parity is not established
- **Recommended next action:** Retain rejection boundaries; add representative PE-loader fixtures only for the next selected application profile

### BIN-02

**Guest machine, platform and ABI selection**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-architecture.md#L82](../../../guest-architecture.md#L82); [docs/research/guest-cpu-architecture.md#3-dimensions-and-legitimate-dependencies](../../guest-cpu-architecture.md#3-dimensions-and-legitimate-dependencies)
- **Production location or explicit absence:** [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Supported profile:** Windows x64 semantics and WindowsX64 service convention; guest and native target identities are conceptually separated
- **Explicit exclusions:** Second guest ISA/mode/platform and arbitrary calling conventions
- **Prerequisites:** ARCH.4 consumer-specific identity materialization before a second profile
- **Qualification obligations:** Reject incompatible machine/mode/ABI combinations; distinguish native target from guest contract
- **Retained evidence:** [tests/unit/input.cpp](../../../../tests/unit/input.cpp); [tests/integration/test_service_abi.py](../../../../tests/integration/test_service_abi.py); [docs/research/guest-composition-current-walkthroughs.md](../../guest-composition-current-walkthroughs.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Accepted architecture does not implement selectable guest profiles
- **Recommended next action:** Preserve the single production profile; materialize additional identities only with an actual second-profile consumer

### BIN-03

**Image identity and byte authority**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#ownership-and-platform-boundaries](../../../program-architecture.md#ownership-and-platform-boundaries); [docs/runtime-provider-architecture.md#image-content-and-image-occurrence](../../../runtime-provider-architecture.md#image-content-and-image-occurrence)
- **Production location or explicit absence:** [compiler/src/pe/input.h](../../../../compiler/src/pe/input.h); [compiler/src/pe/input.cpp](../../../../compiler/src/pe/input.cpp); [compiler/src/pe/image.h](../../../../compiler/src/pe/image.h); [compiler/src/lift/recovery.h](../../../../compiler/src/lift/recovery.h)
- **Supported profile:** One immutable in-memory input snapshot; physical file identity protects publication; group-local source snapshot plus RVA names code
- **Explicit exclusions:** Persistent cross-image recovery identity and incremental dependency identity
- **Prerequisites:** BUILD/REC identity contracts and runtime occurrence ownership
- **Qualification obligations:** Snapshot independence from pathname replacement; distinguish content version, physical file and loaded occurrence
- **Retained evidence:** [tests/unit/input.cpp](../../../../tests/unit/input.cpp); [docs/research/block-recovery/baseline.md](../../block-recovery/baseline.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Persistent reusable recovery identity remains proposed
- **Recommended next action:** Use existing snapshot/occurrence owners; do not use file paths or native symbol names as reusable semantic identities

### BIN-04

**Relocations**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#relocations-and-protected-fields](../../../program-architecture.md#relocations-and-protected-fields)
- **Production location or explicit absence:** [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/lift/image_memory.cpp](../../../../compiler/src/lift/image_memory.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp)
- **Supported profile:** Admitted data DIR64 relocations at a selected checked guest base, protected loader-written extents and explicit restrictions for code/table bytes
- **Explicit exclusions:** General code relocation, arbitrary fixup kinds, unknown dynamic loader writes
- **Prerequisites:** Stable source ranges and safe guest-base arithmetic
- **Qualification obligations:** Exact width/overlap/overflow/duplicate handling; rebased results preserve guest pointer identity
- **Retained evidence:** [tests/integration/test_image.py](../../../../tests/integration/test_image.py); [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Full loader relocation-family support and large multi-image relocation closure are absent
- **Recommended next action:** Expand only against a retained compiler-produced relocation profile and independent loader observation

### BIN-05

**Imports and imported function binding**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#imported-call-recovery](../../../program-architecture.md#imported-call-recovery); [docs/runtime-provider-architecture.md#binding-and-dependency-resolution](../../../runtime-provider-architecture.md#binding-and-dependency-resolution)
- **Production location or explicit absence:** [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/pe/dependencies.cpp](../../../../compiler/src/pe/dependencies.cpp); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Supported profile:** Exact ordinary IAT identity; supported catalogue functions and four CRT data cells; every eager import must bind even if not reached
- **Explicit exclusions:** Unresolved ordinals/API-set/forwarder execution, delayed/bound imports, arbitrary provider exports
- **Prerequisites:** Typed service contract, stable IAT/lookup ownership, all eager dependencies
- **Qualification obligations:** Reject ambiguous/overlapping/unstable slots and unsupported unused imports; preserve ABI/effects
- **Retained evidence:** [tests/integration/test_imports.py](../../../../tests/integration/test_imports.py); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py); [tests/integration/test_service_abi.py](../../../../tests/integration/test_service_abi.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Cross-image guest binding and generalized provider resolution remain proposed
- **Recommended next action:** Choose a small application’s full eager import set and qualify a coherent provider slice instead of individual symbol-name stubs

### BIN-06

**Executable regions and content stability**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms); [docs/guest-memory-architecture.md#executable-content-stability-contract](../../../guest-memory-architecture.md#executable-content-stability-contract)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/leaf_recovery.cpp](../../../../compiler/src/lift/leaf_recovery.cpp); [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/lift/image_memory.cpp](../../../../compiler/src/lift/image_memory.cpp)
- **Supported profile:** Recovered bytes must be file-backed and nonwritable; PE-entry additionally rejects unused writable executable sections
- **Explicit exclusions:** Runtime mutation, JIT, unpacking, self-modifying code and unknown loader writes
- **Prerequisites:** MEM immutable backing/lifetime authority and valid relocation footprint
- **Qualification obligations:** Every entry/callee/table/callback path rejects unstable code; diagnostics identify both owning source and destination
- **Retained evidence:** [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md); [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [tests/integration/test_indirect.py](../../../../tests/integration/test_indirect.py); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** No supported executable mutation/retranslation mechanism
- **Recommended next action:** Keep the invariant; reject affected applications explicitly and define immutable transformed-input profiles before broadening admission

### BIN-07

**Architecture feature admission**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md#qualification-invariants](../../../instruction-qualification.md#qualification-invariants); [docs/research/guest-cpu-architecture.md#47-cpu-identity-capabilities-and-additional-modules](../../guest-cpu-architecture.md#47-cpu-identity-capabilities-and-additional-modules)
- **Production location or explicit absence:** [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp); [compiler/src/lift/operands.cpp](../../../../compiler/src/lift/operands.cpp)
- **Supported profile:** Byte/prefix/form/defined-state admission is independent of LLVM MC recognition; reserved NOP neighbors are rejected
- **Explicit exclusions:** Generic CPUID policy, host feature passthrough, all LLVM-recognized forms
- **Prerequisites:** CPU-QI1/QI2 and CPU-D9 for each support expansion
- **Qualification obligations:** Unsupported prefix/encoding neighbors and state requirements stay visible; decoder recognition never implies semantic support
- **Retained evidence:** [docs/research/multibyte-nop-admission.md](../../multibyte-nop-admission.md); [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [tests/unit/integer.cpp](../../../../tests/unit/integer.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** No complete feature promise tied to guest queries/OS enabled state
- **Recommended next action:** Complete CPU.1 before advertising capabilities; keep decoder and support boundaries separate

### BIN-08

**Unsupported-profile rejection and diagnostics**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/lifting.md#standalone-executables](../../../lifting.md#standalone-executables); [docs/diagnostics.md](../../../diagnostics.md)
- **Production location or explicit absence:** [compiler/src/diagnostics.def](../../../../compiler/src/diagnostics.def); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp); [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp)
- **Supported profile:** Malformed, unsupported, ambiguous and unresolved cases produce structured rejection; no partial successful executable publication
- **Explicit exclusions:** Admission through a successful research model or an ignored import
- **Prerequisites:** Complete startup checks and diagnostic provenance
- **Qualification obligations:** Negative controls distinguish the intended gate from unrelated earlier rejection. Failure publishes no partial candidate and never reports an existing destination as this attempt’s success
- **Retained evidence:** [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py); [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [tests/differential/lift_diagnostics.py](../../../../tests/differential/lift_diagnostics.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Full rejection-space coverage is not established by the sampled tests
- **Recommended next action:** Retain independent destination/entry observers and add neighbors alongside each new admitted profile

### BIN-09

**Binary transformations**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/binary-transformation.md](../../../binary-transformation.md); [docs/research/binary-modification-contracts.md](../../binary-modification-contracts.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Research contracts and bounded preservation/replay models; source bytes may be transformed only through a separately justified input identity
- **Explicit exclusions:** Production patch plan/application engine, unchecked annotations overriding semantics
- **Prerequisites:** PATCH provenance, semantic preservation and invalidation contract; REC/BUILD dependencies
- **Qualification obligations:** Original/derived byte relationship, relocation/effect preservation, stale-transform rejection
- **Retained evidence:** [docs/research/binary-modification/patch1/README.md](../../binary-modification/patch1/README.md); [docs/research/binary-modification-replay-validation.md](../../binary-modification-replay-validation.md)
- **Evidence limitations:** Detailed PATCH evidence is covered by the parent audit; this row records the binary-admission boundary; The canonical PATCH header remains proposed for adoption; body adoption language is subject to review. This audit conservatively records Proposed pending INT.2 authority reconciliation
- **Missing work:** No production end-to-end binary transformation mechanism
- **Recommended next action:** Reconcile PATCH contracts through INT.2; implement only a selected reproducible transformation consumer

### BIN-10

**Multiple images and module composition**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Absent |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md#implemented-accepted-pending-and-deferred](../../../runtime-provider-architecture.md#implemented-accepted-pending-and-deferred); [docs/runtime-provider-architecture.md#resolved-compilation-plan](../../../runtime-provider-architecture.md#resolved-compilation-plan)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/pe/dependencies.cpp](../../../../compiler/src/pe/dependencies.cpp)
- **Supported profile:** Dependency inspection is implemented; production validateEntry rejects DLL lifting and emitted guest execution remains one admitted image
- **Explicit exclusions:** Cross-module guest calls/data, DLL initialization, runtime unload, API-set/forwarder resolution
- **Prerequisites:** RTP.4a image-qualified identities, binding closure, initialization/rollback and MEM occurrence lifetime
- **Qualification obligations:** Exact source/reference paired bodies and contexts; distinct global state/identity; dependency failure rollback
- **Retained evidence:** [docs/research/multi-image-reference-qualification.md](../../multi-image-reference-qualification.md); [tests/integration/test_provider_pair.py](../../../../tests/integration/test_provider_pair.py)
- **Evidence limitations:** Reference qualification establishes the reference fixture relationship, not production multi-image execution
- **Missing work:** Production multi-image admission, linkage and lifetime implementation
- **Recommended next action:** Advance one closed-world two-image provider slice after its prerequisites; keep dynamic loading a separate consumer

### BIN-11

**Loader metadata, resource directories and startup policy**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/lifting.md#standalone-executables](../../../lifting.md#standalone-executables); [docs/program-architecture.md#standalone-pe-headers](../../../program-architecture.md#standalone-pe-headers)
- **Production location or explicit absence:** [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp); [compiler/src/analysis/exception_scope.cpp](../../../../compiler/src/analysis/exception_scope.cpp)
- **Supported profile:** Standard adjacent section layout, original PE header visibility, ordinary resources; known startup obligations are checked before publication
- **Explicit exclusions:** Embedded manifests, load configuration, static PE TLS, CLR, required signature verification and unsupported subsystem features
- **Prerequisites:** Explicit Windows loader policy per admitted application
- **Qualification obligations:** Independent source shapes prove rejection is for the intended startup obligation; no silently skipped loader side effect
- **Retained evidence:** [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py); [tests/fixtures/executable-seh.s](../../../../tests/fixtures/executable-seh.s); [tests/fixtures/metadata.s](../../../../tests/fixtures/metadata.s)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Application-relevant load configuration/security-cookie, manifest, static TLS and exception startup mechanisms
- **Recommended next action:** Use actual compiler-produced application census to order loader work; GUI subsystem admission alone must not imply GUI service support

### BIN-12

**Large PE input and adversarial metadata budgets**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#pe-snapshot-and-stage-policies](../../../program-architecture.md#pe-snapshot-and-stage-policies); [docs/research/compilation-scalability.md](../../compilation-scalability.md)
- **Production location or explicit absence:** [compiler/src/pe/input.cpp](../../../../compiler/src/pe/input.cpp); [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [compiler/src/lift/cfg.h](../../../../compiler/src/lift/cfg.h); [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp)
- **Supported profile:** Input is copied into one owned buffer; parser budgets one million records/64 MiB names; recovery limits each recorded function to 64 KiB and inferred leaves to 4,096 instructions
- **Explicit exclusions:** Arbitrary large-function admission and demonstrated commercial-binary peak-memory bound
- **Prerequisites:** Bounded resource policy and BUILD measurements for whole pipeline
- **Qualification obligations:** Oversize input/budget outcomes explicit; input snapshot and downstream duplication measured together
- **Retained evidence:** [docs/research/compilation-scalability.md](../../compilation-scalability.md); [tests/integration/image_scaling.py](../../../../tests/integration/image_scaling.py)
- **Evidence limitations:** Budgets are source-observed limits; large-commercial-image performance was not measured in this audit
- **Missing work:** Application-size, recovery-expansion and whole-process memory distributions
- **Recommended next action:** Measure representative owned/open-source PEs before raising limits; separate parser limits from successful compilation scalability

## Code recovery

### REC-01

**Instruction decoding**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/block-oriented-code-recovery.md#2-existing-assumptions-and-their-proper-scope](../../block-oriented-code-recovery.md#2-existing-assumptions-and-their-proper-scope)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp)
- **Supported profile:** LLVM 23 X86 MC plus independent prefix/NOP/form checks, exact byte extents and source RVAs
- **Explicit exclusions:** All recognized encodings becoming admissible
- **Prerequisites:** Pinned LLVM and stable byte authority
- **Qualification obligations:** Truncation, prefix order, reserved encoding and branch-interior rejection
- **Retained evidence:** [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [tests/unit/asm_info.cpp](../../../../tests/unit/asm_info.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Keep LLVM as decoder; qualify Forge admission separately

### REC-02

**Entry discovery**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/lifting.md#function-lifting](../../../lifting.md#function-lifting); [docs/program-architecture.md#current-architecture](../../../program-architecture.md#current-architecture)
- **Production location or explicit absence:** [compiler/src/analysis/analysis.cpp](../../../../compiler/src/analysis/analysis.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp)
- **Supported profile:** A selected root, including a PE-header entry, must have an exact eligible unwind-backed range; exports/debug data can enrich inspection
- **Explicit exclusions:** Arbitrary unrecorded root and arbitrary interior entry
- **Prerequisites:** Valid unambiguous AMD64 exception directory
- **Qualification obligations:** Bad/chained/overlapping metadata must not become entry evidence
- **Retained evidence:** [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Add a consumer-backed root-evidence profile through REC rather than guessing entries

### REC-03

**Function recovery**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#recovering-a-called-leaf-without-unwind-metadata](../../../program-architecture.md#recovering-a-called-leaf-without-unwind-metadata)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/leaf_recovery.cpp](../../../../compiler/src/lift/leaf_recovery.cpp)
- **Supported profile:** Direct-call groups and narrowly inferred unwind-free leaves with bounded bytes, supported effects and reachable normal return
- **Explicit exclusions:** General unwind-free nonleaf code, arbitrary stack behavior in inferred leaves
- **Prerequisites:** Supported entry/call evidence, state and frame proofs
- **Qualification obligations:** Leaf boundaries, no-return, loader-written code, disjoint and conflicting callees
- **Retained evidence:** [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp); [docs/research/block-recovery/specimens/rec1a-observation-verification.json](../../block-recovery/specimens/rec1a-observation-verification.json)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Retain bounded leaf admission while REC.2 explores the accepted shared instruction representation

### REC-04

**Shared blocks across function views**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Supplemental host evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/research/block-oriented-code-recovery.md#status-scope-and-recommendation](../../block-oriented-code-recovery.md#status-scope-and-recommendation); [docs/research/block-recovery/rec1a.md](../../block-recovery/rec1a.md)
- **Production location or explicit absence:** [compiler/src/lift/leaf_recovery.cpp](../../../../compiler/src/lift/leaf_recovery.cpp)
- **Supported profile:** Production supports shared intraprocedural continuations and shared callees, but rejects the same decoded tail owned by distinct inferred leaves; research graph represents it
- **Explicit exclusions:** Production shared-tail/function-view admission
- **Prerequisites:** REC instruction identity, CPU incoming-state proofs, EXEC continuation and BUILD body mapping
- **Qualification obligations:** Both call orders of shared RET reject in production; distinct disjoint controls recover; new implementation must execute same semantics
- **Retained evidence:** [docs/research/block-recovery/specimens/rec1a-observation-verification.json](../../block-recovery/specimens/rec1a-observation-verification.json); [docs/research/block-recovery/evidence/linux-amd64-v2/receipt.json](../../block-recovery/evidence/linux-amd64-v2/receipt.json)
- **Evidence limitations:** The production-recovery specimen ran a research compiler on Linux, not macOS and not a translated guest. REC.1a replayed historical structural evidence without rerunning that probe
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Implement the smallest shared-tail consumer with explicit incoming-state obligations; structural graph success alone cannot authorize execution

### REC-05

**Overlapping instruction interpretations**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/research/block-oriented-code-recovery.md#L213](../../block-oriented-code-recovery.md#L213); [docs/program-architecture.md#current-architecture](../../../program-architecture.md#current-architecture)
- **Production location or explicit absence:** [compiler/src/analysis/analysis.cpp](../../../../compiler/src/analysis/analysis.cpp); [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/leaf_recovery.cpp](../../../../compiler/src/lift/leaf_recovery.cpp)
- **Supported profile:** Conflicting metadata or transfers into instruction interiors reject; REC research retains ambiguity separately from shared identical instructions
- **Explicit exclusions:** Selecting a convenient interpretation without evidence
- **Prerequisites:** Source extent and decode-context identity
- **Qualification obligations:** Detect overlap independent of traversal order; preserve ambiguity provenance
- **Retained evidence:** [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp); [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [docs/research/block-recovery/fixtures/manifest-v2.json](../../block-recovery/fixtures/manifest-v2.json)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Keep conflict rejection; do not solve ordinary shared tails by accepting overlapping decodes

### REC-06

**Control-flow recovery**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#conditional-branch-evaluation-during-recovery](../../../program-architecture.md#conditional-branch-evaluation-during-recovery)
- **Production location or explicit absence:** [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/branch_proof.cpp](../../../../compiler/src/lift/branch_proof.cpp)
- **Supported profile:** Reachable paths, explicit leaders, loops, branch proofs, joins and multiple returns within bounded groups
- **Explicit exclusions:** Whole-binary completeness and unproved path pruning
- **Prerequisites:** Register/flag proof validity and admissible byte ranges
- **Qualification obligations:** Branch-proof bypasses, loops, joins and fall-off failures; emitted semantics must match proof assumptions
- **Retained evidence:** [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp); [tests/differential/manifests/control_flow_jcc.json](../../../../tests/differential/manifests/control_flow_jcc.json); [tests/integration/test_jump.py](../../../../tests/integration/test_jump.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Measure real missing edges; retain incomplete readiness without publishing an executable closure

### REC-07

**Direct calls and direct tail transfers**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#direct-tail-transfers](../../../program-architecture.md#direct-tail-transfers)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp); [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Supported profile:** Supported rel32 calls, recursive recorded callees, direct interfunction tails/import thunks, protected guest return/frame checks
- **Explicit exclusions:** General interfunction recursive tail jumps, nonlocal transfer and arbitrary target conventions
- **Prerequisites:** Admitted callee, Windows x64 stack/preservation, result propagation
- **Qualification obligations:** Return identity, normal/terminal effects, stack alignment and tail-call frame preservation
- **Retained evidence:** [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [tests/integration/test_stack.py](../../../../tests/integration/test_stack.py); [tests/fixtures/executable-tail-jump.s](../../../../tests/fixtures/executable-tail-jump.s)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Expand only the demanded tail/call shape after independent frame and terminal-effect qualification

### REC-08

**Indirect calls**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#statically-resolved-register-calls](../../../program-architecture.md#statically-resolved-register-calls); [docs/program-architecture.md#bounded-indirect-calls-through-pointer-tables](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables)
- **Production location or explicit absence:** [compiler/src/lift/guarded_call.cpp](../../../../compiler/src/lift/guarded_call.cpp); [compiler/src/lift/bounded_table.cpp](../../../../compiler/src/lift/bounded_table.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp)
- **Supported profile:** RIP-relative LEA/register proof, guarded immutable pointer chain and bounded table/cursor patterns with live full-width target guards
- **Explicit exclusions:** Arbitrary vtables, computed function-pointer targets and unchecked dynamic dispatch
- **Prerequisites:** Finite sound target set, stable metadata and compatible incoming states
- **Qualification obligations:** Target substitution, high-bit-only mismatch, alias mutation, bypassed proof and unknown targets reject
- **Retained evidence:** [tests/integration/test_indirect.py](../../../../tests/integration/test_indirect.py); [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Select a real indirect-call profile and prove finite targets; do not infer closure from observed traces

### REC-09

**Indirect branches**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#bounded-indirect-branches](../../../program-architecture.md#bounded-indirect-branches)
- **Production location or explicit absence:** [compiler/src/lift/jump_table.cpp](../../../../compiler/src/lift/jump_table.cpp); [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp)
- **Supported profile:** Specific bounded signed-dword relative table dispatch in recorded functions; unresolved branches fail recovery
- **Explicit exclusions:** Arbitrary computed jumps and unbounded indirect transfer fallback
- **Prerequisites:** Stable table bytes and all incoming-path range proof
- **Qualification obligations:** Table proof bypasses, unknown target, repeated destinations, overlap and loader mutation
- **Retained evidence:** [tests/integration/test_jump.py](../../../../tests/integration/test_jump.py); [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Keep unknown remainder explicit in REC records; defer execution until a sound fallback or complete admitted policy exists

### REC-10

**Jump tables**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#bounded-indirect-branches](../../../program-architecture.md#bounded-indirect-branches)
- **Production location or explicit absence:** [compiler/src/lift/jump_table.cpp](../../../../compiler/src/lift/jump_table.cpp); [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Unsigned bounded compare, RIP-relative base, signed 32-bit entries, checked load plus runtime switch; 1,024 entries/site and 4,096/function
- **Explicit exclusions:** Signed guards, absolute-VA tables, loader-written or mutable tables, inferred-leaf tables
- **Prerequisites:** Recorded extent, full-width index proof, immutable nonexecutable table data
- **Qualification obligations:** Index high bits, out-of-range arm, duplicate entries and conflicting relocations
- **Retained evidence:** [tests/integration/test_jump.py](../../../../tests/integration/test_jump.py); [tests/fixtures/jump-dvrt.s](../../../../tests/fixtures/jump-dvrt.s); [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Extend one emitted compiler pattern at a time and preserve table byte/effect observations

### REC-11

**Function pointers and pointer identity**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#bounded-indirect-calls-through-pointer-tables](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables); [docs/runtime-provider-architecture.md#slot-values-and-function-pointer-identity](../../../runtime-provider-architecture.md#slot-values-and-function-pointer-identity)
- **Production location or explicit absence:** [compiler/src/lift/guarded_call.cpp](../../../../compiler/src/lift/guarded_call.cpp); [compiler/src/lift/bounded_table.cpp](../../../../compiler/src/lift/bounded_table.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp)
- **Supported profile:** Guest values remain guest addresses; selected pointer equality and finite live-target guards preserve same-image identity
- **Explicit exclusions:** General address-taken closure, cross-image pointer sets and runtime lookup
- **Prerequisites:** Stable address origin and admitted target inventory
- **Qualification obligations:** Do not truncate/mask targets, preserve alias/equality, reject forged or stale values
- **Retained evidence:** [tests/integration/test_indirect.py](../../../../tests/integration/test_indirect.py); [tests/fixtures/executable-stable-targets.s](../../../../tests/fixtures/executable-stable-targets.s)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Bind future pointer inventories to image occurrences and byte versions, not host addresses

### REC-12

**Guest callbacks**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#crt-initializer-table-reachability](../../../program-architecture.md#crt-initializer-table-reachability); [docs/program-architecture.md#retained-termination-callbacks](../../../program-architecture.md#retained-termination-callbacks)
- **Production location or explicit absence:** [compiler/src/lift/initializer_table.cpp](../../../../compiler/src/lift/initializer_table.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/execution_context.cpp](../../../../compiler/src/lift/execution_context.cpp)
- **Supported profile:** Bounded CRT initializer and retained _onexit callbacks with call-site/origin proof and module-owned translated thunks
- **Explicit exclusions:** General asynchronous, arbitrary service or GUI callbacks and foreign-thread reentry
- **Prerequisites:** EXEC activation, guest frame/preservation, lifecycle and finite callback targets
- **Qualification obligations:** Live bounds/target substitution, terminal outcome stops callback loops, retention ends at occurrence retirement
- **Retained evidence:** [tests/integration/test_process.py](../../../../tests/integration/test_process.py); [tests/fixtures/crt-initterm.s](../../../../tests/fixtures/crt-initterm.s); [tests/fixtures/crt-termination.s](../../../../tests/fixtures/crt-termination.s)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Reuse existing synchronous callback ownership for a selected new boundary; specify thread and cancellation semantics separately

### REC-13

**Unwind metadata interpretation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#exception-scopes-at-the-pe-entry](../../../program-architecture.md#exception-scopes-at-the-pe-entry); [docs/inspection.md#function-discovery](../../../inspection.md#function-discovery)
- **Production location or explicit absence:** [compiler/src/analysis/analysis.cpp](../../../../compiler/src/analysis/analysis.cpp); [compiler/src/analysis/exception_scope.cpp](../../../../compiler/src/analysis/exception_scope.cpp); [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp)
- **Supported profile:** AMD64 runtime-function metadata identifies eligible ranges and structured handler facts; chained/ambiguous ranges constrained
- **Explicit exclusions:** Executing Windows unwind programs and general language-personality dispatch
- **Prerequisites:** Stable checked metadata and handler classification
- **Qualification obligations:** Malformed/chained/overlapping records; exact handler scope and unsupported reason
- **Retained evidence:** [tests/fixtures/chained.s](../../../../tests/fixtures/chained.s); [tests/fixtures/executable-seh.s](../../../../tests/fixtures/executable-seh.s); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Retain metadata as evidence; establish a separate unwind/exception architecture before enabling handlers

### REC-14

**Exception-related control flow**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#exception-scopes-at-the-pe-entry](../../../program-architecture.md#exception-scopes-at-the-pe-entry); [docs/runtime-provider-architecture.md#execution-and-callback-effects](../../../runtime-provider-architecture.md#execution-and-callback-effects)
- **Production location or explicit absence:** [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp); [compiler/src/analysis/exception_scope.cpp](../../../../compiler/src/analysis/exception_scope.cpp)
- **Supported profile:** Reachable exception/termination handlers reject; terminal fault propagation exists elsewhere but does not execute SEH edges
- **Explicit exclusions:** SEH filters/finally, C++ exceptions, stack unwinding, resumption and nonlocal transfers
- **Prerequisites:** CPU effect/state materialization, EXEC continuation/cleanup, Windows ABI unwind/dispatch
- **Qualification obligations:** Independent Windows handler order/side effects and exact guest state at unwind boundaries
- **Retained evidence:** [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Evidence limitations:** No positive guest exception-edge execution evidence was identified. The retained integration tests cover rejection; terminal fault propagation is a separate bounded capability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Create a bounded exception/unwind design only when the chosen application needs it; keep present refusal

### REC-15

**Recovery completeness and rejection**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/block-oriented-code-recovery.md#L213](../../block-oriented-code-recovery.md#L213); [docs/program-architecture.md#design-contracts](../../../program-architecture.md#design-contracts)
- **Production location or explicit absence:** [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp)
- **Supported profile:** Selected supported entry closure must resolve all required edges; partial readiness can retain unresolved information without publication
- **Explicit exclusions:** General all-binary coverage, trace-based proof of unreachability and arbitrary fallback execution
- **Prerequisites:** Closed import/code/data/callback roots and admission policy
- **Qualification obligations:** Unknown/unresolved/conflicting outcomes distinct; failed deferred discovery rethrows before successful emission
- **Retained evidence:** [tests/unit/recovery.cpp](../../../../tests/unit/recovery.cpp); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py); [docs/research/block-recovery/rec1a.md](../../block-recovery/rec1a.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Keep closure explicit; establish real application root inventory before claiming completeness

### REC-16

**Persistent recovered-code identity and invalidation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/block-oriented-code-recovery.md#L137](../../block-oriented-code-recovery.md#L137); [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Accepted REC direction with experimental immutable instruction/block identity and candidate provenance; production recovery is transient per group
- **Explicit exclusions:** Production incremental graph reuse and emitted-artifact reuse
- **Prerequisites:** BUILD dependency ownership, byte/interpretation/annotation/profile identity
- **Qualification obligations:** Changed target evidence invalidates graph while unchanged instruction identity survives; stale evidence rejected
- **Retained evidence:** [docs/research/block-recovery/evidence/linux-amd64-v2/receipt.json](../../block-recovery/evidence/linux-amd64-v2/receipt.json); [docs/research/block-recovery/rec1a.md](../../block-recovery/rec1a.md)
- **Evidence limitations:** Research/native specimen observations have their original producer scope; structural representation is not current production execution qualification
- **Missing work:** Unrestricted capability outside this bounded profile remains unimplemented or unqualified
- **Recommended next action:** Reconcile REC/BUILD identity handoff in INT.2 before implementing reuse

## CPU semantics

### CPU-01

**Architectural registers**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#register-and-flag-proofs](../../../program-architecture.md#register-and-flag-proofs); [docs/research/guest-cpu-architecture.md#43-architectural-state-and-execution-boundaries](../../guest-cpu-architecture.md#43-architectural-state-and-execution-boundaries)
- **Production location or explicit absence:** [compiler/src/lift/execution_context.h](../../../../compiler/src/lift/execution_context.h); [compiler/src/lift/execution_context.cpp](../../../../compiler/src/lift/execution_context.cpp); [runtime/include/forge/process.h](../../../../runtime/include/forge/process.h)
- **Supported profile:** Sixteen x64 GPRs with per-byte origin/definedness and Windows x64 entry/preservation contract
- **Explicit exclusions:** Complete architectural snapshot, coherent every-instruction RIP/flags and FP/vector/control state
- **Prerequisites:** Defined-state entry and EXEC context lifetime
- **Qualification obligations:** Full declared register projection and preserved/opaque origin behavior at the claimed boundary
- **Retained evidence:** [tests/differential/fixtures/arithmetic/architectural_observations.S](../../../../tests/differential/fixtures/arithmetic/architectural_observations.S); [docs/research/cpu3c-architectural-observations.md](../../cpu3c-architectural-observations.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Materialize state only at named consumers; CPU.2 must specify new fault/retry/context boundaries

### CPU-02

**Subregister behavior**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms); [docs/instruction-qualification.md#bounded-architectural-form-identity](../../../instruction-qualification.md#bounded-architectural-form-identity)
- **Production location or explicit absence:** [compiler/src/lift/operands.h](../../../../compiler/src/lift/operands.h); [compiler/src/lift/operands.cpp](../../../../compiler/src/lift/operands.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** 8/16-bit merges, AH/BH/CH/DH offsets and zero-extending 32-bit writes across modeled GPRs
- **Explicit exclusions:** Complete encoding/register-assignment certification from AH/AX/EAX samples
- **Prerequisites:** Exact encoding class and initialized required bits
- **Qualification obligations:** Preserve other parent bits, zero upper dword, source/non-destination behavior; alias sequences
- **Retained evidence:** [docs/research/guest-instruction-qualification/captures.json](../../guest-instruction-qualification/captures.json); [docs/research/cpu3c-architectural-observations.md](../../cpu3c-architectural-observations.md); [docs/research/cpu3d-implementation.md](../../cpu3d-implementation.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Use current finite alias observers for selected forms; add actual encoding neighbors with each new claim

### CPU-03

**Arithmetic flags and direction flag**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms); [docs/program-architecture.md#register-and-flag-proofs](../../../program-architecture.md#register-and-flag-proofs)
- **Production location or explicit absence:** [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp); [compiler/src/lift/call_flow.cpp](../../../../compiler/src/lift/call_flow.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** CF/PF/AF/ZF/SF/OF and DF with explicit definedness; shift-zero preservation, INC/DEC CF preservation, undefined logical AF
- **Explicit exclusions:** General RFLAGS/control flags and coherent terminal snapshot; consuming undefined flags
- **Prerequisites:** Input-dependent ISA definedness and incoming-path proofs
- **Qualification obligations:** Flag transfer and generated values agree; compare preserved/defined flags separately from undefined results
- **Retained evidence:** [docs/research/guest-instruction-qualification/captures.json](../../guest-instruction-qualification/captures.json); [tests/differential/fixtures/arithmetic/sequence_observations.S](../../../../tests/differential/fixtures/arithmetic/sequence_observations.S); [docs/research/cpu3c-architectural-observations.md](../../cpu3c-architectural-observations.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Close definedness-specific observations before widening flag-consuming forms; preserve raw excluded bits

### CPU-04

**Integer operations**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms); [docs/instruction-qualification.md](../../../instruction-qualification.md)
- **Production location or explicit absence:** [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp); [compiler/src/lift/integer.h](../../../../compiler/src/lift/integer.h); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Bounded moves/extensions, ADD/ADC/SUB/SBB/CMP, logic, unary, selected IMUL and shifts
- **Explicit exclusions:** DIV/IDIV, rotates, other multiply forms and arbitrary register/memory/width products
- **Prerequisites:** Typed form selection, operand proofs and independent arithmetic reference
- **Qualification obligations:** Wraparound, sign extension, boundary flags, untouched state and invalid neighboring forms
- **Retained evidence:** [docs/research/guest-instruction-qualification/captures.json](../../guest-instruction-qualification/captures.json); [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz); [tests/unit/integer.cpp](../../../../tests/unit/integer.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Choose forms demanded by the first application; do not equate mnemonic coverage or campaign counts with form qualification

### CPU-05

**Floating-point operations and environment**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/research/guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering](../../guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering); [docs/runtime-provider-architecture.md#execution-and-callback-effects](../../../runtime-provider-architecture.md#execution-and-callback-effects)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No general guest floating-point lowering, rounding/status/exception environment or typed floating service ABI
- **Explicit exclusions:** Scalar floating arithmetic, precise guest exception flags, rounding-mode behavior and host FP-environment substitution
- **Prerequisites:** CPU.2 state, CPU.1 enabled features, strict FP lowering/helper strategy and ABI adaptation
- **Qualification obligations:** Result bits plus signed zeros/NaNs/rounding/flags/exceptions and preserved state under baseline/O2
- **Retained evidence:** [docs/research/runtime-leaf-qualification/fp-findings.md](../../runtime-leaf-qualification/fp-findings.md)
- **Evidence limitations:** Absence is scoped to the current production target/frontend/catalogue; related architecture research does not implement or qualify this capability
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Investigate the smallest application-required scalar FP/environment profile; use effect-aware reference tests before choosing direct IR or helpers

### CPU-06

**SIMD and vector operations**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/research/guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering](../../guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering); [docs/guest-architecture.md#abi-scope-and-difficult-ownership-boundaries](../../../guest-architecture.md#abi-scope-and-difficult-ownership-boundaries)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No production vector register state or instruction lowering
- **Explicit exclusions:** SSE/AVX lanes, upper-lane effects, masked accesses, vector memory/fault ordering and vector ABI
- **Prerequisites:** Feature/state enablement, vector layout and effect model, memory/ABI qualification
- **Qualification obligations:** Lane/upper-state preservation, masks, alignment, memory extent, faults and optimization parity
- **Retained evidence:** [docs/research/guest-instruction-qualification/support-inventory.json](../../guest-instruction-qualification/support-inventory.json)
- **Evidence limitations:** Absence is scoped to the current production target/frontend/catalogue; related architecture research does not implement or qualify this capability
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Measure selected runtime/library demand, then define a bounded feature-consistent vector slice instead of an all-SIMD project

### CPU-07

**x87**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/research/guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering](../../guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No x87 stack/tag/control/status/extended-precision model or lowering
- **Explicit exclusions:** x87 execution and environment interactions
- **Prerequisites:** Actual selected binary need; precise extended-precision and exception contract
- **Qualification obligations:** Stack/tag behavior, precision, rounding, status, exceptional operands and save/restore
- **Retained evidence:** [docs/research/guest-instruction-qualification/support-inventory.json](../../guest-instruction-qualification/support-inventory.json)
- **Evidence limitations:** Absence is scoped to the current production target/frontend/catalogue; related architecture research does not implement or qualify this capability
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Defer unless the chosen application/runtime contains reachable x87; record rejection and required semantics

### CPU-08

**Address calculation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#guest-addresses-and-backing](../../../program-architecture.md#guest-addresses-and-backing); [docs/research/guest-cpu-architecture.md#41-decoding-representations-and-admission](../../guest-cpu-architecture.md#41-decoding-representations-and-admission)
- **Production location or explicit absence:** [compiler/src/lift/operands.cpp](../../../../compiler/src/lift/operands.cpp); [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [compiler/src/lift/group_analysis.cpp](../../../../compiler/src/lift/group_analysis.cpp)
- **Supported profile:** 64-bit base/index/scale/displacement and RIP-relative calculations; selected LEA destinations and exact GS NT_TIB.Self pattern
- **Explicit exclusions:** General address-size overrides, arbitrary segmentation and native-pointer substitution
- **Prerequisites:** Guest-base checks, explicit access width and memory authority
- **Qualification obligations:** Overflow/wrap/canonical profile, sign extension, index high bits, alias origins and guest/native distinction
- **Retained evidence:** [tests/integration/test_image.py](../../../../tests/integration/test_image.py); [tests/integration/test_memory_variants.py](../../../../tests/integration/test_memory_variants.py); [tests/unit/lift.cpp](../../../../tests/unit/lift.cpp)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Keep address arithmetic separate from range validation; qualify each broader addressing form independently

### CPU-09

**Stack operations**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md#stack-layout-and-access](../../../program-architecture.md#stack-layout-and-access); [docs/program-architecture.md#calls-returns-and-saved-registers](../../../program-architecture.md#calls-returns-and-saved-registers)
- **Production location or explicit absence:** [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp); [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Supported profile:** 64-bit PUSH/POP/LEAVE with strict byte marks, return protection, alignment, home space and nonvolatile checks
- **Explicit exclusions:** 16-bit/memory PUSH/POP, arbitrary stack switching, general fault restart and dynamic guard growth
- **Prerequisites:** EXEC activation geometry and MEM stack ownership
- **Qualification obligations:** PUSH/LEAVE preaccess working state, return-slot identity, opaque origin preservation and terminal cleanup
- **Retained evidence:** [tests/integration/test_stack.py](../../../../tests/integration/test_stack.py); [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Add CPU.2 effect-phase observers before guard-growth retry or alternate-stack support

### CPU-10

**Control transfer**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms); [docs/program-architecture.md#direct-tail-transfers](../../../program-architecture.md#direct-tail-transfers)
- **Production location or explicit absence:** [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Direct JMP/Jcc/CALL/RET, admitted register/table targets and selected musttail lowering with guest frame checks
- **Explicit exclusions:** Far/mixed-mode/interrupt return, RET immediate, arbitrary indirect targets and exception continuation
- **Prerequisites:** REC closure plus ABI preservation and EXEC terminal semantics
- **Qualification obligations:** Branch predicates, guest return address, normal versus terminal effect, baseline/O2 edges
- **Retained evidence:** [tests/integration/test_jump.py](../../../../tests/integration/test_jump.py); [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [docs/research/cpu3d-implementation.md](../../cpu3d-implementation.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Expand only the selected control shape and retain independent source-flow versus emitted-flow observations

### CPU-11

**String instructions**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms)
- **Production location or explicit absence:** [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Exactly REP STOSQ with CLD/STD, zero-count no-access and qword progress tracked in RCX/RDI
- **Explicit exclusions:** Other REP/string widths/operations, general restart or retry
- **Prerequisites:** DF entry/call/return policy and checked scalar store
- **Qualification obligations:** Zero count consumes no destination/source; each committed qword updates progress once; fault suppresses later stores
- **Retained evidence:** [docs/research/cpu3e-memory-events/README.md](../../cpu3e-memory-events/README.md); [docs/research/cpu3e1-evidence-integrity.md](../../cpu3e1-evidence-integrity.md); [tests/integration/memory_events.py](../../../../tests/integration/memory_events.py)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Keep the exact qword scope; require independent progress/effect tests for each new string operation

### CPU-12

**Partial effects**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/guest-cpu-architecture.md#43-architectural-state-and-execution-boundaries](../../guest-cpu-architecture.md#43-architectural-state-and-execution-boundaries); [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md)
- **Production location or explicit absence:** [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp); [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Supported profile:** Managed terminal outcomes preserve earlier stores and completed REP iterations; private P1/P2 observers expose selected retained effects
- **Explicit exclusions:** Complete instruction-state rollback, arbitrary interruption or resumability
- **Prerequisites:** Instruction-specific pre/post/commit phase contract
- **Qualification obligations:** Prior-store preservation, subsequent effect suppression, REP pending progress, byte marks and outcome identity
- **Retained evidence:** [docs/research/cpu3e-memory-events/qualification-local.zip](../../cpu3e-memory-events/qualification-local.zip); [docs/research/cpu3e1-memory-events/evidence-validation.json](../../cpu3e1-memory-events/evidence-validation.json)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Extend narrow effect observations before any retry path; never use retained bytes as continuation authority

### CPU-13

**Fault behavior**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering](../../guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp); [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [runtime/include/forge/process.h](../../../../runtime/include/forge/process.h)
- **Supported profile:** Managed tagged failure versus legacy trap; explicit memory/control/ABI/unsupported outcomes under admitted instruction scope
- **Explicit exclusions:** Guest divide/FP faults, complete Windows exception delivery and arbitrary native-fault recovery
- **Prerequisites:** Exact fault-site/extent contract, coherent selected state and EXEC propagation
- **Qualification obligations:** Failure precedence, category/site/width where available, no forbidden follow-on effect and retirement
- **Retained evidence:** [docs/research/cpu3e1-evidence-integrity.md](../../cpu3e1-evidence-integrity.md); [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Keep terminal diagnostics and guest exception semantics separate; qualify new fault classes at a declared state boundary

### CPU-14

**Atomic operations**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/lifting.md#supported-x86-64-forms](../../../lifting.md#supported-x86-64-forms); [docs/research/shared-scalar-memory/semantics.md](../../shared-scalar-memory/semantics.md)
- **Production location or explicit absence:** [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp); [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp)
- **Supported profile:** Aligned 64-bit LOCK CMPXCHG and implicit XCHG use LLVM sequentially consistent atomics after guest/native alignment checks
- **Explicit exclusions:** Other widths/LOCK forms, unaligned atomics, mixed-width concurrent memory profile
- **Prerequisites:** One backing/authority and compatible access discipline for all sharers
- **Qualification obligations:** Exact old/new value, flags/preservation, alignment rejection, event presence and concurrent interactions
- **Retained evidence:** [tests/integration/test_process.py](../../../../tests/integration/test_process.py); [docs/research/shared-scalar-memory/evidence/README.md](../../shared-scalar-memory/evidence/README.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Do not infer general x86 concurrency from SC atomics; qualify the complete selected shared-memory population first

### CPU-15

**Memory ordering**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Supplemental host evidence; Blocked |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/shared-scalar-memory/semantics.md](../../shared-scalar-memory/semantics.md); [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md)
- **Production location or explicit absence:** [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp)
- **Supported profile:** Current ordinary generated loads/stores belong to synchronous admitted ownership; research proposes aligned same-width volatile-SC atomic populations
- **Explicit exclusions:** General x86 TSO on ARM64, mixed-width/racy ordinary accesses, atomics mixed with unsynchronized helper copies
- **Prerequisites:** CONC/CPU.4 event/lifetime/alias discipline and native qualification
- **Qualification obligations:** Permitted-history litmus outcomes, competing-writer coverage, optimizer event preservation and helper aliasing
- **Retained evidence:** [docs/research/shared-scalar-memory/evidence/README.md](../../shared-scalar-memory/evidence/README.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Close the bounded native CONC gate and classify all aliases before admitting guest concurrency

### CPU-16

**Guest-visible CPU identification and feature queries**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/research/guest-cpu-architecture.md#47-cpu-identity-capabilities-and-additional-modules](../../guest-cpu-architecture.md#47-cpu-identity-capabilities-and-additional-modules); [docs/research/guest-cpu-architecture.md#L1027](../../guest-cpu-architecture.md#L1027)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** CPUID has explicit unsupported-instruction tests; no guest XGETBV/feature-query implementation or named enabled-state profile
- **Explicit exclusions:** Host feature passthrough, fabricated feature bits, OS feature queries implying unavailable semantics
- **Prerequisites:** Selected feature contract consistent with instruction, ABI and OS-managed state across every module
- **Qualification obligations:** Positive/negative selectors, cross-query consistency and library dispatch branch behavior
- **Retained evidence:** [tests/integration/test_imports.py](../../../../tests/integration/test_imports.py); [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py)
- **Evidence limitations:** Absence is scoped to the current production target/frontend/catalogue; related architecture research does not implement or qualify this capability
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Complete CPU.1 for the first runtime requiring dispatch; allow conservative refusal until every advertised promise is implemented and qualified

### CPU-17

**Instruction-sequence correctness**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Supplemental host evidence; Independent differential evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md#reviewed-ordinary-observation-contracts](../../../instruction-qualification.md#reviewed-ordinary-observation-contracts); [docs/research/cpu3d-implementation.md](../../cpu3d-implementation.md)
- **Production location or explicit absence:** [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp); [compiler/src/lift/call_flow.cpp](../../../../compiler/src/lift/call_flow.cpp); [compiler/src/lift/group_analysis.cpp](../../../../compiler/src/lift/group_analysis.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Bounded mixed-width, carry/borrow, preserved flag, shift, join and stack/call sequences; separate claims from constituent instructions
- **Explicit exclusions:** All sequence lengths, whole-program correctness and complete state observations
- **Prerequisites:** Independent formulas/reference, identical initialized projection states, configuration separation
- **Qualification obligations:** Alias/flag dependencies, branches, stack effects and non-destination preservation at named boundary
- **Retained evidence:** [docs/research/cpu3d-sequences/evidence-linux.zip](../../cpu3d-sequences/evidence-linux.zip); [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json); [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts; Cited CPU.3d/CPU.3f receipts retain Unicorn/Linux comparisons and ARM64 object generation, not a native macOS sequence pass; ordinary native and hosted acceptance remain outstanding in those records
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Use application-derived short regressions alongside bounded generated inputs; no projection pass should promote every participating instruction

### CPU-18

**Architectural definedness versus LLVM poison/undef**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md#semantic-obligations](../../../instruction-qualification.md#semantic-obligations); [docs/research/guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering](../../guest-cpu-architecture.md#42-instruction-semantics-effects-and-llvm-lowering)
- **Production location or explicit absence:** [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp); [compiler/src/lift/call_flow.cpp](../../../../compiler/src/lift/call_flow.cpp); [compiler/src/lift/execution_context.cpp](../../../../compiler/src/lift/execution_context.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Guest definedness is explicit masks/origins; wrapping arithmetic and masked/widened shift lowering; opaque input values use controlled freeze
- **Explicit exclusions:** Undefined guest bits becoming unconstrained successful results or unjustified LLVM no-wrap/alignment promises
- **Prerequisites:** ISA-defined comparisons and pinned LLVM semantics
- **Qualification obligations:** Dynamic flag definedness, safe shift operands, opaque-value restrictions and baseline/O2 parity
- **Retained evidence:** [docs/research/cpu3d-llvm-semantics.md](../../cpu3d-llvm-semantics.md); [docs/research/guest-instruction-qualification/llvm-audit.md](../../guest-instruction-qualification/llvm-audit.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Maintain per-form LLVM review and independent comparisons; a verifier pass cannot certify guest semantics

### CPU-19

**Scalar memory extent and instruction access semantics**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/instruction-qualification.md](../../../instruction-qualification.md)
- **Production location or explicit absence:** [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp)
- **Supported profile:** Bounded checked scalar access paths; single-row direct access and separately implemented managed crossing-load handling, with stores/RMW/atomics retaining restrictions
- **Explicit exclusions:** Unbounded vector/scatter/gather, crossing-store/RMW/atomic expansion and concurrent mixed access
- **Prerequisites:** MEM full-extent validation, byte order, authority and backing lifetime
- **Qualification obligations:** Exact accessed extent, failing byte, ordered destination publication, untouched bytes and baseline/O2
- **Retained evidence:** [tests/integration/test_memory_variants.py](../../../../tests/integration/test_memory_variants.py); [tests/integration/test_memory_events.py](../../../../tests/integration/test_memory_events.py); [docs/research/cpu3e1-evidence-integrity.md](../../cpu3e1-evidence-integrity.md)
- **Evidence limitations:** Static source and test-contract inspection at the pinned baseline; the audit did not rerun C++/native tests or establish current native test applicability; Instruction-form qualification is narrower than admitted implementation and is evidence/configuration specific; the audit does not infer current native success from historical receipts
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Use the MEM.2b owner evidence for positive crossing loads; historical CPU.3e rejection evidence cannot establish their later success

### CPU-20

**Privileged/system-call instructions and machine environment**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/guest-architecture.md#abi-scope-and-difficult-ownership-boundaries](../../../guest-architecture.md#abi-scope-and-difficult-ownership-boundaries); [docs/research/guest-cpu-architecture.md#46-abi-platform-and-runtime-provider-integration](../../guest-cpu-architecture.md#46-abi-platform-and-runtime-provider-integration)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Supported imported services use the typed runtime catalogue; no direct Windows syscall or privileged-instruction frontend is established
- **Explicit exclusions:** Direct syscall transitions, privileged control state, kernel-mode binaries and anti-cheat drivers
- **Prerequisites:** An explicitly chosen user-mode platform/service profile
- **Qualification obligations:** Reject unsupported transitions; any later adapter must bind number/ABI/version/effects without host syscall passthrough
- **Retained evidence:** [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Evidence limitations:** Absence is scoped to the current production target/frontend/catalogue; related architecture research does not implement or qualify this capability
- **Missing work:** The full unrestricted capability is not implemented or qualified; see explicit exclusions and next action
- **Recommended next action:** Keep kernel/driver profiles excluded; provider integration can avoid translating kernel-facing runtime internals when its contract is independently qualified

## Guest memory

### MEM-01

**Address-space identity and allocation/backing/view incarnation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp)
- **Supported profile:** One process-owned address space; never-reissued allocation/backing identities; canonical views; checked function modes keep their legacy ownership contract
- **Explicit exclusions:** General concurrent mutation and multi-process shared mappings; Distinct borrowed backing IDs do not prove native storage disjointness
- **Prerequisites:** Stable owner-supplied storage and descriptors; Correct invocation admission
- **Qualification obligations:** Identity exhaustion, rollback, alias state and VA reuse; No stale access after removal
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Test inventory in runtime_memory_qualification/runtime_memory_traces is present; this audit does not execute the C++ tests or establish exact-baseline native pass
- **Missing work:** Extend incarnation-bound access with actual commit, retained operation and concurrency consumers
- **Recommended next action:** Preserve existing authority while implementing MEM.2b; qualify each new transition on the native target

### MEM-02

**Reservation and address-space placement**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp); [runtime/src/platform/darwin/host_memory.cpp](../../../../runtime/src/platform/darwin/host_memory.cpp)
- **Supported profile:** Internal sparse private reserve/release; 64 KiB guest allocation granularity, 4 KiB guest pages, first-fit guest placement; pages remain inaccessible
- **Explicit exclusions:** No guest VirtualAlloc/VirtualFree binding; No commitment or partial release
- **Prerequisites:** Host page discovery and anonymous mapping owner
- **Qualification obligations:** Rollback at every metadata/native allocation ordinal; Exactly-once return or explicit abandonment; Guest access denial across the entire reservation
- **Retained evidence:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Evidence limitations:** Native numbers and negative-control outcomes are retained in the architecture report; this audit did not rerun the native seam. A successful 64 GiB reservation is explicitly not a supported size limit
- **Missing work:** Guest-facing reservation adapters and commitment
- **Recommended next action:** Continue bounded MEM.2b.2; do not describe internal reserve/release as Windows virtual-memory support

### MEM-03

**Commitment and commitment accounting**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp)
- **Supported profile:** Committed bytes are accounted for already-published image/heap/stack mappings; managed occurrence ceiling is 16 GiB. Sparse reservations are uncommitted
- **Explicit exclusions:** No commit transition for reserved native backing; No VirtualAlloc MEM_COMMIT
- **Prerequisites:** Transactional preparation/publication; Resource and retained-backing accounts
- **Qualification obligations:** Zero-filled first commitment; Rollback without consuming identity or exposing partial state; Accounting independent of host residency
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Registered unit/model inventory does not demonstrate an unimplemented commit API
- **Missing work:** MEM.2b.2 commit, explicit clearing and retained-backing policy
- **Recommended next action:** Implement and differentially qualify reserve→commit→access for one selected private-memory profile

### MEM-04

**Decommitment and recommitment**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Absent |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Accepted target contract separates guest commitment from retained native backing; production private reservations cannot be committed/decommitted
- **Explicit exclusions:** No VirtualFree MEM_DECOMMIT; No production recommit clearing
- **Prerequisites:** Commit transitions; Borrow/mutation refusal; Retained-backing account
- **Qualification obligations:** Recommit returns zero bytes despite host storage reuse; Failed decommit preserves published state; No stale borrow survives retirement
- **Retained evidence:** [docs/research/backing-storage-native-qualification.json](../../backing-storage-native-qualification.json)
- **Evidence limitations:** Backing experiment is an isolated harness; productionQualifiedByThisCapture is false in the retained ledger
- **Missing work:** Native-backed commit/decommit implementation and applicable guest-visible tests
- **Recommended next action:** Deliver only after commit and borrow rules exist; use the existing backing study as design input

### MEM-05

**Page protection and memory query**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/page_protection.cpp](../../../../runtime/src/core/page_protection.cpp); [runtime/src/core/image_query.cpp](../../../../runtime/src/core/image_query.cpp); [runtime/src/compat/win32/virtual_protect.cpp](../../../../runtime/src/compat/win32/virtual_protect.cpp); [runtime/src/compat/win32/virtual_query.cpp](../../../../runtime/src/compat/win32/virtual_query.cpp)
- **Supported profile:** VirtualProtect changes software page state for admitted non-executable writable PE data; VirtualQuery describes known image/header/page facts
- **Explicit exclusions:** General free/private reservation queries; Executable promotion; Guard/COW/cache-policy emulation; Stack and heap allocation description
- **Prerequisites:** Applicable source page facts; Pending invocation; Whole-output access checks
- **Qualification obligations:** Windows error/output precedence and last-error behavior; Same state observed by scalar access, aliases and query; Cross-page output effects
- **Retained evidence:** [tests/differential/reference/virtual-protect.json](../../../../tests/differential/reference/virtual-protect.json); [tests/differential/reference/virtual-query-windows.json](../../../../tests/differential/reference/virtual-query-windows.json); [tests/differential/reference/virtual-query-wine.json](../../../../tests/differential/reference/virtual-query-wine.json)
- **Evidence limitations:** Reference probes characterize bounded Windows/Wine profiles; they do not qualify every current Forge image layout or guest service
- **Missing work:** Extend to private committed reservations only after state transitions are implemented
- **Recommended next action:** Use native Windows observations for each expanded allocation class; do not map host mprotect state directly to guest state

### MEM-06

**Guard pages and stack-fault retry**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Guard growth and bounded retry are architectural obligations for MEM.3; current faults terminate managed execution
- **Explicit exclusions:** PAGE_GUARD delivery; Automatic stack commitment; Instruction resumption
- **Prerequisites:** CPU/EXEC bounded restart and progress model; Committed guest page state
- **Qualification obligations:** Exactly one guard transition; No duplicated pre-fault effects; Stack probe semantics on fresh pages
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Terminal fault tests cannot establish resumable guard behavior
- **Missing work:** Dynamic stack/guard implementation and reference probes
- **Recommended next action:** Define the minimum retry contract for stack growth before claiming conventional compiled-C stack support

### MEM-07

**Native backing ownership and host-page independence**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/platform/host/memory.h](../../../../runtime/src/platform/host/memory.h); [runtime/src/platform/darwin/host_memory.cpp](../../../../runtime/src/platform/darwin/host_memory.cpp); [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp)
- **Supported profile:** Darwin anonymous mmap owner backs only sparse private reservations; image and heap use existing vector/external storage. Host page size is discovered
- **Explicit exclusions:** Native per-guest-page protection; Host residency guarantee; File-backed/shared mappings
- **Prerequisites:** Valid host page size; Overflow-safe rounded extent
- **Qualification obligations:** Mixed guest/host geometry; Native ENOMEM/EAGAIN/other failures; No double unmap and honest abandonment
- **Retained evidence:** [docs/research/backing-storage-native-qualification.json](../../backing-storage-native-qualification.json)
- **Evidence limitations:** Historical 4 KiB guest/16 KiB host experiment is design evidence, not qualification of every current production allocation
- **Missing work:** Production commitment and resident/retained accounting measurements
- **Recommended next action:** Retain software guest page semantics and measure the actual production backing path when commitment exists

### MEM-08

**Guest-to-host address translation and scalar access**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp); [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [compiler/src/lift/image_memory.cpp](../../../../compiler/src/lift/image_memory.cpp)
- **Supported profile:** Guest VAs stay numeric guest values; stack/generated-image/runtime scalar paths resolve to scoped native pointers. Runtime scalar width is at most eight bytes in one mapping row
- **Explicit exclusions:** Accessible cross-row scalar operations; General vector spans; Retained pointers across mutable mappings
- **Prerequisites:** Live invocation and view/backing authority; Explicit byte and permission checks
- **Qualification obligations:** Same values/fault order across paths; Access width and first denied byte; No pointer use after its validity scope
- **Retained evidence:** [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md); [docs/research/cpu3e-memory-fault-readiness.md](../../cpu3e-memory-fault-readiness.md)
- **Evidence limitations:** Historical bounded events do not prove all memory routes or arbitrary crossing semantics
- **Missing work:** MEM-Q11 crossing loads and unified general path
- **Recommended next action:** Prioritize a measured crossing-load consumer; preserve stricter store/RMW/atomic exclusions until independently qualified

### MEM-09

**Aliasing and canonical byte state**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp)
- **Supported profile:** Views reference canonical backing bytes and backing-relative realization; per-view permissions remain separate; borrowed aliases require owner truth
- **Explicit exclusions:** Universal 16-byte backing congruence; Unrestricted host mutation or cross-instance alias enforcement
- **Prerequisites:** Backing/view identity; Stable storage ownership
- **Qualification obligations:** Read-after-write across aliases; Realization and permissions stay coherent; Executable/writable native overlap rejected
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** The tests exist; complete exact-baseline native alias replay was not performed by this audit
- **Missing work:** Congruence qualification for image/heap/external backing and future shared mappings
- **Recommended next action:** Add only the alignment/alias guarantees required by the next atomic or shared-memory consumer

### MEM-10

**Shared memory and interprocess mappings**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Supplemental host evidence; Blocked |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/research/shared-scalar-memory/semantics.md](../../shared-scalar-memory/semantics.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** CONC proposes one coordinated access population; the production managed process admits one execution chain and no Windows shared mapping service
- **Explicit exclusions:** CreateFileMapping/MapViewOfFile; Cross-process sharing; Mixed-width or unaligned shared populations
- **Prerequisites:** A coherent shared-access discipline; Alias membership and revocation protocol; Native-target qualification
- **Qualification obligations:** Atomicity and guest ordering across all access routes; Lifetime/authority distinction; Helper/direct interoperability
- **Retained evidence:** [docs/research/shared-scalar-memory/evidence/summary-v2.json](../../shared-scalar-memory/evidence/summary-v2.json)
- **Evidence limitations:** All 21 source digests match baseline and 96 Linux atomicity traces were recomputed, but no applicable macOS ARM64 native capture exists
- **Missing work:** CONC gates plus concrete mapped-resource owner
- **Recommended next action:** Complete the current narrow native experiment before designing the first shared mapping API

### MEM-11

**Mapped files and file-backed views**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/research/guest-filesystem-architecture.md](../../guest-filesystem-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Memory and I/O designs name owner/identity obligations; no production file mapping exists
- **Explicit exclusions:** File mapping, shared-write visibility and flush durability
- **Prerequisites:** Filesystem object identity; View/backing ownership; Protection/commit rules
- **Qualification obligations:** File offset/view alias coherence; Close versus unmap lifetime; Partial-page and truncation effects
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Native filesystem probes do not execute file mappings through Forge
- **Missing work:** A selected mapping consistency and lifetime contract
- **Recommended next action:** Defer until a real file-mapping consumer justifies researching Windows mapping semantics

### MEM-12

**Stack geometry, stack growth and uninitialized-byte profile**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/include/forge/process.h](../../../../runtime/include/forge/process.h); [compiler/src/lift/memory.h](../../../../compiler/src/lift/memory.h); [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp)
- **Supported profile:** One fixed 4096-byte stack at guest 0x70000000, byte initialization/origin/return-slot marks, and a native call chain; no PE stack-size-driven growth
- **Explicit exclusions:** Dynamic growth and general stack probes; Fibers and alternate stacks; Guaranteed native-stack exhaustion handling
- **Prerequisites:** MEM commitment; Bounded guard retry; Separate concrete bytes from machine-defined uninitialized memory policy
- **Qualification obligations:** PE stack geometry and probe behavior; Deep calls/recursion without host corruption; Protected slots and callback bounds
- **Retained evidence:** [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md); [docs/research/compilation-backend-lifetimes/followup-validation.md](../../compilation-backend-lifetimes/followup-validation.md)
- **Evidence limitations:** BUILD records eight deep guest-stack failures; finite fixture successes do not establish conventional application stacks
- **Missing work:** MEM.3 stack implementation; qualified native-stack policy
- **Recommended next action:** Make stack/probe readiness an explicit ordinary-C milestone before widening application promises

### MEM-13

**Heap allocation and reuse**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/heap.cpp](../../../../runtime/src/core/heap.cpp); [runtime/src/compat/crt/process_heap.cpp](../../../../runtime/src/compat/crt/process_heap.cpp); [runtime/src/core/instance.h](../../../../runtime/src/core/instance.h)
- **Supported profile:** Legacy CRT malloc/calloc/free create one vector-backed mapping per block; the 64 MiB service budget includes a 256-byte accounting charge per allocation; the guest base is aligned to 16
- **Explicit exclusions:** realloc and Win32 heap APIs; Universal host congruence; Unbounded heap/resource counts
- **Prerequisites:** Address-space publication; CRT occurrence and errno
- **Qualification obligations:** Allocation failure leaves state intact; Free retires mappings before storage; VA reuse and alignment; calloc multiplication bounds
- **Retained evidence:** [docs/research/runtime-stateful-qualification.md](../../runtime-stateful-qualification.md)
- **Evidence limitations:** RTP allocator probes are not a complete production heap qualification or performance study
- **Missing work:** Meaningful workload heap/RSS measurements and selected missing allocator APIs
- **Recommended next action:** Measure allocation count, metadata cost and fragmentation on the first real CLI workload before selecting an arena design

### MEM-14

**Executable-content stability**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Native production-target evidence; Blocked |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/leaf_recovery.cpp](../../../../compiler/src/lift/leaf_recovery.cpp); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp); [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp)
- **Supported profile:** Region recovery rejects writable code; shared runtime admission requires immutable executable backing and rejects overlapping writable native views
- **Explicit exclusions:** JIT/self-modifying code; Executable protection promotion; Untrusted asynchronous writes by an embedding host
- **Prerequisites:** Stable external/template storage; All admission paths use the shared checks
- **Qualification obligations:** Root/callee/leaf/table/callback gates; Cross-view alias rejection; Diagnostic oracle independence; No output on rejection
- **Retained evidence:** [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md)
- **Evidence limitations:** MEM.G10a report explicitly leaves production qualification outstanding after source integration; historical tests are not an exact-baseline gate
- **Missing work:** Applicable production-target MEM.G10a qualification
- **Recommended next action:** Close the existing MEM.G10 release gate, retaining trusted-host backing limits explicitly

### MEM-15

**Fault attribution and partial effects**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [runtime/include/forge/runtime.h](../../../../runtime/include/forge/runtime.h); [runtime/include/forge/process.h](../../../../runtime/include/forge/process.h); [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp); [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Supported profile:** Terminal diagnostics retain address/access/reason and fault class; private observations qualify selected scalar and REP effects
- **Explicit exclusions:** General public fault IP/width/execution identity; Architectural restart snapshot; Guest exception delivery
- **Prerequisites:** Per-instruction effect contract; Live execution provenance
- **Qualification obligations:** First failure at originating operation; Earlier effects retained, later effects suppressed; REP progress and direction
- **Retained evidence:** [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md); [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Private harness knowledge is not an exported architectural state contract; current retrospective EXEC replay is invalidated by generator source change
- **Missing work:** Public diagnostic extension only for named consumer; CPU/EXEC bounded retry
- **Recommended next action:** Separate terminal diagnostic improvement from resumption, and qualify each added state field at its actual producer

### MEM-16

**Concurrent memory access and Windows ordering**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Supplemental host evidence; Blocked |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md); [docs/research/shared-scalar-memory/semantics.md](../../shared-scalar-memory/semantics.md); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp); [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp)
- **Supported profile:** Current scalar lowering is ordinary LLVM access except bounded SC atomic forms; managed admission remains one synchronous chain
- **Explicit exclusions:** Racy ordinary guest accesses; Mixed-width alias populations; Concurrent revocation; Shared stack marks
- **Prerequisites:** CONC representation and mutation gates; Thread state and wait semantics
- **Qualification obligations:** One access protocol covers generated paths and memcpy helpers; Guest event ordering; No fallback mutex bypassed by direct accesses
- **Retained evidence:** [docs/research/shared-scalar-memory/evidence/summary-v2.json](../../shared-scalar-memory/evidence/summary-v2.json)
- **Evidence limitations:** Linux aligned same-width fixtures and cross-target objects do not qualify x64 ordering on ARM64 or production helper integration
- **Missing work:** Native CONC.2a qualification and remaining access populations
- **Recommended next action:** Keep concurrency disabled until representation, lifetime, metadata and scheduling gates compose

### MEM-17

**Resource exhaustion and runtime memory scalability**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp); [runtime/src/core/heap.cpp](../../../../runtime/src/core/heap.cpp)
- **Supported profile:** Identity/resource failures are explicit; registration transactions and mapping retirement have failure-injection seams. Accounts cover guest commitment and mapped extent
- **Explicit exclusions:** A proved global host RSS bound; Large thread/resource/pending-operation workloads; Production residency/reclamation measurement
- **Prerequisites:** Bounded owners and deterministic failed-publication semantics
- **Qualification obligations:** Failure at every allocation/native acquisition point; Retry preserves identity/state; No leaked live authority after refusal
- **Retained evidence:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md); [docs/research/backing-storage-native-qualification.json](../../backing-storage-native-qualification.json)
- **Evidence limitations:** The 16 GiB guest commit ceiling is not a host-memory/RSS budget; small backing experiments do not establish application scale
- **Missing work:** Metadata and byte-storage growth measurements under selected real workload
- **Recommended next action:** Measure resource costs separately and use the measurement to choose explicit supported bounds

## Guest execution

### EXEC-01

**Managed process creation and guest child processes**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp)
- **Supported profile:** An embedder creates/registers/runs/closes one managed occurrence; guest CreateProcess and Windows child process semantics are absent
- **Explicit exclusions:** Guest process spawning; Cross-process handles and inheritance
- **Prerequisites:** Validated immutable artifact and startup inputs
- **Qualification obligations:** Registration rollback and one-shot state transitions; Isolation between two occurrences
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No native process-creation semantics established by host occurrence creation
- **Missing work:** Selected child-process policy if a workload requires it
- **Recommended next action:** Retain current embedding lifecycle; defer Windows child processes until a selected application needs them

### EXEC-02

**Guest entry and entry-return result semantics**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [runtime/include/forge/process.h#L48](../../../../runtime/include/forge/process.h#L48)
- **Production location or explicit absence:** [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [compiler/src/lift/execution_context.cpp](../../../../compiler/src/lift/execution_context.cpp); [runtime/src/platform/darwin/startup.cpp](../../../../runtime/src/platform/darwin/startup.cpp)
- **Supported profile:** Generated process entry initializes bounded state and returns full RAX as RETURNED; terminal guest services return DWORD as EXIT_PROCESS; Darwin startup exposes low 8 bits
- **Explicit exclusions:** General Windows loader thread-entry return lifecycle; A separately qualified Windows PE-entry DWORD status contract
- **Prerequisites:** Entry kind and native/generated ABI agreement
- **Qualification obligations:** Root-return state preservation; Selected-function versus PE-entry semantics; Exit status width independently observed
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Full-RAX behavior follows the explicit ABI, so it is not by itself a demonstrated defect. PR79 is provisional and outside this audit baseline
- **Missing work:** Resolve entry-result versus process-status distinction with CI.4c evidence
- **Recommended next action:** Preserve the selected-root embedding result while specifying and independently testing PE-entry termination separately

### EXEC-03

**Runtime initialization**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [runtime/src/compat/crt/initterm.cpp](../../../../runtime/src/compat/crt/initterm.cpp); [runtime/src/compat/crt/crt_parameters.cpp](../../../../runtime/src/compat/crt/crt_parameters.cpp)
- **Supported profile:** Imports drive setup of command line, startup data, heap/streams and proved same-image _initterm callbacks
- **Explicit exclusions:** Loader TLS initialization; DllMain/module-order initialization; General C++ runtime startup
- **Prerequisites:** Bound imports; Stable startup rows; Callback target proof
- **Qualification obligations:** Failure rollback at each construction stage; Initializer order and terminal callback suppression; Per-occurrence state isolation
- **Retained evidence:** [docs/research/runtime-stateful-qualification.md](../../runtime-stateful-qualification.md); [tests/differential/fixtures/startup/README.md](../../../../tests/differential/fixtures/startup/README.md)
- **Evidence limitations:** Stateful upstream model results do not establish complete CRT or C++ startup
- **Missing work:** First guest-provider initialization slice and ordinary-C bootstrap work
- **Recommended next action:** Use the already defined provider-pair and selected CRT console workload; avoid implementing an entire runtime in advance

### EXEC-04

**Activation admission and invocation identity**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [runtime/src/core/registration.cpp](../../../../runtime/src/core/registration.cpp); [runtime/src/core/runtime.cpp](../../../../runtime/src/core/runtime.cpp); [runtime/src/core/instance.h](../../../../runtime/src/core/instance.h); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp)
- **Supported profile:** Explicit instance/thread/invocation identities and native TLS routing; managed RUNNING pins one occurrence; duplicate runs/close rejected while active
- **Explicit exclusions:** Foreign-thread callbacks; Resumption or scheduler admission
- **Prerequisites:** Live thread record; Stable image/stack registration
- **Qualification obligations:** Reject stale/foreign/duplicate invocations; Parent routing restored; No active stack borrow after leave
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Historical Release/sanitizer retirement observations are scoped; fresh integrated evidence and independent comparison remain open
- **Missing work:** Current-source terminal qualification
- **Recommended next action:** Close EXEC.2b acceptance before consumers depend on qualified activation retirement

### EXEC-05

**Calls, returns and native/guest stack correspondence**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [compiler/src/lift/execution_context.cpp](../../../../compiler/src/lift/execution_context.cpp); [compiler/src/lift/call_flow.cpp](../../../../compiler/src/lift/call_flow.cpp); [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Supported profile:** Recovered same-image calls use a shared context, boolean success and tagged result; native activations may be optimized differently from guest frames
- **Explicit exclusions:** General unwind or enumerated persistent frame stack; Unbounded native recursion
- **Prerequisites:** Recovered targets; Guest return-slot/origin checks
- **Qualification obligations:** Every successful/faulting return meets its scenario obligation; No later caller hides the original fault; O0/O2 effect equivalence
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Retrospective v3 validation is historical; current replay fails source applicability before semantic replay
- **Missing work:** Fresh integrated EXEC.2b native + Windows/Wine differential evidence
- **Recommended next action:** Retain native calls until a measured stack/exception consumer justifies changing execution shape

### EXEC-06

**Guest thread identity and per-thread architectural state**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md)
- **Production location or explicit absence:** [runtime/src/core/runtime.cpp](../../../../runtime/src/core/runtime.cpp); [runtime/src/core/instance.h](../../../../runtime/src/core/instance.h); [runtime/src/compat/process_state.h](../../../../runtime/src/compat/process_state.h)
- **Supported profile:** Core can create guest thread records with opaque identity and last-error cells; managed execution has only its primary guest thread
- **Explicit exclusions:** Guest CreateThread; A native thread scheduler; General per-thread FP/TEB/TLS stack state
- **Prerequisites:** Explicit execution identity; Per-thread owners
- **Qualification obligations:** Token uniqueness/exhaustion; Removal races; No process or host-thread state substituted for guest identity
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Record synchronization is not concurrent guest execution
- **Missing work:** Guest thread lifecycle and complete per-thread state
- **Recommended next action:** Add actual executing guest threads only after CONC/MEM/EXEC prerequisites are qualified

### EXEC-07

**TLS and guest TEB/TIB**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md)
- **Production location or explicit absence:** [runtime/src/compat/win32/dynamic_tls.cpp](../../../../runtime/src/compat/win32/dynamic_tls.cpp); [runtime/src/compat/win32/process_parameters.cpp](../../../../runtime/src/compat/win32/process_parameters.cpp); [runtime/src/compat/process_state.h](../../../../runtime/src/compat/process_state.h)
- **Supported profile:** Managed primary TIB plus dynamic TLS services for 1088 indices; nested synchronous callbacks retain the same identity
- **Explicit exclusions:** PE TLS directory/template/index initialization and callbacks; Multiple guest-thread TLS values; Fiber-local storage
- **Prerequisites:** Primary guest identity; Bounded occurrence-owned state
- **Qualification obligations:** Allocation/free/reuse and expansion failure; Windows last-error behavior; Per-occurrence separation; Loader TLS ordering when introduced
- **Retained evidence:** [tests/differential/reference/dynamic-tls-windows.json](../../../../tests/differential/reference/dynamic-tls-windows.json)
- **Evidence limitations:** One native reference profile and current test inventory do not establish loader TLS or multi-thread behavior
- **Missing work:** Loader TLS contract/implementation for a real compiler-generated binary
- **Recommended next action:** Treat dynamic TLS API support and PE-loader TLS as separate acceptance gates

### EXEC-08

**Synchronization and waits**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md)
- **Production location or explicit absence:** [runtime/src/compat/win32/critical_section.cpp](../../../../runtime/src/compat/win32/critical_section.cpp); [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp); [runtime/src/platform/darwin/wait.cpp](../../../../runtime/src/platform/darwin/wait.cpp)
- **Supported profile:** Critical sections support one primary guest owner and recursive same-thread entry; contended different-owner acquisition is unsupported; Sleep delegates to host wait
- **Explicit exclusions:** Contended guest mutex/critical-section waiting; Events/semaphores/condition variables; WaitForMultipleObjects and APCs
- **Prerequisites:** Thread lifecycle; CONC ordering; Wake/cancel/timeout race contract
- **Qualification obligations:** No lock held while blocking; Recursion/owner correctness; Wakeup and retirement liveness
- **Retained evidence:** [tests/differential/reference/critical-section-observations.json](../../../../tests/differential/reference/critical-section-observations.json)
- **Evidence limitations:** Windows reference contention observations do not imply Forge supports contention
- **Missing work:** Concrete wait-object/ownership implementation
- **Recommended next action:** Select one synchronization primitive required by the first multi-thread workload, after shared-memory gates

### EXEC-09

**Process termination and CRT cleanup**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md)
- **Production location or explicit absence:** [runtime/src/compat/crt/termination.cpp](../../../../runtime/src/compat/crt/termination.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp)
- **Supported profile:** Terminal result suppresses guest fallthrough; bounded _onexit/_cexit/exit callbacks precede seal; stream finishing and descriptor retirement precede public completion
- **Explicit exclusions:** General Windows process/thread/DLL detach lifecycle; Asynchronous cancellation; Process-wide exception unwinding
- **Prerequisites:** Pending outcome; Same-image callback proof; Explicit resource owner order
- **Qualification obligations:** Callback order/reentry; No post-terminal guest effect; Pipe EOF before result publication; Failure preserves diagnostics
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip); [docs/research/runtime-stateful-qualification/reference-comparison.json](../../runtime-stateful-qualification/reference-comparison.json)
- **Evidence limitations:** Fresh integrated EXEC and independent reference comparison remain open; full Windows termination is outside the current single-chain contract
- **Missing work:** Current EXEC qualification and CI.4c entry lifecycle resolution
- **Recommended next action:** Keep terminal ordering and Windows lifecycle research distinct; implement only accepted guest-visible semantics

### EXEC-10

**Fault propagation and primary-outcome retention**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Supported profile:** Generated checks propagate terminal faults; run returns checked result after root leave. A leave failure or later stream-finishing error replaces the prior result with runtime failure
- **Explicit exclusions:** Dual guest outcome plus cleanup diagnostic; Recovery from arbitrary host integrity failures
- **Prerequisites:** Originating producer publishes result; Successful retirement
- **Qualification obligations:** Fault originates at exact failing activation; Earlier effects remain; Cleanup failure not reported as guest success
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Known overwrite is a documented error-policy boundary, not a reproduced normal-path guest semantic defect
- **Missing work:** Policy for preserving primary outcome while exposing cleanup failure
- **Recommended next action:** Resolve the diagnostic/lifecycle policy before asynchronous or resumable consumers make cleanup failure routine

### EXEC-11

**Structured exception handling and exception delivery**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [compiler/src/analysis/exception_scope.cpp](../../../../compiler/src/analysis/exception_scope.cpp); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp); [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp)
- **Supported profile:** Top-level filter address exchange exists; reachable unsupported handlers are rejected for executable publication. Terminal Forge faults are not Windows exception records
- **Explicit exclusions:** SEH dispatch, handler invocation and continuation; Vectored exception handlers; C++ language exception machinery
- **Prerequisites:** Architectural state reconstruction; Handler recovery; Guest/native cleanup bridge; Fault attribution
- **Qualification obligations:** Windows handler selection/order; Fault vs infrastructure distinction; No duplicated or skipped guest cleanup
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Parsing unwind/scope metadata and storing a filter VA do not implement exception handling
- **Missing work:** An end-to-end SEH/unwind architecture for a selected exception consumer
- **Recommended next action:** Investigate exception dispatch, unwind cleanup and resumption together for one minimal Windows fixture

### EXEC-12

**Stack unwinding and nonlocal transfers**

| Dimension | Assessment |
|---|---|
| Architecture | Investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** EXEC.1 separates state reconstruction, handler dispatch and cleanup and recommends preserving native calls pending evidence
- **Explicit exclusions:** RtlUnwind/RtlVirtualUnwind; setjmp/longjmp family; Selective guest frame retirement; Fibers
- **Prerequisites:** Frame-state mapping across optimization; Guest ABI-specific unwind rules; Borrow cleanup when C++ scopes are bypassed
- **Qualification obligations:** Correct abandoned-frame lifetime; Native and guest stack integrity; Cleanup and continuation admission
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Terminal native return retirement is not selective unwinding or resumability
- **Missing work:** Concrete unwind mechanism and independent Windows observation
- **Recommended next action:** Keep this research targeted to the first selected SEH/C++/nonlocal-jump workload; do not assume LLVM native unwind metadata is sufficient

### EXEC-13

**Callbacks and reentry**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/instance.h](../../../../runtime/src/core/instance.h); [runtime/src/compat/crt/initterm.cpp](../../../../runtime/src/compat/crt/initterm.cpp); [runtime/src/compat/crt/termination.cpp](../../../../runtime/src/compat/crt/termination.cpp); [compiler/src/lift/initializer_table.cpp](../../../../compiler/src/lift/initializer_table.cpp)
- **Supported profile:** Proved same-image initializer/termination callbacks run synchronously in the same managed invocation with explicit callback token restoration
- **Explicit exclusions:** Foreign-host-thread callbacks; General ABI signatures; GUI/timer/audio callbacks; Cross-image callback targets
- **Prerequisites:** Target provenance; Callback signature and effect summary; Pending result and stack authority
- **Qualification obligations:** Nested terminal suppression; No borrowed pointer carried beyond scope; Restored routing and bounded callback depth
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Existing synchronous callback evidence cannot justify event-driven or external-thread reentry
- **Missing work:** Consumer-specific callback bridge for graphics/I/O/provider use
- **Recommended next action:** Add one complete bridge only when its owner, native thread and guest continuation policy are defined

### EXEC-14

**Concurrent guest execution**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Absent |
| Qualification | Supplemental host evidence; Blocked |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp)
- **Supported profile:** Managed process rejects concurrent runs and admits one primary execution chain
- **Explicit exclusions:** Multiple guest threads executing a shared image; Thread pool and asynchronous guest continuations
- **Prerequisites:** Memory representation/ordering; Mutation and quiescence; Complete guest thread state; Wait progress
- **Qualification obligations:** Interaction of byte accesses, metadata and revocation; Thread termination/resources; Long loop progress
- **Retained evidence:** [docs/research/shared-scalar-memory/evidence/summary-v2.json](../../shared-scalar-memory/evidence/summary-v2.json)
- **Evidence limitations:** Even a future passing CONC.2a native run would qualify only its aligned same-width scalar population
- **Missing work:** The remaining CONC admission gates and thread API implementation
- **Recommended next action:** Preserve the restriction until all declared shared-access routes and retirement rules qualify together

### EXEC-15

**Resource retirement and occurrence close**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Production location or explicit absence:** [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [runtime/src/core/registration.cpp](../../../../runtime/src/core/registration.cpp); [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp)
- **Supported profile:** Run retires root invocation/stack and standard descriptors; occurrence close retires mappings before their storage; failing host unmap is reported and not retried
- **Explicit exclusions:** Asynchronous native operations still holding resources; General guest cleanup after terminal sealing
- **Prerequisites:** Single clear owner for each mapping/handle/borrow; Admission cutoff
- **Qualification obligations:** Exactly-once release; One owner survives retryable destroy error; No stale invocation after terminal return
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip); [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md)
- **Evidence limitations:** Historical traces distinguish retained occurrence bytes from live execution authority; current broad integrated acceptance remains open
- **Missing work:** IO retained-operation settlement and cleanup error policy when introduced
- **Recommended next action:** Use the existing lifecycle as sole authority; add owner-specific retirement obligations rather than a second process state machine

## Runtime and operating-system compatibility

### OS-01

**CRT startup and termination compatibility**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/crt-provider-feasibility.md](../../../crt-provider-feasibility.md)
- **Production location or explicit absence:** [runtime/src/compat/crt/msvcrt.cpp](../../../../runtime/src/compat/crt/msvcrt.cpp); [runtime/src/compat/crt/crt_parameters.cpp](../../../../runtime/src/compat/crt/crt_parameters.cpp); [runtime/src/compat/crt/termination.cpp](../../../../runtime/src/compat/crt/termination.cpp); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Supported profile:** Legacy MSVCRT subset including startup data, arguments, errno, heap, strings, selected stdio and initializer/termination services
- **Explicit exclusions:** Full MSVCRT/UCRT/MSVC C++ runtime; General locale/Unicode/formatting; All compiler CRT startup shapes
- **Prerequisites:** Supported recovery/instructions; Runtime state domain; Guest startup profile
- **Qualification obligations:** Independent outputs/errors/effects/order; CRT-specific behavior must not be substituted by same-named library function
- **Retained evidence:** [docs/research/runtime-leaf-qualification.md](../../runtime-leaf-qualification.md); [docs/research/runtime-stateful-qualification/reference-comparison.json](../../runtime-stateful-qualification/reference-comparison.json); [tests/differential/fixtures/startup/README.md](../../../../tests/differential/fixtures/startup/README.md)
- **Evidence limitations:** Selective leaf/stateful comparisons show incompatibilities; they do not establish complete CRT compatibility
- **Missing work:** Minimal real CRT application closure and selective reuse adapters
- **Recommended next action:** Target one measurable console workload and admit only its fully resolved semantic closure

### OS-02

**Runtime provider selection and composition**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Absent |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md)
- **Production location or explicit absence:** [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Supported profile:** Current catalogue-native services are implemented; general provider selection, manifest, lockfile and multi-image composition are specification only
- **Explicit exclusions:** Executable runtime provider registry; Blueprint parser; Dynamic provider selection
- **Prerequisites:** Resolved target/state identity; Multi-image artifact; Licensing/distribution review for chosen component
- **Qualification obligations:** One binding per requirement; Coherent state-domain ownership; Native/guest effect and callback equivalence
- **Retained evidence:** [docs/research/multi-image-reference-qualification.md](../../multi-image-reference-qualification.md); [docs/research/runtime-leaf-qualification.md](../../runtime-leaf-qualification.md); [docs/research/runtime-stateful-qualification.md](../../runtime-stateful-qualification.md)
- **Evidence limitations:** provider-pair is Windows/Wine reference-only; source reuse demonstrations are narrower than integration
- **Missing work:** RTP.4a first composed guest provider
- **Recommended next action:** Implement the existing tiny provider-pair before broad provider infrastructure

### OS-03

**Imported function and data binding**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md)
- **Production location or explicit absence:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp)
- **Supported profile:** 43 native catalogue function bindings and four legacy CRT data cells; every eager import must be supported; function addresses remain opaque guest values
- **Explicit exclusions:** General exports/forwarders/API-set resolution; Arbitrary data exports; FP/vector/aggregate/general callback service types
- **Prerequisites:** Normalized DLL and exact export; IAT and relocation evidence; Reviewed native ABI
- **Qualification obligations:** Compiler/runtime signature agreement; No partial successful publication with missing import; Function-pointer identity
- **Retained evidence:** [docs/research/multi-image-reference-qualification.md](../../multi-image-reference-qualification.md)
- **Evidence limitations:** Reference provider imports are intentionally rejected by Forge
- **Missing work:** Guest-image callable and data targets
- **Recommended next action:** Extend the single catalogue only for actual adapters; implement guest-provider binding through the planned resolved composition

### OS-04

**Guest resource handles and native resources**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/src/compat/win32/standard_handles.cpp](../../../../runtime/src/compat/win32/standard_handles.cpp); [runtime/src/platform/darwin/io.cpp](../../../../runtime/src/platform/darwin/io.cpp)
- **Supported profile:** Opaque per-process standard-output/error handles own captured native descriptors; general typed HANDLE/SOCKET namespaces are proposed IO.2a
- **Explicit exclusions:** CreateFile/CloseHandle/DuplicateHandle general route; Inheritance and cross-process duplication
- **Prerequisites:** Typed resource owner; Slot incarnation and acquisition cutoff
- **Qualification obligations:** Duplicate retains resource and rights; Last-binding retirement distinguished from storage lifetime; No retargeted stale handle
- **Retained evidence:** [docs/research/guest-resource-qualification/captures.json](../../guest-resource-qualification/captures.json); [docs/research/guest-resource-qualification/lifecycle-captures.json](../../guest-resource-qualification/lifecycle-captures.json)
- **Evidence limitations:** Resource historical validation passes, including native probes; production only supports standard-handle subset
- **Missing work:** IO.2a acceptance and first typed file resource
- **Recommended next action:** Implement one owned file resource with scoped synchronous operations

### OS-05

**Dynamic modules and loader services**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Absent |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Static DLL inspection exists; executable DLL translation, LoadLibrary/GetProcAddress and unloading are unavailable
- **Explicit exclusions:** Runtime discovery of new code; DllMain and loader TLS; Unload while callbacks/frames survive
- **Prerequisites:** Multi-image placement/binding; Initialization/rollback/retirement; Finite ahead-of-time module closure or explicit rejection policy
- **Qualification obligations:** Stable module/function/data identity; Loader order and rollback; No stale code/data after unload
- **Retained evidence:** [docs/research/multi-image-reference-qualification.md](../../multi-image-reference-qualification.md)
- **Evidence limitations:** Static two-image reference fixture deliberately excludes DllMain, TLS, forwarders and dynamic lookup
- **Missing work:** Dynamic-loader semantics and finite-module AOT policy
- **Recommended next action:** Separate static composition milestone from runtime loading; first test a finite known module set

### OS-06

**Filesystem operations and path namespace**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/research/guest-filesystem-architecture.md](../../guest-filesystem-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** IO/FS proposals, Windows NTFS and Darwin APFS mechanism probes, and abstract lifecycle models; no production file open/read/seek API
- **Explicit exclusions:** Arbitrary filesystem paths and Windows namespace; File sharing/deletion/rename semantics in production
- **Prerequisites:** Typed file owner; Path/domain policy; Identity-bound deferred memory access
- **Qualification obligations:** Sharing before destructive open; Duplicate/open-instance cursor identity; Case/path policy; Close and deletion lifetime
- **Retained evidence:** [docs/research/guest-filesystem-qualification/captures.json](../../guest-filesystem-qualification/captures.json); [docs/research/guest-filesystem-qualification/evidence/windows-1462b80/receipt.json](../../guest-filesystem-qualification/evidence/windows-1462b80/receipt.json); [docs/research/guest-filesystem-qualification/evidence/darwin-default-5cddc7f/receipt.json](../../guest-filesystem-qualification/evidence/darwin-default-5cddc7f/receipt.json)
- **Evidence limitations:** Selected receipts were inspected, not the complete FS validator replay. Isolated host observations are not Forge file support
- **Missing work:** Accepted initial path profile and synchronous file consumer
- **Recommended next action:** Implement the proposed bounded ordinary-file slice; defer full NT namespace and async engine

### OS-07

**Networking and Winsock**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/research/guest-networking-architecture.md](../../guest-networking-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** NET research retains native Windows/Darwin socket observations and a sequential ownership model; no production Winsock imports
- **Explicit exclusions:** Production sockets, DNS and TCP/UDP; IOCP/APC networking; TLS libraries
- **Prerequisites:** Typed resources and Winsock occurrence; Error/thread state; Nonblocking readiness and memory effects
- **Qualification obligations:** Partial transfer and shutdown; Connection status/readiness consumption; Cleanup epoch and old socket retirement
- **Retained evidence:** [docs/research/guest-networking-qualification/captures.json](../../guest-networking-qualification/captures.json); [docs/research/guest-networking-qualification/checks/net1a-qualification-final.json](../../guest-networking-qualification/checks/net1a-qualification-final.json)
- **Evidence limitations:** Final retained validator report was inspected; no current full Go replay or translated network application executed
- **Missing work:** First synchronous/nonblocking TCP consumer after IO foundation
- **Recommended next action:** Use a loopback deterministic workload and keep server/UDP/DNS/async expansion separate

### OS-08

**Time and clocks**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp); [runtime/src/platform/darwin/wait.cpp](../../../../runtime/src/platform/darwin/wait.cpp)
- **Supported profile:** Sleep exists; no GetTickCount/QueryPerformanceCounter/system-calendar service appears in the catalogue
- **Explicit exclusions:** Guest monotonic/civil clocks; Timer resolution and wrap semantics
- **Prerequisites:** Time-domain policy and explicit units
- **Qualification obligations:** Monotonicity, epoch/unit conversion, wrap behavior; Wait interrupted or failed by host operations
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Presence of host nanosleep/yield is not guest clock compatibility
- **Missing work:** A clock contract for the first time-dependent application
- **Recommended next action:** Investigate and implement the minimum monotonic/civil clocks required by a selected consumer

### OS-09

**Randomness and entropy services**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No Windows randomness/entropy service is bound in the production catalogue
- **Explicit exclusions:** BCryptGenRandom/RtlGenRandom/CryptGenRandom; Reproducing random state as a deterministic test oracle
- **Prerequisites:** Selected API and provider policy
- **Qualification obligations:** Output length/error/partial-effect behavior; Native source and guest pointer validation
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Absence determined from catalogue/runtime inventory, not a claim that every application needs randomness
- **Missing work:** Selected entropy service adapter and observable contract
- **Recommended next action:** Defer until a selected application needs it; use a native cryptographic provider through the existing checked bridge

### OS-10

**Environment, command line and encoding**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [runtime/include/forge/process.h#L239](../../../../runtime/include/forge/process.h#L239)
- **Production location or explicit absence:** [runtime/src/compat/win32/process_parameters.cpp](../../../../runtime/src/compat/win32/process_parameters.cpp); [runtime/src/compat/crt/crt_parameters.cpp](../../../../runtime/src/compat/crt/crt_parameters.cpp); [runtime/src/compat/crt/process_heap.cpp](../../../../runtime/src/compat/crt/process_heap.cpp)
- **Supported profile:** Managed command-line/startup data and legacy __getmainargs; bounded ASCII process inputs and CRT environment storage, not general Windows environment mutation
- **Explicit exclusions:** General Unicode/codepage/locale behavior; Get/SetEnvironmentVariable and inheritance; Wildcard expansion generalization
- **Prerequisites:** Explicit input encoding and startup ownership
- **Qualification obligations:** Quoting/empty arguments; Environment storage lifetime; Length/output error semantics
- **Retained evidence:** [tests/differential/fixtures/startup/README.md](../../../../tests/differential/fixtures/startup/README.md)
- **Evidence limitations:** Existing startup fixtures cover selected argument shapes, not arbitrary Windows shell/locale behavior
- **Missing work:** Selected Unicode/environment API requirements
- **Recommended next action:** Use workload requirements to widen the input profile and independently compare Windows parsing

### OS-11

**Console and standard streams**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md)
- **Production location or explicit absence:** [runtime/src/compat/win32/console.cpp](../../../../runtime/src/compat/win32/console.cpp); [runtime/src/compat/win32/standard_handles.cpp](../../../../runtime/src/compat/win32/standard_handles.cpp); [runtime/src/compat/crt/standard_streams.cpp](../../../../runtime/src/compat/crt/standard_streams.cpp); [runtime/src/platform/darwin/output.cpp](../../../../runtime/src/platform/darwin/output.cpp)
- **Supported profile:** GetStdHandle/WriteFile plus selected legacy CRT stdout/stderr operations; native duplicates are retired before completion
- **Explicit exclusions:** General stdin reading; Interactive Windows console modes; Wide-console APIs and terminal event input
- **Prerequisites:** Signal/output policy supplied by host; Native byte transfer and partial failure
- **Qualification obligations:** Transferred prefix and error semantics; Buffering/flush order; Handle identity; Host originals preserved
- **Retained evidence:** [tests/differential/reference/crt-stream-windows.json](../../../../tests/differential/reference/crt-stream-windows.json); [tests/differential/reference/crt-stream-wine.json](../../../../tests/differential/reference/crt-stream-wine.json); [tests/differential/reference/crt-vfprintf.json](../../../../tests/differential/reference/crt-vfprintf.json)
- **Evidence limitations:** Native terminal, pipe and console semantics vary; current bounded output fixtures do not establish an interactive console
- **Missing work:** Read/input and selected console modes for a real CLI consumer
- **Recommended next action:** Prefer redirected deterministic I/O for the first application acceptance workload

### OS-12

**Registry**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No production registry service or complete registry compatibility investigation was identified in the inspected catalogue and architecture corpus
- **Explicit exclusions:** Windows registry keys/values/views/notifications
- **Prerequisites:** Explicit virtual registry/profile policy; Persistence and access semantics
- **Qualification obligations:** Type/encoding/error behavior; WOW64 view only if a future guest requires it; Atomic persistence policy
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Absence is a scoped repository-inventory result; no blanket claim about all selected applications
- **Missing work:** Consumer-specific registry investigation or declared unsupported profile
- **Recommended next action:** Avoid full registry implementation until a workload requires a bounded key/value profile

### OS-13

**Process and thread APIs**

| Dimension | Assessment |
|---|---|
| Architecture | Deferred |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md); [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [runtime/src/compat/win32/startup_info.cpp](../../../../runtime/src/compat/win32/startup_info.cpp); [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp); [runtime/src/core/runtime.cpp](../../../../runtime/src/core/runtime.cpp)
- **Supported profile:** ExitProcess, startup info, command line and explicit host thread records; no guest process/thread creation or enumeration
- **Explicit exclusions:** CreateProcess/CreateThread; Thread suspend/resume/context; Thread pool and handles
- **Prerequisites:** CONC/EXEC state and lifecycle; Typed handles
- **Qualification obligations:** Per-thread state; Handle and termination ownership; Blocking/wakeup behavior
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Host records do not provide Windows process/thread APIs
- **Missing work:** Concrete guest-thread implementation after concurrency gates
- **Recommended next action:** Expose API support only alongside real qualified scheduling/lifetime behavior

### OS-14

**Asynchronous I/O and retained operations**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/research/guest-io-execution-architecture.md](../../guest-io-execution-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** IO.1b proposes acquisition/admission/native work/completion/cancel/retirement; current production I/O is synchronous
- **Explicit exclusions:** OVERLAPPED, IOCP, APC and callback completion; Retained native writes into guest buffers
- **Prerequisites:** Identity-bound guest operands; Cancellation and notification carrier; EXEC continuation admission
- **Qualification obligations:** Exactly-once completion/cleanup; No retargeting reused VA/handle; Failed observations stay failed; All schedules retain causal events
- **Retained evidence:** [docs/research/guest-io-qualification/captures.json](../../guest-io-qualification/captures.json)
- **Evidence limitations:** Historical validation accepted the 12-receipt inventory, preserving 11 passing receipts and one failed Windows closure-predicate receipt. Abstract schedules/native probes do not qualify production async execution
- **Missing work:** Named async consumer and actual retained operation implementation
- **Recommended next action:** Do not make a general async engine a prerequisite for ordinary synchronous file or network work

### OS-15

**Timers and wait objects**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Partial implementation |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md)
- **Production location or explicit absence:** [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp); [runtime/src/platform/darwin/wait.cpp](../../../../runtime/src/platform/darwin/wait.cpp)
- **Supported profile:** Sleep is implemented; lifecycle research names wait registration and delivery races, but guest timer/event/wait object APIs are absent
- **Explicit exclusions:** Waitable timers; Event/semaphore wait APIs; Alertable waits and APC delivery
- **Prerequisites:** Clock model; Typed resource lifetimes; Continuation/cancel policy
- **Qualification obligations:** No lost wakeups; Timeout/cancellation/close ordering; No callback after terminal seal
- **Retained evidence:** [docs/research/guest-io-qualification/captures.json](../../guest-io-qualification/captures.json)
- **Evidence limitations:** Native kqueue/dispatch experiments are mechanism evidence only
- **Missing work:** A selected timer/wait contract
- **Recommended next action:** Tie the first timer/wait service to a concrete application/event-loop requirement

### OS-16

**Other guest OS services, COM and security/process environment**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No complete COM apartment, RPC, service-control, device, credential or broad process-environment contract was identified; eager imports outside the catalogue fail admission
- **Explicit exclusions:** General Windows kernel/service emulation; COM/RPC apartments; Device I/O and platform integrations
- **Prerequisites:** Application-specific dependency closure; A suitable external provider or explicit unsupported profile
- **Qualification obligations:** Error/effect/lifetime behavior at chosen boundary; Callback threading and ownership
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** These classes are discovered dependencies, not obligations for every console/game profile
- **Missing work:** Real-workload import/API reachability investigation
- **Recommended next action:** Identify and triage actual API families before choosing native adapters or external compatibility integration

### OS-17

**Error, status and result conventions**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Model or reference evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-architecture.md](../../../runtime-architecture.md)
- **Production location or explicit absence:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp); [runtime/src/compat/crt/process_heap.cpp](../../../../runtime/src/compat/crt/process_heap.cpp); [runtime/include/forge/process.h](../../../../runtime/include/forge/process.h)
- **Supported profile:** Native bridge status is separate from guest return value; per-thread LastError and legacy CRT errno obey catalogue-declared policies; unsupported/error/fault statuses remain distinct
- **Explicit exclusions:** All Win32/NTSTATUS/WSA error families; Combined primary outcome and cleanup diagnostic
- **Prerequisites:** Typed service declarations; Exact reference API profile
- **Qualification obligations:** LastError preservation/reset on success/failure; Output untouched or defined prefix on failure; Terminal outcome integrity
- **Retained evidence:** [tests/differential/reference/dynamic-tls-windows.json](../../../../tests/differential/reference/dynamic-tls-windows.json); [tests/differential/reference/virtual-protect.json](../../../../tests/differential/reference/virtual-protect.json); [docs/research/managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip](../../managed-fault-retirement-qualification/exec2b2-release-native-diagnostics.zip)
- **Evidence limitations:** Measured per-service exceptions cannot be generalized from names or POSIX errno values
- **Missing work:** Error maps for newly admitted service families
- **Recommended next action:** Extend per-adapter status rules with independent Windows reference observations, never a generic error-number passthrough

## Application-facing capabilities

### APP-01

**Windowing**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No HWND/message-loop production service
- **Explicit exclusions:** Window creation/destruction, window procedures and native object lifetime
- **Prerequisites:** GUI event/callback ownership and a chosen provider
- **Qualification obligations:** Selected Windows messages and callback order
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Window creation/destruction, window procedures and native object lifetime
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-02

**Input**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No guest input APIs or provider integration
- **Explicit exclusions:** Keyboard/mouse/controller focus, capture and event ordering
- **Prerequisites:** Window/event integration and host input mapping
- **Qualification obligations:** Recorded deterministic input, focus and guest-observable events
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Keyboard/mouse/controller focus, capture and event ordering
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-03

**Graphics**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No production D3D/OpenGL/Vulkan guest graphics bridge
- **Explicit exclusions:** Resource ownership, draw/submit/present and synchronization
- **Prerequisites:** Chosen graphics API/provider bridge, guest ABI and address translation
- **Qualification obligations:** Independent image/readback and API-state comparisons
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Resource ownership, draw/submit/present and synchronization
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-04

**Audio**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No audio provider or guest audio APIs
- **Explicit exclusions:** Buffer ownership, format/timing and callback thread identity
- **Prerequisites:** Audio provider and asynchronous buffer/lifetime contract
- **Qualification obligations:** Deterministic sample/stream observation with tolerated timing policy
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Buffer ownership, format/timing and callback thread identity
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-05

**Display management**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No guest display model or supported display API
- **Explicit exclusions:** Modes, scaling, color, monitors and swap/present policy
- **Prerequisites:** Windowing/graphics provider and capability profile
- **Qualification obligations:** Selected display/mode transitions and errors
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Modes, scaling, color, monitors and swap/present policy
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-06

**Application event processing**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Existing synchronous CRT callbacks do not constitute an application event loop
- **Explicit exclusions:** Native event loop ↔ guest procedure dispatch, reentry, pump/wait and quit
- **Prerequisites:** EXEC callback and thread-affinity policy; timers/waits
- **Qualification obligations:** Message/event order, nested dispatch and terminal cutoff
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Native event loop ↔ guest procedure dispatch, reentry, pump/wait and quit
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-07

**Graphics API translation/provider integration**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No external graphics library is integrated or qualified merely by conceptual reuse
- **Explicit exclusions:** Native host API adaptation and chosen external translation layer
- **Prerequisites:** Provider correctness/licensing/platform review; guest handles/pointers/callbacks
- **Qualification obligations:** Native target artifact plus guest-visible rendering/resource effects
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** Native host API adaptation and chosen external translation layer
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-08

**Media and resource loading**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** PE resource inspection does not provide an application asset/media stack
- **Explicit exclusions:** PE resources, files, codecs, assets, asynchronous streams and lifetime
- **Prerequisites:** Selected resource format, filesystem and provider
- **Qualification obligations:** Byte-identical decoding or justified semantic comparison and cleanup
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** No complete consumer-specific architectural investigation or production-target evidence identified in the inspected runtime/source corpus
- **Missing work:** PE resources, files, codecs, assets, asynchronous streams and lifetime
- **Recommended next action:** Choose one small application/provider profile; investigate only the necessary ABI, ownership and event obligations before implementation

### APP-09

**Long-duration execution and bounded shutdown**

| Dimension | Assessment |
|---|---|
| Architecture | Investigated |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md); [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md)
- **Production location or explicit absence:** [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp); [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp); [runtime/src/compat/win32/services.cpp](../../../../runtime/src/compat/win32/services.cpp)
- **Supported profile:** Current one-shot synchronous execution has terminal cleanup, bounded service resources and external test timeouts; no long-duration application qualification
- **Explicit exclusions:** Long-run stability/leak guarantees; General cancellation of blocked services; Mid/late application-state coverage
- **Prerequisites:** Resource limits and exhaustion policy; Clock/event services; Checkpointable independent observations
- **Qualification obligations:** Repeated workload and resource growth; Long-loop/blocked-call termination; Late-state deterministic regression replay
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** A short successful fixture, finite stress experiment or watchdog timeout does not establish hours-long application correctness
- **Missing work:** A chosen repeatable long-duration workload and resource telemetry
- **Recommended next action:** Add staged duration/state coverage after a real short workload qualifies; measure host RSS/resources and preserve failure traces

### APP-10

**Multi-threaded application behavior**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Absent |
| Qualification | Supplemental host evidence; Blocked |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md); [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md); [docs/guest-io-architecture.md](../../../guest-io-architecture.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** CONC defines prerequisites but the production managed process has one synchronous guest execution chain
- **Explicit exclusions:** General Windows worker threads and synchronization; Graphics/audio/IO callback concurrency
- **Prerequisites:** Complete shared-memory protocol; Guest thread/TLS/FP state; Resource, wait and terminal lifecycle
- **Qualification obligations:** Real translated multi-thread workload, independent reference, bounded schedules and stress; No deadlocks/data corruption or callback after close
- **Retained evidence:** [docs/research/shared-scalar-memory/evidence/summary-v2.json](../../shared-scalar-memory/evidence/summary-v2.json)
- **Evidence limitations:** Aligned same-width scalar fixture results do not qualify actual multi-thread application behavior
- **Missing work:** End-to-end thread and shared-state execution after CONC gates
- **Recommended next action:** Select a tiny deterministic two-thread native Windows workload before complex application threads

## Compilation and publication

### BUILD-01

**LLVM IR generation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/program-architecture.md](../../../program-architecture.md); [docs/lifting.md](../../../lifting.md)
- **Production location or explicit absence:** [compiler/src/lift/lift.cpp#L1148](../../../../compiler/src/lift/lift.cpp#L1148); [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp)
- **Supported profile:** One module and context for the admitted recovered group, with verified LLVM IR and current entry modes
- **Explicit exclusions:** General x64 instruction closure; Partitioned production IR
- **Prerequisites:** Admitted PE/recovery/CPU/MEM closure
- **Qualification obligations:** Independent guest observations before/after optimization; Lifetime and rejected-input checks
- **Retained evidence:** [docs/research/cpu3d-sequences/report.json](../../cpu3d-sequences/report.json); [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** LLVM verification proves structural IR validity, not guest equivalence; Historical native captures are not a blanket baseline qualification
- **Missing work:** Broader application-driven admitted closure
- **Recommended next action:** Keep current emission; qualify each new form and preserve one-unit output equivalence during decomposition

### BUILD-02

**Native target lowering**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/host-architecture.md](../../../host-architecture.md)
- **Production location or explicit absence:** [compiler/src/target/configuration.cpp](../../../../compiler/src/target/configuration.cpp); [compiler/targets/darwin-arm64.json](../../../../compiler/targets/darwin-arm64.json); [compiler/src/target/native_abi.cpp](../../../../compiler/src/target/native_abi.cpp)
- **Supported profile:** darwin-arm64-v1, generic ARM64, Mach-O PIC small code model; native ABI probe independent of build-host sizeof
- **Explicit exclusions:** Other production hosts; Retargeting an already emitted module
- **Prerequisites:** Resolved target before type construction; Selected Clang and runtime C declarations
- **Qualification obligations:** Target/layout/ABI mismatch rejection; Actual runtime binding validation at emission and after O2
- **Retained evidence:** [docs/research/host-portability/host1a/historical-ci-48132348039.zip](../../host-portability/host1a/historical-ci-48132348039.zip); [docs/research/host-portability/host1a/linux-10c88de-local.zip](../../host-portability/host1a/linux-10c88de-local.zip)
- **Evidence limitations:** Earlier HOST.1 native run predates corrected HOST.1a; cross-target objects are supplemental
- **Missing work:** Source-applicable native closure for corrected binding/archive paths
- **Recommended next action:** Reuse HOST native ABI and object checks; reconcile current CI evidence through existing owners

### BUILD-03

**Optimization correctness**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Independent differential evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md](../../../instruction-qualification.md); [docs/research/cpu3d-llvm-semantics.md](../../cpu3d-llvm-semantics.md); [docs/research/cpu3e-llvm-memory-semantics.md](../../cpu3e-llvm-memory-semantics.md)
- **Production location or explicit absence:** [compiler/src/output/executable.cpp#L23](../../../../compiler/src/output/executable.cpp#L23); [compiler/src/lift/integer.cpp](../../../../compiler/src/lift/integer.cpp)
- **Supported profile:** opt default<O2> with verify-each, then selected llc O2; finite scalar/sequence/memory observations
- **Explicit exclusions:** Proof of every reachable form or application; Undefined guest effects becoming arbitrary concrete values
- **Prerequisites:** Defined architectural observations; Independent reference and initialization
- **Qualification obligations:** Baseline and O2 separately accounted; Poison/alignment/lifetime/partial-effect controls
- **Retained evidence:** [docs/research/cpu3d-sequences/report.json](../../cpu3d-sequences/report.json); [docs/research/cpu3f-scalability/correction/README.md](../../cpu3f-scalability/correction/README.md)
- **Evidence limitations:** ABI validation after O2 does not verify semantic equivalence; Baseline IR campaigns may still use optimized native codegen; configuration labels matter
- **Missing work:** Broader admitted effect families and source-applicable execution
- **Recommended next action:** Select observations from the next application closure and keep unobserved effects explicit

### BUILD-04

**Compilation-unit decomposition**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Structural checks only; Blocked |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/compilation-unit-architecture.md](../../compilation-unit-architecture.md); [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md); [docs/research/compilation-unit-qualification.md](../../compilation-unit-qualification.md)
- **Production location or explicit absence:** [compiler/src/lift/lift.cpp#L1148](../../../../compiler/src/lift/lift.cpp#L1148)
- **Supported profile:** Handwritten native mechanism probes and proposed owned summaries; production emits one group module
- **Explicit exclusions:** Production partition planner; Cross-unit guest equivalence
- **Prerequisites:** Owned semantic summaries; Artifact-wide guest-body ABI; Single shared support owner
- **Qualification obligations:** Complete unit membership and compatible snapshot; Cross-unit calls/recursion/tails/callbacks/terminal effects; Native O0/O2 execution
- **Retained evidence:** [docs/research/compilation-units/evidence/build1v/native-attempt-1.json](../../compilation-units/evidence/build1v/native-attempt-1.json); [docs/research/compilation-units/evidence/build1v/linux-pinned-runner.tar.gz](../../compilation-units/evidence/build1v/linux-pinned-runner.tar.gz)
- **Evidence limitations:** Retained native mechanism job was queued; no native observations in that ledger; Even future handwritten native success will not establish translated-guest equivalence
- **Missing work:** BUILD.1b–1d and serial BUILD.2 production path
- **Recommended next action:** Use the existing proposed serial-object design for one measured consumer after its prerequisites; defer LTO and scheduling

### BUILD-05

**Native object generation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/host-architecture.md](../../../host-architecture.md); [docs/research/compilation-backend-lifetimes.md](../../compilation-backend-lifetimes.md)
- **Production location or explicit absence:** [compiler/src/output/executable.cpp](../../../../compiler/src/output/executable.cpp); [compiler/src/output/darwin.cpp](../../../../compiler/src/output/darwin.cpp)
- **Supported profile:** One complete ARM64 Mach-O object, independently verified target and deployment profile
- **Explicit exclusions:** An object proving execution; Cross-unit object cache
- **Prerequisites:** Valid serialized IR; Selected llc; Resolved role and ABI
- **Qualification obligations:** Inspect actual object architecture/type/deployment; Separate compile failure from guest execution failure
- **Retained evidence:** [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** Linux ARM64-object replay is supplemental; native executable evidence has distinct failures
- **Missing work:** Broader source-applicable object/runtime qualification
- **Recommended next action:** Retain exact object provenance and keep execution a separate outcome

### BUILD-06

**Native linking**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/host-architecture.md](../../../host-architecture.md)
- **Production location or explicit absence:** [compiler/src/output/executable.cpp](../../../../compiler/src/output/executable.cpp); [compiler/src/output/darwin.cpp](../../../../compiler/src/output/darwin.cpp)
- **Supported profile:** Darwin link through selected xcrun toolchain, private runtime/startup archive snapshots and validated final Mach-O
- **Explicit exclusions:** General native dynamic plugin loading; Multiple compiled guest-unit assembly
- **Prerequisites:** Compatible archive members and sanitizer options; Deployment floor covering every input
- **Qualification obligations:** Actual selected archive members bound to contracts; Link and final product validation; Previous output preserved on failure
- **Retained evidence:** [docs/research/host-portability/host1a/historical-ci-48132348039.zip](../../host-portability/host1a/historical-ci-48132348039.zip); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** Historical HOST.1 corrections still require source-applicable native evidence; A link succeeds without proving guest behavior
- **Missing work:** Complete current native compatibility evidence; Future multi-unit manifest checks
- **Recommended next action:** Close corrected archive/binding qualification with retained ordinary evidence before broadening native inputs

### BUILD-07

**Artifact and input publication identity**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Supplemental host evidence; Native production-target evidence |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/compilation-backend-lifetimes.md](../../compilation-backend-lifetimes.md); [docs/host-architecture.md](../../../host-architecture.md); [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md)
- **Production location or explicit absence:** [compiler/src/output/publication.cpp](../../../../compiler/src/output/publication.cpp); [compiler/src/output/publication.h](../../../../compiler/src/output/publication.h); [compiler/src/output/executable.h](../../../../compiler/src/output/executable.h)
- **Supported profile:** Owned physical/path input identity and native target/archive identities; one-shot publication handoff
- **Explicit exclusions:** Durable semantic compilation cache key; Cross-snapshot identity equivalence
- **Prerequisites:** Immutable input snapshot; Ownership-preserving handoff
- **Qualification obligations:** Alias/replacement/late-failure controls; No retained frontend/LLVM borrowers
- **Retained evidence:** [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** Physical file identity is not immutable content identity; Historical evidence applicability differs from current artifact compatibility
- **Missing work:** BUILD semantic/snapshot/unit identities when caching is introduced
- **Recommended next action:** Keep publication protection separate from future semantic artifact identity

### BUILD-08

**Dependency tracking**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Model or reference evidence |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md); [docs/binary-transformation.md](../../../binary-transformation.md)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/group_analysis.cpp](../../../../compiler/src/lift/group_analysis.cpp)
- **Supported profile:** Current in-memory recovery/proof dependencies; proposed complete semantic snapshot and cross-unit inventory
- **Explicit exclusions:** Persistent complete dependency graph; Safe reuse inferred from unchanged function bytes
- **Prerequisites:** Stable entry/module identities; Positive and negative recovery dependencies; Service/CPU/MEM contracts
- **Qualification obligations:** Changing roots, caller facts, omitted edges, runtime ABI, target or policy invalidates affected consumers
- **Retained evidence:** [docs/research/compilation-unit-decisions.md](../../compilation-unit-decisions.md); [docs/research/block-recovery/rec1a.md](../../block-recovery/rec1a.md)
- **Evidence limitations:** Research invalidation controls are not a production cache
- **Missing work:** Owned summary extraction and complete dependency publication
- **Recommended next action:** Start conservative whole-request invalidation; refine only when profiling justifies it

### BUILD-09

**Partial recompilation**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/compilation-unit-architecture.md](../../compilation-unit-architecture.md); [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** No production incremental compilation or reusable per-unit artifacts
- **Explicit exclusions:** Reusing native code by RVA or mtime; Runtime code replacement
- **Prerequisites:** Unit identity and assembly contract; Dependency validity; Persistent complete products
- **Qualification obligations:** Change-by-change cache misses/hits; Interrupted/resumed equivalence; Concurrency-safe publication
- **Retained evidence:** [docs/research/compilation-scalability-architecture.md](../../compilation-scalability-architecture.md); [docs/research/pcrecomp/ecosystem-preservation-build.md](../../pcrecomp/ecosystem-preservation-build.md)
- **Evidence limitations:** External chunking/rebuild anecdotes do not qualify Forge reuse
- **Missing work:** BUILD.3 after serial units
- **Recommended next action:** Do not add a cache before correct serial decomposition; first measure cold rebuild cost

### BUILD-10

**Artifact invalidation**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Absent |
| Qualification | Model or reference evidence |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md); [docs/binary-transformation.md](../../../binary-transformation.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** Conservative dependency rules are specified; production has no persistent artifact reuse to invalidate
- **Explicit exclusions:** Fine-grained semantic reuse; Equal derived bytes automatically equivalent provenance
- **Prerequisites:** Compiler/runtime/toolchain/target and semantic input identities
- **Qualification obligations:** Changed input, target, observer, provider and plan controls; Missing or stale artifact rejection
- **Retained evidence:** [docs/research/binary-modification/patch1/validation-patch1a.md](../../binary-modification/patch1/validation-patch1a.md); [docs/research/compilation-unit-decisions.md](../../compilation-unit-decisions.md)
- **Evidence limitations:** PATCH provenance model does not implement BUILD cache invalidation
- **Missing work:** Production BUILD artifact manifest and reuse policy
- **Recommended next action:** Preserve conservative recompile behavior until each reused dependency is explicit

### BUILD-11

**Reproducible publication**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Supplemental host evidence; Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/compilation-backend-lifetimes.md](../../compilation-backend-lifetimes.md); [docs/program-architecture.md](../../../program-architecture.md)
- **Production location or explicit absence:** [compiler/src/output/publication.cpp](../../../../compiler/src/output/publication.cpp); [compiler/src/output/executable.cpp#L135](../../../../compiler/src/output/executable.cpp#L135); [compiler/src/output/build_environment.cpp](../../../../compiler/src/output/build_environment.cpp)
- **Supported profile:** Private staging and checked rename publish one verified result; handoff permits one attempt
- **Explicit exclusions:** Power-loss durability guarantee; Hostile concurrent path transaction; Multi-artifact resume protocol; Universal byte-identical signed package
- **Prerequisites:** Same-filesystem staging; Verified target/archive/object
- **Qualification obligations:** Write/close/replacement failure keeps prior output; Cleanup and alias rechecks; Exact inputs and producer recorded
- **Retained evidence:** [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** Existing contract openly excludes directory-pinned hostile-writer atomicity and crash durability; Paired identical objects do not establish all-build reproducibility
- **Missing work:** Packaging/dependency manifests and interruptions when consumer exists
- **Recommended next action:** Keep atomic visibility claim scoped; specify durability separately for persistent reuse

### BUILD-12

**Memory-budgeted compilation**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/compilation-resource-model.md](../../compilation-resource-model.md); [docs/research/compilation-scalability.md](../../compilation-scalability.md)
- **Production location or explicit absence:** [compiler/src/compilation_profile.cpp](../../../../compiler/src/compilation_profile.cpp); [compiler/src/output/executable.cpp](../../../../compiler/src/output/executable.cpp)
- **Supported profile:** Historical measured process groups and a bounded research driver; current source releases owners before external backends
- **Explicit exclusions:** Production hard memory budget; Parallel resource scheduler; Bound on global analysis or linker
- **Prerequisites:** Measured global/frontend/support/unit/backend/linker terms; Oversize/cancellation policy
- **Qualification obligations:** Time-indexed ownership and actual process-group measurements; Budget exhaustion retains failure
- **Retained evidence:** [docs/research/compilation-scalability/native-2eeb9eb-evidence.zip](../../compilation-scalability/native-2eeb9eb-evidence.zip); [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** RSS sampling is approximate, not unique physical memory or a hard bound; Release events do not imply allocator reclamation
- **Missing work:** End-to-end budget model on actual workload; Serial unit measurements
- **Recommended next action:** Measure the first blocked workload and separate frontend, O2 and linker limits before scheduling parallel jobs

### BUILD-13

**Large-binary scalability**

| Dimension | Assessment |
|---|---|
| Architecture | Investigated |
| Implementation | Partial implementation |
| Qualification | Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Required for complex applications |

- **Authoritative architecture / investigated source:** [docs/research/compilation-scalability.md](../../compilation-scalability.md); [docs/research/compilation-resource-model.md](../../compilation-resource-model.md)
- **Production location or explicit absence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp); [compiler/src/lift/call_flow.cpp](../../../../compiler/src/lift/call_flow.cpp); [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp)
- **Supported profile:** Historical synthetic connected workloads reached 99, 995 recovered instructions at O0; current larger real application closure unqualified
- **Explicit exclusions:** Million-instruction success; Commercial-game memory/time estimates; Native execution inferred from compilation
- **Prerequisites:** Recovery/admission fit; Bounded analysis; Partitioned compilation as warranted
- **Qualification obligations:** Actual recovered counts, topology, full outcomes, RSS/disk/CPU and admitted semantic comparison
- **Retained evidence:** [docs/research/compilation-scalability/native-2eeb9eb-summary.json](../../compilation-scalability/native-2eeb9eb-summary.json); [docs/research/compilation-scalability/native-2eeb9eb-evidence.zip](../../compilation-scalability/native-2eeb9eb-evidence.zip); [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip)
- **Evidence limitations:** Several roughly 10k O2 graph workloads hit 30-second experimental cutoff; Wide group-analysis growth is observed; asymptotic attribution remains unmeasured
- **Missing work:** BUILD.A1 attribution; Representative nonsynthetic admission corpus
- **Recommended next action:** Instrument a bounded blocked workload before choosing an analysis rewrite; do not extrapolate commercial feasibility

## Cross-cutting qualification

### CPU-21

**Instruction-form obligation accounting**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md](../../../instruction-qualification.md); [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json); [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json)
- **Production location or explicit absence:** [tests/differential/qualification.py](../../../../tests/differential/qualification.py); [tests/differential/qualification_observations.py](../../../../tests/differential/qualification_observations.py)
- **Supported profile:** 26 forms: 6 instruction, 8 sequence, 12 observation; 139 obligations; 207 retained contracts, 18 active at baseline
- **Explicit exclusions:** Whole-ISA denominator and retrospective certification
- **Prerequisites:** Reviewed form scope, mandatory configurations, owner-validated execution evidence
- **Qualification obligations:** All mandatory cells remain represented; optional passes cannot hide required failures; observations do not become instruction qualification
- **Retained evidence:** [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json); [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json)
- **Evidence limitations:** Structural audit passed with all 18 active identities unchanged; absent execution inputs in this invocation explain unqualified/unknown statuses, not native failure
- **Missing work:** Remaining scope and evidence limits are explicit above
- **Recommended next action:** Fresh current owner receipts can close bounded CI claims; maintain explicit debt for broader forms

### CPU-22

**Independent reference execution and exact provenance**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Supplemental host evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md](../../../instruction-qualification.md); [docs/research/cpu3c-reference-independence.md](../../cpu3c-reference-independence.md); [docs/research/cpu3f-scalability/correction/README.md](../../cpu3f-scalability/correction/README.md)
- **Production location or explicit absence:** [tests/differential/campaign_evidence.py](../../../../tests/differential/campaign_evidence.py); [tests/differential/campaign_execution.py](../../../../tests/differential/campaign_execution.py); [docs/research/guest-instruction-qualification/execution_evidence.py](../../guest-instruction-qualification/execution_evidence.py)
- **Supported profile:** Prepared PE/reference bodies precede Forge; exact GNU object/extraction/symbol/link/executable chain and per-backend failures retained
- **Explicit exclusions:** Cryptographic execution attestation and universal independent oracle
- **Prerequisites:** Original source/template/tool/body/context identity and committed source history
- **Qualification obligations:** Missing producer or reference must not suppress independent work; equivalent-output cross-template substitution must reject
- **Retained evidence:** [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz); [docs/research/cpu3f-scalability/correction/validation/test_campaign_evidence.log.gz](../../cpu3f-scalability/correction/validation/test_campaign_evidence.log.gz)
- **Evidence limitations:** Four raw report records inspected; fourteen preparation controls rerun; full original native/Windows artifact replay not repeated
- **Missing work:** Remaining scope and evidence limits are explicit above
- **Recommended next action:** Keep backend independence and exact object provenance; add a new oracle only for a claim current references cannot establish

### CPU-23

**Deterministic and seeded campaign generation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Prototype |
| Qualification | Supplemental host evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md](../../../instruction-qualification.md); [docs/research/cpu3f-scalability/README.md](../../cpu3f-scalability/README.md)
- **Production location or explicit absence:** [tests/differential/campaign.py](../../../../tests/differential/campaign.py); [tests/differential/campaign_execution.py](../../../../tests/differential/campaign_execution.py)
- **Supported profile:** Deterministic boundary sets, retained seeds/inputs and bounded MOV/LEA sequence templates reuse seven original probes plus two sequence variants
- **Explicit exclusions:** General instruction generator/fuzzer and automatic widening of reviewed observation contracts
- **Prerequisites:** Explicit valid input domain and independent formulas
- **Qualification obligations:** Reproducibility, boundary coverage, exact ordered samples, per-configuration observations and limits
- **Retained evidence:** [docs/research/cpu3f-scalability/campaign-evidence.tar.xz](../../cpu3f-scalability/campaign-evidence.tar.xz); [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz)
- **Evidence limitations:** Historical Linux measurements only; generated domains deliberately contribute zero qualification cells
- **Missing work:** Remaining scope and evidence limits are explicit above
- **Recommended next action:** Reassess a single useful expanded claim before making bounded campaigns required; keep larger campaigns opt-in

### CPU-24

**Failure reproduction and reduction**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Prototype |
| Qualification | Supplemental host evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/cpu3f-scalability/README.md#failure-retention-and-bounded-reduction](../../cpu3f-scalability/README.md#failure-retention-and-bounded-reduction)
- **Production location or explicit absence:** [tests/differential/campaign.py](../../../../tests/differential/campaign.py); [tests/differential/campaign_execution.py](../../../../tests/differential/campaign_execution.py); [tests/differential/campaign_evidence.py](../../../../tests/differential/campaign_evidence.py)
- **Supported profile:** Retains original failing inputs/categories and bounded same-category operand reduction with raw observations
- **Explicit exclusions:** Arbitrary instruction-sequence minimization, distributed flake reduction and all failure classes
- **Prerequisites:** Deterministic replay and category-preserving comparison
- **Qualification obligations:** Negative controls cannot change failure meaning; original remains retained; unavailable backend remains unavailable
- **Retained evidence:** [docs/research/cpu3f-scalability/campaign-retention.json](../../cpu3f-scalability/campaign-retention.json); [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz)
- **Evidence limitations:** Reduction controls establish bounded diagnostics, not new target correctness or general fuzzer effectiveness
- **Missing work:** Remaining scope and evidence limits are explicit above
- **Recommended next action:** Apply to concrete regressions; extend reduction only after the current bounded mechanism cannot isolate a real failure

### CPU-25

**Observation contracts, historical replay and source invalidation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Structural checks only; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md#reviewed-ordinary-observation-contracts](../../../instruction-qualification.md#reviewed-ordinary-observation-contracts); [docs/research/evidence-revisions.md](../../evidence-revisions.md)
- **Production location or explicit absence:** [tests/differential/qualification_observations.py](../../../../tests/differential/qualification_observations.py); [docs/research/evidence_revisions.py](../../evidence_revisions.py); [tests/differential/campaign_evidence.py](../../../../tests/differential/campaign_evidence.py)
- **Supported profile:** Immutable prior contracts and explicit successors; invocation-local hashing; historical integrity, source applicability and fresh qualification remain distinct
- **Explicit exclusions:** Source digest equality as automatic semantic review or current execution proof
- **Prerequisites:** Complete dependency scope, retained original Git objects and reviewable transitions
- **Qualification obligations:** Dirty/same-time edits, missing history, changed observer and stale source must not reuse prior success
- **Retained evidence:** [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json); [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json); [docs/research/cpu3f-scalability/correction/producer.bundle](../../cpu3f-scalability/correction/producer.bundle)
- **Evidence limitations:** Current active contracts match, but archived CPU.3a inventory has 11 changed scoped files and CPU.3f.1 captures have 10 changed dependencies at baseline
- **Missing work:** Remaining scope and evidence limits are explicit above
- **Recommended next action:** Keep history intact; narrow dependency coupling only through reviewed consumer boundaries, never by deleting conservative scope merely to restore a pass

### CPU-26

**Qualification scalability and evidence retention**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Implemented for a bounded profile |
| Qualification | Supplemental host evidence; Structural checks only |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/research/cpu3f-scalability/accounting/README.md](../../cpu3f-scalability/accounting/README.md); [docs/research/cpu3f-scalability/README.md](../../cpu3f-scalability/README.md)
- **Production location or explicit absence:** [tests/differential/qualification.py](../../../../tests/differential/qualification.py); [tests/differential/qualification_observations.py](../../../../tests/differential/qualification_observations.py); [docs/research/evidence_revisions.py](../../evidence_revisions.py)
- **Supported profile:** Operation-local shared source hashing and batched Git reads; bounded synthetic scaling and real Linux operand campaigns measured
- **Explicit exclusions:** Whole-ISA cost model, commercial-scale state/fault coverage and persistent success caches
- **Prerequisites:** Stable scope/count denominator and resource instrumentation
- **Qualification obligations:** Cost scales independently in claims, required cells, active contracts, history and retained observations; unchanged correctness controls
- **Retained evidence:** [docs/research/cpu3f-scalability/accounting/retention.json](../../cpu3f-scalability/accounting/retention.json); [docs/research/cpu3f-scalability/campaign-retention.json](../../cpu3f-scalability/campaign-retention.json)
- **Evidence limitations:** Historical measured inventory differs from baseline 207 contracts; current source snapshot counts and lightweight structural timing are not a scaling benchmark
- **Missing work:** Remaining scope and evidence limits are explicit above
- **Recommended next action:** Track contract churn, review effort and runner cost as well as evaluator time; use the next application to bound semantic coverage demand

## Composition and operational requirements

### INT-01

**Guest/native/build-host composition and future extensibility**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Supplemental host evidence |
| Application relevance | Future extensibility |

- **Authoritative architecture / investigated source:** [docs/guest-architecture.md](../../../guest-architecture.md); [docs/host-architecture.md](../../../host-architecture.md); [docs/research/guest-composition-current-walkthroughs.md](../../guest-composition-current-walkthroughs.md)
- **Production location or explicit absence:** [compiler/src/target/configuration.cpp](../../../../compiler/src/target/configuration.cpp); [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp); [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h)
- **Supported profile:** Single Windows AMD64 guest and Darwin ARM64 native target; native-target boundary implemented, ARCH.4 guest composition not implemented
- **Explicit exclusions:** Second guest ISA/platform/host; Generic registry without consumer
- **Prerequisites:** Independent machine/ABI/platform/content/native-target identities
- **Qualification obligations:** Reject mixed/contradictory configurations; Preserve current guest/native data widths and ownership
- **Retained evidence:** [docs/research/host-portability/host1a-validation.md](../../host-portability/host1a-validation.md); [docs/research/guest-composition-scenarios.md](../../guest-composition-scenarios.md)
- **Evidence limitations:** Walkthroughs and representation checks do not qualify another target
- **Missing work:** Owner decision on ARCH.3/4 proposals
- **Recommended next action:** Adopt only current-consumer seams during INT.2; retain alternate targets as architectural checks

### INT-02

**Reproducible precompilation binary transformation**

| Dimension | Assessment |
|---|---|
| Architecture | Proposed |
| Implementation | Research model only |
| Qualification | Model or reference evidence; Supplemental host evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/binary-transformation.md](../../../binary-transformation.md)
- **Production location or explicit absence:** Absent from the inspected production implementation; research/reference mechanisms are listed separately.
- **Supported profile:** PATCH.1 finite data/whole-MOV edit model, exact plan/provenance and reviewed negative controls
- **Explicit exclusions:** Production transformed-image input; Runtime mutation; Function substitution; General mod/plugin scripts
- **Prerequisites:** Owned derived snapshot; Ordinary PE/REC/CPU admission; Applicable MEM.G10 sealing; BUILD publication
- **Qualification obligations:** Original/reference/modified/preservation comparison; Equal-content cross-plan provenance rejection; Bounded pre-admission work
- **Retained evidence:** [docs/research/binary-modification/patch1/validation-patch1a.md](../../binary-modification/patch1/validation-patch1a.md); [docs/research/binary-modification/patch1/evidence/linux-amd64-v2/report.json](../../binary-modification/patch1/evidence/linux-amd64-v2/report.json)
- **Evidence limitations:** Linux research model is not actual Forge admission or native original/modified execution; The canonical header says proposed for adoption while body adoption is subject to review; INT.2 should reconcile authority explicitly
- **Missing work:** PATCH.2 production integration and native qualification
- **Recommended next action:** Choose a concrete immutable pre-build edit use case; consume MEM/REC owners rather than creating a parallel authority

### INT-03

**Application observation, checkpoints and failure diagnosis**

| Dimension | Assessment |
|---|---|
| Architecture | Investigated |
| Implementation | Partial implementation |
| Qualification | Independent differential evidence; No applicable evidence |
| Application relevance | Required for ordinary applications |

- **Authoritative architecture / investigated source:** [docs/testing.md](../../../testing.md); [docs/research/daisy-comparative-investigation.md#6-app1--specify-reproducible-application-scenarios](../../daisy-comparative-investigation.md#6-app1--specify-reproducible-application-scenarios)
- **Production location or explicit absence:** [tests/differential/manifests.py](../../../../tests/differential/manifests.py); [tests/differential/native.py](../../../../tests/differential/native.py); [compiler/src/diagnostic.cpp](../../../../compiler/src/diagnostic.cpp)
- **Supported profile:** Existing finite fixture outputs, tagged fault/effect observations and diagnostics; no retained named-application scenario suite
- **Explicit exclusions:** Long-duration scenario coverage; Full guest-to-native debugger or crash mapping
- **Prerequisites:** Versioned workload and input identity; Independent expected state at multiple points
- **Qualification obligations:** Startup/work/failure/shutdown checkpoints; A wrong late result must fail independently; Output and resource growth recorded
- **Retained evidence:** [docs/research/cpu3e-memory-fault-readiness.md](../../cpu3e-memory-fault-readiness.md); [docs/research/daisy-comparative-investigation.md](../../daisy-comparative-investigation.md)
- **Evidence limitations:** Finite fixture passes do not establish save/reload, long-play, GUI or concurrency behavior
- **Missing work:** First bounded real workload scenario and late-error controls
- **Recommended next action:** Bring a small immutable console workload scenario forward; use existing manifest/evidence owners

### INT-04

**Application distribution and native dependency packaging**

| Dimension | Assessment |
|---|---|
| Architecture | Not investigated |
| Implementation | Absent |
| Qualification | No applicable evidence |
| Application relevance | Required for selected application classes |

- **Authoritative architecture / investigated source:** [docs/host-architecture.md](../../../host-architecture.md); [docs/licensing.md](../../../licensing.md)
- **Production location or explicit absence:** [compiler/src/output/darwin.cpp](../../../../compiler/src/output/darwin.cpp)
- **Supported profile:** Standalone Mach-O output and inspected archive/deployment contracts; no audited app-bundle distribution pipeline
- **Explicit exclusions:** A qualified notarized bundle; General entitlements or dependency redistribution; Turnkey commercial game package
- **Prerequisites:** Chosen deployment profile; Exact native providers and notices; App lifecycle and assets
- **Qualification obligations:** Fresh-machine load/run; Dependency identity; Signing/deployment failure separation
- **Retained evidence:** None claimed for this bounded row.
- **Evidence limitations:** Linker-generated signing, if present, would not establish packaging policy; No distribution experiment was performed
- **Missing work:** Package manifest, supported deployment and update contract when first app needs it
- **Recommended next action:** Defer broad packaging; define one runnable app bundle only after a GUI/provider consumer exists

### INT-05

**Provider reuse suitability and supply identity**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Partial implementation |
| Qualification | Model or reference evidence; Supplemental host evidence |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md); [docs/research/runtime-component-sourcing-research.md](../../runtime-component-sourcing-research.md); [docs/licensing.md](../../../licensing.md)
- **Production location or explicit absence:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h); [compiler/src/output/darwin.cpp](../../../../compiler/src/output/darwin.cpp)
- **Supported profile:** Reviewed native service catalogue and archive identities; separately scoped upstream leaf/stateful experiments
- **Explicit exclusions:** Drop-in Wine/DXVK/SDL or arbitrary CRT substitution; Source availability implying rights or semantic equivalence
- **Prerequisites:** Guest/native ABI bridge; Pointer/handle/lifetime authority; Compatible license and transitive dependencies
- **Qualification obligations:** Exact provider source/build identity and effects; Cross-boundary fault/callback/error checks
- **Retained evidence:** [docs/research/runtime-leaf-qualification/README.md](../../runtime-leaf-qualification/README.md); [docs/research/runtime-stateful-qualification.md](../../runtime-stateful-qualification.md)
- **Evidence limitations:** Algorithm equivalence can exclude return-value/fault semantics; No GUI/graphics provider was integrated or tested
- **Missing work:** A bounded adapter and qualification contract per selected provider
- **Recommended next action:** Reuse native algorithms through the existing service boundary; choose exact inputs and validate stateful edges before expanding

### INT-06

**Qualification closure and runner operation**

| Dimension | Assessment |
|---|---|
| Architecture | Accepted |
| Implementation | Partial implementation |
| Qualification | Structural checks only; Native production-target evidence; Evidence applicability unresolved |
| Application relevance | Foundational |

- **Authoritative architecture / investigated source:** [docs/instruction-qualification.md](../../../instruction-qualification.md); [docs/testing.md](../../../testing.md); [docs/research/evidence-revisions.md](../../evidence-revisions.md)
- **Production location or explicit absence:** [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml); [tests/differential/qualification.py](../../../../tests/differential/qualification.py); [docs/research/evidence_revisions.py](../../evidence_revisions.py)
- **Supported profile:** Named incremental acceptance gates, historical evidence replay, three ordinary macOS allocations and independent stage outcomes
- **Explicit exclusions:** All admitted forms retrospectively qualified; A green PR proving every architecture gate; Draft PR exempt from full CI
- **Prerequisites:** Source-applicable observer/producer/reference identities; Available native and Windows reference environments
- **Qualification obligations:** Failed/missing/blocked evidence remains visible; Required named claims and complete inventory; Historical facts preserved under source changes
- **Retained evidence:** [docs/research/cpu3f-scalability/correction/README.md](../../cpu3f-scalability/correction/README.md); [docs/research/compilation-validation-reliability.md](../../compilation-validation-reliability.md)
- **Evidence limitations:** Large historical contract growth and broad build-source coupling require explicit maintenance budget; Current baseline push run was still in progress when first inspected
- **Missing work:** Per-profile closure handoff and evidence-budget measurements
- **Recommended next action:** Reconcile a concrete production profile in INT.2; narrow source scopes only through reviewed dependencies, and coordinate docs-only PR CI
