# Architectural dependency analysis

**Baseline:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`. This is an INT.1a analytical snapshot and input to INT.2/INT.3, not an implementation roadmap or a new authority for track ordering. An arrow identifies a required promise, not a requirement to finish an entire track first. Source dispositions are recorded in [baseline](baseline.md); actual handoffs are in [interactions](interaction-matrix.md).

## Edge vocabulary

| Kind | Meaning | Example of an invalid inference |
| --- | --- | --- |
| K — hard correctness | The consumer cannot safely claim the specified behavior without this invariant. | A successful component fixture substitutes for the missing invariant. |
| I — implementation | A concrete owner, interface or representation must exist before this implementation can use it. | Every possible future implementation of the provider must be complete first. |
| Q — qualification | The claim needs applicable observations under a reviewed producer/observer/reference contract. | A merged source change or a historically intact receipt closes the claim. |
| C — conditional | The dependency becomes necessary only when admitting the named profile. It can contain K/I/Q obligations. | Future shared-memory requirements block all current single-chain memory work. |
| O — delivery preference | An ordering reduces engineering or operational risk but is not a semantic prerequisite. | Choosing a different order is automatically incorrect. |
| F — future extensibility | A future platform, guest, format or application class will require this relationship. | The architecture must implement a universal framework now. |

## Compilation and publication graph

The labels distinguish semantics, owned handoffs and observation gates. PATCH, multi-image RTP and physical unit extraction remain proposed or deferred; the present one-image/one-module path already enforces its applicable subset.

```mermaid
flowchart TD
    P["PATCH: owned derived input"] -->|"I, conditional"| S["Immutable input and admitted guest"]
    G["ARCH: guest interpretation"] -->|"K"| S
    S -->|"K"| R["REC and CPU: settled semantic facts"]
    M["MEM: executable stability"] -->|"K"| R
    R -->|"I: owned summaries"| B["BUILD: units and shared support"]
    T["RTP: provider and image plan"] -->|"K, profile dependent"| B
    H["HOST: native ABI and products"] -->|"K"| B
    B -->|"K: compatible assembly"| A["Published artifact"]
    A -->|"Q"| Q["Applicable execution claim"]
```

This does not allow BUILD to determine guest reachability or HOST to choose guest semantics. Nor does it require an artifact to be executed during every ordinary compilation. The final Q edge concerns claiming qualified behavior, not producing a file.

## Runtime access and completion graph

```mermaid
flowchart TD
    C["CPU: event and effect semantics"] -->|"K"| E["EXEC: execution and publication authority"]
    M["MEM: access and storage authority"] -->|"K"| A["Admitted memory event"]
    E -->|"K"| A
    N["CONC: all-alias population"] -->|"C: sharing"| A
    A -->|"K: operand effects"| I["IO: operation settlement"]
    E -->|"K: cutoff and delivery"| I
    H["HOST: native ownership"] -->|"K"| I
    R["RTP: provider finishing"] -->|"K: live endpoints"| T["Public terminal completion"]
    I -->|"K: obligations settled"| T
    E -->|"K: primary result"| T
