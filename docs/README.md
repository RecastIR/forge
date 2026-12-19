# Forge documentation

[Forge](../README.md) inspects and experimentally recompiles Windows x64 binaries
for Apple Silicon.

## Use Forge

- [Getting started](getting-started.md) builds Forge and runs the bundled Windows console fixture as a native program.
- [Building](building.md) covers LLVM, Conan, presets, alternate build trees, and troubleshooting.
- [CLI reference](cli-reference.md) lists arguments, defaults, and exit codes.
- [Inspection and function discovery](inspection.md) explains PE metadata, static dependency resolution, and unwind-backed function ranges.
- [Lifting](lifting.md) covers function-to-IR and executable workflows and their support boundaries.
- [Diagnostics](diagnostics.md) documents report schemas, readiness evidence, and failure codes.
- [Licensing](licensing.md) covers notices, third-party material, and distribution.

## Develop or embed Forge

- [Program architecture](program-architecture.md) describes pipeline stages, recovery, guest memory, and compiler interfaces.
- [Host platform contracts](host-architecture.md) separates guest interpretation, native target and build-machine responsibilities, native ABI/product validation, and runtime host mechanisms while retaining the macOS ARM64 production target.
- [Binary transformation contracts](binary-transformation.md) records INT2-D01/D02/D12's accepted identity/provenance/deferral scope and the remaining PATCH.1 proposed edit profile, rollback and qualification requirements. Its bounded model is research only; production integration and executable-content enforcement remain PATCH.2 owner gates.
- [Guest machine, platform and ABI composition](guest-architecture.md) records the accepted ARCH.1/ARCH.2 boundaries and INT2-D03's narrow admitted-guest handoff, with other ARCH.3 proposals and ARCH.4 implementation still outstanding. Its [current inventory](research/guest-composition-inventory.md), [integration handoffs](research/guest-composition-integration.md), [walkthroughs and rejection matrix](research/guest-composition-current-walkthroughs.md) and [decision ledger](research/guest-composition-decisions.md) distinguish maintainer acceptance, pending work and implemented behavior.
- [Instruction qualification](instruction-qualification.md) defines bounded instruction forms, semantic obligations, evidence-derived status and the CPU-D9 gate for new or expanded support.
- [Runtime architecture](runtime-architecture.md) describes guest process ownership, the native C ABI, and compatibility services.
- [Guest I/O architecture](guest-io-architecture.md) is the canonical IO.2a owner; INT2-D08 accepts the bounded first-file portions of MD01–07/11–13 and corresponding contracts. Networking, wider filesystem and general asynchronous I/O remain separately pending. Its [reconciliation records](research/guest-io-reconciliation/baseline-and-validation.md) preserve source identities and historical qualification; [readiness and handoffs](research/guest-io-reconciliation/readiness-and-handoffs.md) identify implementation gates without adding production support.
- [Guest virtual memory architecture](guest-memory-architecture.md) specifies the guest address space, memory access strategies, compiler/runtime memory contracts and managed stacks. It holds the reconciled decision ledger and the staged MEM.2a implementation plan.
- [Runtime provider architecture](runtime-provider-architecture.md) specifies how independently sourced runtime implementations compose with a translated application: identities, selection and binding contracts, state ownership, lifecycle and the first multi-image implementation boundary. It is a specification and enables no new execution.
- [Runtime build and embedding](../runtime/README.md) shows how to build and link the runtime independently.
- [Component design guide](design-guide.md) maps the repository and shows where to extend each stage.
- [C++ style guide](cpp-style.md) covers coding and review conventions.
- [Testing](testing.md) describes native checks and fixture generation.
- [Windows fixtures and differential testing](../tests/differential/README.md) covers producing and validating reference observations.
- [Contributor and agent instructions](../AGENTS.md) define engineering and documentation conventions.

## Research and verification records

These reports describe the revisions, fixtures, and environments studied. See
the user guides above for current support.

