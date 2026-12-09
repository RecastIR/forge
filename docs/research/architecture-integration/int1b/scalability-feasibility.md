# Scalability and architectural feasibility

## Assessment

The pinned architecture is a plausible foundation for **selected immutable Windows x64 binaries with a closed, explicitly supported runtime profile**. It has not demonstrated the recovery completeness, operating-system compatibility, memory behavior or resource costs needed for arbitrary large Windows applications. This is a scope and evidence conclusion, not proof that the AOT strategy is impossible.

The useful question for the next implementation step is whether one selected application can obtain a complete admitted execution closure at an acceptable cost. A larger architecture inventory cannot substitute for that observation. The [application ladder](application-readiness.md) gives consumers that can bring this feedback forward.

## Compilation: what has actually been measured

The BUILD.0 report and retained evidence are [docs/research/compilation-scalability.md](../../compilation-scalability.md), [docs/research/compilation-scalability/native-2eeb9eb-evidence.zip](../../compilation-scalability/native-2eeb9eb-evidence.zip), [docs/research/compilation-scalability/evidence-validation.md](../../compilation-scalability/evidence-validation.md) and [docs/research/compilation-scalability/execution-ledger.json](../../compilation-scalability/execution-ledger.json). Its measured producer is `2eeb9ebf71a980068490abc70602b061ef30b84e`; the report's audited baseline is `2f27727a35f56a1d9977e38c3af7a4a58bffe594`. Neither is the INT.1b production baseline.

| Historical observation | What it establishes | What it does not establish |
|---|---|---|
| 188 trials: 158 successful native compilations, 20 timeouts, 10 admission failures | A retained bounded frontier, with unsuccessful outcomes counted separately | 188 successful executions, or support for the failed/rejected inputs |
| Largest connected success: 99,995 instructions, 5,882 functions, 5,882 basic blocks and 5,881 calls; O0 17.910 s; sampled aggregate RSS estimate 1,189.7 MiB; code generation 12.718 s | A concrete synthetic graph and compiler cost at the historical producer | A commercial-scale binary, whole-program execution correctness, or a hard peak-memory bound |
| Deep 94,997-instruction / 5,000-function case: 14.221 s, about 1,021 MiB | Compilation under that graph shape | Guest stack feasibility or a valid execution of that depth |
| Recursive 91,649-instruction / 4,166-function case: 9.846 s, about 845.5 MiB | Another synthetic compile-cost shape | General recursive runtime behavior or a predictable per-instruction cost |
| Connected wide/deep/dense shapes near 10,000 instructions: all three O2 repetitions timed out at the experiment's 30 s cutoff | Optimization cost is strongly shape-dependent | Permanent compiler nontermination, or a universal 30 s product limit |
| Wide analysis time increased from 0.0233 s to 3.0737 s between approximately 10k and 100k instructions | A reason to attribute repeated global analysis work | Proof of a quadratic algorithm or a justified rewrite before attribution |

The RSS estimator samples several processes non-atomically; it may count shared pages more than once and miss short peaks. Backend CPU, parent RSS, aggregate RSS and wall time are different measurements. The synthetic image's padding or input byte size is not a proxy for recovered instruction count, function graph structure or runtime working set. The audit inspected the report, ledger and retained summary structure; it did not replay all 188 trials.

### LLVM ownership correction and its measured limits

The production path in [cli/src/commands/lift_execution.cpp](../../../../cli/src/commands/lift_execution.cpp) releases analysis ownership, serializes native compilation inputs, and releases the LLVM module/context before backend publication. [compiler/src/output/executable.h](../../../../compiler/src/output/executable.h) makes that ownership boundary explicit. This is a meaningful lifetime correction; it does not itself bound the maximum size of the earlier global analysis or generated module.

The audit replayed **all sixty** retained Linux object-comparison cells at producer `22702b812bb3fee7601e657c45c53b39d4786cc5` against baseline `7cfd438fa77baa7feff14261b03a206b8738ffe5`, using the documented source bundle and current replay validator. Object/count and retained IR comparisons passed. The evidence is [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz) (SHA-256 `ffba3050167ce44dcd515f30ceae25438c6d98796cec9dec9fcd9d249b3d5c6c`). Linux cross-generated objects are supplemental evidence; the replay explicitly sets native guest qualification false. Destruction is observable, but no material general memory reduction follows from this sample.

The audit separately inspected raw `paired/results.json`, `comparison.json` and `completion.json` in [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip) (SHA-256 `f7a2b8923e5c7bd7f99b336bf87c8f6c2954912aededdf0ca1c0bb80424f4287`). Its producer is `ff12dd362735be6103924b4bde3432d5317d94a3`:

- Forty compilation cells passed.
- Twenty-four finite execution cells passed; **eight deep executions failed** at the guest-stack boundary.
- Eight dense cells were explicitly compilation-only and were not executed.
- Sixteen of twenty pairs passed their full applicable contract; four failed. Overall completion was failed and `native_guest_qualification` was false.

