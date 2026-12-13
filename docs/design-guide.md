# Designing changes in Forge

For changes that span guest functions, transformations, or output targets, see the [program architecture review](program-architecture.md). It traces a direct-call lift and documents the lifetimes of source facts, proofs and executable state.

## Component responsibilities

The CLI owns command registration, argument parsing, reports, diagnostic formatting and exit codes. Its executors call the compiler library. Future commands for native compilation, packaging, Blueprints and runtime configuration belong here. The CLI may coordinate runtime packaging or execution without linking a runtime implementation.

### Repository layout

The root CMake project builds the `forge_core` compiler library, the independent `forge_runtime` static library and, when `FORGE_BUILD_CLI` is enabled, the `forge` executable. The CLI and core contract tests call the compiler library. Native hosts can link the runtime through its [public C header](../runtime/include/forge/runtime.h). See the [standalone build instructions](../runtime/README.md).

| Location | Responsibility |
| --- | --- |
| `cli/src/` | Application entry point, argument compatibility, shared analysis input, and report and diagnostic rendering |
| `cli/src/commands/` | Typed options, CLI11 registration, and execution for inspect, analyze, and lift |
| `compiler/src/diagnostic.*`, `compiler/src/diagnostics.def` | Diagnostic model and failure codes shared by compiler stages and CLI renderers |
| `compiler/src/pe/` | File input, PE parsing, image metadata, and DLL dependency resolution |
| `compiler/src/analysis/` | Function discovery, range validation, findings, and optional debug enrichment |
| `compiler/src/lift/` | Translation of supported function instructions to LLVM IR |
| `compiler/src/target/` | Explicit guest/native target resolution and independent native ABI/layout validation |
| `compiler/src/output/` | LLVM module publication, native product orchestration, Darwin product verification/linking and build-machine publication mechanisms |
| `runtime/` | Native macOS ARM64 runtime, versioned C ABI and guest thread last-error state |
| `cmake/` | Formatting and static-analysis commands |
| `tests/integration/` | Build, CLI, code generation, and native execution suites and their Python helpers |
| `tests/fixtures/` | SDK-free PE fixture sources and their generator |
| `tests/unit/` | Core contracts, parser-free lift command coverage, and native runtime ownership and concurrency tests |
| `tests/benchmarks/` | Informational native runtime-call and lifecycle benchmarks |
| `tests/support/` | C++ harness for calling a lifted function from a test |
| `tests/differential/` | Windows x64 fixtures, manifests, cross-build tooling, and Wine reference capture |

Register production targets in their component CMake files and test suites in
`tests/CMakeLists.txt`. See [Testing Forge](testing.md) for the fixture workflows.

### Compiler and runtime

The compiler owns PE input and metadata, function and program recovery, and analysis of registers, flags, and guest addresses. Its `forge_core` library owns the diagnostic model and provides APIs to generate, verify, and publish LLVM IR. The stack checks and image-memory operations that Forge emits into a module are part of code generation. The library builds independently of CLI11 and the runtime.

The differential harness runs LLVM’s `opt` on the generated module to test the O2 variant. Future production transformations belong in the compiler. [Differential build rules](../tests/CMakeLists.txt)

For compilation-time guest byte edits, follow the
[binary transformation contract](binary-transformation.md). PATCH owns exact
applicability, immutable plans and provenance. PE input owns a separately owned
derived snapshot and retains original publication protection; analysis, recovery,
CPU admission, MEM sealing and native publication keep their current authority.
PATCH.1 supplies research specifications only. Its input-buffer handoff and
qualified executable-content enforcement are explicit PATCH.2 prerequisites.