[First upstream workload: zlib Adler-32 (A1.1)](research/application-workloads/a1-1/README.md)
records the reproducible Windows images, selected-root requirements and A1.2 entry conditions.

[First upstream CRT-dependent CLI — qrencode (A2.1)](research/application-workloads/a2-1/README.md)
records reproducible Windows builds, PE-entry recovery failures and the path to native qualification.

[Bounded relative jump-table recovery (A2.REC.1)](research/application-workloads/a2-rec1/README.md)
checks both qrencode option switches against the PE bytes and records the next recovery failures.

[Register-guarded split-address tables (A2.REC.2a)](research/application-workloads/a2-rec2a/README.md)
checks the second Debug switch and traces the next admission failure to the CRT import `atoi`.

[Saved import-pointer investigation (A2.REC.2b)](research/application-workloads/a2-rec2b/README.md)
identifies the missing service effects at the first `_stricmp` call and records opt-in recovery controls.

[Legacy MSVCRT comparison (A2.CRT.1)](research/application-workloads/a2-crt1/README.md)
records Windows results and the mapped errno write that limits `_stricmp` preservation proofs.

[Legacy MSVCRT integer conversions (A2.CRT.3)](research/application-workloads/a2-crt3/README.md)
records local catalogue and managed results and explains how to compare the Windows x64 probe.

[Checked MSVCRT byte search and qrencode recovery (A2.CRT.4)](research/application-workloads/a2-crt4/README.md)
follows the borrowed `strchr` result through both size-option paths, bounds the two parser writes
and separates new import bindings from the unchanged entry refusals.

[qrencode Debug argv lifetime](research/application-workloads/qrencode-argv/README.md)
traces the two vectors, the saved count and pointer, and the null sentinel through
initialization and all 31 incoming edges to the option loop.

[Execution model for the first native qrencode run (A2.REC.8)](research/application-workloads/a2-rec8/README.md)
chooses function bodies with a caller-independent entry and image-wide checked selection, and defers block execution.
It records the emitted-IR check, the reuse table, rollback criteria and the next implementation Goal.

[Indirect calls at application scale (A2.REC.4)](research/application-workloads/a2-rec4/README.md)
compares per-site proofs, shared facts and finite target sets across both qrencode
builds and explains which evidence could advance each refusal.

[Release guard at `0x178e9` (A2.REC.4 follow-up)](research/application-workloads/a2-rec4-guard/README.md)
rechecks all three switches and the thirteen saved import identities on the recorded caller graph.

[Saved imports and switch recovery (A2.REC.5-Release)](research/application-workloads/a2-rec5-release/README.md)
traces thirteen bindings through compiler revalidation, partition and an earlier refusal during ordered publication.

[Managed qrencode startup and option parsing (A2.INT.1)](research/application-workloads/a2-int1/README.md)
checks S07 and S02 with synthetic guest data and records the remaining Windows questions.

[Writable local pointer calls at PE entry (A2.REC.3)](research/application-workloads/a2-rec3/README.md)
demonstrates the local proof, the live target guard and the original Debug refusal.

[Managed `atoi` and the remaining Debug proof (A2.REC.3a)](research/application-workloads/a2-rec3/atoi.md)
traces the errno exception and the original store refusal at `0x42a8`.

[Frame stores and the remaining guest-call effects (A2.REC.3b)](research/application-workloads/a2-rec3/frame-stores.md)
accounts for all 11 stores and measures why `0x3c88` still fails after proving `0x42a8`.

[Debug `getopt_long` write footprint](research/application-workloads/a2-rec3/getopt.md)
traces the argv swaps, index pointer, option flags and nested calls against the writable cell.

[Debug `argv` allocation and signed permutation bounds](research/application-workloads/a2-rec3/argv.md)
checks all three `permute_args` callers and identifies the missing lifetime and return guarantees.