The explanatory stack arithmetic in [docs/research/compilation-backend-lifetimes/followup-validation.md#completed-bounded-native-run--failed-deep-execution-applicability](../../compilation-backend-lifetimes/followup-validation.md#completed-bounded-native-run--failed-deep-execution-applicability) is consistent with the production 4 KiB guest stack. This is direct evidence that compiling a large call graph does not imply it is executable. The report's selected large-body RSS improvement of roughly 10.3 MiB has only two alternating repetitions under substantial host load; it is not a general capacity result.

### Decomposition: credible direction, incomplete production mechanism

[docs/research/compilation-unit-architecture.md](../../compilation-unit-architecture.md) and [docs/research/compilation-unit-decisions.md](../../compilation-unit-decisions.md) propose the right separation: global semantic analysis, owned summaries, an artifact-wide guest ABI, shared support ownership, unit planning, serial object production, assembly and eventual cache/budget management. These are not all implemented by the lifetime correction. Current [compiler/src/lift/lift.cpp#L1148](../../../../compiler/src/lift/lift.cpp#L1148) still emits one module for the recovered group.

The critical prerequisites are semantic, not just file splitting:

| Required mechanism | Why splitting LLVM files alone is insufficient | Smallest useful decision measurement |
|---|---|---|
| Owned frontend summaries | Borrowed recovery nodes and converged call/return/address facts currently outlive many consumers | Peak live ownership and time by global analysis phase on bounded wide/deep controls |
| Artifact-wide guest context and ABI | Context shape currently depends on whole-group origins, stack, callbacks and service usage | One-unit versus two-unit equivalence for direct calls, tail transfers, aliases and faults |
| Cross-unit dependency identity | A changed callee effect can invalidate a caller even if caller bytes are unchanged | Recompute versus reuse on a deliberately changed shared callee; reject a stale caller summary |
| Single ownership of support/data | Per-unit globals or runtime state copies could break guest aliases and lifecycle | Cross-entry writes, callback reentry and one shared image instance |
| Planner and fallback for large functions | One very large function can exceed a nominal function-per-unit budget | Measure largest-function cost and decide whether oversized-unit rejection or block partitioning is required |
| Publication and cache validation | Native object identity alone omits frontend proof, ABI, toolchain and transformation provenance | Changed-target/toolchain/plan/dependency negative controls and reproducible clean versus reused output |

ThinLTO, parallel code generation and a persistent cache should follow a correct bounded unit boundary and a measured bottleneck. They can increase memory pressure or invalidation complexity when introduced earlier. BUILD.1's native mechanism probe is not a translated-guest equivalence demonstration; its retained native attempt was queued without an assigned runner. Linux hand-written mechanism probes do not close that gap. [docs/research/compilation-units/evidence/build1v/README.md](../../compilation-units/evidence/build1v/README.md)

## Runtime scalability

| Dimension | Baseline implementation / evidence | Missing measurement and its decision purpose |
|---|---|---|
| Guest VA size and sparse reservation | Guest integer identity is separate from native backing. MEM.2b provides a bounded internal sparse reservation/release path. | Metadata and native residency versus reserved size, committed bytes, fragmented runs and view count. Determines whether page/run structures and policies fit real heaps. |
| Commitment and protection | Selected committed image/stack regions and `VirtualProtect`/`VirtualQuery` behavior exist; the public reserve/commit/decommit lifecycle does not. | Windows reference plus native ARM64 transition/failure observations before general `VirtualAlloc`/`VirtualFree`. Measure rollback and resource pressure, not only successful allocation. |
| Guest stack | Fixed 4 KiB geometry; native deep-call failures are retained. | PE-sized reserve/commit/guard growth, probes, exhaustion and host nesting. Determines the minimum ordinary C workload profile. |
| Resolution overhead | Checked accesses and a region-cache investigation exist. | End-to-end instruction mix with cold/warm resolution, protection changes and representative working sets. A lookup microbenchmark cannot predict application speed. |
| Threads and shared memory | Managed primary thread; CONC bounded scalar research; no general multi-threaded guest runtime. | Cost and correctness of thread entry/TLS, competing access, waits, cancellation and retirement together. There is no measured guest-thread scaling curve. |
| Handles and pending operations | Resource and operation state machines are research models; standard streams/handles are bounded production services. | Active/retired handle counts, pending operations, completion backlog, cancellation races and exhaustion. Needed before asynchronous or event-heavy consumers. |
| Guest/host transitions and callbacks | Selected runtime services and reviewed callbacks have explicit ownership. | Transition latency plus retained-borrow duration under callback/reentry patterns. No general API callback frequency or main-thread dispatch budget has been established. |
| Long duration and failure recovery | Terminal faults and bounded retirement are investigated; no representative long-running application qualification. | Memory/handle growth over named checkpoints, timer drift, repeated open/close, error recovery and late corruption. A short smoke run cannot establish this behavior. |

Concrete source limits include a **64 MiB legacy CRT heap budget including a 256-byte accounting charge per allocation**, **4,096 critical-section objects**, **1,088 dynamic TLS indices**, and a **16 GiB guest commitment accounting ceiling**. These are different accounting domains, not a process RSS budget; the commitment ceiling does not mean reserved pages can already be committed through a public VM lifecycle. See [runtime/src/compat/crt/process_heap.cpp#L11](../../../../runtime/src/compat/crt/process_heap.cpp#L11), [runtime/src/compat/process_state.h#L21](../../../../runtime/src/compat/process_state.h#L21), and [docs/guest-memory-architecture.md#L2030](../../../guest-memory-architecture.md#L2030).

The source boundaries are [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md), [docs/runtime-architecture.md](../../../runtime-architecture.md), [docs/research/shared-scalar-memory/README.md](../../shared-scalar-memory/README.md), [docs/research/guest-resource-architecture.md](../../guest-resource-architecture.md) and [docs/research/guest-io-execution-architecture.md](../../guest-io-execution-architecture.md). These rows identify measurements to request when a consumer justifies them; the audit performed no new runtime scaling experiment.

## Challenges to the current direction

### Complete recovery is not a reasonable unbounded admission promise

Static recovery of all possible indirect targets, runtime-generated code and data-dependent module behavior cannot be assumed from a PE parser plus direct-call traversal. REC.1 demonstrates useful block-oriented alternatives and explicit unknown remainders; production still has function ownership restrictions and bounded dispatch. A credible alternative is a closed immutable module set, explicit entry/target manifests with validated provenance, and rejection when closure cannot be established. For selected programs, compiler metadata or author annotations may be practical inputs, provided their claims remain distinguishable from observed binary facts and tested with negative controls.

This narrows eligible applications. It must not be presented as arbitrary-binary compatibility. If a desired application fundamentally requires runtime executable mutation, that requirement challenges the accepted static-content contract and demands a strategic decision rather than another recovery heuristic. [docs/research/block-oriented-code-recovery.md](../../block-oriented-code-recovery.md), [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md)

### Recreating Windows one function at a time is an expensive default

The service catalogue is an appropriate ownership and ABI boundary. It does not make thousands of APIs cheap to implement. Prefer a consumer-driven provider cluster—startup, allocation, text, files or one event backend—with explicit guest/native pointer, error, callback, shutdown and licensing rules. Existing RTP research shows why an apparently reusable leaf is not automatically equivalent: even `strcmp` return magnitude and fault behavior can differ while the sign agrees. Reusing a stateful CRT component also imports initialization, locks, allocator identity and termination obligations. [docs/research/runtime-component-sourcing-research.md](../../runtime-component-sourcing-research.md), [docs/research/runtime-leaf-qualification/strcmp-findings.md](../../runtime-leaf-qualification/strcmp-findings.md), [docs/research/runtime-stateful-qualification.md](../../runtime-stateful-qualification.md)

External SDL/graphics providers can reduce implementation work, but they require an adapter architecture and may introduce threading, platform or deployment constraints. The [application report](application-readiness.md#provider-reuse-options) evaluates concrete candidates. An entire alternate compatibility stack should not be adopted merely because a small leaf works.

### Keep architectural extensibility proportionate to a current consumer

ARCH and HOST contracts correctly distinguish guest CPU/platform/ABI, native code target and build host. That distinction should remain. Implementing Windows x86, other guest CPUs, other native operating systems or a universal register abstraction now would multiply qualification work without addressing the sole production target's immediate stack, runtime and application gaps. Record the extension boundary; implement its second instance only when authorized and justified.

### Use comparative projects as constrained evidence

The Daisy investigation inspected `886245e9339aed815387677f688b4e1a5dc1ec1a` without independently reproducing native application claims. Its framework and application glue are informative, but its PolyForm Noncommercial licensing is not a blanket source-reuse permission. The pcrecomp investigation pinned `a23ba8b9f765946714590b475222050608df9bfa` and exposes the value and maintenance cost of annotations, runtime glue and per-game profiles. Its bounded historical Unicorn matches and corrected SIMD observer are not general ISA certification. Splitting C files also does not bound a very large function or provide sound partial invalidation. [docs/research/daisy-comparative-investigation.md](../../daisy-comparative-investigation.md), [docs/research/pcrecomp-comparative-investigation.md](../../pcrecomp-comparative-investigation.md)

### Bring one real consumer forward

The next plan should not require every research phase to finish before any real application is examined. A small checksum/compression or text-processing Windows x64 workload can reveal actual recovery, compiler-generated instructions, startup and service closure. Build it reproducibly, retain a Windows reference and qualify exact native outcomes. Then add one capability cluster at a time. Preserve rejected neighbors and avoid silent source substitutions that turn a Windows-binary demonstration into a native source port.

## Feasibility decision for INT.2

Retain the AOT, checked ownership, explicit admission and evidence-derived qualification direction. Do not make a general commercial-application readiness claim. Reconcile two bounded work lanes: first, applicable native qualification of the accepted production profile; second, one selected real consumer with an exact dependency inventory and a measured compile/runtime envelope. Let that consumer choose among stack, recovery, CRT/provider and I/O prerequisites. Defer parallel compilation, broad graphics integration and additional native hosts until a demonstrated need justifies their cost.
