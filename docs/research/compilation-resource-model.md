# Compilation resources, partition policy and global analysis (BUILD.1)

## Status and scope

**Source baseline:** `20b0d8d984ec8a35e253c034d59194d252bf93bb`, which includes
BUILD.0/BUILD.0a in PR #63 and BUILD.0b in PR #69. **Implementation target:**
Windows x64 to native macOS ARM64. This document defines proposed BUILD resource
contracts; it changes no production owner, limit, analysis algorithm or scheduler.

The [unit architecture](compilation-unit-architecture.md) owns stage decomposition
and the implementation sequence. The [decision ledger](compilation-unit-decisions.md)
and [BUILD.2 qualification](compilation-unit-qualification.md) own their corresponding
requirements.
The [unit contracts](compilation-unit-contracts.md) own identities, summaries,
invocation, shared support and assembly compatibility. This companion owns the
partition comparison, cost vocabulary, resource lifetimes and global-analysis
investigation. The accepted [BUILD.0 report](compilation-scalability.md),
[ownership audit](compilation-scalability-architecture.md) and
[evidence-validation contract](compilation-scalability/evidence-validation.md)
remain authoritative for historical measurements and their limitations.

**Conclusion:** serial, deterministic packing of complete admitted bodies is
the simplest initial partition policy. It can limit the amount of IR submitted
to one backend invocation, subject to oversized-body handling. It does not bound
global recovery, global analysis, shared support, linking or total physical
memory. No numerical production unit budget or million-instruction feasibility
claim follows from the evidence available here.

## 1. Historical evidence and what it permits

The observations below belong to measurement revision
`2eeb9ebf71a980068490abc70602b061ef30b84e`, not to a new run at the BUILD.1
baseline. BUILD.0b validated its historical configuration and ledger binding;
it did not remeasure it. The later successful observer qualification and two
failed observer captures remain separately identified in the
[execution ledger](compilation-scalability/execution-ledger.json).

| Historical observation | Architectural consequence | Limit on interpretation |
| --- | --- | --- |
| Wide O0 recovered **99,995 instructions**, 5,882 functions and 5,881 call edges; sampled process-group RSS was approximately **1,189.7 MiB**. | Include retained coordinator/frontend memory and backend children in the same observation window. Establish independent unit lifetimes before parallelism. | One 100k-target trial on a hosted native ARM64 VM; not a qualified memory requirement for another input or host. |
| Dense 10k O0 emitted **84.06 LLVM instructions per guest instruction**, versus approximately **21.73–25.82** for recursive/deep/wide 100k O0. | Instruction count needs shape-sensitive companion predictors, especially call and target incidences. | Workloads differ in scale and topology. These are observed amplification ratios, not coefficients that can be multiplied into a guaranteed memory cap. |
| All three O2 repetitions of wide, deep and dense workloads near the 10k target exceeded the **30-second** experimental cutoff; `opt` was still observed. | Keep optimization mode in estimates and qualification. Smaller backend inputs deserve investigation. | A timeout is censored work, not a completed duration or a proof that a workload cannot finish. |
| Wide group analysis increased from **0.0233 s at 9,997 instructions** to **3.0737 s at 99,995**, approximately **132x** time for **10x** recovered instructions. | Investigate caller revisits, convergence and worklist behavior separately from backend partitioning. | This comparison is an observation, not an asymptotic complexity proof or isolated attribution to one routine. |
| Recovery and analysis retain complete reachable structures before emission; parent analysis/module owners survive into external compilation. | Distinguish global and unit-local owners and specify release barriers. | Source-observed lifetime overlap does not identify its byte contribution or establish a leak. |
| No connected million-instruction compilation was successfully qualified. | Retain an explicit large-scale qualification frontier. | A million-target catalogue/data control recovered only 16 instructions. Generator counts, timeout samples and resource projections cannot substitute for a successful connected compilation. |