[Repository tooling architecture and Go migration strategy (TOOL.0)](research/tooling-architecture/README.md)
records the accepted tooling decisions, TOOL.1’s offline replay scope and the independent A1 application slot.

The IO.1a, IO.1b, FS.1 and NET.1 reports below remain historical investigations
at their audited revisions. Their proposals and open gates are reconciled by
the [canonical I/O contract](guest-io-architecture.md); their native
observations and bounded models do not establish implemented file or socket
support. The [resource/operation dispositions](research/guest-io-reconciliation/resource-operation-dispositions.md),
[filesystem/network dispositions](research/guest-io-reconciliation/filesystem-network-dispositions.md)
and [consumer walkthroughs](research/guest-io-reconciliation/consumer-walkthroughs.md)
provide the trace from source recommendations to the scoped accepted first-file
and remaining proposed composition.

- [Binary lifting evaluation](binary-lifting-evaluation.md)
- [Conventional MinGW startup and reference results](../tests/differential/fixtures/startup/README.md)
- [CRT provider feasibility](crt-provider-feasibility.md)
- [Runtime reuse, specialization and bootstrap architecture](research/runtime-provider-bootstrap-research.md)
- [Open-source runtime components, licensing and custom providers](research/runtime-component-sourcing-research.md)
- [Comparative qualification of reusable leaf runtime components](research/runtime-leaf-qualification.md)
- [Historical evidence integrity and current applicability](research/evidence-revisions.md)
- [Architecture integration (INT.2c)](research/architecture-integration/int2/integration-readiness.md) records the published audits, accepted decisions and BUILD evidence. The [INT.3 application-driven roadmap](research/architecture-integration/int3/README.md) selects the first compiled-C workload and defines the prerequisites for implementation and qualification.
- [Stateful runtime component qualification](research/runtime-stateful-qualification.md)
- [Multi-image reference fixture qualification (RTP.4a.0)](research/multi-image-reference-qualification.md)
- [Rosetta-informed architecture and optimization review](research/rosetta-lessons.md)
- [Daisy comparative architectural investigation (COMP.1)](research/daisy-comparative-investigation.md)
- [pcrecomp, static recompilation and PC game preservation (COMP.2)](research/pcrecomp-comparative-investigation.md)
- [Guest CPU architecture and multi-ISA extensibility (CPU.0)](research/guest-cpu-architecture.md)
- [Block-oriented guest code recovery (REC.1)](research/block-oriented-code-recovery.md), with an isolated structural pilot, an existing shared-tail rejection and explicit translation/execution qualification gaps.
- [Guest instruction semantics, coverage and qualification (CPU.3a)](research/guest-instruction-qualification.md)
- [Reference isolation, independent execution and architectural observations (CPU.3c)](research/cpu3c-implementation.md)
- [Instruction-sequence semantics and LLVM optimization qualification (CPU.3d)](research/cpu3d-implementation.md)
- [Architectural faults, memory events and partial effects (CPU.3e)](research/cpu3e-implementation.md), with the [capability readiness matrix](research/cpu3e-memory-fault-readiness.md) and [LLVM memory audit](research/cpu3e-llvm-memory-semantics.md)
- [Managed memory evidence integrity and independent failure accounting (CPU.3e.1)](research/cpu3e1-evidence-integrity.md)
- [Scalable deterministic and randomized qualification (CPU.3f)](research/cpu3f-scalability/README.md), with measured accounting costs, bounded input campaigns, replay and reduction controls, and explicit native acceptance limits.
- [Opaque incoming RDI preservation investigation](research/cpu-opaque-rdi-investigation.md) records the separate supplemental discrepancy and the evidence needed to determine its production significance.
- [Concurrent guest execution and shared-memory research](research/concurrent-guest-execution-research.md)
- [Shared-scalar LLVM representation qualification (CONC.2a)](research/shared-scalar-memory/README.md)
- [Guest execution state and control transitions](research/guest-execution-state-research.md)
- [Guest architecture extensibility and 32-bit readiness](research/guest-architecture-extensibility.md)
- [Host platform portability and native Windows execution (HOST.0)](research/host-platform-portability.md)
- [HOST.1 dependency disposition](research/host-contracts-inventory.md) and [cross-host qualification handoff](research/host-contracts-qualification.md)
- [HOST.1 implementation validation](research/host-portability/host1-validation.md) records exact local producers, command outcomes and native qualification gaps.
- [HOST.1a corrections and native qualification](research/host-portability/host1a-validation.md) preserves the original hosted native results and separates corrected-source qualification from historical evidence.
- [Binary modification, community mods and software preservation (PATCH.0)](research/binary-modification-preservation.md)
- [Historical PATCH evidence and native artifact validation (PATCH.0a)](research/binary-modification-replay-validation.md)
- [Guest resource identity, ownership and lifecycle (IO.1a)](research/guest-resource-architecture.md)
- [Guest I/O execution, retention, cancellation and completion (IO.1b)](research/guest-io-execution-architecture.md)
- [Compilation scalability and resource consumption (BUILD.0)](research/compilation-scalability.md)
- [Compilation validation reliability and execution budgets (BUILD.0c)](research/compilation-validation-reliability.md)
- [Guest process inventory, timing evidence and proposed execution budgets (CI.6a)](research/compilation-validation/ci6/README.md)
- [Compilation-unit architecture and cross-unit contracts (BUILD.1)](research/compilation-unit-architecture.md)
- [Publication identity and compiler backend lifetimes (BUILD.1a)](research/compilation-backend-lifetimes.md)
- [Guest filesystem identity, namespace, sharing and synchronous files (FS.1)](research/guest-filesystem-architecture.md)
- [Guest networking, Winsock socket semantics and native execution (NET.1)](research/guest-networking-architecture.md), with [NET.1a qualification corrections](research/guest-networking-qualification/net1a-review.md)
- [Managed fault and effect boundary qualification](research/managed-fault-effect-qualification.md)
- [Managed terminal fault propagation and retirement (EXEC.2b)](research/managed-fault-retirement-qualification.md)
- [Semantic correctness and regression coverage audit](research/semantic-coverage-audit.md)
- [Multibyte NOP admission audit](research/multibyte-nop-admission.md)
- [Guest virtual memory investigation](research/guest-memory-investigation.md)
- [Executable-content immutability and compiled-code coherence (MEM.G10)](research/mem-g10-executable-coherence.md)
- [Resolver and region-cache measurements (MEM.1b.1)](research/region-cache-measurements.md)
- [Backing storage and sparse commitment measurements (MEM.1b.2)](research/backing-storage-measurements.md)
- [CI performance and test isolation audit](research/ci-performance-audit.md)
- [Windows and Wine reference-process reliability (CI.4)](research/reference-process-reliability.md)
- [Guest entry-point return and process termination semantics (CI.4c)](research/entry-lifecycle-semantics.md)
- [Historical function verification and fastgron probe](research/early-lifting-verification.md)


- [A1.CPU.1 exact immediate multiply candidate](research/application-workloads/a1-cpu1/README.md) records instruction semantics, CPU-D9 obligations, contract successors and the immutable zlib re-inventory.

- [A1.EXEC.1 qualification closure](research/application-workloads/a1-exec1/qualification-closure.md) records accepted fixture observations under CI.6.
- [Accepted A1 milestone](research/application-workloads/a1-2/README.md) records bounded selected-root native equivalence of upstream zlib 1.3.1 Adler-32, the complete fresh matrix, and the original Release receipt rejection.
- [A1.CPU.2 exact memory-operand candidate](research/application-workloads/a1-cpu2/README.md) records five instruction claims, checked-memory controls, proposed successors and the frozen workload classifier closure.
