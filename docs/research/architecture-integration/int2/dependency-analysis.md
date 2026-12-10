# Reconciled architectural dependencies

## Interpretation

This is input to INT.3, not a task sequence. Nodes below name promises or bounded
consumer profiles, not mandatory new classes, components or project tracks. An
edge applies only to its stated consumer and condition. An existing qualified
mechanism can satisfy a promise; the graph does not require reimplementation or
completion of the whole owning track.

The immutable inputs are the
[INT.1a dependency analysis](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/dependency-analysis.md)
and [INT.1b capability inventory](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/capability-matrix.md).
Current evidence applicability is determined separately in
[qualification reconciliation](qualification-reconciliation.md). Material new
contracts in INT2-D01–D12 have [explicit maintainer acceptance](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
dated December 9, 2026 (EST), within the exact recorded scopes and exclusions.
Decision edges for those scopes are discharged; their implementation and
qualification edges remain. Edges requiring unselected mechanisms, stronger
cross-snapshot compatibility, narrower qualification dependencies, concurrency
or other future consumer contracts remain open. The registers retain all 26 reconciliation edges
and 46 typed planning edges and does not infer support from architectural approval.

| Edge class | Meaning |
| --- | --- |
| Hard correctness dependency | The consumer cannot safely admit the specified behavior without this invariant. |
| Architectural decision dependency | A material new contract or choice requires explicit maintainer acceptance before the consumer relies on it. |
| Implementation dependency | A concrete producer/handoff must exist for this consumer. |
| Qualification dependency | The support claim requires the named applicable independent observations; a build or valid old receipt alone is insufficient. |
| Conditional dependency | The obligation becomes necessary only when the named expansion/profile is admitted. |
| Application-specific dependency | The selected binary/scenario, rather than every application, creates this demand. |
| Delivery-order preference | An order can reduce work or risk but is not a correctness requirement. |

## Compilation and application path

```mermaid
flowchart TD
    P["Selected binary and profile"] --> G["Admitted immutable interpretation"]
    G --> R["Converged recovery and proofs"]
    R --> M["Existing monolithic emission"]
    R --> S["Owned summaries and shared ABI"]
    S --> U["Serial native units"]
    M --> A["Validated artifact"]
    U --> A
    A --> Q["Independent application observations"]
    Q --> C["Bounded application claim"]
```

The two emission routes are alternatives. A1 does not acquire an artificial
dependency on unit decomposition. HOST's target/ABI/deployment checks and the
MEM executable lifetime invariant apply to both routes. The diagram summarizes
the typed edge table; it does not establish acceptance or qualification.

## Typed edge register

INT-E identifiers are local analytical edge keys, not implementation task IDs.
The producer and consumer columns define the directed graph checked for cycles.

| Edge | Producer | Consumer | Class | Condition, owner and discharge boundary |
| --- | --- | --- | --- | --- |
| INT-E001 | Frozen application inventory | Required application closure | Application-specific dependency | Exact binary, imports, roots, stack, runtime, input and scenario select requirements; INT-R012/R020. A chosen source project name alone is insufficient. |
| INT-E002 | Immutable source and admitted interpretation | Converged recovery and proofs | Hard correctness dependency | PE/ARCH supply validated bytes and guest meaning; REC/CPU own closure. Existing sole-profile consumers can use their valid current route; this does not mandate a second guest or native TargetMachine. |
| INT-E003 | Executable lifetime admission | Admitted execution | Hard correctness dependency | MEM/REC preserve stable executable backing for the applicable lifetime; external participants must meet the trusted-host contract. Runtime mutation is refused; INT-R021. |
| INT-E004 | Converged recovery and proofs | Owned semantic summaries | Implementation dependency | Complete roots, callers, target sets, omitted-edge evidence, effects and origins are frozen before summary consumption; BUILD cannot prune edges to meet a budget. |
| INT-E005 | Accepted source-realization amendment | Shared-source summary integration | Architectural decision dependency | INT2-D01 resolves REC/BUILD identity before summaries consume a shared graph. It does not gate serial units retaining present exclusive-body admission. |
| INT-E006 | Owned semantic summaries | Serial unit implementation | Implementation dependency | No borrowed frontend nodes survive owner release; local reconstruction verifies frozen facts rather than performing independent recovery. |
| INT-E007 | Artifact-wide guest ABI and shared support | Serial unit implementation | Hard correctness dependency | One layout/result/continuation agreement and one native definition owner per realization; callers use compatible declarations; one image/support owner. |
| INT-E008 | Native configuration and product validation | Validated artifact | Hard correctness dependency | HOST owns target/ABI/deployment agreement and selected archive/member validation; BUILD owns compatible assembly and protected publication. |
| INT-E009 | Serial unit implementation | Validated artifact | Implementation dependency | Conditional on selecting the unit route. Monolithic publication remains independently available. |
| INT-E010 | Applicable cross-unit observations | Qualified unit profile | Qualification dependency | Actual translated direct calls, recursion/tails as admitted, shared state, terminal effects and refusal controls under required native configurations; handwritten link mechanics are insufficient. |
| INT-E011 | Complete artifact dependency inventory | Exact-snapshot reuse | Hard correctness dependency | Positive/negative semantic dependencies, provider/toolchain/native ABI, startup naming and PATCH provenance must agree; INT-R001/R002/R019. |
| INT-E012 | Accepted stronger compatibility relation | Cross-snapshot reuse | Architectural decision dependency | Defer until complete dependencies and adversarial invalidation evidence justify a stronger contract. Equal bytes are not unchanged semantic knowledge. |
| INT-E013 | Correct measured serial units | Parallel compilation | Delivery-order preference | Reduces simultaneous failure/resource domains. Compiler workers have no dependency on guest-thread support. Actual resource ownership remains a correctness requirement. |
| INT-E014 | Measured unit optimization loss | ThinLTO selection | Application-specific dependency | Link-time optimization needs a demonstrated benefit and measured resource cost; no current application claim depends on it. |
| INT-E015 | Measured rebuild cost | Persistent cache selection | Delivery-order preference | Keep exact regeneration until persistence is useful; durability, interruption and dependency checks apply if selected. |
| INT-E016 | Owned derived input and original protection | Production precompile transformation | Implementation dependency | PATCH/PE create separately owned immutable bytes; normal parsing/recovery/CPU/MEM admission and source publication protection remain authoritative. |
| INT-E017 | Accepted bounded PATCH contract | Production precompile transformation | Architectural decision dependency | INT-R019; first unmodified application has no PATCH dependency. Native changed/unchanged effects still require separate qualification. |
| INT-E018 | Accepted IO.2a first-file choices | Synchronous file implementation | Architectural decision dependency | INT2-D08 accepts the existing FS-P1 portions of MD01–07/11–13: bounded path, sharing, cursor, rights, partial-effect and terminal choices. The decision gate is discharged only for that scope; implementation and qualification remain. |
| INT-E019 | Typed file owner and sharing domain | Synchronous file implementation | Implementation dependency | Ordinary binding/incarnation, native ownership, bidirectional sharing, captured-stream conflicts and same-open cursor are required from the first open. |
| INT-E020 | Whole-call memory stability contract | Synchronous file implementation | Hard correctness dependency | IO option A must cover content/permissions/backing/stack and exclude callback/reentry/conflicting host mutation; stage bounded bytes and keep independent output obligations. Its implementation can arrive with the consumer; INT-E023 gates the qualified support claim. |
| INT-E021 | Original-binding MEM access | Retained IO implementation | Conditional dependency | Required when whole-call stability cannot be established or an operand survives invocation/mutation. A storage pin or reused VA cannot substitute. |
| INT-E022 | Wait cutoff and settlement contract | Retained IO implementation | Architectural decision dependency | EXEC/CONC/IO define interruption, cancellation, completion, final use and reentry. First eventual-return synchronous local-file calls need no general scheduler. |
| INT-E023 | Applicable translated file observations | Qualified synchronous file profile | Qualification dependency | Windows/reference plus ARM64 byte/count/error/cursor/sharing/partial-failure/retirement observations; research models alone cannot discharge this edge. |
| INT-E024 | Accepted provider domain and image plan | Frozen two-image implementation | Architectural decision dependency | INT2-D07; select callable/data binding and one coherent owner per state domain without requiring package discovery. |
| INT-E025 | Cross-image recovery and binding closure | Frozen two-image implementation | Hard correctness dependency | Known exact image set, guest addresses/roles, compatible signatures/state and immutable backing. Native link success is not guest binding closure. |
| INT-E026 | Occurrence initialization and retirement | Frozen two-image implementation | Implementation dependency | Transactional construction/rollback, separate image storage, declared shared domains and no code/data user after retirement. Dynamic discovery is excluded. |
| INT-E027 | Applicable provider-pair observations | Qualified frozen composition | Qualification dependency | Translate the existing independent reference scenario; compare shared data/callable identity, rebasing, decoys, init failure and cleanup. |
| INT-E028 | Frozen composition foundations | Dynamic module lifecycle | Conditional dependency | Only a selected load/unload consumer adds loader TLS/DllMain/order, unknown modules and active-frame/callback/resource retirement. Frozen composition does not claim these. |
| INT-E029 | Accepted all-access discipline | Concurrent guest implementation | Architectural decision dependency | INT2-D04 leaves representation unresolved. MEM/CPU/CONC/HOST must cover aliases, native object lifetime, overlap, ordering, copies, transition and revocation. |
| INT-E030 | Guest thread state and lifecycle | Concurrent guest implementation | Implementation dependency | EXEC/RTP own guest thread identity, stack/TLS/state, entry/exit and process registry; a native worker is not automatically a guest thread. |
| INT-E031 | Access drain and quiescence | Concurrent revocation | Hard correctness dependency | All direct, mediated, provider and retained native accesses participate; backing retention alone cannot authorize revoked access. |
| INT-E032 | Applicable complete sharing observations | Qualified concurrent profile | Qualification dependency | Native ARM64 plus independent x64 observations for the admitted mixed routes and lifecycle; homogeneous scalar evidence alone is insufficient. |
| INT-E033 | Scoped commit and clearing mechanics | Guest commit-decommit lifecycle | Implementation dependency | MEM owns transactional state/publication, zeroing and resource accounts; general concurrency is not a prerequisite while single-chain restrictions remain. |
| INT-E034 | Instruction effect and retry contract | Guard-growth stack implementation | Architectural decision dependency | CPU/EXEC distinguish pre-fault effects, repeated memory operation and committed REP progress; no universal continuation required. |
| INT-E035 | Guest commit-decommit lifecycle | Guard-growth stack implementation | Implementation dependency | MEM owns stack reservation/commit/guard geometry. Native stack headroom is an independent qualification obligation. |
| INT-E036 | Native stack bound observations | Qualified deeper-call profile | Qualification dependency | A larger guest stack cannot establish safe native recursion. Preserve explicit unsupported limits until measured failure/retirement is qualified. |
| INT-E037 | Selected FP-vector feature state | Expanded FP-vector implementation | Architectural decision dependency | CPU/ARCH/RTP agree on advertised/enabled state, ABI, flags/rounding and preserved lanes; only the demanded profile is selected. |
| INT-E038 | Selected exception-continuation consumer | Exception-unwind contract | Application-specific dependency | EXEC/REC/CPU define state reconstruction, handler order, borrowed-resource cleanup and any permitted resume. Current terminal return needs no general SEH. |
| INT-E039 | Accepted event and callback boundary | Selected graphical implementation | Architectural decision dependency | Provider/API, UI-thread affinity, guest callback admission, input/event ordering and buffer ownership must be specified for the actual workload. |
| INT-E040 | Selected graphical implementation | Qualified graphical profile | Qualification dependency | Independent state/pixel or audio observations, deterministic input, shutdown and lifecycle negatives are required; provider existence supplies no inherited qualification. |
| INT-E041 | Runnable selected consumer | Application checkpoints and duration | Implementation dependency | Add checkpoint/resource/late-failure observations to a real workload; no general walkthrough framework is required before it runs. |
| INT-E042 | Applicable exact observations | Bounded application claim | Qualification dependency | Binary/dependency/input/reference/configuration and required effects bind each claim; unavailable required execution remains open. |
| INT-E043 | Historical restoration and owner result dimensions | Evidence aggregation | Implementation dependency | Existing History/owner validators remain authorities; a vocabulary or adapter can report integrity, observed failure, applicability and qualification independently. |
| INT-E044 | Reviewed complete dependency boundary | Narrower observation scope | Architectural decision dependency | INT2-D10; preserve detection of relevant semantic/observer/compiler/configuration/build changes and all immutable history. No source deletion merely to avoid renewal. |
| INT-E045 | Scoped qualification cost measurements | Further registry infrastructure | Delivery-order preference | Measure transition fan-out, history size, review effort and native renewal cost before normalization/indexing; no framework is authorized here. |
| INT-E046 | Exact deployment and provider inventory | Distributable application profile | Application-specific dependency | HOST/BUILD define required native resources, target floor, package/signing/load outcomes and provider notices only for the chosen distribution consumer. |

## Independent bounded slices

| Question | Conclusion | Conditions and remaining obligations |
| --- | --- | --- |
| Can serial units precede shared-block recovery? | **Yes.** | Preserve current exclusive-body admission; freeze existing global proofs; provide owned summaries, one artifact ABI/support owner and exact native definition ownership; qualify actual cross-unit effects. The shared-source mapping is accepted; its implementation is still required before units consume shared graphs. |
| Can synchronous files precede general asynchronous operations? | **Yes.** | D08 accepts IO.2a's exact first profile; prove whole-call stability A or require B/reject, no callback/reentry or conflicting mutation, scoped grants/staging, real sharing/cursor/native ownership and eventual-return settlement. No bounded-cancellation promise is implied. |
| Can bounded provider composition precede general dynamic loading? | **Yes.** | Freeze two exact images and all imports/data bindings before admission; define initialization/rollback/state-domain/retirement. Reject discovery, unload and unsupported loader/TLS behavior. |
| Can real compiled-C qualification precede general CPU coverage? | **Yes.** | Inventory the actual emitted closure and meet every applicable per-form and application observation; preserve unsupported neighbors. A checksum component establishes neither all C programs nor the complete library. |
| Can single-threaded applications proceed while concurrency remains restricted? | **Yes.** | Admit only the existing primary chain and compatible services; no guest-visible or hidden provider worker may introduce unqualified shared access or callback reentry. Compiler/native housekeeping workers are evaluated by their actual participation. |
| Can a selected graphical workload precede a general graphics compatibility layer? | **Yes.** | Choose one API/provider and finite software-rendered or otherwise bounded profile; solve its actual event/thread/callback/resource/deployment contract and observe state/pixels. This is conditional architectural permission, not current implementation readiness. |

## Cycles removed or retained at their owning boundary

**Recovery and semantic proofs remain an intentional fixed point.** New roots
and callers can revoke facts and require rediscovery. Treat the complete
converged domain as the producer of frozen summaries. Do not turn each feedback
edge into a circular project prerequisite or let unit boundaries decide
reachability. New knowledge invalidates dependent summaries even when instruction
bytes are unchanged (INT-R001/R012).

**Recursion is not a compilation scheduling cycle.** Semantic summaries may
converge over a strongly connected component. Native objects can contain mutually
referencing declarations under one ABI; recursive guest functions need not share
one LLVM module. Hashing a coherent snapshot/component avoids recursively
defining each artifact's final identity in terms of itself.

**Provider finishing must not wait on its own drain.** Seal guest execution, stop
new admission, settle work that does not require finishing, keep explicitly
owned finishing endpoints live, finish natively without guest reentry, then
settle dependent work and retire resources before publication. The lifecycle
accepted D05 contract owns failure and integrity facts (INT-R005/R007/R008). This permits
endpoint retention, not renewed operand authority.

**Callback and revocation waits require an actual transition protocol.** A future
callback must not wait for authority held by an outer activation that can only
release it after the callback returns. A specified release/park/revalidation
mechanism is a gate for that profile. The present restricted execution does not
gain a universal recursive-lock or scheduler requirement from this hypothetical
cycle.

**Evidence cannot approve its own observer.** Reviewed transition acceptance,
historical integrity and new execution are separate producers. Changed digests
and matching results do not authorize the changed observer. An application can
generate new semantic questions without making unqualified success the
prerequisite for defining its qualification contract.

The table's blocking graph is acyclic when those internal semantic fixed points
are represented by their frozen output nodes. Delivery preferences are retained
as preferences, not promoted to correctness blockers. No artificial dependency
requires complete CPU/CRT/IO/CONC tracks before a bounded real application.

## INT.3 use

INT.3 should select accepted decisions and exact consumer closure, check remaining
qualification requirements, then schedule at most two active tasks project-wide.
It should preserve separate decision, implementation, empirical and qualification
statuses. This graph supplies no dates, speculative task identifiers or automatic
launch/runner authorization; [handoff](int3-handoff.md) records the unresolved
inputs that the plan must keep visible.
