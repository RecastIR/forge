# Application-driven delivery

## Authority and purpose

**Architecture-driven design, application-driven delivery** is authorized by the
INT.2 assignment and explicitly accepted under INT2-D11 on December 9, 2026 (EST). Architectural invariants determine how a capability
is implemented; a representative application's actual dependencies determine
which capability is useful next. Windows x64 to native macOS ARM64, immutable
executable content, managed single-chain execution and independent fail-closed
qualification remain the production boundaries. The
[maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576) separately accepts D01–D12
within the [decision register](decision-register.md)'s exact scopes. D11/D12 do
not select a final application binary, establish compatibility or authorize
another implementation track.

This document converts the independent
[INT.1b application assessment](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/application-readiness.md)
and [INT.1a feasibility challenge](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/architecture-challenges.md)
into selection and qualification requirements for INT.3. No candidate application
was built, recovered or executed in INT.2. Candidate feasibility is therefore a
recommendation, not a support claim.

## Capability progression

These are capability classes, not a total ordering or a schedule. A filesystem
utility can remain single-threaded and single-image; a frozen two-image
calculation can need no filesystem; a graphical pilot may need no GPU API.

| Class | Representative milestone | Minimum observation boundary | Deliberate limitations and likely gate |
| --- | --- | --- | --- |
| A0 | Existing controlled fixtures and qualification baseline | Exact selected instruction, sequence, memory, lifecycle and native-product observations | Existing evidence is claim- and producer-specific; [qualification reconciliation](qualification-reconciliation.md) owns the current conclusions. A0 does not certify an application. |
| A1 | Real fixed-buffer compiled-C workload | A frozen upstream algorithm in a reproducible Windows x64 PE, deterministic corpus and independent reference outputs | Exact emitted instruction/recovery/stack closure, no assumed CRT, file, thread, FP or vector support. |
| A2 | CRT-dependent command-line utility | Actual startup, argv/environment, output/error handling, allocator and termination of one toolchain/runtime profile | Runtime dependency closure, selected-function versus process-result semantics, callbacks and any static TLS must be explicit. |
| A3 | Filesystem-dependent utility | Open/read/write/close effects, cursor, error precedence, file bytes and sharing/retirement for selected API profile | D08 accepts the FS-P1 read-only first-file portions of IO.2a MD01–07/11–13. Writes/creation and broader profiles need their own admission; ordinary synchronous files can precede async operations, with sharing and memory authority from the first open. |
| A4 | Bounded multi-image **or** concurrent application | Frozen EXE/provider pair with cross-image state, **or** a selected guest-thread scenario with complete memory/lifetime observations | These are independent branches. Frozen composition does not require dynamic loading. Concurrency requires the unresolved all-access discipline and its native evidence. |
| A5 | Small graphical application | One chosen event/callback/window provider, deterministic input, state/pixel checkpoints and shutdown | A software-rendered single-window profile may precede a general graphics compatibility layer; thread affinity, callbacks and buffer ownership cannot be omitted. |
| A6 | Small open-source game | Exact source/build/assets, finite scenario set, repeatable input, state/save/frame or audio observations | Only admitted modes and dependencies are claimed. Optional network, audio or worker features cannot silently inherit another profile's result. |
| A7 | Large and complex application | Named scenarios, complete demanded dependency closure, compile/runtime resource envelope and late-execution checks | No current readiness claim or completion estimate. Executable mutation, unknown dynamic targets or unqualified ownership can exclude the selected binary. |

The class labels introduce no new architecture owner. Existing CPU, MEM, EXEC,
RTP, IO, HOST and BUILD owners retain their boundaries. An application
qualification owner coordinates their consumer requirements and observations;
the maintainer should assign that responsibility when selecting the consumer,
without requiring a new APP subsystem.

## First real workload: recommended selection

**Recommend the upstream zlib 1.3.1 Adler-32 implementation, called by a small
fixed-buffer driver, as the first candidate to inventory.** This is narrower
than the upstream example or a compression utility. It supplies real maintained
algorithm code with input-dependent loops, byte accesses, arithmetic and multiple
paths while avoiding a requirement to claim the complete zlib API.

