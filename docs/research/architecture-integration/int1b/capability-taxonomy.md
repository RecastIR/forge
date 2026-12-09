# Capability taxonomy

This is a **132-row audit inventory** for `9f292d082051d93e8e5ef4d34335fce8ecc363fc`, not a replacement capability registry. It spans the complete guest binary lifecycle and includes the user-requested minimum taxonomy plus discovered loader-policy, definedness, qualification, composition, observation and distribution obligations. The same mechanism may appear at more than one layer: binary transformation admission, transformation implementation and compiled-artifact invalidation are different responsibilities with linked evidence.

Each leaf below links to one independently assessed row in the [maturity matrix](capability-matrix.md). The four maturity dimensions are never combined into a percentage. Dependencies are identified in the row, the [application ladder](application-readiness.md) and the [missing-research register](missing-research.md).

## Lifecycle hierarchy

### 1. Binary admission and interpretation

- [BIN-01 — PE loading and validation](capability-matrix.md#bin-01).
- [BIN-02 — Guest machine, platform and ABI selection](capability-matrix.md#bin-02).
- [BIN-03 — Image identity and byte authority](capability-matrix.md#bin-03).
- [BIN-04 — Relocations](capability-matrix.md#bin-04).
- [BIN-05 — Imports and imported function binding](capability-matrix.md#bin-05).
- [BIN-06 — Executable regions and content stability](capability-matrix.md#bin-06).
- [BIN-07 — Architecture feature admission](capability-matrix.md#bin-07).
- [BIN-08 — Unsupported-profile rejection and diagnostics](capability-matrix.md#bin-08).
- [BIN-09 — Binary transformations](capability-matrix.md#bin-09).
- [BIN-10 — Multiple images and module composition](capability-matrix.md#bin-10).
- [BIN-11 — Loader metadata, resource directories and startup policy](capability-matrix.md#bin-11).
- [BIN-12 — Large PE input and adversarial metadata budgets](capability-matrix.md#bin-12).

### 2. Code recovery

- [REC-01 — Instruction decoding](capability-matrix.md#rec-01).
- [REC-02 — Entry discovery](capability-matrix.md#rec-02).
- [REC-03 — Function recovery](capability-matrix.md#rec-03).
- [REC-04 — Shared blocks across function views](capability-matrix.md#rec-04).
- [REC-05 — Overlapping instruction interpretations](capability-matrix.md#rec-05).
- [REC-06 — Control-flow recovery](capability-matrix.md#rec-06).
- [REC-07 — Direct calls and direct tail transfers](capability-matrix.md#rec-07).
- [REC-08 — Indirect calls](capability-matrix.md#rec-08).
- [REC-09 — Indirect branches](capability-matrix.md#rec-09).
- [REC-10 — Jump tables](capability-matrix.md#rec-10).
- [REC-11 — Function pointers and pointer identity](capability-matrix.md#rec-11).
- [REC-12 — Guest callbacks](capability-matrix.md#rec-12).
- [REC-13 — Unwind metadata interpretation](capability-matrix.md#rec-13).
- [REC-14 — Exception-related control flow](capability-matrix.md#rec-14).
- [REC-15 — Recovery completeness and rejection](capability-matrix.md#rec-15).
- [REC-16 — Persistent recovered-code identity and invalidation](capability-matrix.md#rec-16).

### 3. CPU semantics

- [CPU-01 — Architectural registers](capability-matrix.md#cpu-01).
- [CPU-02 — Subregister behavior](capability-matrix.md#cpu-02).
- [CPU-03 — Arithmetic flags and direction flag](capability-matrix.md#cpu-03).
- [CPU-04 — Integer operations](capability-matrix.md#cpu-04).
- [CPU-05 — Floating-point operations and environment](capability-matrix.md#cpu-05).
- [CPU-06 — SIMD and vector operations](capability-matrix.md#cpu-06).
- [CPU-07 — x87](capability-matrix.md#cpu-07).
- [CPU-08 — Address calculation](capability-matrix.md#cpu-08).
- [CPU-09 — Stack operations](capability-matrix.md#cpu-09).
- [CPU-10 — Control transfer](capability-matrix.md#cpu-10).
- [CPU-11 — String instructions](capability-matrix.md#cpu-11).
- [CPU-12 — Partial effects](capability-matrix.md#cpu-12).
- [CPU-13 — Fault behavior](capability-matrix.md#cpu-13).
- [CPU-14 — Atomic operations](capability-matrix.md#cpu-14).
- [CPU-15 — Memory ordering](capability-matrix.md#cpu-15).
- [CPU-16 — Guest-visible CPU identification and feature queries](capability-matrix.md#cpu-16).
- [CPU-17 — Instruction-sequence correctness](capability-matrix.md#cpu-17).
- [CPU-18 — Architectural definedness versus LLVM poison/undef](capability-matrix.md#cpu-18).
- [CPU-19 — Scalar memory extent and instruction access semantics](capability-matrix.md#cpu-19).
- [CPU-20 — Privileged/system-call instructions and machine environment](capability-matrix.md#cpu-20).

### 4. Guest memory

- [MEM-01 — Address-space identity and allocation/backing/view incarnation](capability-matrix.md#mem-01).
- [MEM-02 — Reservation and address-space placement](capability-matrix.md#mem-02).
- [MEM-03 — Commitment and commitment accounting](capability-matrix.md#mem-03).
- [MEM-04 — Decommitment and recommitment](capability-matrix.md#mem-04).
- [MEM-05 — Page protection and memory query](capability-matrix.md#mem-05).
- [MEM-06 — Guard pages and stack-fault retry](capability-matrix.md#mem-06).
- [MEM-07 — Native backing ownership and host-page independence](capability-matrix.md#mem-07).
- [MEM-08 — Guest-to-host address translation and scalar access](capability-matrix.md#mem-08).
- [MEM-09 — Aliasing and canonical byte state](capability-matrix.md#mem-09).
- [MEM-10 — Shared memory and interprocess mappings](capability-matrix.md#mem-10).
- [MEM-11 — Mapped files and file-backed views](capability-matrix.md#mem-11).
- [MEM-12 — Stack geometry, stack growth and uninitialized-byte profile](capability-matrix.md#mem-12).
- [MEM-13 — Heap allocation and reuse](capability-matrix.md#mem-13).
- [MEM-14 — Executable-content stability](capability-matrix.md#mem-14).
- [MEM-15 — Fault attribution and partial effects](capability-matrix.md#mem-15).
- [MEM-16 — Concurrent memory access and Windows ordering](capability-matrix.md#mem-16).
- [MEM-17 — Resource exhaustion and runtime memory scalability](capability-matrix.md#mem-17).

### 5. Guest execution

- [EXEC-01 — Managed process creation and guest child processes](capability-matrix.md#exec-01).
- [EXEC-02 — Guest entry and entry-return result semantics](capability-matrix.md#exec-02).
- [EXEC-03 — Runtime initialization](capability-matrix.md#exec-03).
- [EXEC-04 — Activation admission and invocation identity](capability-matrix.md#exec-04).
- [EXEC-05 — Calls, returns and native/guest stack correspondence](capability-matrix.md#exec-05).
- [EXEC-06 — Guest thread identity and per-thread architectural state](capability-matrix.md#exec-06).
- [EXEC-07 — TLS and guest TEB/TIB](capability-matrix.md#exec-07).
- [EXEC-08 — Synchronization and waits](capability-matrix.md#exec-08).
- [EXEC-09 — Process termination and CRT cleanup](capability-matrix.md#exec-09).
- [EXEC-10 — Fault propagation and primary-outcome retention](capability-matrix.md#exec-10).
- [EXEC-11 — Structured exception handling and exception delivery](capability-matrix.md#exec-11).
- [EXEC-12 — Stack unwinding and nonlocal transfers](capability-matrix.md#exec-12).
- [EXEC-13 — Callbacks and reentry](capability-matrix.md#exec-13).
- [EXEC-14 — Concurrent guest execution](capability-matrix.md#exec-14).
- [EXEC-15 — Resource retirement and occurrence close](capability-matrix.md#exec-15).

### 6. Runtime and operating-system compatibility

- [OS-01 — CRT startup and termination compatibility](capability-matrix.md#os-01).
- [OS-02 — Runtime provider selection and composition](capability-matrix.md#os-02).
- [OS-03 — Imported function and data binding](capability-matrix.md#os-03).
- [OS-04 — Guest resource handles and native resources](capability-matrix.md#os-04).
- [OS-05 — Dynamic modules and loader services](capability-matrix.md#os-05).
- [OS-06 — Filesystem operations and path namespace](capability-matrix.md#os-06).
- [OS-07 — Networking and Winsock](capability-matrix.md#os-07).
- [OS-08 — Time and clocks](capability-matrix.md#os-08).
- [OS-09 — Randomness and entropy services](capability-matrix.md#os-09).
- [OS-10 — Environment, command line and encoding](capability-matrix.md#os-10).
- [OS-11 — Console and standard streams](capability-matrix.md#os-11).
- [OS-12 — Registry](capability-matrix.md#os-12).
- [OS-13 — Process and thread APIs](capability-matrix.md#os-13).
- [OS-14 — Asynchronous I/O and retained operations](capability-matrix.md#os-14).
- [OS-15 — Timers and wait objects](capability-matrix.md#os-15).
- [OS-16 — Other guest OS services, COM and security/process environment](capability-matrix.md#os-16).
- [OS-17 — Error, status and result conventions](capability-matrix.md#os-17).

### 7. Application-facing capabilities

- [APP-01 — Windowing](capability-matrix.md#app-01).
- [APP-02 — Input](capability-matrix.md#app-02).
- [APP-03 — Graphics](capability-matrix.md#app-03).
- [APP-04 — Audio](capability-matrix.md#app-04).
- [APP-05 — Display management](capability-matrix.md#app-05).
- [APP-06 — Application event processing](capability-matrix.md#app-06).
- [APP-07 — Graphics API translation/provider integration](capability-matrix.md#app-07).
- [APP-08 — Media and resource loading](capability-matrix.md#app-08).
- [APP-09 — Long-duration execution and bounded shutdown](capability-matrix.md#app-09).
- [APP-10 — Multi-threaded application behavior](capability-matrix.md#app-10).

### 8. Compilation and publication

- [BUILD-01 — LLVM IR generation](capability-matrix.md#build-01).
- [BUILD-02 — Native target lowering](capability-matrix.md#build-02).
- [BUILD-03 — Optimization correctness](capability-matrix.md#build-03).
- [BUILD-04 — Compilation-unit decomposition](capability-matrix.md#build-04).
- [BUILD-05 — Native object generation](capability-matrix.md#build-05).
- [BUILD-06 — Native linking](capability-matrix.md#build-06).
- [BUILD-07 — Artifact and input publication identity](capability-matrix.md#build-07).
- [BUILD-08 — Dependency tracking](capability-matrix.md#build-08).
- [BUILD-09 — Partial recompilation](capability-matrix.md#build-09).
- [BUILD-10 — Artifact invalidation](capability-matrix.md#build-10).
- [BUILD-11 — Reproducible publication](capability-matrix.md#build-11).
- [BUILD-12 — Memory-budgeted compilation](capability-matrix.md#build-12).
- [BUILD-13 — Large-binary scalability](capability-matrix.md#build-13).

### 9. Cross-cutting qualification

- [CPU-21 — Instruction-form obligation accounting](capability-matrix.md#cpu-21).
- [CPU-22 — Independent reference execution and exact provenance](capability-matrix.md#cpu-22).
- [CPU-23 — Deterministic and seeded campaign generation](capability-matrix.md#cpu-23).
- [CPU-24 — Failure reproduction and reduction](capability-matrix.md#cpu-24).
- [CPU-25 — Observation contracts, historical replay and source invalidation](capability-matrix.md#cpu-25).
- [CPU-26 — Qualification scalability and evidence retention](capability-matrix.md#cpu-26).

### 10. Composition and operational requirements

- [INT-01 — Guest/native/build-host composition and future extensibility](capability-matrix.md#int-01).
- [INT-02 — Reproducible precompilation binary transformation](capability-matrix.md#int-02).
- [INT-03 — Application observation, checkpoints and failure diagnosis](capability-matrix.md#int-03).
- [INT-04 — Application distribution and native dependency packaging](capability-matrix.md#int-04).
- [INT-05 — Provider reuse suitability and supply identity](capability-matrix.md#int-05).
- [INT-06 — Qualification closure and runner operation](capability-matrix.md#int-06).

## Ownership and reuse

The hierarchy describes obligations, not a demand for Forge-owned implementations. Container parsing and instruction decoding can use existing libraries; LLVM supplies native optimization/lowering within its semantics; native providers may supply filesystem, networking, window, graphics, audio or cryptographic mechanisms. Forge still needs explicit guest-visible policy, ABI conversion, lifetime, fault/error, identity and observation contracts for each admitted boundary.

Existing service catalogue, guest memory, execution, provider, HOST and BUILD owners remain authoritative. No new subsystem or active work track is created here. Proposed APP ownership in findings identifies a missing integration responsibility for maintainer assignment.

## Significant refinements beyond the minimum list

- Loader policy includes delay imports, static TLS, resource directories, initialization and malformed-image resource budgets; reading a directory is different from executing its semantics.
- CPU state includes definedness, partial-byte origins, FP control/status, feature enablement and privileged/system operations; an opcode mnemonic is too coarse a support claim.
- Execution includes host cleanup failures and primary guest outcome preservation, selected-function results versus PE process status, and eventual callback/thread affinity.
- Memory separates virtual reservation, commitment accounting, native residency, backing identity, aliases and authority after retirement.
- Qualification is an operational capability with independent producer identity, completeness, source applicability, negative controls, reproducibility and runner capacity.
- Application readiness includes checkpoints, input replay, late effects, provider selection, assets and deployment. A correct isolated instruction or a linked Mach-O artifact does not cover these obligations.