Sources: [observed compilation costs](compilation-scalability.md#observed-compilation-costs)
and [experimental frontiers](compilation-scalability.md#experimental-frontiers-variability-and-measurement-limits).
The original input, toolchain, runtime, native host and observer identities stay
bound to those results. The BUILD.1 source review establishes current ownership
relationships independently; it does not transfer old timings to newer sources.

### Measurement rules carried forward

- A process-group sample is a non-atomic scan sum. Shared pages may be counted
  repeatedly, short peaks may be missed and sequential processes can span a
  scan. It is not an exact simultaneous unique-physical-memory measurement.
- Parent lifetime high-water RSS is not a stage-local peak. Never add it to a
  child peak or a group sample as though all three were simultaneous disjoint
  allocations. In wide 100k O0, adding independent process peaks would give
  1,682.828 MiB, while the recorded group estimate was 1,189.703 MiB.
- Missing phase samples remain missing. BUILD.0 had no wholly contained group
  scan for 80.3% of successful named phase intervals. Boundary readings remain
  useful but cannot fill in an unobserved maximum.
- The observer itself has cost and is outside the measured compiler group.
  Its 10k calibration showed material timing perturbation. No fixed correction
  factor is established, and no instrumentation-only speed comparison is valid
  without a perturbation control.
- Logical/allocated temporary disk bytes, object size, instruction-section
  size and final executable size are different measurements. Runtime/startup
  code in the final artifact is not guest-body code alone.
- O0 and O2, completed and censored trials, semantic rejection and resource
  termination, and historical captures with failed measurement integrity remain
  separate populations. BUILD.0's hypothetical scenarios are planning examples,
  not performance acceptance thresholds.

These rules also apply to future per-unit measurements. The
[BUILD.0 resource accounting](compilation-scalability.md#resource-accounting)
and [calibration findings](compilation-scalability.md#measured-profilersampler-perturbation)
contain their full definitions.

## 2. Partition policies

A compilation partition assigns already admitted bodies to backend units. It
does not decide executable reachability, reclassify unknown effects, change
guest image ownership or authorize an instruction. A semantic-analysis SCC and
a native-symbol dependency cycle need not be a compilation unit. The
[current recovery restriction](../../compiler/src/lift/recovery.cpp), enforced
by `indexTransfers`, still rejects a transfer SCC containing a recursive
cross-function tail transfer; splitting the objects cannot bypass it.

| Policy | Determinism, calls and optimization | Resources and overhead | Reuse, stability and exceptions |
| --- | --- | --- | --- |
| Monolithic | Sort admitted bodies explicitly; every call stays in the module and whole-module optimization remains available. | One object/tool sequence minimizes fixed invocation and object overhead; no partition-derived limit on live IR or backend state. | Any body change affects the unit. A whole guest module can be arbitrarily large within admission limits. Preserve as a one-unit plan/control, not a second production pipeline. |
| Function-based | One stable body identity per unit; ordinary recursive calls and most direct calls become native external references. Cross-body inlining needs later cross-unit optimization. | Small per-unit body sets, but no protection against one oversized body. Object/symbol/relocation count, tool startups and final-link work can be high. | Fine granularity and stable membership when unrelated bodies are added. Good qualification control; expensive default for many tiny functions. |
| Fixed-size | Stable traversal and explicit additive thresholds pack complete bodies. Calls may cross boundaries independently of graph structure. | Limits selected structural counts per unit, not LLVM memory. Amortizes fixed costs compared with function-per-object. Secondary shape limits are needed for dense calls. | Small insertions can shift later bucket boundaries. One body over the threshold needs an explicit outcome; no intra-body splitting is implied. |
| Dependency-aware | A deterministic edge policy groups related bodies, potentially preserving inlining and reducing boundary crossings. Ordinary recursion does not make grouping mandatory. | Clusters can grow beyond any useful limit; treating SCCs as indivisible can recreate a monolith. More planning/index work. | Small edge or caller-origin changes can reorganize large regions. Guest-module grouping retains image provenance but does not ensure manageable units. |
| Cost-budgeted | Stable order plus a versioned cost estimator and fixed comparison rules produce reproducible membership. Model decisions affect boundaries. | Accounts for more than instruction count, but prediction error and opaque backend behavior remain. Calibrating different optimization/target profiles costs work. | Estimator updates invalidate plans; floating-point ties or host-load-dependent choices must not accidentally change durable membership. A body can exceed an estimate or an execution limit. |
| Hybrid | Deterministic bounded dependency preference under explicit structural/cost ceilings; cut edges when groups are too large. | Can balance object overhead and locality, but adds clustering choices before their benefit has been measured. No stronger memory guarantee than its estimator/enforcement. | Potentially useful later, especially for stable hot clusters. Dependency-group oversize must split between bodies, or reject if one body is oversized; SCC membership is not an exemption. |

Guest-module boundaries are provenance and shared-support boundaries, not a
universal size policy. The first implementation admits one image as today.
Future module-aware planning may avoid mixing image memberships in a unit, but
must allow multiple units per image and separately record cross-image semantic
dependencies. Generic packing operates on opaque image/body identities and
structural summaries; it must not bake PE RVAs or x64 register rules into its
container algorithm.

### 2.1 Recommended initial policy

**Proposed for BUILD.2:** deterministic sequential packing of whole bodies in
canonical `(guest-image identity, admitted body identity)` order. The exact
canonical encoding belongs to the [identity contract](compilation-unit-contracts.md).
Use integer structural counters, checked addition and explicit thresholds for
guest instructions, blocks and call-target incidences. Include body count as an
independent guard on per-unit declarations and bookkeeping; it does not bound
total object count or final-link overhead. Record all
thresholds and the policy version in the plan. Do not choose numeric defaults
from BUILD.0's illustrative 10k scenario.

1. Validate the coherent analysis snapshot and produce a complete sorted body
   inventory. Deduplicate identities by validation, not by dropping records.
2. Compute each body's structural features from settled recovery/summaries.
   A missing counter or arithmetic overflow rejects planning with context.
3. If adding a body would exceed any configured unit threshold, close the
   current nonempty unit and retry that body in a fresh unit.
4. If the body alone exceeds a threshold, apply the explicit oversized-body
   policy below. Never drop it, truncate its CFG or treat its effects as empty.
5. Emit a membership manifest and external dependency set. Validate exactly
   one owning unit for each admitted body, regardless of recursion or cycles.

This is a fixed-size baseline with several measured structural dimensions,
not a calibrated cost-budgeted scheduler. It is simpler to review than graph
clustering and makes monolithic, function-per-unit and several split plans
available through the same architecture. BUILD.2 should run units serially;
runtime load and available RAM may influence whether a plan can execute, not
silently change membership of an already identified plan.

Determinism does not imply edit stability. A new early body can shift many
later boundaries. Record that cost honestly and defer stable bucket schemes,
content-defined cuts and optimization-driven clustering until BUILD.3/5 have
a demonstrated reuse/optimization need. Even a one-unit plan uses the same
summaries, ABI declarations, shared-support contract and assembly checks.

### 2.2 Oversized bodies and dependency groups

Distinguish three different limits:

| Limit | Meaning and required outcome |
| --- | --- |
| Semantic admission limit | Owned by recovery/CPU/MEM/EXEC policy. For example, `maxFunctionBytes` currently limits a recorded decode window to 64 KiB. Rejection remains the original unsupported/admission result; more host memory does not authorize it. |
| Soft planning target | A desired structural/cost size for ordinary units. Default oversize outcome is an explicit `OversizedBody` planning result identifying the body, violated dimensions, limits and policy. A caller-selected dedicated-singleton policy can override only these soft targets and must be recorded in the plan. |
| Execution resource constraint | An operational byte/time/disk/process constraint with a stated enforcement mechanism and uncertainty. A singleton exception cannot silently relax it. Execution may require a newly selected budget, defer or reject. An estimate below it is not proof that the operation fits. |

The dedicated-singleton alternative means the whole otherwise admissible body
is attempted under explicitly revised limits; it is not authorization to
change semantic admission, skip validation or split a body mid-CFG. BUILD.2
need only implement the fail-closed default. Ordinary dependency clusters can
be separated across objects using the settled ABI; an oversized SCC does not
force a singleton cluster. Any genuinely inseparable requirement must be named
and qualified as a semantic/ABI dependency, not inferred from graph topology.

## 3. Provisional cost model

The purpose of an estimate is to support planning, job admission and diagnostics
without first materializing the full LLVM program. It is separate from semantic
admission and from the process observer's enforced stop policy.

### 3.1 Features and availability

Stages: **P** before recovery; **R** after recovery; **A** after settled semantic
analysis; **E** during LLVM emission; **B** after native backend completion.
The first reliable availability below does not imply every earlier proxy is
useless; proxies must be identified separately from recovered observations.

| Feature | First useful availability | Meaning, producer and limitation |
| --- | --- | --- |
| File size, executable section extents, recorded candidate count | P: immutable input and parsed/discovered metadata | Useful for snapshot/catalogue costs. A PE range or file byte is not an admitted instruction or reachable function. |
| Recovered guest instruction and distinct code-byte counts | R: recovered bodies | Actual admitted extents, excluding padding that was not recovered. Do not replace with generator/source estimates. |
| Body and basic-block count | R: finished recovered inventory/CFG | Predicts declarations, per-body support and block bookkeeping. A single large body differs from many small bodies at equal instruction count. |
| CFG edge count and multiplicity | R: validated finished CFG | Preserve duplicate emitted edges where semantics require them. A block count alone misses join and PHI complexity. |
| Call-site count and guest-target incidences | R: validated call records | Count sites separately from the sum of bounded targets. Dense graphs can expand checks and state transfer at each incidence. |
| Graph topology, fan-in/out, SCC sizes, tail closure | R for transfer topology; A for settled dependent effects | Useful to classify recovery/analysis and potential ABI costs. A compiler-unit budget cannot cap global fixed-point work just by cutting edges. |
| Indirect targets and callback/registration origins | R/A after all relevant origins settle | Count inventory and checks; newly admitted origins can invalidate recovery and summaries rather than merely increment a feature. |
| Selected initialized bytes, zero extent, relocations, import cells | A: image selection and global support plan | Charge canonical shared support separately. Do not multiply an image's writable storage by the number of referencing units. |
| Register/flag liveness, carried effects, checked accesses and service signatures | A: authoritative semantic summaries | Shape-dependent estimate of lowering/check overhead. Known empty, unknown and unsupported cannot collapse to zero. |
| Expected LLVM amplification | A: heuristic derived from preceding features and versioned historical observations | No full module is needed. Unknown categories return an unknown estimate or a conservative policy class; do not silently reuse a ratio from a different profile. |
| Actual LLVM instructions, blocks, declarations, constants and serialized bytes | E: per-unit emission/profile | Feedback for future plans and an optional stop-before-backend check. A cap discovered here cannot undo emission memory already spent. |
| Optimization mode, pass pipeline and target/backend profile | P: requested configuration; used at A and E | Identity includes exact LLVM/tools, target triple/features/layout and codegen options. Unknown topology-by-mode interaction remains uncertainty. |
| Actual optimizer/backend time, process-group samples and object size | B: validated receipts | Calibration outcomes, including timeouts/stops and failures. Successful-only histories cannot erase expensive censored outcomes. |
| Per-context/tool startup, declaration and runtime/support overhead | P as profile selection; B for observed calibration | Fixed costs must be measured separately where possible. Whole-process bytes/instruction includes fixed/global costs and is not a marginal per-body allocation. |

Source producers are the existing [profile model](../../compiler/src/compilation_profile.h),
[`RecoveredFunctionGroup`](../../compiler/src/lift/recovery.h),
[`GroupAnalysis`](../../compiler/src/lift/group_analysis.h) and
[`ImagePlan`](../../compiler/src/lift/image_memory.h). A future independently
owned summary must expose the features it can establish without retaining those
source objects. Profiling output remains observational, not an authority for
guest semantics.

### 3.2 Interface shape and provenance

The following is a **conceptual typed interface**, not new production types or
a serialized schema:

```text
estimate(UnitFeatures, SemanticSnapshotIdentity, HostCompilationProfile,
         EstimatorIdentity) -> CostEstimate

CostEstimate:
  category = HistoricalObservation | HeuristicEstimate | Unknown
  quantities = optional working-set bytes, wall time, output bytes, temp bytes
  scope = unit frontend | optimizer | codegen | shared support | assembly
  dependencies = feature provenance + tool/configuration identities
  evidence = applicable historical receipt identities
  uncertainty = unmodelled features + censored observations + applicability limits

applyPolicy(CostEstimate, StructuralCounts, ResourcePolicy)
  -> Eligible | Defer | Oversized | Unestimated | Invalid
```

Resource-policy limits have their own kind and enforcement scope. A
`ConservativePolicyLimit` is a selected restriction, not an estimated byte
count. `QualifiedResourceBound` must name the admitted domain, measurement or
proof method, enforcement and host conditions; **none is established here**.
Optional quantities are explicitly absent when unknown, never zero. Estimates
must identify whether parent/unit/backend costs overlap and whether shared costs
are already included. An estimator must not charge the whole parent process to
every unit and then call the sum a measured concurrent footprint.

Simple integer structural limits are sufficient to make BUILD.2 planning
reviewable. Fit resource models only after actual separated-unit observations
exist. A future model may combine a fixed term, instruction/block terms and
call/target/check terms, with configuration-dependent interactions; this task
assigns no coefficients. Preserve exact estimator versions, deterministic
rounding and tie rules before estimates control durable partition membership.
Live observed pressure can reduce concurrency or stop a job without rewriting
its semantic contract or pretending its prior estimate was a bound.

## 4. Ownership and release barriers

The baseline implements the existing monolithic lifetimes in the second
column. The final two columns are proposed release contracts. They require
implementation and qualification before any earlier destruction is sound.

| Resource | Baseline owner and retained borrows | Proposed lifetime and release barrier | Required evidence before release |
| --- | --- | --- | --- |
| Immutable input snapshot | `ParsedImage` owns bytes and the COFF object; the latter, mapped ranges and `Step::bytes` borrow bytes. `AnalyzedImage` owns the image. | Global input lease through all byte-dependent recovery and unit redecoding, unless replaced by an independently owned verified byte store. | Reopening a path is insufficient; identity and bytes must remain the admitted snapshot. Destroy COFF/views before bytes. |
| Executable metadata and function catalogue | `ParsedImage` metadata; `AnalyzedImage` ranges/findings; service/import records can be borrowed by recovery. | Detach only needed immutable metadata/provenance into the snapshot. Catalogue can eventually release after recovery closure and summary publication. | No retained section/import/range pointer; preserve original input alias/publication guard and contrary admission evidence. |
| Decoder metadata and instructions | `RecoveredFunctionGroup` owns decoder and bodies; opcode names borrow decoder, bytes borrow image. | Initially global through analysis; eventually decode one unit from immutable bytes under the settled snapshot. | Local decoding must reconstruct the admitted instruction extents and transfer evidence exactly; no independent re-admission or new IR is implied. |
| CFGs, call records and incoming indices | Bodies own graphs/calls; incoming/callback/source references borrow other group records. | Release full recovery only after every consumer uses independently owned summaries/IDs. Local CFGs then live through that unit's emission. | Remove pointer edges in `FunctionPlan::tableInstructions`, `CallSiteEffect::site` and callback/incoming references; retain proof and negative dependencies. |
| Global interprocedural working state | `analyzeGroup` owns `FunctionAnalyzer` instances, block address/spill states, suspended cursors and worklists. | Release after convergence and a validated summary snapshot. They need not survive unit compilation. | Effects, reachability, image selection and proof validity are settled together; a partial epoch cannot be published as complete. |
| Semantic summaries and indices | No detached API today; `GroupAnalysis` retains group borrows through verification. | Coordinator owns immutable summaries; units borrow stable values or verified materialized slices. | No parser/decoder/CFG/call-site/LLVM pointers. Referenced summary records stay alive until the consumer is done. |
| Shared image support plan | `ImageMemory` borrows source evidence; `ImagePlan` owns relocated selected bytes, with service catalogue borrows. | One support owner emits canonical image data/descriptors/import bindings; units reference it. Release generation buffers after verified support output. | One logical image/occurrence contract; preserve MEM backing, exclusions, initialization and relocation identity. Shared output itself can be large. |
| Unit-local LLVM context/module | Caller context outlives returned module. `emitGroup` currently declares/emits all bodies. | One independent context/module per active unit. Destroy module before context after verified object generation or complete serialization. | No `Value*`/`Type*` shared between contexts; finalization/diagnostics and serialized output no longer borrow IR. |
| Unit-local decoded representation | Currently group-owned alongside emitted IR. | Release after unit IR construction/verification no longer needs source-local proofs; later tools consume serialized IR. | All required provenance/diagnostics and dependency receipts are owned values; failures remain attributable after destruction. |
| Serialized IR/bitcode | Private native staging owns `.ll` and optional optimized `.bc`; backend tools read files. | Keep until downstream consumer succeeds and evidence policy allows removal. Unit outputs can replace upstream files after validation. | Close/validate before consumption. Do not delete input while a child is using it. Resume requires separate BUILD.3 completeness records. |
| Native objects | Private staging retains one object today. | Assembly lease owns all completed required unit/support objects until final verification/publication. | Digests, valid target/object structure and full manifest compatibility; nonzero file size is not validity. |
| Optimizer/codegen processes | External `opt` then `llc`; parent retains module/input analysis. | Independent worker process lifetime or serialized tool sequence; release parent unit IR before children where safe. | Reap/cancel all owned children before deleting their staging. Process exit releases address space, but measured residency/sampling still needs qualification. |
| Linker state | Native tool process plus input/output staging; parent image/module remain retained today. | Global assembly phase after required units/support are validated; no need to retain every LLVM module. | Valid input manifests and artifact identities before linking; final object compatibility checks and native verification remain required. |
| Diagnostics and evidence | Owned findings/error context plus recovery-owned proof/revocation records. | Retain compact provenance through reporting and artifact receipts; release large raw structures when detached. | A cap may truncate explicitly optional presentation, never required proof/diagnostic truth or the identity of an unsupported dependency. |
| Publication guard and temporaries | `publishIR`/native `publish` borrow `ParsedImage` for input identity and path-alias checks; staging cleans on ordinary exit. | Detachable small guard can permit earlier image/catalogue release after all byte consumers finish; final rename remains transactional. | Preserve captured physical input identity and original directory-entry protection, including replacement/alias races already covered by publication tests. |

The implementation paths are
[`InputFile::read`](../../compiler/src/pe/input.cpp),
[`ParsedImage`](../../compiler/src/pe/image.h),
[`RecoveredFunctionGroup`](../../compiler/src/lift/recovery.h),
[`analyzeGroup`](../../compiler/src/lift/group_analysis.cpp),
[`generateGroupIR`/`emitGroup`](../../compiler/src/lift/lift.cpp),
[`lift_execution.cpp`](../../cli/src/commands/lift_execution.cpp) and
[`emitObject`/`publish`](../../compiler/src/output/executable.cpp).
The full [BUILD.0 ownership audit](compilation-scalability-architecture.md#1-current-data-flow-and-ownership)
records baseline per-stage scaling dimensions.

### 4.1 What may be optimized later

Compact summaries are a current architectural requirement because they sever
real borrows. On-demand decoding, releasable body storage, paged metadata and
disk-backed summaries are possible implementations, not simultaneous mandates.
Measure the relevant owner before choosing them. A paged record still needs
validated identity, a lifetime lease and bounded materialization; loading all
records into another index would defeat the intended release.

Text IR already streams to a file in the ordinary publication path. That does
not mean LLVM constructs the module incrementally or that external optimization
streams it without materialization. Bitcode can reduce staging size or permit
different loading strategies, but its parser/optimizer lifetimes require their
own accounting. Do not rebuild a whole-program LLVM module by concatenating
units as the default final assembly step.

Release-before-backend is a smaller first change than detached redecoding. It
can demonstrate correct destruction and preserve publication guards even while
global recovery remains monolithic. Source destruction establishes a lifetime;
allocator/OS retention can keep RSS elevated afterward. Measure its actual
effect rather than promise an RSS drop equal to earlier stage readings.

## 5. End-to-end resource model

### 5.1 Time-indexed accounting

For an instant `t`, use conceptual disjoint ownership buckets:

```text
M_task(t) = C(t) + I(t) + K(t) + R(t) + A(t) + S(t) + H(t)
            + sum_active_units [U_i(t) + B_i(t)] + L(t) + P(t) + X(t)
M_task_peak = max_t M_task(t)
```

`C` is coordinator/control state; `I` input bytes; `K` metadata/catalogue;
`R` recovered graphs/decoder state; `A` global analysis worklists/facts;
`S` published summaries/indices; `H` support-generation working state;
`U_i` unit-local decoding/IR/context; `B_i` its backend subprocesses;
`L` linker state; `P` publication buffers/guards; and `X` other compiler
costs such as allocator retention, diagnostics not assigned elsewhere,
tool startup and measurement uncertainty. Shared immutable data are assigned
once to their owner, not again to every borrower.

This equation expresses lifetime requirements, **not a sum computable by
adding independent RSS peaks**. A chosen measurement metric must state shared
page/accounting behavior and any overlaps between its observations. Native
process-group RSS supplies the existing descriptive observational vocabulary;
it does not decompose automatically into these allocation-owner buckets.

| Phase | Actual or proposed overlap that must be counted |
| --- | --- |
| Input/discovery | Snapshot + parser/catalogue + their temporary construction buffers. A regular-file/addressable-buffer check is not a configured byte budget. |
| Recovery/analysis | Snapshot + catalogue + entire recovered graph + global facts/worklists. Publishing detached summaries temporarily adds `S` before `R/A` can be released. |
| Shared support | Snapshot/summary leases + selected initialized bytes + support LLVM state/serialization. A separate support object moves this work; it does not eliminate it. |
| Current emission/backend | Full recovery/analysis overlaps growing module through verification. They then release, but CLI input/catalogue/module/context persist while external tools run. `opt` exits before `llc`; `llc` exits before link. |
| Proposed serial unit compilation | Retained global state + one local decode/IR working set, and any child overlap not explicitly removed. Serial execution still cannot bound an oversized body/backend or the retained global terms. |
| Future concurrent compilation | Retained global/support state + each active worker's live parents/children. Nested LLVM/ThinLTO concurrency must be counted; a worker count alone is insufficient. |
| Final assembly/publication | Required object/manifest inputs + native linker + output verification + staging/publication, with any remaining coordinator/global owners. Units must have released their transient IR to exclude it. |

The desired host feasibility condition also includes operating-system,
unrelated-application and observer headroom. Installed RAM is only context;
available pressure/headroom and explicit user policy determine an operational
budget. BUILD.0's `max(3 GiB, 20% of installed RAM)` reserve is an illustrative
scenario setting, not a measured OS requirement or a default established here.
Memory pressure can change during a job; correctness cannot depend on guessing
how much unrelated memory will remain available.

### 5.2 Temporary disk and retained artifacts

At time `t`, account for input copies actually staged, detached summaries,
completed unit objects and metadata, active-unit IR/bitcode/objects, shared
support products, linker temporary files, the new final artifact and any
previous destination that must survive until atomic replacement. Add retained
failure logs/receipts and abandoned staging according to their real cleanup
policy. Count logical and allocated bytes separately; shared/reflinked storage
must not be assumed without a measured filesystem contract.

Serial compilation reduces concurrent unit working sets, but completed objects
accumulate until assembly. Streaming summaries and deleting consumed IR can
shift cost to disk and I/O rather than eliminate it. A disk-full failure at
serialization, object write, linking or publication must preserve the prior
destination and cannot produce a complete success receipt. BUILD.3 owns durable
resume, quotas, eviction, concurrent writers and crash cleanup; BUILD.2 staging
alone does not promise reusable artifacts after process death.

### 5.3 Currently unbounded or unqualified terms

| Term | Remaining limitation / owner of next evidence |
| --- | --- |
| Input snapshots and executable metadata | Full-file allocation scales with file size; parser record/name limits bound some dimensions, not measured aggregate memory. BUILD.1a/1b and future input-storage work. |
| Global recovery, discovery replay and graph indices | Complete reachable graph, proof evidence and retries remain global. Existing admission limits do not establish a byte/time bound. Recovery + BUILD.A1. |
| Global convergence and address/spill state | Feature limits restrict some alternatives; the count of functions, blocks, snapshots and revisits still scales. BUILD.A1. |
| Detached summary publication | No measured representation size, construction overlap or serialization/index cost yet. BUILD.1b. |
| Shared support/data | Selected data have existing admission budgets, but generated LLVM/backend amplification and process initialization metadata are unqualified. BUILD.1d. |
| Individual unit and exceptionally large body | Structural packing and heuristic cost have no qualified mapping to optimizer/backend memory or runtime. BUILD.2b/2c. |
| Fixed/nested backend overhead and importing | Tool initialization, internal workers and future imported IR are configuration-dependent. BUILD.4/5. |
| All-object native linking and verification | Object/symbol/relocation growth can dominate despite small LLVM modules; no application-scale link budget qualified. BUILD.2c then BUILD.6. |
| Diagnostics, artifact receipts and temporary disk | Count/size, retention and failure accumulation lack an end-to-end measured ceiling. BUILD.2 measurement, BUILD.3 storage policy. |
| OS, shared pages, allocator residency and observer uncertainty | Cannot be inferred from source ownership or independently sampled peaks. Measurement methodology and host policy remain explicit. |

These are unqualified resource terms, not claims of memory corruption or leaks.
No total bounded-memory assertion is valid until the admitted domain and every
relevant term/lifetime have been qualified or explicitly constrained with an
honest enforcement policy.

## 6. Resource-policy behavior

**Proposed invariant:** resource pressure changes scheduling or completion
status, never guest semantic validation. Preserve the exact failing stage,
unit/body identity, budget kind, observed/estimated usage and reusable-product
status in a structured diagnostic.

Before work begins, a planner can produce smaller units under the same settled
semantic snapshot, identify a singleton oversize result, or decline a job whose
global/support/link requirements cannot be estimated or admitted by policy.
A changed membership has a new plan identity. Reducing worker concurrency,
waiting for current workers to finish or running serially need not change that
plan. The policy must declare whether unknown estimates are admitted with a
guard or rejected; missing estimates never mean zero cost.

During work, stop admitting additional workers when reserves are insufficient.
If an active unit exceeds a configured stop condition, stop/cancel its owned
process tree, wait for its children to terminate, mark the attempt incomplete
and retain its failure evidence. A sampled guard can overshoot between scans;
label it as such rather than call it a hard physical-memory cap. A real host
enforcement mechanism would need independent qualification for this platform.
Do not silently retry with fewer guest checks, a different entry mode, omitted
targets, reduced CPU semantics, O0 substituted for requested O2, JIT or an
interpreter. A user-selected configuration change requires a new identified
compilation request.

Assembly waits for the complete validated set. A failed/deferred unit never
becomes an optional input merely because the native linker happens to succeed
without it. The previous published application remains intact. Retain completed
unit work within the active build where sound; durable reuse after interruption
requires BUILD.3 identities and completion records. Restarting under a different
snapshot/ABI cannot consume those products without compatibility validation.

This is a contract for later scheduler/publication implementations, not a new
production resource guard. BUILD.2 is serial; BUILD.4 introduces admission and
worker coordination only after measured unit/shared/link costs exist.

## 7. Global-analysis scalability

### 7.1 What current source establishes

The following source observations were rechecked at the BUILD.1 baseline.
Their cost attribution has not been experimentally isolated.

| Mechanism | Source-observed behavior | Investigation consequence |
| --- | --- | --- |
| Return-effect convergence | `proveCallFlow` starts with all functions in an ordered pending set. `returnEffect` resets every block's incoming effect and traverses the function CFG on each revisit. A changed return effect schedules all incoming callers. | Count body/block/call-prefix visits separately from actual summary changes. A low-RVA wide root can be revisited between changed callees and repeatedly scan a large call list. |
| Register and flag inputs | After return effects settle, entry definitions are initialized and met across actual callers; callbacks add their own initial state. Each pending function traverses its block effects and call prefixes. | Distinguish required consumption from carried effects. Summaries can sever lifetime dependencies, but cannot drop caller-sensitive facts or turn unknown input into defined input. |
| Address-state propagation | `CallAddresses::enter` restarts on changed entry facts. First returns awaken suspended caller blocks; widened returns schedule caller restarts. Multi-target first returns can restart a caller already past another alternative. | Instrument suspension/resumption versus full restart, entry/return changes, target multiplicity and the amount of discarded work. |
| Repeated function traversal | `FunctionAnalyzer::analyzeAddresses` clears `blockAddresses` and `suspendedBlocks` on restart. Once convergence completes, `collectAddresses` traverses stabilized blocks to select memory spans, then clears local state. | Keep convergence work distinct from final collection. Caching a partial traversal requires an explicit dependency/invalidation proof; freeing state prematurely is unsound. |
| Tail-write closure | `propagateTailWrites` propagates modified-register sets backward only along admitted tail edges. | Preserve activation-wide validation facts; partition cuts cannot truncate this closure. |
| Caller-dependent branch proofs | `RecoveredFunctionGroup` retries discovery when `CallInputAnalysis::validate` revokes proofs; it clears the recovered map before another attempt. An import observer may cause a final settled replay. | Count epochs, revoked proofs, newly exposed edges and recovered instructions. A larger result after revocation is a semantic difference, not just repeated work on an identical graph. |
| Recursive dependency components | Recovery computes transfer components with explicit stacks and rejects recursive tail forms; ordinary calls still participate in global effect/address convergence. | Distinguish recursion in guest execution, SCC analysis, worklist iteration and native symbol cycles. SCC-aware scheduling is a possible analysis optimization, not a partition requirement. |
| Worklist and state representation | Ordered sets/maps retain stable traversal; address alternatives have bounded widening and spills share snapshots until mutation. | Measure queue insertions/no-op deduplication, copied spill states and high-water live entries before changing representation or order. |

Sources: [`proveCallFlow`/`returnEffect`](../../compiler/src/lift/call_flow.cpp),
[`CallAddresses`, `FunctionAnalyzer`, `propagateTailWrites`, `analyzeGroup`](../../compiler/src/lift/group_analysis.cpp),
[`RecoveredFunctionGroup`, `GroupDiscovery::run`, `indexTransfers`](../../compiler/src/lift/recovery.cpp),
[`CallInputAnalysis`](../../compiler/src/lift/call_inputs.h) and
[`AddressFact`/`StackSpills`](../../compiler/src/lift/address_fact.h).

The wide-root schedule is a concrete candidate for repeated work, consistent
with BUILD.0's warning sign. It does not establish that this routine caused the
observed 132x increase, nor prove a general complexity class. Changes in proof
precision, admitted code, state alternatives or instrumentation must be excluded
before attributing timing to one traversal pattern.

### 7.2 What the summary boundary can change

Independently owned summaries let emission release decoded graphs and consume
stable semantic records. Stable IDs and explicit dependency sets can also make
future invalidation precise: a worklist can identify which consumers actually
depend on a changed return, entry, memory or proof fact. Neither benefit implies
that current global convergence is incremental or that a summary is final after
one function has been visited.

Publish only after the recovery closure and all required analysis facts have a
coherent convergence epoch. A changed root, new callback origin or revoked
omitted-edge proof invalidates the applicable epoch. Future summary equivalence
may permit reuse across epochs, but BUILD.1 does not implement that compatibility
proof. Cycles need a settled component/snapshot identity rather than recursive
hashing of each member's hash.

Potential follow-ups, subject to measurement, include dependency-directed
worklists, separate change versions for entry/return facts, compact integer-ID
indices, SCC-local scheduling, incremental fixed points and explicit convergence
epochs. Any optimization must preserve actual caller meets, returnability,
unknown/unreachable distinctions, proof revocation and diagnostics. It must
produce the same accepted graph and semantic facts, or document an intentional
owner-approved semantic change. LLVM ThinLTO summaries cannot supply these
guest-analysis facts.

### 7.3 Dedicated task: BUILD.A1 — attribute global-analysis scaling

**Proposed scope:** a small instrumentation and experimental investigation,
coordinated with recovery/CPU owners and separate from production partitioning.
Do not make a speculative algorithm rewrite part of BUILD.1 or BUILD.2b.

1. Instrument convergence epochs, function/block/call-prefix visits, return and
   entry changes, caller notifications, address restarts/resumptions, spill-copy
   traffic, proof revocations and worklist high-water counts. Keep instrumentation
   optional and its identity in every receipt.
2. Run bounded wide/deep/dense/recursive controls with fixed final recovery
   inventories. Vary body count, body size, fan-in/out and entry ordering
   independently where admission permits; retain rejections and changed recovery
   rather than normalizing them away.
3. Compare structural work counters and timings with instrumentation on/off.
   Use the existing historical harness vocabulary; this need not repeat the
   full BUILD.0 matrix or claim a million-instruction result.
4. Identify whether wide scaling is dominated by return-effect revisits,
   actual entry propagation, address analysis, recovery replay or another cost.
   Document counterexamples and an unproven attribution if evidence is incomplete.
5. Propose one small owner-reviewed algorithm/representation change only after
   attribution. Its separate implementation gate compares complete summary
   facts, admitted/omitted edges, negative proof dependencies and diagnostics,
   including new-caller revocation and recursive/callback cases.

Completion means a reproducible attribution and a bounded follow-up proposal,
not an unsupported speed target. This investigation can proceed alongside ABI,
support and serial-unit work. Partitioning does not resolve its obligation.

## 8. Qualification and remaining dependencies

BUILD.2 must measure the same actual translated fixtures through one-unit and
multiple-unit plans. In addition to guest semantic equivalence, retain total
wall time, observer uncertainty, global recovery/analysis retention, unit-local
counts and working-set observations, worker/child overlap, support generation,
all-object link cost, logical/allocated temporary disk, object/final sizes and
cross-unit runtime effects. O0 and O2 are separate configurations. No performance
acceptance threshold is established by this design.

Resource-specific negatives include an oversized body, an oversized dependency
group that can be split between bodies, unknown/overflowed estimates, a unit
backend failure, disk exhaustion and a complete link attempt with a missing
required unit. Verify the previous destination remains intact and that receipts
distinguish resource rejection, failed measurement and semantic admission. Use
controlled failure injection where appropriate; do not deliberately exhaust
the developer's machine to test a diagnostic.

The [architecture roadmap and qualification matrix](compilation-unit-architecture.md)
own the authoritative BUILD sequence. Prerequisites relevant to this model are:

- **BUILD.1a/1b:** correct release-before-backend and detached summary ownership;
  **BUILD.1c/1d:** stable invocation and one shared support owner.
- **Recovery/CPU:** complete admitted graphs and caller/proof semantics; current
  admission budgets remain intact. **BUILD.A1** owns scaling attribution.
- **MEM/EXEC/CONC:** memory and execution semantics cannot be specialized away
  to make a unit fit. Compiler parallelism is independent of guest concurrency.
- **RTP/IO:** runtime service effects, callback and initialization ownership for
  the fixtures that use them; unrelated future services do not block arithmetic
  split-unit controls. **ARCH:** keep guest policy separate from generic packing.
- **BUILD.3/4/5/6:** durable reuse, resource-aware worker admission, optimization
  importing and application-scale qualification respectively. Those stages must
  retain all global/support/link/host terms, not merely the nominal unit size.

This document changes no memory/resource behavior. Its review traces the
snapshot/COFF, decoder/step, group/call-site and LLVM-context borrows and keeps
their proposed release conditions explicit. No sanitizer execution or measured
memory improvement is claimed for a documentation-only change.