INT.2 inspected the upstream
[adler32.c](https://github.com/madler/zlib/blob/v1.3.1/adler32.c), Git blob
`04b81d29bad1691878648d7ae1680726abd905e4`, and
[compress.c](https://github.com/madler/zlib/blob/v1.3.1/compress.c), Git blob
`f43bacf7ab97073455a08bfed03408851682bf22`, through read-only source retrieval.
The former contains short, unrolled and 5,552-byte block paths plus an optional
`NO_DIVIDE` implementation. The latter calls initialization, deflate and cleanup
and supplies default allocation callbacks. Those facts motivate the relative
scope; they do not determine emitted Windows instructions or prove Forge can
admit either program.

| Candidate | Value | Additional burden | Recommendation |
| --- | --- | --- | --- |
| zlib `adler32_z` in a frozen driver | Genuine upstream algorithm, finite deterministic outputs, bounded input storage, visible control/data flow | Freeze all headers/macros and ABI widths; inspect compiler-generated arithmetic/helpers, root/unwind metadata and stack use | First inventory candidate, subject to maintainer selection and actual binary closure. |
| zlib bounded compression through `compress2` | Adds meaningful output bytes, buffer-capacity failure and a larger real call graph | Deflate state/allocator, wider instruction/recovery closure and initialization/cleanup; fixed output storage alone does not eliminate internal allocation | Follow-on candidate if it supplies useful demand after the checksum slice; not the fallback assumption for A1. |
| Full upstream example or file compression tool | Exercises CLI and filesystem integration | CRT, formatting, gzip/file operations and runtime startup materially widen the profile | A2/A3 candidate after its own inventory. Do not describe checksum success as this program running. |

Selection should optimize for a useful complete observation, not simply for the
fewest rejected instructions. If a compiler shape is unsupported, record it and
either close that bounded prerequisite or approve a clearly named reduced build.
Do not replace the upstream algorithm with hand-written fixture arithmetic while
retaining the upstream support claim.

### Required selection record for INT.3

| Requirement | Concrete record before an application claim |
| --- | --- |
| Source availability | Exact upstream commit, original source blobs, headers, notices and a source-bundle digest; separate the constrained driver and every source change. The inspected tag/blob pair above is selection evidence, not the final build lock. |
| Reproducible Windows x64 build | Pinned compiler, linker and runtime inputs; target/ABI, options, preprocessor definitions, entry symbol, object/link map, PE digest and complete eager-import inventory. Repeat the build or explain a reviewed nonsemantic nondeterminism policy. |
| Frozen compiler options | Record optimization, inlining, vectorization, stack-protector, runtime, exception/unwind, feature-dispatch and entry choices as exact options. Verify emitted results; disabling vectorization is not proof that no vector instruction exists. |
| Runtime dependencies | Record all eager imports, helper routines, data references, callbacks, TLS/load metadata and any provider state. A statically linked binary can still contain a substantial runtime. |
| Recovery and memory closure | Retain entry evidence, recovered targets, unknown remainder, demanded instruction forms, executable stability, stack maximum/probe behavior and data extents. The current fixed stack must fit the actual bounded workload; no general stack-growth claim follows. |
| Independent reference | Run the identical Windows PE in the owner-approved independent Windows environment. A local native source port or baseline/O2 agreement alone is insufficient. Keep observer identity and failure separate from guest result. |
| Deterministic corpus | Record exact bytes, lengths, seeds where used, initial checksum/state and ordered sample identity; retain every required case, including rejected or incomplete observations. |
| Observable result | Record the full checksum value and untouched input/canaries in the defined accessible region, plus structured driver status. A low-byte process exit code is not a sufficient checksum oracle. |
| Cost and gap discovery | Record admitted/rejected shape, compilation phases, wall/CPU time, peak-memory method and runtime resource counts. If admission fails, retain the first real mechanism gap instead of claiming application failure is a CPU-only problem. |

For the Adler candidate, start with zero-length valid buffers; valid one-byte
buffers; lengths immediately below, at and above 16 and 5,552; several blocks
plus a tail; all-zero, all-255, alternating, incremental and fixed-seed byte
corpora; and supported initial checksum values. Compare a complete call with
equivalent chunked calls as an additional check, while preserving the independent
Windows output as the comparison authority. Null-buffer behavior must follow the
actual upstream preconditions: in the inspected implementation the length-one
path dereferences before the null check. An invalid pointer test must not be
invented as a defined algorithm result or confuse an observer failure with a
guest fault.

The proposed driver can place data in bounded static buffers and write a result
record for the independent harness. Keep selected-function and raw PE-entry
execution separate. A selected-root A1 result is useful even if process-return
research remains pending; it does not establish normal Windows process startup
and termination. If a freestanding entry or scalar `NO_DIVIDE` configuration is
selected, name that variant and preserve its source/option identity. Investigate
the ordinary variant as a separate demand; never mix their evidence.

## Application qualification model

An application observation binds the exact binary/dependency set, admitted
profile, transformation provenance if any, semantic startup configuration,
runtime providers, native target/toolchain, input/scenario and comparison policy.
Physical file identity and output publication identity remain separate from the
guest-visible executable name. The [accepted identity contracts](decision-register.md)
govern those distinctions; an application manifest consumes them and creates no
competing persistent registry.

| Observation dimension | Required practice |
| --- | --- |
| Results and side effects | Compare full relevant output, stdout/stderr, process or selected-root result, filesystem effects, API-state or pixels as applicable. Preserve API-defined partial effects and normalization rules. |
| Rejection and failure | Cover unsupported neighbors, malformed inputs, missing dependencies, resource limits and selected runtime failures. Confirm the intended gate, no partial successful publication and no false successful prior output. |
| Lifecycle | Observe initialization, work, guest sealing, owner-specific settlement/finishing, retirement and public completion. Separate guest outcome from cleanup and environment integrity under the accepted D05 completion contract; implementation and compound-failure evidence remain open. |
| Resource consumption | Record host RSS with its measurement limits, guest commitment, live/retained bytes, handles/resources, pending operations and cleanup to a defined baseline. Counters from one domain do not establish another domain's bound. |
| Repeated execution | Distinguish fresh occurrences, repeated calls allowed by an existing profile and unsupported reentry. Repeat construction/work/retirement to expose leaked authority and state drift. |
| Checkpoints | Use deterministic input/event identities and independently meaningful state or output checkpoints. Retain order and the history required to reach them. A still-running process is not a success oracle. |
| Save and resume | When the application supports saving, bind the save to binary, provider and scenario identity and compare restored externally visible state. An application save is not a Forge execution-continuation mechanism. |
| Late failure | Test at least one deliberately wrong later observable so the observer cannot pass after only startup. Add longer runs and later state only after a runnable consumer exists; preserve a full-history run when checkpoint replay would omit the cause. |
| Independent coverage | Keep required references and baseline/optimized native configurations separate; failed or unavailable stages cannot be hidden by an aggregate pass. Continue precise instruction/lifecycle regressions alongside application evidence. |

For graphical or game consumers, first define the exact input/event timing policy,
permitted nondeterminism, frame/state/audio comparison and shutdown boundary.
Do not construct a general walkthrough, universal save format or unattended
gameplay platform before a runnable consumer demonstrates the need. A short
scenario qualifies that scenario, not every level, content pack, mode or long
session.

## Planning consequences

General CPU coverage, whole horizontal tracks and general shared-memory support
are not prerequisites for A1 when its precise emitted closure fits the existing
profile. Existing per-form qualification remains required for each actual
expansion. Likewise, synchronous file calls, a frozen two-image pair and a
selected graphical pilot have independent bounded paths documented in
[dependency analysis](dependency-analysis.md).

INT.3 should turn an accepted consumer and its observed blockers into a plan
within the authorized maximum of two active development tasks project-wide.
INT.2b and BUILD.0d occupy the two current slots, with BUILD.0d receiving hosted
macOS priority. These documents provide conditions and choices; INT.3 starts only
after the [agreed integration boundary](integration-readiness.md). No final
implementation sequence or speculative task IDs are assigned here.