For a runtime change, start with the resource owner, its borrowers and the guest-visible result. Compiler proofs and guest call lowering belong in the compiler. Runtime state and service behavior belong behind the versioned C ABI. The runtime architecture defines these contracts for both function entries and managed process artifacts. [Component boundaries](runtime-architecture.md#runtime-component-boundaries) · [Resource ownership](runtime-architecture.md#resource-ownership-and-borrowing)

### Adding a runtime service

For a service that invokes guest code, define the supported guest signature, the evidence for its targets, and the propagation of a tagged outcome before implementing iteration. Bind a generated dispatcher to the service's native call site. Borrow the current managed invocation and release the instance lock before running guest code. A protected native-to-guest continuation can be consumed only by the checked return path. [Initializer callback contract](runtime-architecture.md#crt-initializer-callback-design)

For retained callbacks, store the guest VA and its registration evidence in the process that owns the registration. At cleanup, match the live value and that origin to the module’s translated entry before invoking it. Destruction releases stored registrations without calling guest code. [Retained termination callbacks](program-architecture.md#retained-termination-callbacks)

Start in `runtime/src/compat/win32/` for Win32 services and `runtime/src/compat/crt/` for MSVCRT services. Keep process-scoped Windows data with the loaded occurrence’s `WindowsProcessState`. A synchronous service borrows it through the instance after validating its caller. The core thread record holds the last-error slot for both managed and standalone callers. Win32 defines the rules for reading, setting and preserving it. [Source ownership matrix](runtime-architecture.md#runtime-source-ownership)

When a service needs startup resources, select them during managed registration using the recovered calls and CRT data imports. Bind observed function IAT slots separately so a guest can inspect a function address without initializing that service. Stage new storage in the occurrence before core borrows any descriptors or bytes. Test a late registration failure and a successful retry on the same process handle. [Managed registration](../runtime/src/managed_process.cpp) · [Ownership and teardown order](runtime-architecture.md#resource-ownership-and-borrowing)

| Change | Where to put it and what to check |
| --- | --- |
| Win32 API | Put observable behavior in Win32. `SetUnhandledExceptionFilter` exchanges an opaque guest VA on the active process and preserves last error. `ExitProcess` supplies a tagged result with a DWORD exit code through core’s terminal-result operation. |
| CRT function | Put CRT return values, errno and startup data with MSVCRT or the relevant CRT implementation. A `calloc` overflow produces a null guest result and CRT errno. Use the process's allocation and registration path so freed memory becomes inaccessible through every guest access path. Heap suballocation is an [open question](guest-memory-architecture.md#questions-for-maintainers). |
| Guest-memory feature | Put range publication, permission checks, stack protection and faults in core. Publish and remove guest ranges through the core address space, the only writer of the allocation index, backing records, views, page-state runs and write realization. Change page state only through its prepared transactions, and key realization by backing identity, never by guest VA. State the allocation’s type, owner and release rule at the call site, and describe runtime-owned storage with a backing layout. Use the existing checked operations for a service buffer. A second address map in a service could accept a stale mapping after free or detach. Put a proof that permits a direct translated load in the compiler. [Guest memory architecture](guest-memory-architecture.md) |
| Host operation | Use a narrow private host contract with a concrete Darwin implementation for current output/wait consumers. Native VM needs a separate MEM consumer before introducing an interface. For standard output the native operation reports the exact transferred prefix and classified/raw native error; the owner hides native resource values. Win32 `WriteFile` validates guest buffers, commits the count and maps the outcome to a Windows result. The owning host controls signal policy. |

Declare the native C adapter and use one binding in the shared catalogue for the export, guest signature, pointer direction and extent, error policy, process requirement and control flow. Reuse that binding in lowering and typed service buffers. Exports from more than one DLL may use the same adapter. Check resource selection and function address identity for each export. [Import path and catalogue](runtime-architecture.md#from-pe-import-to-native-call)

Keep returning effects at `Unknown` unless the service explicitly opts in through `withReturningEffects`. Review every helper and every guest continuation, including CRT errors. Account for mapped state, aliases, stack marks, backing lifetime, pointer escape and re-entry. The errno exception covers only the current managed occurrence’s four-byte cell. Test the declaration and the actual write boundary separately. [Returning service effects](runtime-architecture.md#returning-service-effects)

Test the smallest observable contract first. Runtime unit tests can assert return bits, last error or errno, process isolation, invalid invocations, guest faults and the order of side effects. For a pointer or handle service include an invalid buffer or partial transfer where applicable. Use a lifted import fixture to exercise the actual guest argument positions and result propagation. Use a managed executable when registration, exit or startup is part of the behavior. Compare defined exit status, output bytes and other relevant effects with a pinned reference, recording which stages ran. [Runtime process tests](../tests/unit/runtime_process.cpp) · [Write tests](../tests/unit/runtime_write.cpp) · [Lifted ABI tests](../tests/integration/test_service_abi.py) · [Executable comparison](../tests/differential/fixtures/startup/README.md)

## Where does the change belong?

The CLI calls `forge_core`. Inspection follows imports across files and returns a report. Analysis and lifting share one parsed image. The CLI can render the analysis or request a verified LLVM module and pass it to publication. Keep dependencies pointing toward the data each stage consumes. Core contract tests call these same interfaces directly.

| Component | Responsibility and contract |
| --- | --- |
| [File input](../compiler/src/pe/input.h) | `InputFile` owns the open descriptor. Validation, physical file identity, and the byte snapshot come from that descriptor. |
| [PE parsing](../compiler/src/pe/image.h) | `ParsedImage` owns the snapshot, the LLVM COFF object that borrows it, and the observed PE metadata in `forge::Module`. Put file-format facts and checked RVA mapping here. |
| [Dependency inspection](../compiler/src/pe/dependencies.h) | `inspect` uses `inspectPE` to obtain detached module metadata. It resolves imports in the importing directory and configured search paths, then returns modules, locations, and dependency edges in a `Report`. DLL search policy belongs here. |
| [Function analysis](../compiler/src/analysis/analysis.h) | `AnalyzedImage` owns its `ParsedImage`. It derives function ranges, overlaps, findings, and eligibility from the parsed records. Optional debug enrichment uses the same image. |
| [Lifting](../compiler/src/lift/lift.h) | `generateIR` validates the request against the borrowed analysis. The [recovered group](../compiler/src/lift/recovery.h) owns the reachable CFGs and validated calls. [Group analysis](../compiler/src/lift/group_analysis.h) prepares the proofs and memory plan for the selected entry contract and guest base. LLVM emission uses these inputs to build and verify the caller-owned module. |
| [Publication](../compiler/src/output/publication.h) | `PublicationIdentity` owns the captured input path and physical identity without retaining its parsed image. `publishIR` borrows the completed module and either that detached record or a caller-owned image. It owns destination checking and replacement. The [native output stage](../compiler/src/output/executable.h) validates the resolved native configuration and ABI, then owns a `NativeCompilation` handoff with verified serialized IR, private staging and copied configuration; external tools require no live frontend or LLVM objects. Darwin product validation and compiler-host files/processes remain separate from execution-host mechanisms. [Host contracts](host-architecture.md) |
| [CLI](../cli/src/main.cpp) | The entry point registers commands and handles help and usage errors. Each command selects policies, sequences core calls, and returns an exit status. Renderers consume reports, findings, and classified errors. |

## Adding a CLI command

1. Follow the [inspect implementation](../cli/src/commands/inspect.cpp). Put the option struct and registration declaration in a header under `cli/src/commands/`. Store paths, flags, and existing core request types by value. Keep command-specific options, validation, and help text in the matching implementation.
2. In `main.cpp`, declare the options before the `CLI::App`, then call the registration function with the app, options, and exit status. CLI11 retains references to option storage. Bind a `final_callback` that calls the typed executor and records its return value. It runs after help and argument checks. Use `trigger_on_parse()` for options whose every occurrence needs validation.
3. Keep the executor independent of CLI11. Call the owning core interfaces, render reports to stdout and diagnostics to stderr, and return the command's status. Use `parsing.h` for shared input and report options and `report.h` for existing renderers. Add the command's sources to the `forge` target in [the CLI build](../cli/CMakeLists.txt).
4. Exercise the public syntax, both streams, and exit status in the [CLI suite](../tests/integration/test_inspect.py). For a separately testable executor, see the [typed lift test](../tests/unit/lift_command.cpp), which calls the production executor with a generated PE fixture and a diagnostic stream. Register tests in `tests/CMakeLists.txt`.

From the repository root, run the focused tests with fixture setup, including when the build was previously configured with tests disabled.

```sh
make provision
make test CONFIG=Debug BUILD_TESTING=ON CTEST_ARGS='-R "^(cli|lift_command)$$"'
```

## Extending an existing component

1. Trace a similar change from a caller through the owning interface to a test. Identify the first stage with enough information to answer the new question. An import's spelling comes from parsing, its resolution status comes from inspection, and its displayed text comes from the CLI.
2. Use the owner's existing model, parser, validation, and error mechanism. List the input assumptions, output guarantees, failure classifications, and observable behavior callers rely on. If any must change, identify the affected callers and describe the revised contract.
3. Trace each borrowed value back to its owner. Both the section and bytes returned by `ParsedImage::mapRva` borrow the image. Pass the image down while those views are in use. Reopening its path could read a replacement file. Reuse the parsed image and make the borrow explicit before considering shared ownership. Follow the [C++ style guide](cpp-style.md) and its [ownership and borrowed storage rules](cpp-style.md#ownership-and-borrowed-storage).
4. Test the rule at the lowest level that can observe it. Add a contract or CLI test when data, errors, or side effects cross a boundary. For new lifting behavior, compare defined guest results against an independent reference. Preserve negative cases and enabled comparisons. An enabled case that starts returning “unsupported” is a regression. [Test layers](../AGENTS.md#test-layers) and [differential coverage rules](../tests/differential/README.md#regression-ci-and-local-reproduction)

### Adding or changing instruction support

The [instruction qualification contract](instruction-qualification.md) adopts
CPU-QD1–CPU-QD12 and makes **CPU-D9** a development acceptance requirement. For a
new or materially expanded instruction form, identify the exact encoding/width,
admission conditions, architectural obligations, associated case observations,
required execution configurations and independent references. Supply the actual
applicable evidence and retain unsupported neighboring forms. A semantic change
to an existing instruction must identify the affected existing obligations.
[Required PR record](instruction-qualification.md#cpu-d9-instruction-support-pr-acceptance-gate)

Implementation and LLVM verification alone do not establish semantic support.
Reuse existing evidence when its form scope, observations, producer, comparison
policy and configurations apply. Missing required evidence blocks that expansion;
experimental paths remain explicitly isolated. Existing qualification debt stays
visible without freezing unrelated work. Keep direct ISA-specific LLVM lowering,
current execution ownership and the production selectors as the admission
authority.

Use the narrow companion to existing test manifests for form/obligation/case
associations. Case definitions continue to own inputs and expected values;
receipts own outcomes. Qualification status is derived. Changes to reviewed
obligations, required configurations, references or comparison policies need an
explicit contract diff and maintainer review. Structural validation checks these
relationships; reviewers still assess completeness of the obligations, truthful
scope, evidence sharing and architecturally valid exclusions.
[Association ownership](instruction-qualification.md#association-model-and-ownership)
· [Coverage protection](instruction-qualification.md#coverage-changes-and-execution-policy)

## When to introduce a component

Extract a component when the change introduces a distinct responsibility or resource lifetime. For a new component or meaningful cross-stage change, a short note in the change description is enough. Small edits can follow the existing contract directly.

```text
Responsibility:
Why an existing component is not the right owner:
Inputs, outputs, and dependencies:
Ownership and lifetime:
Failure behavior and preserved invariants:
How the contract will be tested:
```

Use a **function** for an operation with no state to retain between calls. Use a **value type** for data that travels together, such as the start RVA and entry mode in `LiftRequest`. Use an **owning object** when resources must share a lifetime or destruction order, as the COFF object and its backing bytes do in `ParsedImage`. Introduce an **interface** when a current caller needs to use different implementations through the same contract. Use LLVM types directly where the contract already calls for decoded instructions or IR.

Keep helpers with the responsibility they serve. A long file or a new directory alone does not warrant a component or library. Speculative factories, backend registries, inheritance hierarchies, catch-all utilities, and generic managers make it harder to find the owner of a rule.

## Forge-specific decisions

- **Executable entry.** Keep PE admission in the compiler and pass the admitted result through the native startup adapter to the managed process ABI. [Executable input requirements](lifting.md#standalone-executables) · [Process registration and lifecycle](runtime-architecture.md#12f--process-lifecycle-integration)
- **Guest and output target.** Keep guest decoding/calling semantics, native target and build environment independent. Resolve the native target before native structure/ABI construction; validate target-compiled layout agreement and native product identity before publication. [Host contracts](host-architecture.md) · [Platform and transformation boundaries](program-architecture.md#platform-and-transformation-boundaries)
- **Addresses.** Use checked RVA conversion and preserve guest VAs through the service boundary. [PE snapshot and address types](program-architecture.md#pe-snapshot-and-stage-policies)
- **Invocation state.** Keep the guest context shared across recovered bodies, with expected frame values owned by each call activation. [Guest invocation contract](program-architecture.md#guest-stack-memory)
- **Source recovery.** Add a callee recovery rule at the recovered-group boundary. The snapshot and explicit entry RVA identify every function. For an inferred leaf, the mapped window bounds decoding and the CFG steps own the instruction extents. Incoming indices borrow the caller’s resolved call-site records. Establish each target from decoded source evidence before group analysis. Record the producer RVA and use the decoded CALL operand for the runtime check. Validate the candidate before registering its CFG or constructing IR. Keep recorded ranges in PE analysis. [Leaf recovery policy](program-architecture.md#recovering-a-called-leaf-without-unwind-metadata)
- **Indirect branch proofs.** Keep the table evidence and index-ordered edges on the recovered guest block. Validate bounds against every edge in the finished graph before exposing it to analysis. Memory preparation consumes the proven load span, and emission uses the actual guest target address. Flag PHI multiplicity follows emitted edges when several table entries share a destination. [Bounded indirect branches](program-architecture.md#bounded-indirect-branches)
- **Call analysis.** Use the recovered site for the callee, the fallthrough RVA and incoming-call traversal. Attach derived effects to that site. Derive register writes and flag effects over each block in instruction order. Compute normal-return effects to a fixed point over the discovered functions, then propagate the actual entry definitions from all callers. Keep flag bits that a body can carry separate from flags proved available for consumption. A shared helper may preserve a defined caller flag even when another caller enters with it undefined. The address worklist propagates the four register arguments, possible entry RSPs, and RAX on normal returns. A missing call or return path is distinct from an unknown guest value. Invalidate other volatile facts and stack saves across calls since the callee may store through an alias. Keep a nested frame’s symbolic displacement separate from absolute VAs. A full-width read at that frame’s entry RSP identifies the callee’s set of continuation RVAs. Only dereferences with this provenance select exact executable byte ranges. Collect image spans after the address facts stabilize, then emit one module resolver.
- **Image initialization.** Keep relocation and loader-write policy with the image plan and preserve permitted subranges within shared backing. [Image mapping and selection](program-architecture.md#pe-image-memory)
- **Saving incoming registers.** Preserve byte origins through moves and saves and check them on restoration. [Opaque register values and returns](program-architecture.md#guest-stack-memory)
- **Facts and policy.** Keep the raw record, analysis conclusion, and caller’s selection distinguishable. For example, `--signature` selects an entry mode and supplies no evidence about the original function’s type. Preserve the [inspection and function analysis parse policies](program-architecture.md#pe-snapshot-and-stage-policies) when extending their shared parser.
- **Failures.** Assign an `InspectionError` its `FailureCode` where the cause is known. Carry owned context through callers. Malformed input, unsupported capabilities, I/O failures, and internal defects have distinct consequences for consumers. Classify lift failures by stage, category, and code. Parsing diagnostic prose makes a wording change alter program behavior. [Failure definitions](../compiler/src/diagnostics.def) and [CLI diagnostic schema](diagnostics.md#function-lift-diagnostics)

## Worked examples

### Extending the lifter with an immediate multiply (hypothetical)

Forge supports register-pair `IMUL`. Suppose we wanted to lift `imul rdx, rcx, -3` (Intel syntax). LLVM decodes it as `IMUL64rri8`. The 64-bit imm8 form remains outside admission. A1.CPU.1 adds only the [reviewed dword/full-imm32 form](research/application-workloads/a1-cpu1/README.md). Merely accepting the suffix would send it through a path in `Translator::integer` that reads the old destination. With RCX = 4 and RDX = 7, that would give −21. The guest result is −12. [Form recognition](../compiler/src/lift/integer.cpp) and [operand lowering](../compiler/src/lift/lift.cpp)

The extension would read RCX and the signed immediate, reuse `IntegerSemantics::arithmetic` for the product and its carry and overflow flags, and write RDX. Instruction bytes would still borrow the analyzed image. A unit test could check form recognition, and a negative lift test should still get `LIFT_UNSUPPORTED_INSTRUCTION` for the neighboring memory form `IMUL64rmi8`. A differential fixture modeled on `multiply_flags` would use distinct register values and expose the product and defined flags. Compare baseline and optimized native runs with Wine for ordinary and overflowing inputs. [Integer unit tests](../tests/unit/integer.cpp) and [assembly fixtures](../tests/differential/fixtures/arithmetic/integer_cases.S)

Under CPU-D9, that PR would also declare the immediate form's preservation and
sign-extension obligations, associate each required observation/configuration with
applicable evidence, and leave unobserved effects visibly incomplete. Merely
reaching the new lowering branch or passing the selected arithmetic projection
would not establish the entire form's qualification.

### Why publication warrants a component (implemented)

`generateIR` returns a verified module that the caller owns. The image can be destroyed after generation. The caller's `LLVMContext` must outlive the module. Opening the destination inside the translator would let an unsupported instruction truncate an existing file and would impose filesystem effects on in-memory callers. [Generation and lifetime tests](../tests/unit/lift.cpp)

Publication has a separate resource lifetime. The CLI captures `PublicationIdentity` and preflights the path with `checkedOutputDestination`. At publication, `publishIR` checks it again against the captured physical identity and original directory entry. Publication owns a sibling temporary through writing and closing, then renames it into place. A write, close, or replacement failure carries a publication I/O code and triggers cleanup while preserving the previous destination. CLI tests exercise these guarantees by forcing a write failure and a failed replacement, checking both the old contents and the absence of a leftover temporary. [Publication implementation](../compiler/src/output/publication.cpp) and [CLI failure tests](../tests/integration/test_functions.py)

For native output, `NativeCompilation` verifies and serializes the complete module
before returning a backend-ready owner. It retains copied paths, toolchain options,
publication identity and private staging, with no frontend or LLVM references.
The CLI releases its analyzed image after emission, then its module and context
after serialization, before calling `publish`. Existing borrowed module/image APIs
use that same implementation and leave their caller's objects valid. A handoff
permits one publication attempt; its destructor removes staging on abandonment,
success or failure. This is an in-process lifetime boundary, not a persistent
compilation artifact or a new lowering path.
[Lifetime qualification](research/compilation-backend-lifetimes.md)

## Architecture-driven design, application-driven delivery

**Accepted INT2-D11/D12 direction, December 9, 2026 (EST), with the documented
conditions and exclusions.** The
[maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
finalizes the scoped delivery, simplification and deferral direction prepared in
[INT.2b](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/design-guide.md#architecture-driven-design-application-driven-delivery).
The INT.2 assignment had already authorized the planning principle:
**architectural invariants determine how capabilities are implemented;
representative applications determine which capabilities are delivered first.**
Windows x64 → native macOS ARM64 remains the sole production target. Preserve
immutable executable admission, managed execution restrictions and independent
fail-closed qualification. Cost or runner scarcity never waives those boundaries.

Use a frozen application's actual code, runtime dependencies and observations to
select bounded work. Entire horizontal tracks need not finish before a workload
inside the admitted profile can be qualified. A constrained real upstream
component qualifies only that exact component/build/driver/corpus; it does not
establish general library or application compatibility. Conceptual distinctions
do not mandate one allocation, registry or framework per concept.

Expand a mechanism only for an identified consumer and obligation. Preserve
ownership, source/proof distinctions and evidence dependencies without requiring
persistent objects for every concept. Serial compilation units may precede
parallel scheduling; exact-snapshot regeneration may precede general caches;
scoped synchronous operations may precede async infrastructure; and a concrete
event/provider bridge may precede a broad graphics layer. Each bounded slice
still requires its applicable accepted contract, implementation and qualification.
Deferral never waives a correctness obligation or admits an unsupported profile.

Keep at most two active development tasks project-wide. Follow-ups consume their
parent slot. The [integration record](research/architecture-integration/int2/integration-readiness.md)
records the handoff between assignments. The [application roadmap](research/architecture-integration/int3/README.md)
owns current workload selection, ordering and runner dependencies. Each production
expansion requires applicable evidence from the existing architectural owners.
