# pcrecomp and PC game preservation (COMP.2)

## 1. Assessment

**pcrecomp establishes a useful, implemented pattern for game preservation:
shared binary-recovery and instruction-translation tools, combined with
application-owned runtime adapters, annotations, modifications and validation.**
Its strongest lessons for Forge are architectural separation, practical recovery
feedback, explicit guest-width marshalling, partitioned native compilation and
same-OS diagnostic execution. The inspected evidence does not establish a
general automatic porting solution or complete instruction/game correctness.
[Ecosystem and implementation boundaries](pcrecomp/ecosystem-preservation-build.md#1-repositories-and-evidence-boundaries)

The strategically relevant conclusions are:

1. **Windows-to-Windows preservation is a legitimate HOST consumer.** Real
   Windows services can reduce the compatibility-provider work when the guest
   data layout and callable ABI match. They still need translated callbacks,
   guest stack/state bridges, exception adaptation and lifecycle ownership.
   All three requested games produce **32-bit Windows executables**; requiring
   Windows 10/11 x64 does not establish x86-to-x64 output. A separately pinned
   SystemES3 host supplies an implemented Win64-to-Win64 route.
   [Host matrix](pcrecomp/memory-execution-runtime.md#6-same-os-and-cross-host-assessment)
2. **Generated C is a machine-state representation, not recovered original
   source.** Its convenient patch points and C toolchains are useful, but they
   do not remove instruction semantics, guest-state or host-language obligations.
   There is no measured reason here to replace Forge's LLVM backend.
   [Translation](pcrecomp/translation-and-certification.md#2-translation-representation-and-semantics)
3. **Reusable infrastructure and per-game work are both substantial.** The
   shared lifter/runtime code is real; so are manual seeds, version-specific
   address maps, function substitutions, graphics/input adaptations and scenario
   knowledge. These latter responsibilities belong in application integration
   and future PATCH profiles, rather than becoming compiler-wide assumptions.
   [Division of responsibility](pcrecomp/ecosystem-preservation-build.md#1-repositories-and-evidence-boundaries)
4. **Preserve Forge's explicit admission and memory authority.** Some pcrecomp
   routes emit no-ops or empty bodies for unsupported behavior, while others
   abort. A 4-GiB guest arena solves important pointer-width problems but its
   inspected reservation/protection behavior does not implement Forge's logical
   page-state contract. Those are route-specific tradeoffs, not evidence that an
   arena or generated C is intrinsically unsuitable.
   [Failure policies](pcrecomp/translation-and-certification.md#incomplete-recovery-has-several-outcomes)
   · [Memory and execution](pcrecomp/memory-execution-runtime.md)
5. **Keep successful comparisons scoped to their observers.** The adapted
   upstream 32-bit corpus produced 419/419 matches against Unicorn here, and a
   function-level mutation control detected the injected error. Separate
   negative controls demonstrated that two broader comparators can suppress
   defined integer differences. Passing a harness and qualifying an architectural
   claim remain different conclusions.
   [Experiments E2/E6](pcrecomp/README.md#experiment-outcomes)
6. **Partitioning is demonstrated; bounded memory and effective incremental
   translation need additional contracts.** Fixed function-count C chunks permit
   independent object compilation, but neither bound a large function nor supply
   complete dependency identities. In the synthetic workload, an unchanged
   regeneration rewrote all generated units and headers and triggered a full
   ordinary-Make rebuild. BUILD.1 should retain analysis-domain/unit separation,
   resource budgets and truthful invalidation requirements.
   [Compilation assessment](pcrecomp/ecosystem-preservation-build.md)
   · [E5](pcrecomp/README.md#compilation-measurement-boundaries)

This research changes no production compiler, runtime, admission, supported
host, feature advertisement, CI assignment or adopted architecture contract.
The findings below are recommendations for existing owners. They do not impose
new merge gates on unrelated work.

## 2. Baselines and evidence model

| Subject | Exact source identity / scope |
| --- | --- |
| Forge, latest `main` fetched at task start | `20b0d8d984ec8a35e253c034d59194d252bf93bb` |
| pcrecomp, primary subject | `a23ba8b9f765946714590b475222050608df9bfa` |
| Red Alert 2 / Yuri's Revenge | `c973ad7f6e04079f89a46ad38a905bcda7070e32` |
| Civilization III | `672038e48cb295b703a4ab87aa93ce4acd822614` |
| Knights of the Old Republic | `32b287ab3a63e56f48ab9f42137f1b407b1894b7` |
| SystemES3, bounded additional Win64-host inspection | `fc120d678d1ef6f967a3ba61fa1d2288cb13a20c` |
| SystemES3's own pcrecomp gitlink | `035c1eb39e717fef540a67d95bc6437ed37265ec`; different from the primary pcrecomp pin; not reproduced as a combined build |
| Research date | December 8, 2026, America/New_York |
| Independent execution | Linux x86_64, Python 3.12.16, GCC 14.2.0, GNU Make 4.4.1; synthetic inputs and comparison controls only |

Repository identities, languages, status, licenses and dependencies are recorded
in the [ecosystem inventory](pcrecomp/ecosystem-preservation-build.md) and
[SystemES3 inventory](pcrecomp/memory-execution-runtime.md#7-bounded-additional-repository-systemes3).
The [source manifest](pcrecomp/sources.json) retains historical file identities;
the [dated tag observations](pcrecomp/repository-status.json) retain release-ref
metadata separately from source/execution claims; the
[capture](pcrecomp/evidence/capture.json) records commands, environments,
source trees, producer hashes, artifact digests and observed outcomes. Full
upstream checkouts, generated C and native binaries remain outside Forge.

**COMP.2a corrects the experimental record reviewed at
`492f04d37dbafc9198975ed21210ca3a801472be`.** That version's authored SSE case
stored XMM3 instead of the arithmetic result in XMM0, and its integrity checks
did not reconstruct every reported outcome. The current v2 capture reruns the
same pinned upstream implementations with the corrected fixture and stronger
observation contracts. Historical v1 evidence remains available with its original
producer and these known limitations; it is not silently requalified. The source
findings, architectural recommendations and downstream owners remain unchanged.
[Correction and verification details](pcrecomp/README.md)

### Forge contracts reviewed

| Existing owner | Baseline relationship to this investigation |
| --- | --- |
| COMP.1 / COMP.1a | Retain the existing Daisy source/claim distinction, CPU-capability lesson and REC.1 proposal; no new Daisy execution or changed Daisy pin. [F-COMP] |
| ARCH / program architecture | Guest ISA/mode, guest ABI/data model, generated-code target and runtime provider remain distinct dimensions. Current implementation target stays Windows x64 → macOS ARM64. [F-ARCH] [F-PROGRAM] |
| CPU.0 / CPU.3 | The authoritative instruction-qualification contract adopts bounded forms, obligations, observation/configuration identities and CPU-D9. Existing qualification debt is not converted into a retrospective pass. [F-CPU] [F-QUAL] |
| MEM | MEM.2a.1–2a.4 have landed at this baseline; subsequent access/stack work retains the logical address-space, backing/view/page-state and transaction ownership. Historical reports' earlier status text does not override the current document. [F-MEM] |
| EXEC / CONC | State, entry authority, callbacks, fault effects, quiescence and retirement retain their existing owners. Research directions do not establish general multiple-thread execution. [F-EXEC] [F-CONC] |
| RTP | Provider identity, binding, guest/native data layout, state ownership and module lifecycle remain distinct from a host library's availability. [F-RTP] |
| IO / FS / NET | Resource identity, retained operation state, publication authority, namespace/share semantics and socket requirements remain with their existing tracks. No standalone NET.1 report was present in this pinned tree. [F-IO] [F-FS] |
| BUILD | BUILD.0/0a/0b evidence and the analysis-domain/unit-boundary audit are present. The similarly named architecture companion is BUILD.0's audit, not an adopted BUILD.1 implementation. [F-BUILD] [F-BUILD-ARCH] |
| HOST / PATCH | HOST.0 was not present as a standalone report at the pinned baseline. HOST/PATCH are downstream consumers of this research, not implemented backends or patch specifications adopted here. |

### Classification rules

**Documented** means an upstream description. **Source-observed** means the
identified code path exists. **Upstream-reported** means a result described by
the project, retaining its scenario/version limitations. **Reproduced** means
this investigation actually executed the named bounded configuration and retained
its observations. **Inference** identifies the architectural consequence drawn
from that evidence. **Proposed** means future work, not a current feature or
accepted decision. An unavailable input or environment remains **blocked**.

Fresh source inspection does not rerun an old game result. A release tag is not
an inspected output executable. A native executable header identifies its
architecture, but execution requires its own observation. Zero lift errors,
decoder recognition, emitted-function counts, successful compilation, startup,
scenario completion and sustained qualification are separate claims.
[Translation/test evidence](pcrecomp/translation-and-certification.md)
· [Historical integrity versus applicability][F-EVIDENCE]

The experiment runner uses upstream Python APIs, so its original research
orchestration is Python alongside Forge's existing evidence tooling. No new
runtime/build dependency is introduced. The upstream implementation is inspected
and executed in external source trees, not vendored or integrated into Forge.

## 3. Comparative architectural assessment

The dimensions below summarize the detailed chapters. “Source” is not a claim
that every listed implementation was independently run. The final column records
the recommended disposition rather than a competitive ranking.

| Dimension | pcrecomp: observed strengths and boundaries | Forge baseline and recommended action |
| --- | --- | --- |
| Architectural objective | Reusable toolbox plus game frameworks; broad application-directed engineering | General, explicit analysis/lifting/runtime boundaries; keep game adapters outside generic owners |
| Binary recovery | Automated seeds, prologue/branch/pointer rules, symbol tools, manual seeds, feedback from unresolved calls, x64 emitted-edge closure | Current recovery admits narrower evidence; use REC.1 to qualify new candidates and retain conflicting evidence |
| Translation representation | Multiple instruction-to-C emitters with native labels/calls and guest-address dispatch | Direct LLVM lowering remains appropriate; transfer behavioral requirements, not a new backend |
| Instruction semantics | Substantial integer/FP/SIMD handling; path-specific lazy/eager flags and approximations; C width/aliasing/alignment obligations | Preserve precise admission, defined behavior and optimization-specific checks; no overall correctness superiority is claimed |
| Instruction certification | Snippet, function and native-x64 test infrastructure; observed corpus passes have restricted state/configuration coverage | CPU-D9 form/obligation gates remain authoritative; add observer sensitivity and reference-independence cases |
| Guest memory | Direct/low-address and explicit-offset routes; implemented 4-GiB arena for 32-bit pointers on 64-bit HLE hosts | Preserve allocation/backing/view/page-state authority; evaluate storage mechanisms separately from guest permissions |
| Execution | Native C calls plus guest stack/address bookkeeping; global and explicit CPU routes; callbacks, guest unwind adapters and diagnostic original-code execution | Preserve tagged outcomes, authority/lifecycle and guest/native continuation distinctions; qualify every transition's admitted state |
| Runtime integration | Same-ABI Windows delegation and broad off-Windows HLE; subsets and success stubs vary by API | Use RTP/provider catalogues, IO ownership and per-API qualification; API presence alone does not establish guest semantics |
| Guest portability | Separate 16/32/64-bit machinery and ABI-specific hosts; not a universal data-layout abstraction | ARCH/CPU contracts should prepare consumers without claiming a second implemented guest |
| Host portability | Source routes for Windows x86/x64 and selected Linux/macOS game hosts; different dependencies and fallback rules | HOST should inventory exact OS/ISA/ABI combinations and establish independent executable/runtime evidence |
| Compilation | Function-count C chunks and ordinary object reuse; per-module DLL helper; large translation state and coarse regeneration remain | BUILD.1 needs bounded unit costs, cross-unit contracts, stable identities and dependency-aware publication |
| Modification | Function hooks, generated-line replacements, runtime overlays and presentation changes; targets are often VA/version-specific | PATCH should bind original identity, target predicates, composition, ABI and provenance; BUILD owns resulting invalidation |
| Qualification | Useful original-code oracle, milestones and saves; shared runtime and broad normalization limit independence | Distinguish instruction, sequence, subsystem, startup, scenario and extended application qualification |
| Preservation | User-supplied inputs/assets, source-level modification recipes and inspectable setup | Preserve dependency/input identities, redistributable recipe boundaries and reproducibility independently of current launcher behavior |
| Licensing | MIT-authored toolkit/game hosts, separate bundled/dependency licenses and original-game rights; packaging questions remain | No implementation reuse here; require a separate review of the actual future source/output/distribution composition |

Sources and detailed limits: [recovery/CPU](pcrecomp/translation-and-certification.md),
[memory/execution/providers](pcrecomp/memory-execution-runtime.md),
[ecosystem/patch/build/qualification/licensing](pcrecomp/ecosystem-preservation-build.md).

## 4. What the independent experiments establish

The [experiment record](pcrecomp/README.md) owns exact commands and measurements.
There are **27 expected stages**: **22 successful executions, two observed
nonzero exits and three excluded environment/scenario profiles**. The verifier
reconstructs the bounded outcome and build relationships as well as checking
integrity. Valid failure evidence remains a failed execution.

| Experiment | Reproduced observation | Limit |
| --- | --- | --- |
| E1 — minimal translation | Original two-function PE32 fixture recovered/lifted; direct native invocation returns 42 and preserves expected EBP/ESP, agreeing with original bytes in Unicorn | No Windows loader, CRT startup, real application or guest process lifecycle exercised; native return EIP is not observed |
| E2 — instruction behavior | Original full harness first fails GNU linking without libm; explicit compiler adapter then yields 419/419 upstream comparisons, checked against a separately reproduced input/configuration inventory. Eight independently authored cases retain complete bounded reference and target observations and independent expected results | The 419 cases retain upstream verdicts, while the eight additional cases retain raw state; Unicorn reference, global-register x86-32 path, O0 and selected observations/control; no ISA-wide or cross-host certification |
| E2 — SSE observer sensitivity | Corrected XMM0 store reconstructs binary32 3.75 (`00 00 70 40`). Executed subtraction and unrelated-XMM3-store controls produce matching but incorrect reference/target values, both rejected by the original arithmetic objective | Two executed controls are separate from retained-evidence mutation tests; final XMM lanes and MXCSR exceptions are unobserved |
| E2 — failure policy controls | Recognized RDRAND produces an unimplemented marker without a TODO; deliberately injected emitter exception produces an empty failed function while returning an inventory entry | Emitter behavior, not execution of RDRAND or a claim about every game driver |
| E3 — host artifact | Synthetic generated artifact is independently inspected as ELF64, EM_X86_64, and executed on Linux x86_64 | Windows, ARM64 and macOS artifacts/runs remain blocked |
| E4 — substitution | RA2 patch helper applies present targets and replacement directives; absent target leaves synthetic text unchanged without error | API-level synthetic source text, not an end-to-end patched game |
| E5 — partitioning/invalidation | 64 recovered synthetic functions produce eight body units plus dispatch. Ten snapshots plus exact compile/link observations establish the no-op build, full ten-object rebuild after identical regeneration, and full rebuild after the one-immediate edit; only the last body unit changes generated content | Source, declaration, catalogue, object and executable relationships are validated; one serial synthetic Make trial, not a game CMake benchmark or a million-instruction forecast |
| E6 — observer qualification | Eighty retained function-comparison rows reconstruct 40 original matches and 37 discrepancies after sin/cos mutation, with stop classifications and the upstream summary checked; synthetic controls expose untyped float and pointer-shaped-integer suppression | These rows retain the upstream comparator projection, not complete function architectural state. Mutation sensitivity establishes the tested property only; full game scenarios are upstream-reported and unrun |

The full suite's “match hardware” wording is preserved in its raw log but is
described as **Unicorn comparison** here. The comparison implementation is
inspected rather than treated as an infallible oracle. E6's integer controls
demonstrate why observation policies need their own semantic qualification:
`0x3f800000` and `0x3f800001` differ as integers yet satisfy the function
comparator's float tolerance; `0x00400000` and `0x00400001` are both treated as
pointer-like by the Civ3 comparator. The controls also confirm that ordinary
register/small-scalar differences are detected. These are reproducible bounded
limitations, not claims that an actual game save contained those exact errors.
[Raw controls](pcrecomp/evidence/E6.comparator-controls.log)

The SSE correction is itself a concrete observer lesson: reference/target
agreement can conceal an unobserved intended effect. Each bounded case now
declares initial state, mandatory observations, defined flag masks, independent
semantic expectations and unobserved state. The verifier reconstructs memory
from initial bytes plus retained changes; matching empty register dictionaries
or missing destination changes cannot establish agreement. The x87 depth
observation remains a TOP-derived proxy, not proof of final tag-word or live
register correctness. [Eight-case review and limits](pcrecomp/README.md)

Configuration checks bind the explicit libm adapter, both generated Makefiles,
the provisioned Linux x86_64 tool/dependency profile and the stage prerequisite
graph. They distinguish a deliberate profile exclusion from a stage blocked by
an actual failed prerequisite. These are retained-consistency guarantees, not
cryptographic execution attestation or complete toolchain provenance.
[Producer contract](pcrecomp/contract.json)

## 5. Actionable findings register

Priority is relative to the named consumer: **high** means resolve before that
consumer expands support; **medium** means include in its next implementation or
qualification slice. None creates an independent new development track.

| ID / class | Evidence and implication | Owner / priority | Dependencies and principal risk | Follow-up / disposition |
| --- | --- | --- | --- | --- |
| C2-01 / A immediate | Windows games use x86 hosts; Win64 host has a separate ABI bridge. OS identity alone does not imply delegation compatibility. [Runtime §6](pcrecomp/memory-execution-runtime.md#6-same-os-and-cross-host-assessment) | HOST.0 / ARCH / RTP — high | Guest profile, provider ABI, callbacks; risk of accidental pointer-width or calling-convention compatibility claims | Add the exact guest/output/host/runtime tuple and mechanism compatibility table to HOST.0 |
| C2-02 / A immediate | No-op, empty-body, zero-return and abort paths coexist. [CPU failure policies](pcrecomp/translation-and-certification.md#incomplete-recovery-has-several-outcomes), E2 | CPU / EXEC / RTP — high | Typed unsupported outcomes and executed-code provenance; risk of apparent success without an effect | Preserve Forge's refusal semantics; include reached-unsupported and fallback controls in qualification |
| C2-03 / A immediate | Offset arena and guest-visible temporary structures make pointer-width adaptation explicit. [Memory chapter](pcrecomp/memory-execution-runtime.md) | ARCH / MEM / RTP — high before x86 support | ABI descriptions and scoped guest allocations; risk of widened pointer fields or escaped temporary borrows | Add a 32-bit-on-64-bit marshalling experiment under the existing architecture/provider work |
| C2-04 / A immediate | HLE context save omits declared XMM/MXCSR; CPUID behavior differs by route/compiler. [Runtime/CPU chapters](pcrecomp/memory-execution-runtime.md) | CPU.1 / CPU.2 / EXEC / CONC — high | Admitted state and capability profile; risk of host features or incomplete context becoming guest promises | State-preservation sentinels around services/callbacks/yields; capability closure before advertisement |
| C2-05 / B future implementation | Seeds, indirect-call feedback and emitted-edge reconciliation improve practical recovery. [Recovery](pcrecomp/translation-and-certification.md#1-input-and-recovery-architecture) | REC.1 / CPU — medium | Provenance, instruction-boundary/entry proofs, closure budgets; risk of treating observations as execution authority | Add these as candidate sources to REC.1's bounded fixture inventory; reject ambiguous cases explicitly |
| C2-06 / B future implementation | Partitioned C/object compilation works; fixed function count and global headers do not bound cost or preserve incremental work. E5; [build chapter](pcrecomp/ecosystem-preservation-build.md) | BUILD.1 and downstream BUILD — high | Cross-unit state/ABI, stable unit IDs, memory/time budgets; risk of giant units or full invalidation | Include oversized-function disposition, narrow dependency summaries and write-if-changed publication in BUILD design |
| C2-07 / C qualification | Untyped float and pointer normalization can hide integer differences. E6 | CPU.3 / application qualification — high | Typed observation contracts and retained raw data; risk of a false pass from a broad normalization | Add comparator mutations before widening observation coverage; mask only predeclared justified fields |
| C2-08 / C qualification | Faulted references can skip target work yet enter agreement counts; original-code oracle shares loaders/shims. [CPU/ecosystem chapters](pcrecomp/translation-and-certification.md) | CPU.3c / HOST / IO / RTP — high | Independent references and complete stage accounting; risk of common-mode errors or skipped work counted as execution | Preserve independent producer outcomes, exact compared/omitted populations and native-platform provider references |
| C2-09 / C qualification | Game gates use milestone/checkpoint subsets; nonempty save intersections are not complete workload inventories. [Behavioral assessment](pcrecomp/ecosystem-preservation-build.md) | Existing test owners / future application qualification — high | Deterministic input/checkpoint contracts and termination expectations; risk of matching a short prefix after failure | Declare required scenarios, durations, checkpoints, failure signals and artifact identities before execution |
| C2-10 / D preservation | Address-tag patches can silently miss; timestamp identity and limited generation stamps omit dependencies. E4; [patch assessment](pcrecomp/ecosystem-preservation-build.md) | PATCH / BUILD / RTP — high | Original bytes, recovery identities, substitution ABI, patch ordering; risk of wrong-version edits, conflict overwrite or stale artifacts | Bind patch preconditions, exact cardinality, before/after identities, composition and invalidation; reject ambiguity |
| C2-11 / D preservation | Linked translated code and optional extracted icons can enter packages even when assets are user supplied. [Licensing](pcrecomp/ecosystem-preservation-build.md) | HOST / PATCH / licensing — high before distribution | Actual output/dependency/license inventory; risk of conflating toolkit license with input/output rights | Audit the intended distributable separately; prefer reproducible user-side recipes until rights are established |
| C2-12 / E application-specific | Sidebar repair, voxel changes, debug function replacements and asset overlays use original-game knowledge. [Modification traces](pcrecomp/ecosystem-preservation-build.md) | PATCH / application host — medium | Named executable version and scenario validation; risk of leaking game assumptions into shared semantics | Keep application annotations/providers separate and test modified behavior against its explicit objective |
| C2-13 / F rejected transfer | An arena, one machine lock, host exits and success stubs suit some standalone subsets but do not supply Forge's ownership/retirement contracts. [Runtime chapter](pcrecomp/memory-execution-runtime.md) | MEM / EXEC / CONC / IO — retain contracts | Embedding, concurrent access, revocation, partial effects; risk of host behavior replacing guest semantics | Reject those shortcuts as substitutes; evaluate mechanisms only with the owning semantic qualification |
| C2-14 / F not justified | No equivalent-workload evidence favors rewriting LLVM output to C or inheriting entire foreign runtimes. [CPU comparison](pcrecomp/translation-and-certification.md) | ARCH / BUILD / RTP — retain direction | Workload equivalence and separate reuse review; risk of losing explicit contracts for an unmeasured benefit | Transfer requirements and experiments; no backend rewrite or code integration proposed |

## 6. Proposed follow-up scopes

These are additions to existing task ownership, not new automatically accepted
milestones. Work already underway should absorb applicable cases without being
renamed or duplicated.

**HOST.0: exact delegation profiles.** Distinguish guest executable ISA and
address width, native output ISA, host OS/process bitness, guest and provider
ABIs, CRT identity and original-code fallback policy. First qualify a synthetic
import plus a nested callback, guest-visible pointer/structure transfer and
failure/retirement path. A same-OS test must identify what remains shared with
the reference and cannot use shared-provider agreement as independent provider
qualification. Acceptance requires both output-header and execution evidence for
the selected tuple, with unavailable tuples explicitly absent.

**CPU.3c and downstream observation work: prove the observer sees errors.**
Use state sentinels and deliberately corrupted GPR, flag, memory, FP and vector
observations for the actually admitted forms. Require an independently expected
effect where one is available; agreement alone does not prove it was observed.
Preserve reference execution when
target compilation/execution fails; separate reference-invalid, target-skipped,
timeout and compared populations. Add field-typed normalization controls before
save/state comparison becomes an application gate. Existing CPU-QI5/QI9 already
require these properties; COMP.2 supplies concrete adversarial cases, not a
second instruction inventory. [F-QUAL]

**BUILD.1/downstream BUILD: make independent artifacts semantically useful.**
Include stable compilation-unit identity, a bounded oversized-function policy,
cross-unit state and callback contracts, dependency summaries, resource-budgeted
workers and staged publication. A null regeneration should preserve unchanged
artifact bytes and avoid unnecessary rebuilds. A patch changes its target and
declared dependencies; changes to imported ABI/state layouts invalidate their
actual consumers. Measure peak resources across the whole pipeline, including
analysis and linking, before forecasting commercial-game compilation.
[F-BUILD-ARCH]

**Future PATCH contract: reproducible transformations with typed targets.**
Start with one original synthetic function substitution and one instruction/data
patch. Bind input digest/version, original bytes or recovered identity,
precondition, target cardinality, guest ABI, modified effect, ordering/conflicts,
transformation provenance and resulting BUILD dependencies. Missing targets,
wrong bytes, overlapping incompatible patches and stale generated outputs must
be explicit failures. Keep original-behavior and intentionally modified-behavior
qualification distinct. Application providers own rendering/timing/gameplay
changes; the shared compiler owns faithful translation of the selected input.

The recommended immediate work is therefore to feed C2-01/02/04 into the
current contracts and C2-07/08 into CPU.3c, then carry C2-06/10 into BUILD/PATCH.
No commercial game acquisition, Windows backend implementation or production
instruction expansion is required to use these findings.

## 7. Limitations and deliverable map

No commercial game was acquired or run; no Windows or macOS/ARM64 execution was
available. No release archive, complete dependency supply chain or full game
license entitlement was audited. Source-level concerns about context, memory
protection, unsupported instructions and API semantics are not presented as
reproduced failures in named games. The native scalability experiment is small,
serial and informational; there is no Forge/pcrecomp performance ranking.

| Requested deliverables | Location |
| --- | --- |
| Architecture, ecosystem, dependencies, source identities | This report; ecosystem chapter; sources.json |
| Recovery, translation, instruction coverage/certification | [Translation and certification](pcrecomp/translation-and-certification.md) |
| Memory, execution, native runtime, same-OS/cross-host configurations | [Memory, execution and runtime](pcrecomp/memory-execution-runtime.md) |
| Modifications, preservation, build scalability, behavior, licensing | [Ecosystem, preservation and builds](pcrecomp/ecosystem-preservation-build.md) |
| Original probes, contracts, raw observations and reproduction limits | [Experiment guide](pcrecomp/README.md), probe.py, contract.json and evidence/ |
| Comparative assessment, findings register, proposed follow-ups | Sections 3, 5 and 6 above |

### Review and memory/resource safety

The chapters received independent cross-review. COMP.2a corrects the review's
four findings: the SSE fixture, substantive outcome reconstruction, build
relationships and configuration binding. Independent implementation review also
caught inconsistent self-check stop records, meaningless discrepancy records,
an unchecked ELF artifact type and partial-log/status schema gaps; focused
negative tests cover those defects. Source and historical producer checks use
the existing `History` mechanism and never substitute a current working tree for
a recorded revision. [Reproduction and validation](pcrecomp/README.md)

There is no production ownership change. Probe processes own their temporary
files and bounded subprocesses; generated code/binaries remain in an explicit
external work directory, while the repository retains text evidence and hashes.
The original native harness owns and frees its synthetic memory window. This is
not a sanitizer or runtime-memory qualification of pcrecomp or Forge.

## Forge baseline sources

[F-COMP]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/daisy-comparative-investigation.md
[F-ARCH]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-architecture-extensibility.md
[F-PROGRAM]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/program-architecture.md
[F-CPU]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-cpu-architecture.md
[F-QUAL]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/instruction-qualification.md
[F-MEM]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/guest-memory-architecture.md
[F-EXEC]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-execution-state-research.md
[F-CONC]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/concurrent-guest-execution-research.md
[F-RTP]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/runtime-provider-architecture.md
[F-IO]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-io-execution-architecture.md
[F-FS]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-filesystem-architecture.md
[F-BUILD]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/compilation-scalability.md
[F-BUILD-ARCH]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/compilation-scalability-architecture.md
[F-EVIDENCE]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/evidence-revisions.md
