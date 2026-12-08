# Host platform contracts (HOST.1)

Windows x64 → macOS ARM64 remains Forge's only production guest/host pair.
HOST.1 makes that pair explicit, separates its native product and runtime
mechanisms, and establishes the boundaries needed by the next Windows x64 host.
It does not admit Windows output, another guest ISA, or additional instructions.

This document owns the adopted host contracts. The
[HOST.0 investigation](research/host-platform-portability.md) remains a historical
proposal and experiment record. Its decisions are adopted only to the scope
specified below. The [updated dependency inventory](research/host-contracts-inventory.md)
reconciles every H01–H43 entry with this implementation. The
[qualification plan](research/host-contracts-qualification.md) defines the bounded
R/W/D handoff; it records requirements, not successful Windows execution.

## Baseline and adjacent contracts

**Original production comparison baseline:** `800a1d745473c676c4ab978b728bf84ac67e60b2` on `main`.
The HOST.0 source audit was performed against
`20b0d8d984ec8a35e253c034d59194d252bf93bb`. Between those revisions there are no
changes under `compiler/`, `runtime/`, `cli/`, `cmake/`, or root
`CMakeLists.txt`. The historical source observations therefore remain applicable
at the HOST.1 starting point; their line numbers are not a permanent API.

The intervening merges are COMP.2/COMP.2a (`c957d41e`, #74), HOST.0/HOST.0a
(`e6349176`, #75), and BUILD.1 (`800a1d74`, #73). All three retain the distinction
between research acceptance, proposed contracts, implemented behavior and
qualified execution. HOST.0a strengthens the binding and replay of historical
object evidence. It supplies neither a production native layout oracle nor a
Windows execution result.

**Integrated review base:** `7cfd438fa77baa7feff14261b03a206b8738ffe5` (#76).
The subsequent CI.4/CI.4a and reference process-exit merge changes test producers,
observers, fixtures and their reviewed identity contracts; it changes no
`compiler/`, `runtime/`, `cli/`, `cmake/` or root `CMakeLists.txt` production
source. HOST.1 retains the original production comparison and consumes the
accepted reference changes from this newer review base. Fresh results identify
which fixture/observer revision produced them; earlier fixture products are not
relabeled as the integrated corpus.

| Owner | Applicable baseline and consequence for HOST.1 |
| --- | --- |
| ARCH | [ARCH.1](research/guest-architecture-extensibility.md) keeps executable facts, guest ISA/mode/data model and native generation distinct. PE32 and x86 guests remain unavailable. |
| CPU | [Instruction qualification](instruction-qualification.md), including CPU-D9 and CPU-QI, is adopted. Existing selectors and forms remain the instruction admission authority. HOST.1 changes no form, admission, projection or expected outcome; the [ordinary observation identity transitions](#existing-evidence-contracts) retain old contracts and require fresh execution. CPU.3c's independent-reference and architectural-observer changes are absent from this baseline and are downstream prerequisites where required. |
| MEM | [Guest memory architecture](guest-memory-architecture.md), through MEM.2a.4 / #67, owns logical allocations, backing identity, views, page state, transactions and commitment accounting. Current ordinary C++ storage stays in use. Sparse native backing remains MEM.2b work. |
| EXEC / CONC | Current [managed execution](runtime-architecture.md) and tagged outcomes are implemented; [EXEC.1](research/guest-execution-state-research.md) and [CONC.1](research/concurrent-guest-execution-research.md) describe broader proposed transitions. Preserve one managed chain. Native threads, SEH and host TLS do not admit guest concurrency, resumable snapshots or exception dispatch. |
| RTP | [Provider architecture](runtime-provider-architecture.md) owns provider identity, state domains and future composition. The existing service catalogue and native C adapters remain authoritative. A host OS change cannot select another guest CRT or enable direct API passthrough. |
| IO / FS | [IO.1a](research/guest-resource-architecture.md), [IO.1b](research/guest-io-execution-architecture.md) and [FS.1](research/guest-filesystem-architecture.md) are merged research. General resource tables, filesystem operations and asynchronous operation ownership are not implemented by those merges. Current standard-output contracts are the concrete HOST consumer. |
| NET | NET.1 is not present in this baseline. Native socket-backed output supplies no guest socket identity, Winsock API or networking admission. Consume accepted NET requirements only at a future concrete consumer. |
| BUILD | [BUILD.1 contracts](research/compilation-unit-contracts.md) are now available as merged research, superseding HOST.0's “open PR” description. Semantic snapshots, partitioned compilation, persistent artifacts and caching remain unimplemented. HOST supplies native identity inputs to that owner; no HOST cache or parallel ledger is introduced. |
| COMP | [COMP.2/COMP.2a](research/pcrecomp-comparative-investigation.md) supports explicit guest-width marshalling and normal same-ISA recompilation. Its corrected observer experiments are not Forge CPU evidence. Application-specific patches, annotations and native delegation remain separate owners. |
| CI | Existing [runner allocation and evidence rules](testing.md#hosted-macos-runners) remain in force. [CI.4/CI.4a and the process-exit fix](research/reference-process-reliability.md) are accepted in the integrated review base. Their lifecycle collectors, capture-failure publication and reviewed reference-entry wrappers are available. A raw PE-entry return outside those wrapper recipes is still not full process completion; the qualification plan records the remaining per-fixture gates. |

## Adopted decisions

“Adopted” below establishes a constraint or downstream requirement. It does not
declare the corresponding future backend or experiment implemented. This scope
is narrower than adopting every mechanism considered in HOST.0.

| Decision | Contract and implementation owner | Invariant and failure behavior | Validation and downstream consumer |
| --- | --- | --- | --- |
| HOST-D01 | HOST target admission; [bounded Windows profile](#initial-windows-x64-profile) | Windows x64 is the first additional host to implement. The current resolver rejects it as unavailable; an explicit unsupported request never falls back to Darwin. | Negative target tests now; HOST.2a/2b implement the profile, HOST.2c/3 supply native/integrated qualification. |
| HOST-D02 | PE loader, guest recovery and native target resolver | Observed PE format/machine/entry metadata stay loader-owned. Guest interpretation, native target and build environment are independent. Contradictions reject before target-sensitive emission. | Guest/machine/mode/ABI negatives and explicit/default current-target agreement; all future output consumers. |
| HOST-D03 | [Program architecture](program-architecture.md), compiler recovery/lifting | One normal semantic pipeline handles every admitted host. Native ISA equality never authorizes jumping to original guest instructions or changing guest stack/control rules. | Current direct/callback/return tests; HOST.2c must bind the exact PE through recovery, IR and native artifact. |
| HOST-D04 | [Runtime ownership](runtime-architecture.md), Win32/CRT and RTP | Guest results, last-error/errno, resource identity and callbacks remain guest-owned. Native adapters report mechanisms and effects. Unqualified operation/callback requirements reject at their owning boundary. | Existing service, lifetime and partial-effect tests; HOST.2b and future RTP/IO provider consumers. |
| HOST-D05 | Compiler native output, build-machine file/process owners and runtime host mechanisms | Extract only concrete target/layout, product, output/wait and startup consumers. Portable storage, locks and TLS need no abstract platform counterpart. | Source dependency inventory and unchanged semantic tests; HOST.2a/2b replace mechanisms without cloning guest semantics. |
| HOST-D06 | [MEM authority](guest-memory-architecture.md) | Host allocation supplies bytes beneath logical allocation/backing/view/page state. Native pointers, page sizes and resource identities do not become guest state. Ordinary storage is sufficient for the first Windows host. | Existing allocation/alias/transaction/recommit tests; sparse native realization requires MEM.2b's own contract and evidence. |
| HOST-D07 | EXEC/CPU admission; native backend unwind policy | Native exceptions/unwind describe generated host frames. They do not imply a coherent guest snapshot or guest SEH. Preserve current tagged faults and existing unsupported cases. | Fault/return/terminal tests now; any native-to-guest exception mapping needs an explicit future EXEC consumer. |
| HOST-D08 | BUILD identity, RTP compatibility, CPU configuration owners | Bind every consumed native layout/ABI/codegen/runtime/startup fact at the applicable boundary. Matching names or pointer widths are insufficient. No parallel HOST qualification or artifact store. | Wrong-layout/module/archive negatives; BUILD.1 extraction and future BUILD.3 persistence consume the [identity requirements](#artifact-and-provider-identity). |
| HOST-D09 | CPU evidence owners; HOST.3 configuration plan | R, W and D remain separate outcomes. A missing or failed arm cannot become success; R must run independently of either translation. | Failure/substitution controls and complete declared denominator; accepted CPU.3c/CI.4 consumers and HOST.3. |
| HOST-D10 | ARCH/CPU guest data model, RTP and future PATCH provenance | Guest pointer arithmetic/serialized layouts stay at the admitted guest width. Native target choice does not widen the guest or silently change its provider/patch contract. | Current guest width/relocation/service tests; future x86 or PATCH profiles require their own admission/evidence. |
| HOST-D11 | Core tagged completion and native startup/embedding policy | Guest exit is a full guest outcome until retirement settles. Only native startup renders a host process status. Ordinary guest services do not terminate the host. | Full-result versus Darwin low-byte tests and cleanup witnesses; Windows DWORD process reporting is HOST.2a/2c. |
| HOST-D12 | Existing producer/evidence contracts | Cross-generated objects and alternative-toolchain results establish only the recorded mechanism. Unrun native execution, wrong pins and missing required stages remain explicit. | Retain exact tool, producer, input and target identities; all HOST handoffs and [evidence revisions](research/evidence-revisions.md). |

HOST-D01 is refined to permit Darwin-hosted Windows product generation before a
Windows-hosted Forge compiler exists. HOST-D06 explicitly does not depend on
sparse VM completion. These refinements follow the source audit's existing
portable storage and separate build-machine responsibilities; they change no
guest contract.

## Configuration and resolution

There are four distinct inputs, followed by one resolved native configuration.

| Input | Authoritative owner and facts | Consumer |
| --- | --- | --- |
| Observed guest image | `ParsedImage` owns the opened byte snapshot, physical identity and PE metadata: PE32+ magic, AMD64 machine, image/entry/base, subsystem and loader characteristics. | Admission and recovery; never overwritten by a requested configuration. |
| Guest interpretation | Existing x86-64 long mode, 64-bit guest addresses, Windows LLP64 data model, bounded Windows x64 entry/service ABI and existing execution/instruction admission. | Decoder, recovery, guest arithmetic, service lowering and guest runtime. |
| Requested native target | Native OS/ISA/ABI, object/executable formats, LLVM triple, CPU/features, deployment and code-generation requirements. | Native target resolver before any target-sensitive structure, signature or IR. |
| Build environment | Compiler build-machine identity, available tools/SDK, process-launch and file-publication capabilities, explicitly selected runtime/startup artifacts. | Native generation/linking/publication. It does not infer the requested execution host. |

Resolution validates the requested pair, selects the native target machine and
derives its LLVM data layout. That resolved configuration is the source for
module triple/layout and native code-generation decisions. Guest integers and
addresses retain their guest widths; an LLVM native pointer has the selected
target's representation.

[`TargetRequest` and `ResolvedTarget`](../compiler/src/target/configuration.h)
carry that boundary. `GuestInterpretation` constrains observed input;
`NativeTargetRequest` requests the native profile; `BuildEnvironment` records
the compiler's own machine separately. `ResolvedTarget` owns the selected LLVM
target machine, configures the module and validates its configuration at native
output. The canonical
[Darwin native profile](../compiler/targets/darwin-arm64.json) also supplies the
target-compiled ABI probe and native archive compatibility identity through
[CMake's profile configuration](../cmake/native_target.cmake). Consumers do not
maintain independent copies of its triple, CPU/features and codegen settings.

The current profile is Windows / PE32+ / AMD64 long mode with the existing
bounded Windows x64 guest ABI, producing macOS / ARM64 / Darwin native ABI /
Mach-O. Existing CPU, entry and runtime admission remains in force. Unsupported
guest architectures or modes, contradictory PE facts, unavailable hosts,
incompatible native ABI, invalid settings and missing required tool capabilities
are classified failures. A module whose triple/layout disagrees with its
resolved configuration cannot be published as a native product.

The pre-HOST.1 generated-IR triple is `arm64-apple-macosx11.0.0`. This minimum
must not be confused with the deployment floor of separately compiled runtime
and startup archives or the hosted runner image. The qualified CI profile can
compile those archives with a newer `MACOSX_DEPLOYMENT_TARGET`. The linked
product's actual deployment requirements must include every selected native
input. HOST.0's `macosx15.0.0` experiment is historical mechanism evidence,
not a change to the default production IR profile.

Darwin artifact inspection derives the runtime/startup deployment requirements
from the native inputs, and final executable validation requires a deployment
floor at least as high as every selected input. The canonical profile's codegen
floor and the final linked product's observed floor are different facts.
Generated objects must declare the exact resolved deployment profile; a lower
or higher object floor, another Apple platform, or contradictory macOS and
legacy iOS/tvOS/watchOS requirements is rejected. An independently compiled
runtime/startup member may declare a newer macOS floor, which raises the final
product's required floor instead of retargeting the generated guest object.

No public CLI target selector is required for this extraction. Native target
validation is an internal compiler boundary. Future selectors must feed that
same resolver and must not silently reinterpret already emitted Darwin IR.

## Target-sensitive LLVM and native ABI

The order is admission → native target resolution → module triple/layout →
native structures and helper signatures → guest emission → verification →
native product generation. Optimization and object generation consume the
already configured module; changing its triple afterward is not a retargeting
mechanism.

Native records shared by generated IR and the runtime include execution state,
process results, image/range/import/callback descriptions and artifact records.
Their explicitly sized guest values remain guest values; native pointers,
structure alignment, padding and helper call signatures follow the native ABI.
The runtime headers remain the authoritative C definitions. HOST does not add
a second writable register, page-state or execution owner.

The independent observation is compiled from those headers for the **selected
native target**. It derives `sizeof`, alignment, every consumed field offset and
field size/alignment, native pointer representation and ABI-relevant scalar
types. Compiler validation compares that observation with the generated LLVM
types and helper declarations. A build-host `sizeof` comparison alone would
be insufficient when the compiler and product targets differ. A mismatch is a
compilation/admission failure before native output publication.

[`validateNativeABI`](../compiler/src/target/native_abi.h) consumes the independent
[target-C observation](../compiler/probes/native_abi.c). The private
[native contract record](../runtime/src/native_contract.cpp) travels with each
runtime/startup archive and is compiled by that archive's **C++ compiler** with
its actual target settings from the authoritative headers and
[consumed-field inventory](../runtime/src/native_abi_fields.def). The
[shared private definition](../runtime/src/native_contract.h) supports both C and
C++ observations without copying numeric native layouts into compiler source.
It records native sizes/alignments/offsets, scalar representation, public
ABI/artifact versions and the configuration/header identity. Runtime and startup
roles remain distinct; the Darwin product boundary verifies the expected role,
actual native format/machine and exact compatibility record before linking.
This private link-time record does not change the public guest/native C ABI.
Comparing the target-C observer with the separately C++-compiled archive record
also catches a runtime build whose native packing/alignment settings differ
from the ABI used by generated code.

This layout check establishes agreement with the selected native definitions;
it does not prove that an arbitrary archive found at a pathname implements
them. Runtime and startup artifact compatibility is a separate admission
boundary. Neither check replaces executing a target-native caller/callee ABI
witness. Windows layout, stack alignment, native nonvolatile registers,
aggregate lowering and unwind qualification remain HOST.2a obligations.

## Native products and build-machine operations

Shared compiler orchestration owns verified IR, optimization, object-generation
sequencing and the publication transaction. Darwin product operations own
Mach-O inspection, macOS linker/SDK arguments, native libraries and the current
startup/runtime choice. HOST.2a adds COFF/PE inspection and a Windows linker
profile at this boundary; guest parsing, recovery, instruction lifting and
provider resolution remain shared.

The concrete implementation boundaries are
[`output/executable.h`](../compiler/src/output/executable.h) for orchestration,
[`output/darwin.h`](../compiler/src/output/darwin.h) for product inspection,
archive admission and linker policy, and
[`output/build_environment.h`](../compiler/src/output/build_environment.h) for
required tools, argument-vector execution, artifact paths and private staging.
Existing [`publication.h`](../compiler/src/output/publication.h) remains the
input-identity/alias/replacement authority.

Compiler-host input/output is separate from guest filesystem behavior and
execution-host runtime operations:

| Operation | Owner and required lifetime/failure behavior |
| --- | --- |
| Input acquisition and snapshot | `InputFile` owns one opened identity; `ParsedImage` owns the captured bytes and metadata. Do not reopen by path after validation. |
| Paths and physical identity | Existing build-machine file operations distinguish directory-entry identity and file identity. Guest DLL-name policy stays in dependency resolution. A future Windows compiler requires a separately qualified wide-path/share implementation. |
| Tool invocation | Build-machine process support launches argument vectors, retains native failure/status diagnostics and observes actual output. A failed tool does not authorize publication. |
| Private staging | Create temporary native products on the destination filesystem; RAII cleanup removes unpublished temporaries after failure. |
| Runtime/startup snapshots | Acquire each selected archive through the existing descriptor-bound input reader, copy it into private staging, validate that snapshot and link those same bytes. Replacing the original pathname after admission cannot substitute different native input. |
| Output replacement | Existing `checkedOutputDestination`/publication rules reject input/output and selected-archive aliases, recheck before replacement, and preserve valid previous output when generation, verification or publication fails. |

The build-machine implementation remains POSIX-specific where its current
contract requires that. A Darwin-hosted compiler emitting Windows products
would still use these Darwin/POSIX input, process and publication mechanisms.
Windows-native runtime implementation does not require a Windows-hosted Forge
compiler in the same task.

## Runtime mechanisms and ownership

The host mechanism boundary is private to the runtime. It represents owned
native output resources, native errors and exact accepted byte prefixes.
Compatibility code continues to define guest handle identity, buffer validation,
text conversion, last-error/errno and result publication. Native descriptors,
HANDLEs and pointers never become generic guest resource values.

[`host::OutputResource`](../runtime/src/platform/host/output.h) owns a private
implementation and is move-only. Its `CaptureResult` distinguishes captured,
unavailable, exhausted and other failed acquisition. `WriteProgress` preserves
accepted bytes even when an operation fails; `inspectionFailed` distinguishes
a failed prerequisite observation from a write error. The
[`host::Error`](../runtime/src/platform/host/error.h) category is a native
mechanism classification with an optional raw native code; Win32 and CRT map
it independently to their guest contracts. The private
[host wait declarations](../runtime/src/platform/host/wait.h) are implemented
by the current Darwin backend.

| Boundary | Native owner, borrowed values and operation contract | Guest responsibility |
| --- | --- | --- |
| Standard-output acquisition | A move-only host output owner acquires its own native resource from the selected standard stream. The original host stream stays borrowed during acquisition. Failure distinguishes missing source, exhaustion and other host errors, releasing every acquired resource. | Win32 decides whether a missing stream is admissible, issues opaque guest handles and maps capture failure to registration status. |
| Output transfer | A live owned resource borrows a bounded native byte span for the synchronous call. Return the exact committed prefix and classified native error, including failed inspection. Preserve raw native diagnostics. Destruction releases the resource once. | Win32/CRT validate guest memory and operation shape, stage bytes, map errors, perform text/buffer accounting and publish the guest count/result under their existing contracts. |
| Output signal policy | The Darwin backend reports safety requirements and checks current policy. The native executable or embedding host owns signal dispositions and shared native descriptor flags throughout a borrow. | Services retain their existing refusal behavior when the host cannot safely report an output failure. |
| Yield and wait | Host operations implement the already selected yield/finite/infinite wait, including native interruption handling. They run outside the instance lock where the existing service requires it. | Win32 selects `Sleep` semantics and preserves guest last-error state. HOST does not introduce cancellation or guest scheduling. |
| Invocation routing | Existing portable C++ `thread_local` routes native callers to the active managed invocation. | Core retains guest thread token, invocation, continuation and retirement authority; Win32 owns guest dynamic TLS slots. |
| Ordinary backing | Existing vectors/arrays own bytes; address-space records borrow them under MEM publication and teardown rules. | MEM alone owns allocations, backing identity, views, guest protection/page state and commitment. No sparse VM boundary is added without its consumer. |

Darwin's descriptor duplication, pipe/regular-file/socket mechanics and wait
implementation remain concrete backend code. Linux conditional branches and
portable mechanism tests are not Linux production-host admission. Standard C++
mutexes, arrays, vectors and native TLS remain directly used where they already
provide the required semantics.

## Startup and completion

Shared startup orchestration validates the generated artifact, creates the
managed process, registers the occurrence with owned startup inputs, invokes it
synchronously and destroys it after settlement. Native startup supplies native
arguments/environment and output-signal policy, reports diagnostic failures,
and renders the terminal outcome to its OS process interface. Embedding remains
a separate client of the public process ABI and supplies its own policy.

The full guest completion value is retained in the process result. Darwin
startup exposes the existing low eight exit bits to its process interface.
Windows startup must later preserve its defined DWORD exit observation; it
must not reuse the Darwin mask. A stdout match followed by a stalled reference
process is not successful completion. Guest `ExitProcess` remains a tagged
guest outcome until the responsible startup/embedding boundary applies its
policy, after resource retirement.

[`startup::runArtifact`](../runtime/src/startup.h) returns an `Outcome` containing
the failed/completed stage, runtime status and full process result. Shared
[`startup.cpp`](../runtime/src/startup.cpp) owns this lifecycle; native
[`platform/darwin/startup.cpp`](../runtime/src/platform/darwin/startup.cpp) owns
`main`, host signals/inputs and rendering. Both remain in the separate static
startup archive; embedded clients need not link native `main`.

## Artifact and provider identity

HOST contributes required inputs to BUILD and RTP. It does not create a cache,
provider lockfile, persistent unit format or instruction-qualification ledger.
The merged [BUILD.1 identity proposal](research/compilation-unit-contracts.md#2-identity-domains)
continues to distinguish semantic snapshot, native unit and final assembly.

| Owner/boundary | Facts to bind when consumed | Incompatibility consequence |
| --- | --- | --- |
| Guest image interpretation | Exact PE bytes/length, parser and guest ISA/mode/ABI/profile, selected base/relocation policy and entry contract | Reject contradictory input/configuration; invalidate affected guest facts rather than retagging them. |
| Native IR/unit | Resolved OS/ISA/ABI, canonical target triple/data layout, CPU/features, code/relocation model, target-sensitive native ABI observation and relevant emission contract | Regenerate target-sensitive IR; reject a mixed configuration even if the LLVM verifier accepts it. |
| Native object | Exact input IR/optimized bitcode, LLVM identity, IR and native optimization settings, native format, deployment and feature requirements, runtime/body ABI | Reject incompatible assembly or reuse. Equal symbol names or native pointer widths are insufficient. |
| Runtime/startup selection | Actual native machine/format, public runtime ABI and descriptor contract, target-compiled ABI observation, startup policy, minimum deployment, compiler/CRT/native-library requirements and archive identities | Reject at artifact selection/linking or runtime registration, according to which owner can establish the property. A filename is not a compatibility proof. |
| Provider selection | Existing guest API/CRT contract, implementation and state-domain identity, buffer/callback/effect policy, native adapter ABI and required target capability | RTP re-resolves or rejects; never silently select the Windows host CRT as the guest CRT. |
| Final product | Exact objects, runtime/startup inputs, linker/SDK/import-library identity, flags, subsystem/entry/unwind requirements and independently inspected native product | Publish only after product validation; keep previous output on failure. |
| Qualification | Guest input/observer/comparison contracts, producer revision, build environment, resolved target, runtime/provider identities, execution OS/architecture, every required stage/configuration | Retain failure, skip or blocked outcome; derive status through the existing evidence owner. |

Canonical persistent encoding and cache invalidation belong to BUILD.3. Paths,
native pointers and wall-clock timestamps are provenance rather than semantic
identity. The implementation must not claim that merely listing these future
inputs supplies a persistent artifact system.

Current enforcement covers the resolved module identity, independent native
layout/signatures, archive role/format/machine/compatibility records, inspected
deployment floors and snapshot-bound native input. Exact persistent LLVM,
linker/SDK/library and full artifact identities in the table are requirements
for their existing BUILD/RTP/evidence consumers; HOST.1 does not implement a
durable compilation identity or attest arbitrary tool binaries from a pathname.

## Initial Windows x64 profile

This is the selected bounded implementation direction for HOST.2a/2b, **not an
available target**. The current ordinary guest profile is deliberately retained
so the first port can isolate target/ABI/mechanism differences.

| Dimension | Selection or explicit deferral | Owner and acceptance gate |
| --- | --- | --- |
| Guest and native ISA | Existing Windows x64 guest; native Windows x64. Normal recovery/lifting; no execution of original instructions. | HOST.2c retains provenance and current guest negatives. |
| Native ABI/triple | Microsoft x64 native C ABI, `x86_64-pc-windows-msvc`; little-endian 64-bit native pointers. | HOST.2a target-compiled layout/signature agreement and executing caller/callee witnesses. |
| CPU feature floor | LLVM generic x86-64 baseline, including baseline SSE2; no host-native CPU autodetection or optional AVX requirement. This does not enable guest SSE instructions. | HOST.2a inspect generated requirements; HOST.2c execute on a recorded compatible CPU. Any extension requires explicit profile identity. |
| Native formats and subsystem | AMD64 COFF objects and ordinary PE32+ console executable; no ARM64EC, mixed-mode module or GUI startup contract. | HOST.2a verifies machine, subsystem, entry, imports, sections and unwind metadata. |
| LLVM and linker family | Repository-pinned stable LLVM family with `lld-link` and explicitly supplied Windows SDK libraries. Exact compatible release/SDK revision is deferred. | HOST.2a records checksum/tool identities and demonstrates actual linking/native execution without an implicit SDK download. |
| Native CRT/library family | Microsoft/UCRT-compatible native C/C++ runtime family for Forge itself. Exact static/dynamic linkage and C++ support-library packaging are deferred. Guest legacy MSVCRT behavior stays with the current provider. | HOST.2a selects one coherent compiler/CRT/STL/unwind combination, inventories required DLLs and demonstrates clean-host startup; RTP reviews any guest provider change separately. |
| Deployment version | Initial reference/qualification infrastructure may reuse the existing `windows-2022` x64 job family. That runner label does not define a supported Windows client range. Exact minimum Windows build and SDK API floor are deferred. | HOST.2a declares the version before execution, verifies imports/API availability and records the actual OS build. No Windows 10/11 compatibility claim before its required matrix runs. |
| Archives | COFF static runtime and startup archives (`.lib`), distinct from generated guest object and original guest PE. | HOST.2a rejects Darwin/wrong-machine/ABI inputs and retains exact archive identities. |
| Startup/result | Dedicated Windows native entry; shared managed startup/retirement; full guest DWORD completion reported under a declared process policy. Unicode command-line/environment capture requires explicit guest conversion. | HOST.2a/2c full-value, empty/Unicode argument/environment, startup-failure, resource-closure and embedding tests. |
| Storage | Current ordinary C++ backing and MEM authority, preserving existing guest addresses/page/accounting rules. Sparse native reservation is not required. | HOST.2b existing allocation/isolation/zeroing/rollback tests; MEM.2b owns any later sparse realization. |
| Required mechanisms | Owned standard-stream resources; synchronous exact-prefix writes; native error classification; yield/wait; existing native TLS and locks; native startup signal/error policy equivalent in scope. | HOST.2b actual Windows acquisition, borrowing, failure/partial-write/close/retirement and wait tests. No general files, sockets or async framework. |
| Compiler build host | Cross-generating/linking from an admitted build environment is the first consumer. A Windows-hosted Forge compiler is explicitly deferred. | HOST.2a demonstrates target-compatible tool/runtime discovery independently of build-host identity; Windows filesystem/process/locking portability is a separately authorized follow-up. |

Unresolved native deployment/SDK/CRT choices block Windows admission, not the
current Darwin extraction. HOST.2a must resolve them in one reviewable profile
before publishing or executing claimed Windows products.

## Existing evidence contracts

The existing ordinary `flag_add` and `shift_dword` observations receive explicit
`.v5` identity contracts because HOST.1 changes root/tests CMake target, ABI and
test wiring and the shared diagnostic consumers. All accepted `.v1`–`.v4`
contract objects remain unchanged; `.v4` is the active CI.4/process-exit
predecessor. The active associations and four affected per-form digests move
through exact old/new records in the existing qualification baseline, compared
with integrated main `7cfd438fa77baa7feff14261b03a206b8738ffe5`. Explicit net
transitions also retain comparison with the original `800a1d74` baseline.
The guest assembly,
initialization/projection helpers, native harness, manifests, selected case
entries, inputs, expected outcomes and accepted CI.4 reference behavior are
unchanged from that integrated base. This is a maintainer review
transition; fresh execution in every required configuration remains necessary.
It creates no instruction form, admission, observation scope or qualification.

The historical BUILD.0 reader now obtains its original diagnostic vocabulary
from a [versioned, hash-checked source snapshot](../tests/benchmarks/compilation/fixtures/README.md).
Hermetic history tests use the same pinned compiler and measurement-producer
bytes. Actual retained captures still require verification against their own
Git objects and execution records. HOST.1's compiler does not satisfy the old
compiler observation contract merely because those historical tests pass; new
captures require a separately reviewed producer/source contract. No retained
BUILD.0 digest, result or historical acceptance gate is rewritten.

## Handoff and acceptance

The [HOST.1 implementation validation record](research/host-portability/host1-validation.md)
binds the actual local producer, source-publication tree, commands, artifacts,
baseline comparisons and outstanding native/quality gates.

The focused checks are registered with the existing CTest inventory:

| Check | Observed boundary and limit |
| --- | --- |
| [`target_contract`](../tests/unit/target.cpp) | Default/explicit profile agreement, guest/configuration contradictions, unavailable target/ABI, module triple/layout/features and output preservation after refusal. |
| [`native_abi_contract`](../tests/unit/native_abi.cpp) | Independent target-C layout/type/signature agreement and mutation sensitivity. The target-native C++ record comparison runs only on the production host; portable checks do not claim native execution. |
| [`native_archive_contract`](../tests/integration/test_native_target.py) | Real cross-compiled Mach-O objects/archives, exact generated-object deployment, contradictory Apple platform commands, archive role and header/layout record admission, wrong machine/format/pointer model, packed layout, mixed/duplicate/malformed members and maximum archive deployment requirement. It inspects products without executing a target program. |
| [`runtime_host_output`](../tests/unit/runtime_host_output.cpp) | Owned capture, retained borrowing, category/native-error observations, acquisition failure and resource release under the current native implementation. |
| [`runtime_startup_contract`](../tests/unit/runtime_startup_contract.cpp) | Shared startup stages, process-ABI failure cleanup and full tagged result preservation through controlled ABI outcomes. Native process startup still requires integration execution. |

Existing runtime write/sleep/process, compiler publication, integration and
differential suites retain the wider guest semantics and native behavior checks.
Test registration describes the assertions available; actual outcomes and
environment limits must accompany the implementation evidence.

**HOST.2a** consumes the resolved target, independent target-compiled ABI
observation and native product boundary. It must implement COFF/PE generation
and validation, select compatible runtime/startup/SDK/CRT artifacts, qualify
native ABI/unwind and startup, and preserve build-machine publication guarantees.
Producing a COFF file alone does not satisfy its executable gate.

**HOST.2b** implements the private runtime host mechanism contracts on Windows
while keeping guest identities, memory, TLS, errors, callbacks and terminal
policy with existing owners. It must exercise real acquired resources and
failure/partial-effect settlement; stubs alone cannot establish Windows behavior.
It can proceed alongside HOST.2a without waiting for sparse VM support.

**HOST.2c/3** integrate the exact guest fixtures from the
[qualification plan](research/host-contracts-qualification.md), preserving
independent reference execution and existing CPU/evidence ownership. Full
R/W/D qualification remains downstream. Existing native Darwin build,
integration/differential, Debug/Release and sanitizer observations remain
required to qualify preservation of the production pair; a portable Linux
build or source review cannot substitute for them.