```

The current synchronous output path uses the bounded subset. A native descriptor, storage pin or operation object cannot authorize a guest memory event. Internal guest termination and public completion are different transitions; provider finishing may need live endpoints after guest execution is sealed. Proposed retained operations introduce additional settlement obligations, not a second execution owner.

## Edge register

The register is deliberately narrower than a track-to-track Cartesian product. The consumer and its precise promise determine applicability. “Future” in a row is a boundary on the claim, not an acceptance disposition.

| ID / kind | Required promise → consumer | Scope, current status and source |
| --- | --- | --- |
| D01 K | Owned immutable input bytes → parser, analysis and REC borrowers | Current `ParsedImage` owns its buffer and borrowing COFF object. Derived input must enter that ownership boundary, not mutate existing borrows. [PE owner](../../../../compiler/src/pe/image.h?plain=1#L195), [PATCH integration](../../../../docs/binary-transformation.md#9-ordinary-production-integration-boundary). |
| D02 K / I | Admitted guest interpretation → decoder, lowering, providers and artifact identity | The bounded x64 path exists, but selection is not yet a proof-carrying admitted handoff; [F002](findings.md#int-a-f002). ARCH.4 can address this without implementing another guest. [Selected representation](../../../../docs/guest-architecture.md#selected-representation-and-ownership). |
| D03 K | Stable executable content for the whole applicable lifetime → recovered/lowered instruction validity | Current G10 admission rejects incompatible sources/aliases; external physical/cross-instance alias obligations remain trusted-host requirements. A patch creates new immutable input before admission. [G10 contract](../../../../docs/binary-transformation.md#10-executable-content-coherence-and-memg10). |
| D04 K | Settled roots, callers, targets and negative proofs → semantic summaries and emission | Discovery and proof revocation must converge before a frozen summary is trusted. Unit budgets cannot weaken closure. [Convergence](../../../../docs/research/compilation-unit-contracts.md#32-inventory-and-convergence). |
| D05 I | Shared source identity versus context-qualified native realization → persistent REC/BUILD identities | Resolve [F001](findings.md#int-a-f001) before encoding incompatible durable keys. This does not block inspecting today's conservative overlap rejection. [REC reconciliation](../../../../docs/research/block-oriented-code-recovery.md#43-build-identity-reconciliation). |
| D06 I | Complete owned summaries → releasing source graph owners and reconstructing local units | Current BUILD.1a releases owners only after whole-module serialization. Unit-local reconstruction is a different, unimplemented boundary. [Ownership](../../../../docs/research/compilation-unit-contracts.md#31-ownership-and-fact-states), [reconstruction](../../../../docs/research/compilation-unit-contracts.md#33-local-reconstruction-and-streaming-constraints). |
| D07 K / I | One artifact-wide invocation/state/result agreement → cross-unit guest calls | Unit boundaries cannot introduce independent state layouts, terminal owners or continuation rules. Recursive calls do not imply one module per recursive component. [Invocation](../../../../docs/research/compilation-unit-contracts.md#43-guest-body-invocation), [recursion](../../../../docs/research/compilation-unit-contracts.md#44-tail-transfers-and-recursion). |
| D08 K | Unique native definition and shared image/support ownership → linker and runtime registration | One owner of each definition/support object; compatible declarations are borrowers. Shared source instructions need not imply one native realization. [Support](../../../../docs/research/compilation-unit-contracts.md#5-shared-image-and-runtime-support), [native assembly](../../../../docs/research/compilation-unit-contracts.md#61-symbol-and-native-object-contract). |
| D09 K | Exact HOST ABI, member/configuration compatibility and owned link inputs → native publication | Native layout is observed from authoritative C declarations; archive observations do not become alternate ABI definitions. Physical source protection remains separate from content identity. [Host architecture](../../../../docs/host-architecture.md), [publication order](../../../../docs/research/compilation-unit-contracts.md#63-validation-order-and-failure-closure). |
| D10 K / C | Exact snapshot plus complete positive/negative dependencies → artifact reuse | Initial proposed rule rejects cross-snapshot reuse. Finer reuse becomes conditional on proving every changed dependency, including newly discovered roots, target sets and semantic startup naming. [Reuse](../../../../docs/research/compilation-unit-contracts.md#7-incremental-reuse-and-interruption), [F006](findings.md#int-a-f006). |
| D11 I / K | Owned derived-buffer handoff and original-source publication protection → production PATCH | The model is insufficient: ordinary reparse, recovery, CPU/MEM admission and output protection still apply to the selected result. No live executable mutation follows. [PATCH.2](../../../../docs/binary-transformation.md#15-patch2-implementation-and-admission-handoff). |
| D12 C / K | Coherent provider semantic/state-domain choice → mixed-provider composition | Occurrence-wide provider cardinality prose conflicts with detailed domain selection; resolve [F005](findings.md#int-a-f005). Current Forge services need no new generic provider registry. [Provider architecture](../../../../docs/runtime-provider-architecture.md). |
| D13 F / K | Image roles, imports, state sharing and live occurrence binding → multi-image compilation/execution | BUILD already names an image set by role; RTP defers live occurrence naming. Complete the bridge when adding that consumer, rather than treating it as a current single-image bug. [Image identity](../../../../docs/research/compilation-unit-contracts.md#21-guest-images-and-occurrences), [provider architecture](../../../../docs/runtime-provider-architecture.md). |
| D14 K | Active invocation plus valid MEM view/page state → current generated or runtime access | Current managed RUNNING pins the occurrence; short scalar borrows are instruction-scoped. A mutex on mediated copies alone is not a universal direct-access lock. [Runtime architecture](../../../../docs/runtime-architecture.md), [memory architecture](../../../../docs/guest-memory-architecture.md). |
| D15 C / K | Alias-complete population membership, transitions and byte-storage lifetime → concurrent shared access | Removing the one-chain restriction is insufficient. [F003](findings.md#int-a-f003) precedes an ordinary shared-thread claim, but not serial reserve/commit work. [CONC semantics](../../../../docs/research/shared-scalar-memory/semantics.md). |
| D16 C / K | Effect-aware publication and access drain → concurrent mapping revocation | Quiescence must cover direct accesses and active/retained consumers. Storage retention and mapping generation alone cannot authorize use after permission revocation. [Execution-point categories](../../../../docs/research/guest-execution-state-research.md#3-four-different-execution-point-categories), [IO memory](../../../../docs/guest-io-architecture.md#memory-authority). |
| D17 C / K | CPU-specific effect phase, stack incarnation and guard policy → stack-growth retry | PUSH/LEAVE and REP require different progress rules. A terminal diagnostic is not a resumable context; native recursion needs a separate bound. [Effects](../../../../docs/research/guest-execution-state-research.md#42-representative-effect-boundaries), [native-stack question](../../../../docs/research/guest-execution-state-research.md#q6-guest-recursion-approaching-native-stack-limits). |
| D18 K | Shared execution result and guest reentry admission → provider callbacks/initializers | Current ordinary returns propagate terminal state. Correct the inverted pending-result checklist separately, [F009](findings.md#int-a-f009). General foreign-thread callbacks require additional admission. [Host transitions](../../../../docs/research/guest-execution-state-research.md#61-transition-contract). |
| D19 C / K | Resource grants, native ownership and per-call MEM authority → initial synchronous files/sockets | General async scheduling is not a prerequisite. Each native effect still needs failure accounting and output-publication policy. [Synchronous IO](../../../../docs/guest-io-architecture.md#synchronous-operations), [filesystem acquisition](../../../../docs/guest-io-architecture.md#filesystem-acquisition). |
| D20 C / K | Operation incarnation, retained native context, storage and copyback authority → retained IO | A later completion may not look up a recycled handle or original pointer and assume equivalence. Cancellation is a request, not settlement. [Retained operations](../../../../docs/guest-io-architecture.md#retained-operations), [memory authority](../../../../docs/guest-io-architecture.md#memory-authority). |
| D21 C / K | Pending duplication reference and linearized family/binding updates → duplicate/concurrent close | Shared-resource policy already distinguishes provisional semantic reference from object storage retention. Each subsystem decides last-handle semantics. [Acquisition/retirement](../../../../docs/guest-io-architecture.md#acquisition-and-retirement), [closure](../../../../docs/guest-io-architecture.md#closure-contracts). |
| D22 C / K | Terminal cutoff, operation settlement and still-live finishing endpoints → public completion | IO's proposed sequence avoids waiting on its own finishing dependency. Existing synchronous standard output has a narrower lifecycle. [Terminal sequence](../../../../docs/guest-io-architecture.md#terminal-sequence). |
| D23 C / K | Primary outcome, cleanup outcome, integrity and readmission disposition → retained work, resumption or selective abandonment | Resolve [F004](findings.md#int-a-f004) before allowing cleanup uncertainty to determine future execution eligibility. One-shot terminal reporting can remain bounded meanwhile. [Cleanup/admission](../../../../docs/research/guest-execution-state-research.md#7-cleanup-and-continuation-admission). |
| D24 K / C | Stable namespace/file identity, sharing domain, cursor and partial-effect rules → filesystem service semantics | Native paths/fds do not supply guest object identity. Shared host policy domains can require synchronization even with one guest chain per process. [Filesystem identity](../../../../docs/guest-io-architecture.md#filesystem-identity-and-sharing), [position](../../../../docs/guest-io-architecture.md#file-position-and-provider-state). |
| D25 K / C | Winsock epoch, socket/attempt identity and guest error/readiness policy → networking services | Readiness is an observation, not proof of bytes or successful connection; close/cancel must settle the appropriate incarnation. [Networking](../../../../docs/guest-io-architecture.md#networking). |
| D26 Q | Exact source/producer, reviewed observation, independent reference and native configuration → qualified instruction or integration claim | CI derives qualification rather than assigning it by task/PR status. Missing evidence remains missing. [Qualification contract](../../../../docs/instruction-qualification.md). |
| D27 Q | Native homogeneous scalar observation → CONC.2a experiment's conditional claim | The retained native capture is BLOCKED; a future successful capture would still not close D15's arbitrary byte-storage/all-alias contract. [Shared-scalar status](../../../../docs/research/shared-scalar-memory/README.md). |
| D28 Q | Fresh applicable G10 and EXEC integrated observations → closure of those current qualification gates | Source correction and valid historical replay do not replace the outstanding integrated lanes. [G10 ledger](../../../../docs/research/mem-g10-executable-coherence.md), [EXEC retirement ledger](../../../../docs/research/managed-fault-retirement-qualification.md). |
| D29 Q | Native unit mechanics plus translated cross-unit semantics → unit-support claim | Handwritten LLVM link observations and current single-module execution are necessary evidence in different scopes; neither supplies the missing translated unit path. [Unit qualification](../../../../docs/research/compilation-unit-qualification.md). |
| D30 Q | Global/input/summary/support/backend/link resource observations → bounded large-application feasibility claim | Unit budgets do not bound all terms. Historical synthetic measurements establish motivation, not commercial-game scale. [Resource model](../../../../docs/research/compilation-resource-model.md#5-end-to-end-resource-model). |
| D31 Q / I | Historical-integrity, current-applicability and result-category agreement → cross-track evidence aggregation | Reconcile NET's result interface ([F007](findings.md#int-a-f007)); review dependency scope cost ([F008](findings.md#int-a-f008)) without accepting changed observers automatically. [Evidence contract](../../../../docs/research/evidence-revisions.md). |
| D32 O | Correct serial ownership/unit implementation → parallel scheduling or LTO optimization | Recommended to reduce overlapping failure domains; compiler workers do not require guest-thread support. [BUILD release-before-concurrency decision](../../../../docs/research/compilation-unit-decisions.md#build1-d10--lifetime-release-before-concurrency). |
| D33 O | One complete first service profile → broader filesystem/TCP/UDP/async inventory | Files-before-sockets or TCP-before-UDP is a delivery choice, not an inherent correctness dependency between independent resources. [Initial filesystem profiles](../../../../docs/guest-io-architecture.md#initial-filesystem-profiles), [networking profiles](../../../../docs/guest-io-architecture.md#initial-networking-profiles). |
| D34 F | Guest data model, mode/segments, ABI codecs, state, providers and references → x86 Windows guest admission | The generic uint64 carrier does not decide pointer width or wrapping. No universal guest mask or memory-core rewrite is implied. [Guest widths](../../../../docs/guest-architecture.md#widths-and-endianness), [address integration](../../../../docs/guest-architecture.md#4-guest-addresses-and-data-model-integration). |
| D35 F | Native ABI/product/startup/memory/IO/error mechanism profile → alternative host admission | Guest semantics stay independent even on a host with the same ISA. Exact native observation is required, not host-native guest API passthrough. [HOST architecture](../../../../docs/host-architecture.md). |

## Cycles and their dispositions

### Recovery and proof convergence: an intentional semantic fixed point

Recovery discovers callees and callers; caller knowledge affects a branch proof; revocation can require recovery again. That is an intentional dependency cycle inside the owning semantic analysis, not a reason to schedule compilation before closure. The freeze boundary is after the fixed point. Incremental dependency changes must invalidate both positive facts and omissions justified by the old closure. Current recovery makes the dependency concrete; the proposed [summary contract](../../../../docs/research/compilation-unit-contracts.md#32-inventory-and-convergence) preserves it.

The architectural failure would be letting a unit planner decide that some edge or caller need not be analyzed because it crosses a budget boundary. Partitioning may affect native optimization and placement, not whether a guest edge exists. F001 reconciles the identities on which that reasoning depends.

### Recursive guest calls: symbol cycles, not mandatory module cycles

Mutually recursive bodies can call external definitions through the same artifact-wide ABI. Their native symbol graph contains a cycle, but ordinary linking does not require all bodies in one LLVM module. Analysis summaries may converge over strongly connected components independently of native unit packing. Recursive content hashes should use a coherent snapshot/component description instead of attempting to hash each member in terms of its own final hash. The [tail/recursion contract](../../../../docs/research/compilation-unit-contracts.md#44-tail-transfers-and-recursion) already separates these concerns.

### Callback versus memory revocation: a conditional wait cycle

A future callback could request a mutation that waits for the outer activation's still-held access authority; the outer activation cannot release it until the callback returns. Waiting while retaining that authority would deadlock. The concurrency/execution proposals require parking or dropping applicable own/outer access authority before a wait and re-admitting the continuation afterward. The audit did not execute or establish this deadlock in the current single-chain profile. The dependency is on an explicit transition protocol, not on a generic recursive lock. [Callback question](../../../../docs/research/guest-execution-state-research.md#q3-callback-re-entry-changes-permissions), [CONC investigation](../../../../docs/research/concurrent-guest-execution-research.md).

### Terminal drain versus provider finishing: already separated in the proposal

If retirement waited for all operations before provider finishing, but one operation required finishing to release a buffer or endpoint, neither stage could proceed. IO.2a's [terminal sequence](../../../../docs/guest-io-architecture.md#terminal-sequence) explicitly excludes that finishing-dependent work from the earlier drain, then settles it after the native finish phase. Keep that distinction in a future implementation. It is a positive contract result, not a new finding. F004 concerns reporting failure and integrity across this sequence, not whether provider finishing may run guest instructions after the seal.

### Evidence and changed observers: provenance must precede acceptance

An observer cannot approve its own semantic change merely by recording new matching digests/results. Reviewed observation transitions bind previous and replacement contracts and leave historical evidence under its actual producer. The existing [ordinary observation-contract rules](../../../../docs/instruction-qualification.md#reviewed-ordinary-observation-contracts) break that potential acceptance cycle. F008 questions the maintenance cost of broad whole-file scopes; removing reviewed transitions or historical records would lose the protection rather than simplify it safely.

## Dependencies that should not become track-wide blockers

| Work | Small prerequisite that matters | Broader prerequisite not established by the audit |
| --- | --- | --- |
| ARCH.4 admitted guest handoff | Existing target owner, real image admission and decoder consumer; F002. | A second native host, 32-bit execution, complete provider planning or a universal profile registry. |
| Single-chain memory commitment or guard research | MEM owner/transaction and relevant CPU/EXEC effect obligations. | Full guest threading, every CONC representation or general asynchronous IO. Guard retry still needs its specific state contract. |
| Initial synchronous file service | Typed resource ownership, policy/capability boundary, memory/effect/partial-result rules. | A reactor, IOCP, guest scheduler, retained operation engine or Winsock implementation. |
| Serial unit extraction | Settled summaries, shared invocation/support and native assembly; F001 before units consume a shared source graph. | Multi-image guest execution, partial cache reuse, compiler-worker concurrency, LTO or shared-source recovery when current exclusive-body admission is preserved. |
| Production finite PATCH handoff | Owned immutable derived input, exact normal admission and source protection; mode-specific G10 applicability. | Runtime executable mutation, generic rewrite language or persistent recompilation cache. |
| Global-analysis attribution | Existing producers, fixed workload/resource definitions and owner-phase accounting. | Native unit support or all unrelated guest APIs. Such experiments remain deferred by this audit's resource constraints. |
| F007/F009/F010 corrections | Their owning evidence interface or documentation contract. | Resolving F001/F003 or executing macOS campaigns to prove a wording/interface mismatch. |

## High-impact decisions and reconciliation input

The widest downstream effects attach to source/native definition identity (F001), admitted guest interpretation (F002), shared-access population and byte-storage rules (F003), terminal completion/integrity (F004), and exact semantic inputs to reusable artifacts (F005/F006). These affect different profiles and need not be resolved as one universal architecture replacement.

For INT.2, reconcile each promise against INT.1b independently, decide which currently proposed contracts to adopt, and preserve explicit gates where an observation or consumer is absent. For INT.3, any delivery order should be derived from those accepted promises and available evidence resources. This audit supplies the edge classification, concrete stop points and alternatives; it intentionally establishes no authoritative schedule.
