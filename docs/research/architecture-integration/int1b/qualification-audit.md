# Qualification completeness and applicability audit

**Baseline:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`. This report examines **37 significant invariants** across all existing tracks. It is a representative deep audit, not an exhaustive reexecution of every retained capture or test. Each record separates representation, observation, independence, environment, negative controls, completeness, provenance, current applicability and the actual justified conclusion.

## Main conclusion

The repository has substantial mechanisms for truthful qualification: explicit observation contracts, independent references, negative controls, failed-result retention, source-bound history and required claims. Several important production or cross-track profiles remain unqualified or unimplemented. Historical native evidence must not be discarded, but it also must not be promoted to current-source support merely because a PR merged.

In particular, **native production-target evidence is a type of observation, not automatically production qualification**. The native backing research ledger explicitly records `productionQualifiedByThisCapture=false`. Its Darwin measurements qualify its experiment/design scope; they do not by themselves validate all later production memory paths. Similarly, a native standalone Windows or Darwin I/O specimen does not implement or qualify a Forge-translated filesystem consumer.

## Representative deep inspections actually performed

| Evidence family | Audit action and outcome | Boundary retained |
|---|---|---|
| CPU accounting | Counted current registries; structural validator passed with18 active source-current contracts,26 claims and139 obligations | Structural invocation supplies no execution inputs; its unqualified/unknown output is not a hosted semantic failure |
| CPU3f.1 | Read all four raw corrected campaign reports and source applicability; fourteen preparation-control tests passed | Linux/Unicorn/reference and test-only pipeline substitutions; zero macOS campaign observations; no qualification promotion |
| BUILD1a historical | Restored documented source bundle; replayed all60 retained Linux paired cells;28 existing replay controls passed | Cross-Mach-O object/IR evidence, no native execution; counter/tool retention limits preserved |
| BUILD1a native follow-up | Recounted every paired compilation/execution/comparison/completion record |40 compile passes,24 execution passes,8 deep guest-stack failures,8 compilation-only; full completion remains failed |
| IO resource history | Full registered historical receipt validation after exact history restoration |11 receipts plus rejected preflight; three failed captures preserved; no production general HANDLE/file implementation |
| IO operation history | Full historical profile/model-trace validation and self-check |12 receipts,566 corruption-control instances,35 accepted variations; failed Windows observation remains failed |
| CONC scalar experiment | Independently checked153 artifact digests and21 source digests; recomputed all96 atomicity traces across two configurations |98,304 qualifying samples per configuration; no mismatch; Linux execution only, Darwin native remains blocked; not full official protocol replay |
| EXEC retirement | Attempted documented historical Release replay at the pinned checkout | Correct source-applicability rejection before semantic replay due changed fixture generator; no current execution failure inferred |
| FS/NET/RTP/MEM/HOST/PATCH | Inspected selected raw receipts/ledgers, current source, negative-control definitions and reports | Full package validators/captures were not all replayed; scope below is narrower than a comprehensive test pass |

Exact commands, time costs, environment and omissions are in [coverage](coverage.md). Detailed performance and maintenance implications are in [qualification-scalability](qualification-scalability.md).

## Invariant register

| ID | Significant invariant |
|---|---|
| [BIN-I01](#bin-i01) | All consumed binary facts belong to one checked immutable snapshot; pathname identity is not content identity. |
| [REC-I01](#rec-i01) | A decoder-recognized encoding does not imply admitted instruction semantics. |
| [REC-I02](#rec-i02) | An executable publication must not silently drop unresolved required edges. |
| [REC-I03](#rec-i03) | Shared identical instruction interpretation and overlapping conflicting interpretation are distinct. |
| [CPU-I01](#cpu-i01) | Register/flag definedness, bits and byte origins remain distinct semantic facts. |
| [CPU-I02](#cpu-i02) | Partial progress and terminal failure do not grant restart or resumption authority. |
| [CPU-QI04](#cpu-qi04) | Every mandatory semantic obligation/configuration remains represented and cannot be filled by an optional pass. |
| [CPU-QI06](#cpu-qi06) | Reference observations bind the actual body/object linked and executed, with independent preparation. |
| [CPU-QI07](#cpu-qi07) | Baseline and optimized target variants are independent observations. |
| [CPU-QI10](#cpu-qi10) | Historical integrity, current applicability and fresh qualification are separate outcomes. |
| [CPU-QI11](#cpu-qi11) | New instruction support must satisfy its actual form claims rather than only bounded helper observations. |
| [CPU-QI12](#cpu-qi12) | Qualification optimizations cannot cache successful evidence judgments across source changes. |
| [MEM-I01](#mem-i01) | One address-space authority; allocation/backing/view identity cannot be silently reused. |
| [MEM-I02](#mem-i02) | Failed memory publication exposes no partial records, consumes no identities and releases unpublished native mappings. |
| [MEM-I03](#mem-i03) | Guest page state is independent of host mapping/protection/residency and reserved bytes remain inaccessible. |
| [MEM-I04](#mem-i04) | Each compiled instruction depends on immutable executable content for its whole applicable lifetime. |
| [MEM-I05](#mem-i05) | Memory-event order and committed partial effects survive translation and LLVM optimization. |
| [MEM-I06](#mem-i06) | Shared accesses use one coherent ordering and atomicity discipline across generated code, runtime copies and aliases. |
| [MEM-I07](#mem-i07) | Storage retention is not authority to access a guest mapping after mutation or reuse. |
| [EXEC-I01](#exec-i01) | Every activation return preserves its scenario-specific pending or terminal outcome, not merely eventual final failure. |
| [EXEC-I02](#exec-i02) | Terminal execution publishes once, suppresses further guest work and retires invocation/resource authority before completion. |
| [EXEC-I03](#exec-i03) | Guest result representation and Windows process exit status are distinct contracts. |
| [OS-I01](#os-i01) | One native service catalogue defines binding, guest ABI, pointer extent, error policy and control-flow shape. |
| [OS-I02](#os-i02) | Resource binding identity, resource storage and native capability ownership remain distinct through duplication and last-handle cleanup. |
| [OS-I03](#os-i03) | Deferred I/O publication targets the originally admitted binding and retains actual causal schedule events. |
| [OS-I04](#os-i04) | File namespace/share/deletion and socket readiness/error semantics belong to guest policy, not host API names. |
| [OS-I05](#os-i05) | Runtime reuse preserves effects, allocation ownership, state domains and callback behavior, not just result bits. |
| [ARCH-I01](#arch-i01) | Guest CPU/platform/ABI, native target and build host are distinct composition inputs. |
| [BUILD-I01](#build-i01) | Compilation decomposition preserves global semantic closure and shared guest state. |
| [BUILD-I02](#build-i02) | Backend inputs own all data they need after LLVM context and module release. |
| [BUILD-I03](#build-i03) | Compilation success, execution success, timeout and inapplicability remain separate results. |
| [BUILD-I04](#build-i04) | Scalability conclusions match measured shapes, environments and sampling uncertainty. |
| [HOST-I01](#host-i01) | Actual runtime-facing native types, calls and descriptor bindings obey the selected native ABI. |
| [HOST-I02](#host-i02) | Published native output uses checked compatible objects/archives and does not overwrite its source input. |
| [PATCH-I01](#patch-i01) | A transformed artifact binds original bytes, derived bytes, plan, provenance and affected semantic dependencies. |
| [COMP-I01](#comp-i01) | Comparative claims and reusable components retain source, license, platform and observation scope. |
| [CI-I01](#ci-i01) | Required stages and failed/incomplete producers cannot silently yield a qualified merged capability. |

## Detailed observations

### BIN-I01

**All consumed binary facts belong to one checked immutable snapshot; pathname identity is not content identity.**

- **Authority:** [docs/program-architecture.md#pe-snapshot-and-stage-policies](../../../program-architecture.md#pe-snapshot-and-stage-policies)
- **Qualification representation / mechanism:** InputFile reads one descriptor into owned storage; ParsedImage owns the buffer and borrowing COFF reader.
- **Concrete observation:** Input tests exercise replacement/identity and malformed lengths; their assertions were inspected, not rerun.
- **Independence:** Fixtures and expected parser errors are separate from parsing, but no independent production loader replay was conducted.
- **Execution environment:** Static inspection at baseline; current native evidence not sampled.
- **Negative controls:** Truncation, out-of-range metadata, nonregular input and publication/input alias contracts.
- **Observation completeness:** Snapshot/identity and malformed-input cases were inspected, not executed; no complete loader-state space claimed.
- **Provenance:** Current production/fixture sources are present; run-specific native receipts were not sampled.
- **Applicability to pinned baseline:** Source-level applicability only; no renewed native parser qualification.
- **Retained evidence:** [compiler/src/pe/input.cpp](../../../../compiler/src/pe/input.cpp) [compiler/src/pe/pe.cpp](../../../../compiler/src/pe/pe.cpp) [tests/unit/input.cpp](../../../../tests/unit/input.cpp)
- **Limit and justified conclusion:** Large full-buffer allocation and persistent cross-image identity remain distinct unmeasured consumers.
- **Recommended next action:** Use explicit source and occurrence identity for any persistent REC/BUILD reuse.

### REC-I01

**A decoder-recognized encoding does not imply admitted instruction semantics.**

- **Authority:** [docs/instruction-qualification.md#qualification-invariants](../../../instruction-qualification.md#qualification-invariants)
- **Qualification representation / mechanism:** CFG applies prefix and reserved NOP checks; lowering rejects unsupported forms.
- **Concrete observation:** Independent byte-level rules reject LLVM-recognized reserved /1..7 hint NOP encodings.
- **Independence:** The byte rule follows ISA encoding, not decoder opcode label.
- **Execution environment:** Source/test-contract inspection; historical admission report retained.
- **Negative controls:** Reserved ModRM, prefix order, REX.W/register forms, truncation and interior branches.
- **Observation completeness:** Selected supported/rejected forms and registry distinctions were inspected; no complete x64 encoding denominator exists.
- **Provenance:** Pinned decoder/admission and fixture sources; historical CPU inventory is separately source-bound.
- **Applicability to pinned baseline:** Current production admission inspected; old support inventory rejects current applicability.
- **Retained evidence:** [compiler/src/lift/cfg.cpp](../../../../compiler/src/lift/cfg.cpp) [docs/research/multibyte-nop-admission.md](../../multibyte-nop-admission.md) [tests/integration/test_functions.py](../../../../tests/integration/test_functions.py)
- **Limit and justified conclusion:** No complete encoded-form denominator and no fresh native instruction admission run in this audit.
- **Recommended next action:** Keep exact form identity and negative neighbors with every expansion.

### REC-I02

**An executable publication must not silently drop unresolved required edges.**

- **Authority:** [docs/program-architecture.md#design-contracts](../../../program-architecture.md#design-contracts)
- **Qualification representation / mechanism:** Recovery resolves admitted direct/finite-indirect closure and rethrows deferred discovery failures; startup validates every eager import.
- **Concrete observation:** Structured partial readiness distinguishes recoverable information from successful closure; production handlers/imports reject.
- **Independence:** Source/tests establish explicit behavior; exhaustive closure truth remains a per-profile proof and review obligation.
- **Execution environment:** Static inspection.
- **Negative controls:** Unresolved calls, unused unsupported eager imports, handler-bearing bodies, bypassed table proofs.
- **Observation completeness:** REC pilot records20 scenarios and26 phases, including explicit unknown remainder; production closure remains separately bounded.
- **Provenance:** Versioned specimen, pilot and production diagnostic sources; no pilot-to-production substitution.
- **Applicability to pinned baseline:** Research representation evidence does not implement production recovery.
- **Retained evidence:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp) [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp) [tests/integration/test_executable.py](../../../../tests/integration/test_executable.py)
- **Limit and justified conclusion:** No arbitrary-application closure guarantee; dynamic target universe and DLL lifecycle unimplemented.
- **Recommended next action:** Prefer a selected finite application profile and typed unresolved-edge report over a global recovery-completeness promise.

### REC-I03

**Shared identical instruction interpretation and overlapping conflicting interpretation are distinct.**

- **Authority:** [docs/research/block-oriented-code-recovery.md](../../block-oriented-code-recovery.md)
- **Qualification representation / mechanism:** Production leaf owner rejects shared tails; experimental graph shares immutable instruction identity and retains conflict statuses.
- **Concrete observation:** REC.1a retains both shared-call orders, disjoint structural controls and exact nested CALL/RET diagnostic provenance.
- **Independence:** Expected bytes/edge counts derive from authored immutable fixture and production diagnostic contract; record is not its own expectation.
- **Execution environment:** Historical native production specimen plus Linux Go research model; no current production execution.
- **Negative controls:** Wrong instruction/caller/target/count, missing duplicate specimen, candidate provenance removal and fabricated completeness.
- **Observation completeness:** Identical shared tails and conflicting overlap are separate pilot cases; arbitrary overlap completeness was not established.
- **Provenance:** Current shared-tail rejection and retained REC specimen identities.
- **Applicability to pinned baseline:** Current restriction observed by source; no new native execution.
- **Retained evidence:** [docs/research/block-recovery/specimens/rec1a-observation-verification.json](../../block-recovery/specimens/rec1a-observation-verification.json) [docs/research/block-recovery/evidence/linux-amd64-v2/receipt.json](../../block-recovery/evidence/linux-amd64-v2/receipt.json) [tools/block-recovery/indirect_verification_test.go](../../../../tools/block-recovery/indirect_verification_test.go)
- **Limit and justified conclusion:** The pilot emits no LLVM and externally supplied candidates do not prove target completeness.
- **Recommended next action:** Qualify incoming state/activation and code realization when implementing shared instruction ownership.

### CPU-I01

**Register/flag definedness, bits and byte origins remain distinct semantic facts.**

- **Authority:** [docs/program-architecture.md#register-and-flag-proofs](../../../program-architecture.md#register-and-flag-proofs) [docs/instruction-qualification.md#semantic-obligations](../../../instruction-qualification.md#semantic-obligations)
- **Qualification representation / mechanism:** RegisterView/write masks, call-flow/group proofs and lowering enforce initialized reads and preserve opaque saves.
- **Concrete observation:** Finite alias/ADD/SHR projections and mixed-width/carry/flag sequences observe named values and flags.
- **Independence:** Formula/Unicorn/native references are separate from Forge lowering; shared projection helpers remain an explicit dependency.
- **Execution environment:** Retained Windows/Darwin/Linux evidence is configuration-specific; current structural applicability alone is not execution evidence.
- **Negative controls:** Undefined AF consumers, shift count boundaries, parent-register preservation and observer mutations.
- **Observation completeness:** Bounded GPR, flag and origin cases; no FP/vector/x87 architectural-state completeness.
- **Provenance:** Current emitter/layout and historical independent observation contracts.
- **Applicability to pinned baseline:** Observer digests may match while actual required execution evidence remains separately needed.
- **Retained evidence:** [tests/differential/fixtures/arithmetic/architectural_observations.S](../../../../tests/differential/fixtures/arithmetic/architectural_observations.S) [docs/research/cpu3c-architectural-observations.md](../../cpu3c-architectural-observations.md) [docs/research/cpu3d-implementation.md](../../cpu3d-implementation.md)
- **Limit and justified conclusion:** No complete full-state observer; terminal flags are not universally materialized; narrow projection success does not qualify all aliases.
- **Recommended next action:** Close exact missing obligations only when the next form or runtime transition needs them.

### CPU-I02

**Partial progress and terminal failure do not grant restart or resumption authority.**

- **Authority:** [docs/research/guest-cpu-architecture.md](../../guest-cpu-architecture.md) [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md)
- **Qualification representation / mechanism:** REP writes then updates progress; PUSH/LEAVE may publish working RSP before access; terminal result propagates through EXEC.
- **Concrete observation:** P0/P1/P2 capture tagged result, selected bytes/marks and REP pending progress.
- **Independence:** Independent reference plus fixture/source facts; private retained views never stand in for full architectural state.
- **Execution environment:** Historical managed captures and current source; no new target replay.
- **Negative controls:** Prior-write mutation, following sentinel, zero-count control and per-sample mismatch retention.
- **Observation completeness:** Selected managed access/terminal sequences; no resumable exception-state inventory.
- **Provenance:** Versioned fault/effect and execution contracts; exact producer scopes remain explicit.
- **Applicability to pinned baseline:** Current implementation inspected; fresh integrated native/reference acceptance not inferred.
- **Retained evidence:** [compiler/src/lift/lift.cpp](../../../../compiler/src/lift/lift.cpp) [tests/integration/memory_events.py](../../../../tests/integration/memory_events.py) [docs/research/cpu3e1-memory-events/evidence-validation.json](../../cpu3e1-memory-events/evidence-validation.json)
- **Limit and justified conclusion:** Historical crossing-rejection observation is not positive MEM.2b evidence; no general restart snapshot.
- **Recommended next action:** Define CPU.2 effect phases with EXEC/MEM before guard retry or SEH implementation.

### CPU-QI04

**Every mandatory semantic obligation/configuration remains represented and cannot be filled by an optional pass.**

- **Authority:** [docs/instruction-qualification.md#qualification-invariants](../../../instruction-qualification.md#qualification-invariants)
- **Qualification representation / mechanism:** Qualification evaluator combines mandatory cases conjunctively; frozen baseline records scope and transitions.
- **Concrete observation:** Current structural run:26 claims/139 obligations/207 contracts/18 active, zero validation errors and all active source identities unchanged.
- **Independence:** Case owners supply observations; evaluator derives status instead of accepting a handwritten qualified flag.
- **Execution environment:** Local structural validation only, 0.451 seconds wall.
- **Negative controls:** Missing baseline/O2, changed inputs/observer, masked disagreement and source-change controls exist in accounting tests.
- **Observation completeness:** All26 registered claims and18 active contracts included in structural evaluation; no execution receipts supplied.
- **Provenance:** Frozen associations/baseline and exact checked source digests.
- **Applicability to pinned baseline:** All18 active contracts source-current; no execution qualification from this invocation.
- **Retained evidence:** [tests/differential/qualification.py](../../../../tests/differential/qualification.py) [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json) [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json) [tests/differential/test_qualification.py](../../../../tests/differential/test_qualification.py)
- **Limit and justified conclusion:** The local report has no execution inputs. Its 25 unqualified/1 unknown results are not evidence that current hosted execution failed.
- **Recommended next action:** Collect fresh applicable existing CI receipts before any current qualification conclusion.

### CPU-QI06

**Reference observations bind the actual body/object linked and executed, with independent preparation.**

- **Authority:** [docs/research/cpu3c-reference-independence.md](../../cpu3c-reference-independence.md) [docs/research/cpu3f-scalability/correction/README.md](../../cpu3f-scalability/correction/README.md)
- **Qualification representation / mechanism:** Prepared PE before Forge; corrected campaign binds source/template→GNU object→extraction/symbol extents→link→batch executable.
- **Concrete observation:** Four retained corrected reports preserve independent completed backends; 14 preparation controls passed locally.
- **Independence:** Formulas are independent of Forge; GNU reference code bodies are checked against exact PE. Alternative backend independence is explicit, not a universal oracle claim.
- **Execution environment:** Linux x86-64 supplemental captures; no native macOS observations in campaign.
- **Negative controls:** Equivalent-outcome cross-template object substitution, changed bridge/executable, missing Unicorn/GNU/target producer.
- **Observation completeness:** All four correction reports read; complete Linux capture288 comparisons per backend/configuration; no macOS comparisons.
- **Provenance:** Exact source/template/object/link/executable relation inspected; ten historical dependencies differ from baseline.
- **Applicability to pinned baseline:** Fourteen preparation controls current; archived campaign results remain historical supplemental evidence.
- **Retained evidence:** [tests/differential/campaign_evidence.py](../../../../tests/differential/campaign_evidence.py) [tests/differential/test_campaign_preparation.py](../../../../tests/differential/test_campaign_preparation.py) [tests/differential/test_campaign_evidence.py](../../../../tests/differential/test_campaign_evidence.py) [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz)
- **Limit and justified conclusion:** Audit inspected raw report inventory/current digests and executed14 controls; it did not rerun all 36 provenance controls or full archives.
- **Recommended next action:** Retain exact relationship checks and backend independence for every new campaign consumer.

### CPU-QI07

**Baseline and optimized target variants are independent observations.**

- **Authority:** [docs/instruction-qualification.md#qualification-invariants](../../../instruction-qualification.md#qualification-invariants)
- **Qualification representation / mechanism:** Existing variant preparation records verify versus verify,default<O2>,verify; each codegen/link/execution receipt remains separate.
- **Concrete observation:** CPU.3c reference path and CPU.3f preparation code attempt the independent variant when prerequisites permit.
- **Independence:** Artifact-byte equality does not replace a separately executed variant receipt.
- **Execution environment:** Baseline means baseline IR, not necessarily unoptimized native machine code.
- **Negative controls:** Failure of one variant cannot create or suppress the other; absent O2 cannot be inferred from baseline.
- **Observation completeness:** Required variant fields and separate observations inspected; not all historical native variants replayed.
- **Provenance:** Variant-specific receipts bind tested artifacts and observer versions.
- **Applicability to pinned baseline:** Selected evidence requirements inspected; no broad current O2 correctness assertion.
- **Retained evidence:** [docs/research/cpu3c-reference-independence.md](../../cpu3c-reference-independence.md) [tests/differential/campaign_execution.py](../../../../tests/differential/campaign_execution.py) [tests/differential/test_campaign_preparation.py](../../../../tests/differential/test_campaign_preparation.py)
- **Limit and justified conclusion:** LLVM validity alone does not establish guest correctness, and Linux target execution is supplemental.
- **Recommended next action:** Preserve separate native production-target receipts when closing required CI claims.

### CPU-QI10

**Historical integrity, current applicability and fresh qualification are separate outcomes.**

- **Authority:** [docs/instruction-qualification.md#qualification-invariants](../../../instruction-qualification.md#qualification-invariants) [docs/research/evidence-revisions.md](../../evidence-revisions.md)
- **Qualification representation / mechanism:** Retained original commits/bundles and immutable contracts; current-source mismatch prevents reuse as fresh qualification.
- **Concrete observation:** CPU.3a inventory check rejects11 changed scoped files at baseline; CPU.3f.1 report hashes differ in 10 dependencies. Current18 active observer contracts separately match.
- **Independence:** Historical validators rederive original contracts; source freshness is neither independent semantic review nor execution proof.
- **Execution environment:** Local metadata/hash checking; no historical artifact promotion.
- **Negative controls:** Wrong producer/schema, missing Git objects, stale source and rewritten outcomes rejected.
- **Observation completeness:** All active source identities checked; one historical inventory applicability check and four campaign reports sampled.
- **Provenance:** Immutable contracts, producer/source digests and retained source bundle.
- **Applicability to pinned baseline:** Historical CPU.3a inventory and CPU.3f campaign captures cannot be promoted to current production qualification.
- **Retained evidence:** [docs/research/guest-instruction-qualification/inventory.py](../../guest-instruction-qualification/inventory.py) [docs/research/cpu3f-scalability/correction/producer.bundle](../../cpu3f-scalability/correction/producer.bundle) [tests/differential/qualification_observations.py](../../../../tests/differential/qualification_observations.py)
- **Limit and justified conclusion:** Original research reports often retain old counts/status; referring to them as baseline-wide claims would overstate scope.
- **Recommended next action:** Reference current registry/source separately and preserve historical reports unchanged.

### CPU-QI11

**New instruction support must satisfy its actual form claims rather than only bounded helper observations.**

- **Authority:** AGENTS.md [docs/instruction-qualification.md](../../../instruction-qualification.md)
- **Qualification representation / mechanism:** Named --require-qualified selections feed regression-gate; thirteen ordinary/sequence and five managed claims are currently selected.
- **Concrete observation:** CI source inspection finds fresh v3 prerequisite and Dev/Sanitize managed owner requirements.
- **Independence:** Owners validate execution before accounting; code-owner review must still identify all affected new forms.
- **Execution environment:** Hosted gate definition inspected, no workflow dispatched.
- **Negative controls:** Missing required claim/evidence/configuration yields failed acceptance; both reports retained.
- **Observation completeness:** All18 named workflow selections inspected, including13 ordinary/sequence and5 managed claims.
- **Provenance:** Pinned workflow and coverage evaluator; future semantic scope still requires owner review.
- **Applicability to pinned baseline:** Gate definition current; audit did not run or close the native gate.
- **Retained evidence:** [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml) [tests/differential/coverage_report.py](../../../../tests/differential/coverage_report.py) [tests/differential/qualification.py](../../../../tests/differential/qualification.py)
- **Limit and justified conclusion:** Mechanical selection cannot prove a developer declared every semantic expansion; current selections are not an ISA coverage denominator.
- **Recommended next action:** Maintain explicit form/obligation review whenever admission changes; automate inventory-diff aids only if they improve that review.

### CPU-QI12

**Qualification optimizations cannot cache successful evidence judgments across source changes.**

- **Authority:** [docs/research/cpu3f-scalability/accounting/README.md](../../cpu3f-scalability/accounting/README.md)
- **Qualification representation / mechanism:** One-operation source snapshot and batch Git retrieval share byte reads only; every operation rereads and validates relationships.
- **Concrete observation:** Historical matched accounting measurements reduce repeated hashing while current source-scope and outcome checks remain active.
- **Independence:** Timing uses matched old inventory; synthetic scaling never becomes semantic evidence.
- **Execution environment:** Historical Linux measurements; current structural invocation separately recorded.
- **Negative controls:** Same-size/same-mtime edits, removed/repaired sources and failed/repaired JSON force reevaluation.
- **Observation completeness:** Accounting controls and source lookup strategy inspected; full historical performance/equivalence suite not rerun.
- **Provenance:** Invocation-local snapshots and batched historical reads; no persistent success cache.
- **Applicability to pinned baseline:** Current strategy reviewed; measured structural pass is a small inventory observation.
- **Retained evidence:** [tests/differential/qualification_observations.py](../../../../tests/differential/qualification_observations.py) [tests/differential/test_qualification_scalability.py](../../../../tests/differential/test_qualification_scalability.py) [docs/research/cpu3f-scalability/accounting/retention.json](../../cpu3f-scalability/accounting/retention.json)
- **Limit and justified conclusion:** Compute optimization does not remove review/source-scope churn or establish whole-ISA scalability.
- **Recommended next action:** Measure scope churn and reviewer effort alongside evaluator time before changing architecture.

### MEM-I01

**One address-space authority; allocation/backing/view identity cannot be silently reused.**

- **Authority:** docs/guest-memory-architecture.md: memory model and implemented identity boundaries
- **Qualification representation / mechanism:** [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp) [runtime/src/core/address_space.h](../../../../runtime/src/core/address_space.h)
- **Concrete observation:** Unit trace/model and failure-injection inventories cover identity exhaustion, conflicting views, heap reuse and retirement.
- **Independence:** tests/support/memory_model.cpp is a separate reference representation; shared trace semantics still require human review.
- **Execution environment:** Production-target CTest obligations exist; this audit inspected source/registrations, did not execute C++ tests.
- **Negative controls:** Identity-exhaustion traces, rollback/retry sweeps and alias conflicts are present.
- **Observation completeness:** Model sequence inventory and per-operation state assertions are present; no exhaustive state-space claim.
- **Provenance:** Versioned fixture/model/replay sources; native run-specific receipts not independently sampled here.
- **Applicability to pinned baseline:** Source inventory current; native execution applicability not reassessed.
- **Retained evidence:** [tests/unit/memory_traces/identity-exhaustion.trace](../../../../tests/unit/memory_traces/identity-exhaustion.trace) [tests/unit/memory_traces/heap-reuse.trace](../../../../tests/unit/memory_traces/heap-reuse.trace) [tests/unit/runtime_memory_qualification.cpp](../../../../tests/unit/runtime_memory_qualification.cpp)
- **Limit and justified conclusion:** Existence of these tests does not establish a passing native gate at the pinned revision.
- **Recommended next action:** Preserve this owner through commit/retained-operation changes and record applicable native receipts.

### MEM-I02

**Failed memory publication exposes no partial records, consumes no identities and releases unpublished native mappings.**

- **Authority:** docs/guest-memory-architecture.md: mutation transaction contract
- **Qualification representation / mechanism:** [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp) [runtime/src/core/heap.cpp](../../../../runtime/src/core/heap.cpp)
- **Concrete observation:** MEM.2b.1 describes every allocation/native-acquisition ordinal and retry matching a fresh reference; release refusal is separately recorded.
- **Independence:** Failure seam substitutes mmap/munmap/sysconf while executing unchanged backend source; independent model records semantic state.
- **Execution environment:** Reported native macOS ARM64 reservation tests; no fresh run in this audit.
- **Negative controls:** Planted partial-publication, leaked-backing and identity-consumption defects are documented; failure sweeps include unreachable-injection control.
- **Observation completeness:** Bounded operation/ordinal coverage rather than all allocation patterns.
- **Provenance:** Native source and prescribed test inventory are named; per-negative-control executable artifacts were not deep-sampled.
- **Applicability to pinned baseline:** Current source implementation inspected; historical run-to-current applicability unresolved.
- **Retained evidence:** [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md) [tests/unit/runtime_reservation.cpp](../../../../tests/unit/runtime_reservation.cpp) [tests/unit/runtime_memory_qualification.cpp](../../../../tests/unit/runtime_memory_qualification.cpp)
- **Limit and justified conclusion:** Documented negative controls were not reexecuted; release-abandonment policy may leave host storage after an OS refusal and correctly reports it.
- **Recommended next action:** Use this same seam and reference snapshot for the new commitment transition.

### MEM-I03

**Guest page state is independent of host mapping/protection/residency and reserved bytes remain inaccessible.**

- **Authority:** docs/guest-memory-architecture.md: P3/P4 and MEM.2b.1
- **Qualification representation / mechanism:** [runtime/src/platform/darwin/host_memory.cpp](../../../../runtime/src/platform/darwin/host_memory.cpp) [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp) [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp)
- **Concrete observation:** Reservation state is logical Reserved with no permissions although native mmap is RW; 4 KiB guest geometry and discovered native page size are separate.
- **Independence:** Independent per-byte memory model and injected host geometry; historical native backing study is a different harness.
- **Execution environment:** Historical Darwin16 KiB host pages; Linux evidence supplemental only.
- **Negative controls:** Invalid page sizes, sub-host-page reservations, first/middle/last byte access, native exhaustion and output sentinels.
- **Observation completeness:** Structural reservation inventory covers six named sizes plus optional64 GiB attempt, not commercial address-space stress.
- **Provenance:** Backing ledger identifies actual producer/tested revision, host geometry and scope; audit read raw ledger.
- **Applicability to pinned baseline:** Historical design evidence; exact current reservation native run not replayed.
- **Retained evidence:** [docs/research/backing-storage-native-qualification.json](../../backing-storage-native-qualification.json) [tests/unit/runtime_reservation.cpp](../../../../tests/unit/runtime_reservation.cpp)
- **Limit and justified conclusion:** The backing ledger explicitly says productionQualifiedByThisCapture=false; residency deltas cannot establish committed bytes.
- **Recommended next action:** Keep software permission checks as authority when adding commit/decommit; qualify actual production storage.

### MEM-I04

**Each compiled instruction depends on immutable executable content for its whole applicable lifetime.**

- **Authority:** docs/guest-memory-architecture.md: executable-content stability
- **Qualification representation / mechanism:** [compiler/src/lift/recovery.cpp](../../../../compiler/src/lift/recovery.cpp) [compiler/src/lift/leaf_recovery.cpp](../../../../compiler/src/lift/leaf_recovery.cpp) [runtime/src/core/address_space.cpp](../../../../runtime/src/core/address_space.cpp) [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp)
- **Concrete observation:** Current code rejects writable recovered regions, mutable executable backing and overlapping writable native views.
- **Independence:** Independent section-permission diagnostic oracle and specialized positive/negative fixtures were added; not rerun here.
- **Execution environment:** MEM.G10a report retains historical native runs but leaves integrated qualification outstanding.
- **Negative controls:** Root/callee/leaf/specialized-target writable variants and runtime alias cases exist; trusted-host mutation is outside enforcement.
- **Observation completeness:** Admission path inventory is explicit; this audit verified source routes, not every native fixture.
- **Provenance:** Report separates original defect, correction and latest-main reconciliation.
- **Applicability to pinned baseline:** Implementation present at baseline; accepted production qualification remains blocked.
- **Retained evidence:** [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md) [tests/fixtures/executable-stable-targets.s](../../../../tests/fixtures/executable-stable-targets.s) [tests/fixtures/writable-code.s](../../../../tests/fixtures/writable-code.s)
- **Limit and justified conclusion:** This is not a sandbox against an embedding host that violates backing ownership; no JIT/self-modification admitted.
- **Recommended next action:** Close the current production-target qualification gate without broadening executable mutation.

### MEM-I05

**Memory-event order and committed partial effects survive translation and LLVM optimization.**

- **Authority:** docs/guest-memory-architecture.md: instruction scope/event atomicity; EXEC.2a
- **Qualification representation / mechanism:** [compiler/src/lift/memory.cpp](../../../../compiler/src/lift/memory.cpp) [runtime/src/core/guest_memory.cpp](../../../../runtime/src/core/guest_memory.cpp) [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Concrete observation:** Selected scalar store→faulting-load and REP STOSQ cases retain earlier writes, failing-byte identity and private progress observations.
- **Independence:** Private observer reads real producer state; O0/O2 pairing plus reference companions are separate obligations.
- **Execution environment:** Historical macOS ARM64 Debug/sanitizer; CPU3e current campaign accounting is handled by CPU audit.
- **Negative controls:** Sentinel later writes, direction variants, permission/width/return-slot faults and observer mutation tests.
- **Observation completeness:** Only explicitly named instruction/event profiles; no general instruction restart coverage.
- **Provenance:** Historical fixture digest, compiler/toolchain, native host and instrumentation scope documented.
- **Applicability to pinned baseline:** Historical bounded behavior; current production-source replay not established by this sample.
- **Retained evidence:** [docs/research/managed-fault-effect-qualification.md](../../managed-fault-effect-qualification.md) [docs/research/cpu3e-memory-fault-readiness.md](../../cpu3e-memory-fault-readiness.md)
- **Limit and justified conclusion:** Private registers/fixture-known IP do not form a complete public restart snapshot; crossing scalar stores and shared observers remain excluded.
- **Recommended next action:** Require new CPU event qualification before crossing loads, stack retry or shared-memory expansion.

### MEM-I06

**Shared accesses use one coherent ordering and atomicity discipline across generated code, runtime copies and aliases.**

- **Authority:** CONC.1 and docs/research/shared-scalar-memory/semantics.md
- **Qualification representation / mechanism:** Experimental volatile atomic accesses and checked shims; production ordinary accesses unchanged.
- **Concrete observation:** Audit rehashed153 artifacts and all 21 recorded sources; independently recomputed96 Linux atomicity batch traces: 98304 qualifying samples in each configuration, no mismatches.
- **Independence:** Independent progress snapshots and validator recomputation expose overlap adequacy; observer is not production MEM resolver.
- **Execution environment:** Linux x86_64 O0/O2; arm64 Mach-O lowering only; applicable native Darwin capture absent.
- **Negative controls:** 54 rejected authority/admission cases per configuration; historical v1 and incomplete-v2 captures retained; audit did not rerun all official mutation controls.
- **Observation completeness:** Both raw files contain250 records; only 96 atomicity traces were independently recomputed beyond digest checking.
- **Provenance:** Bundle SHA256 matches; all 153 artifact digests match; source snapshots match21/21 current baseline files.
- **Applicability to pinned baseline:** Experiment source applicable; production-target execution still blocked.
- **Retained evidence:** [docs/research/shared-scalar-memory/evidence/summary-v2.json](../../shared-scalar-memory/evidence/summary-v2.json) [docs/research/shared-scalar-memory/evidence/linux-v2-llvm23.1.5.tar.gz](../../shared-scalar-memory/evidence/linux-v2-llvm23.1.5.tar.gz)
- **Limit and justified conclusion:** Finite aligned same-width scalar observations do not prove x64 mixed-width/unaligned ordering, shared stack metadata or production lifetime integration.
- **Recommended next action:** Obtain one complete native capture for the existing profile, then separately qualify mixed populations/helper interoperability.

### MEM-I07

**Storage retention is not authority to access a guest mapping after mutation or reuse.**

- **Authority:** MEM ownership/mutation; IO.2a memory authority
- **Qualification representation / mechanism:** Current synchronous managed invocation excludes concurrent mapping changes; future scoped identity-bound access is proposed.
- **Concrete observation:** Source returns native scalar pointer after releasing mutex; lifetime relies on single-chain managed exclusion, not a generalized lease.
- **Independence:** CONC/IO lifecycle models distinguish stored owner references from operational authority; no production concurrent implementation.
- **Execution environment:** Logical models and current source inspection; no native concurrent revocation qualification.
- **Negative controls:** IO reused-VA/handle, stale operation and publication-cause controls are present in historical model validation.
- **Observation completeness:** 20 bounded IO lifecycle schedules; not exhaustive native scheduler traces.
- **Provenance:** IO historical replay passed12 receipts and 566 rejection controls with 35 positives.
- **Applicability to pinned baseline:** Research integrity established; production access remains limited to its synchronous scope.
- **Retained evidence:** [docs/research/guest-io-qualification/captures.json](../../guest-io-qualification/captures.json) [docs/research/guest-io-reconciliation/readiness-and-handoffs.md](../../guest-io-reconciliation/readiness-and-handoffs.md)
- **Limit and justified conclusion:** Making pages atomic or keeping shared_ptr storage alive cannot discharge revocation/permission obligations.
- **Recommended next action:** Admit a concrete retained or concurrent consumer only after original-binding and retirement gates are implemented.

### EXEC-I01

**Every activation return preserves its scenario-specific pending or terminal outcome, not merely eventual final failure.**

- **Authority:** EXEC.2b.2 strengthened return contract
- **Qualification representation / mechanism:** [tests/integration/execution_observation.py](../../../../tests/integration/execution_observation.py) [compiler/src/lift/execution_checks.cpp](../../../../compiler/src/lift/execution_checks.cpp)
- **Concrete observation:** Retained historical Release report contains 36 records/196 occurrences/18 raw-instrumented pairs and a delayed-C-fault negative control.
- **Independence:** Observer removal/IR equivalence and paired uninstrumented executions limit interference; independent Windows/Wine comparison remains missing.
- **Execution environment:** Historical native Release and sanitizer observations; no fresh integrated v3 run claimed.
- **Negative controls:** Changing C successful/pending while moving fault exposure to B passed v2, is rejected by v3 at C.
- **Observation completeness:** Historical inventory explicit; baseline applicability failure prevents claiming the audit revalidated all 196 occurrences.
- **Provenance:** Source archive and native ZIP digests are pinned before historical comparator loading; audit reached applicability refusal.
- **Applicability to pinned baseline:** Correctly rejected as inapplicable by current replay; historical acceptance remains historical.
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification/exec2b2-native-replay.json](../../managed-fault-retirement-qualification/exec2b2-native-replay.json) [docs/research/managed-fault-retirement-qualification/exec2b2-delayed-terminal-reproduction.json](../../managed-fault-retirement-qualification/exec2b2-delayed-terminal-reproduction.json)
- **Limit and justified conclusion:** At pinned baseline, documented replay exits1 before semantic replay because tests/fixtures/generate.py changed.
- **Recommended next action:** Perform reviewed source/output applicability discharge or fresh integrated capture; preserve the old receipt unchanged.

### EXEC-I02

**Terminal execution publishes once, suppresses further guest work and retires invocation/resource authority before completion.**

- **Authority:** Runtime ownership; EXEC.2b; RTP termination responsibilities
- **Qualification representation / mechanism:** [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp) [runtime/src/core/registration.cpp](../../../../runtime/src/core/registration.cpp) [runtime/src/compat/crt/termination.cpp](../../../../runtime/src/compat/crt/termination.cpp)
- **Concrete observation:** Current managed path runs outside lifecycle mutex while RUNNING pins occurrence; stack/invocation leave and descriptor reset occur before terminal state publication.
- **Independence:** Historical private traces plus pipe/output observations; final status alone would be insufficient.
- **Execution environment:** Historical native observations, not full current integrated acceptance.
- **Negative controls:** Duplicate leave/run, foreign token, callback-after-terminal and authority-retirement checks are registered.
- **Observation completeness:** Observed scenarios distinguish root leave, retained occurrence bytes and occurrence destruction.
- **Provenance:** Historical producer/head/tested merge and six required CTest receipts recorded separately.
- **Applicability to pinned baseline:** Fresh native/reference requirements remain open.
- **Retained evidence:** [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md)
- **Limit and justified conclusion:** Asynchronous operations, nonlocal unwinding and cleanup-error primary-outcome retention are not qualified.
- **Recommended next action:** Retain single owner and qualify cleanup/error policy before adding asynchronous owners.

### EXEC-I03

**Guest result representation and Windows process exit status are distinct contracts.**

- **Authority:** runtime/include/forge/process.h:48; Darwin startup exitStatus
- **Qualification representation / mechanism:** [compiler/src/lift/execution_context.cpp](../../../../compiler/src/lift/execution_context.cpp) [runtime/src/core/process.cpp](../../../../runtime/src/core/process.cpp) [runtime/src/platform/darwin/startup.cpp](../../../../runtime/src/platform/darwin/startup.cpp)
- **Concrete observation:** RETURNED carries64-bit RAX; EXIT_PROCESS requires32-bit range; Darwin reduces either to low 8 bits.
- **Independence:** Source trace across emitter, runtime result validator and startup independently confirms declared behavior.
- **Execution environment:** Static source inspection only; PR79 native Windows entry-lifecycle evidence remains out of baseline.
- **Negative controls:** No new audit execution; existing executable-return fixture and explicit API contract inspected.
- **Observation completeness:** Complete source path for the specific width question; no general Windows loader lifecycle claim.
- **Provenance:** Pinned baseline source, no imported provisional result used as authority.
- **Applicability to pinned baseline:** Current deliberate behavior established; semantic interpretation requires a profile decision.
- **Retained evidence:** [runtime/include/forge/process.h](../../../../runtime/include/forge/process.h) [tests/fixtures/executable-return.s](../../../../tests/fixtures/executable-return.s)
- **Limit and justified conclusion:** The same artifact ABI serves selected non-PE roots; full RAX is not automatically an erroneous Windows status.
- **Recommended next action:** Define PE-entry completion semantics separately from embedded selected-root results and qualify width/order via CI.4c.

### OS-I01

**One native service catalogue defines binding, guest ABI, pointer extent, error policy and control-flow shape.**

- **Authority:** docs/runtime-architecture.md: from PE import to native call
- **Qualification representation / mechanism:** [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h) [compiler/src/lift/executable.cpp](../../../../compiler/src/lift/executable.cpp) [runtime/src/managed_process.cpp](../../../../runtime/src/managed_process.cpp)
- **Concrete observation:** 43 function bindings and 4 legacy CRT data cells; eager unsupported imports reject publication.
- **Independence:** Catalogue is intentionally shared authority, not an independent semantic oracle; Windows references must test actual service effects.
- **Execution environment:** Source/structural qualification in this audit; native ABI tests are inventoried elsewhere.
- **Negative controls:** Unsupported argument categories, missing imports and wrong target requirements reject.
- **Observation completeness:** All declared service entries inspected; semantic execution not exhaustive.
- **Provenance:** Pinned production header and emitter/managed binding sources.
- **Applicability to pinned baseline:** Source current; no all-services native qualification asserted.
- **Retained evidence:** [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md) [tests/integration/test_service_abi.py](../../../../tests/integration/test_service_abi.py)
- **Limit and justified conclusion:** No general provider resolver or external ABI bridge follows from this catalogue.
- **Recommended next action:** Keep one binding authority while adding real guest-provider targets; use independent observations for expanded effects.

### OS-I02

**Resource binding identity, resource storage and native capability ownership remain distinct through duplication and last-handle cleanup.**

- **Authority:** IO.2a acquisition/retirement and resource invariant ledger
- **Qualification representation / mechanism:** General resource mechanism is a research lifecycle model; production standard handles have concrete native owners.
- **Concrete observation:** Resource historical validator passes11 receipts plus one preflight rejection, preserving three failed captures; native required profiles pass.
- **Independence:** Native Windows/Darwin standalone specimens and independent logical ownership model; none links Forge.
- **Execution environment:** Recorded native reference/mechanism hosts plus Linux model; no translated general HANDLE implementation.
- **Negative controls:** 47 unique negative-control IDs and 31 semantic negatives reported; 4 characterization positives and 8 self-check record groups.
- **Observation completeness:** All registered resource receipts checked after fetching exact missing producer history; lifecycle separate ledger not replayed here.
- **Provenance:** Historical producer/command/host/receipt metadata validated; exact source objects restored without changing branch.
- **Applicability to pinned baseline:** Historical integrity passed; current production file/socket support remains absent.
- **Retained evidence:** [docs/research/guest-resource-qualification/captures.json](../../guest-resource-qualification/captures.json)
- **Limit and justified conclusion:** Offline receipts do not independently authenticate remote execution or rehash expired GitHub artifact ZIPs.
- **Recommended next action:** Implement first typed file owner with last-binding/native-use settlement and qualify end to end.

### OS-I03

**Deferred I/O publication targets the originally admitted binding and retains actual causal schedule events.**

- **Authority:** IO.1b.1 and IO.2a memory/retained-operation contracts
- **Qualification representation / mechanism:** Versioned lifecycle model with independent action replay and native standalone I/O specimens.
- **Concrete observation:** Historical --require-profiles --require-model-traces --self-check passes12 receipts: 11 captures passed and one semantic failure remains failed.
- **Independence:** Model causal validator is separate from state producer; 566 corruption-control instances reseal digests and 35 valid variations remain accepted.
- **Execution environment:** Windows reference, Darwin mechanism profiles and Linux lifecycle models are separately identified.
- **Negative controls:** Changed native failure, wrong raw facts, missing/duplicate schedules, retargeted output, stale identity and unknown historical producer contracts reject.
- **Observation completeness:** All 12 registered receipts checked; final trace model covers20 declared schedules, not every possible native interleaving.
- **Provenance:** Exact local producer restored from committed bundle; source/command/timeouts/host and failed-record contracts verified.
- **Applicability to pinned baseline:** Historical integrity passed; production original-binding implementation remains a prerequisite.
- **Retained evidence:** [docs/research/guest-io-qualification/captures.json](../../guest-io-qualification/captures.json) [docs/research/guest-io-qualification/validation.md](../../guest-io-qualification/validation.md)
- **Limit and justified conclusion:** Validating a model/host mechanism cannot discharge a production pointer-lifetime or cancellation implementation.
- **Recommended next action:** Use scoped synchronous operations first; add a retained object only with a real async consumer.

### OS-I04

**File namespace/share/deletion and socket readiness/error semantics belong to guest policy, not host API names.**

- **Authority:** IO.2a filesystem/networking and FS.1/NET.1 research
- **Qualification representation / mechanism:** Standalone NTFS/APFS and Windows/Darwin socket specimens plus sequential models; no production file/socket APIs.
- **Concrete observation:** Selected filesystem receipts show duplicated cursor state, Windows sharing before truncation and distinct delete dispositions; networking ledger retains failures and profile-specific passes.
- **Independence:** Native reference behavior and host mechanism behavior compared as separate roles; native kernel itself is not instrumented by fixture sanitizers.
- **Execution environment:** Windows Server2022 NTFS; Darwin ARM64 named APFS profiles; named socket hosts.
- **Negative controls:** Historical validators include coordinated semantic mutation controls; this audit did not run FS/NET full validators.
- **Observation completeness:** Representative selected receipt inspection; package inventories retained for traceability.
- **Provenance:** Receipts include producer, host, commands, binary/raw hashes and outcomes; full chains not deep-revalidated here.
- **Applicability to pinned baseline:** Historical source applicability not independently discharged in this sample.
- **Retained evidence:** [docs/research/guest-filesystem-qualification/evidence/windows-1462b80/receipt.json](../../guest-filesystem-qualification/evidence/windows-1462b80/receipt.json) [docs/research/guest-filesystem-qualification/evidence/darwin-default-5cddc7f/receipt.json](../../guest-filesystem-qualification/evidence/darwin-default-5cddc7f/receipt.json) [docs/research/guest-networking-qualification/captures.json](../../guest-networking-qualification/captures.json)
- **Limit and justified conclusion:** Selected raw receipt inspection supports the bounded policy examples only; not a complete current-source replay.
- **Recommended next action:** Accept one filesystem/network profile and qualify actual translated consumer instead of expanding abstract scenarios indefinitely.

### OS-I05

**Runtime reuse preserves effects, allocation ownership, state domains and callback behavior, not just result bits.**

- **Authority:** RTP.3 provider execution/state and selective sourcing contracts
- **Qualification representation / mechanism:** Current Forge services plus research musl/MinGW specimens; no general provider composition.
- **Concrete observation:** Retained strcmp magnitude mismatch, fmax FP-flag difference and MinGW/UCRT onexit reentry differences constrain reuse.
- **Independence:** Independent Windows/Wine reference and isolated native/guest specimens; result-only equivalence is explicitly rejected.
- **Execution environment:** Named Windows/Wine/Darwin capture revisions, many historically scoped.
- **Negative controls:** Boundary inputs, allocation failure, callback reentry and original/adapted variants in retained research.
- **Observation completeness:** Bounded specimens and explicitly excluded effects; not all upstream functions.
- **Provenance:** Darwin capture records exact JSON digests and notes native binaries were not committed.
- **Applicability to pinned baseline:** Historical findings constrain architecture; current integrated provider support absent.
- **Retained evidence:** [docs/research/runtime-leaf-qualification.md](../../runtime-leaf-qualification.md) [docs/research/runtime-stateful-qualification/reference-comparison.json](../../runtime-stateful-qualification/reference-comparison.json) [docs/research/runtime-stateful-qualification/darwin-capture.json](../../runtime-stateful-qualification/darwin-capture.json)
- **Limit and justified conclusion:** Only selected JSON summaries/receipts inspected here; no full RTP replay and no large-runtime closure established.
- **Recommended next action:** Use the smallest coherent state/ownership unit; implement provider-pair before large library integration.

### ARCH-I01

**Guest CPU/platform/ABI, native target and build host are distinct composition inputs.**

- **Authority:** [docs/guest-architecture.md](../../../guest-architecture.md) [docs/host-architecture.md](../../../host-architecture.md)
- **Qualification representation / mechanism:** [compiler/src/target/configuration.cpp](../../../../compiler/src/target/configuration.cpp) [compiler/targets/darwin-arm64.json](../../../../compiler/targets/darwin-arm64.json)
- **Concrete observation:** ARCH/HOST scenario and current-walkthrough inventories expose width/target boundaries; production target is still Darwin ARM64 only.
- **Independence:** Structural composition and negative configuration checks are separate from generated guest semantics; no second native host demonstrated.
- **Execution environment:** Current source inspection and historically scoped structural probes.
- **Negative controls:** Unsupported machine/target/ABI combinations and invalid descriptor/configuration checks are present; not rerun in this audit.
- **Observation completeness:** Current composition consumers inspected; no exhaustive Cartesian product of guests/hosts.
- **Provenance:** Exact production target configuration and canonical decisions are pinned.
- **Applicability to pinned baseline:** Current architectural boundary; future-target qualification absent by design.
- **Retained evidence:** [docs/research/guest-composition-current-walkthroughs.md](../../guest-composition-current-walkthroughs.md) [docs/research/guest-composition-decisions.md](../../guest-composition-decisions.md) [docs/research/host-portability/qualification.md](../../host-portability/qualification.md)
- **Limit and justified conclusion:** Architecture extensibility is not an obligation to implement another guest or native host now.
- **Recommended next action:** Preserve explicit composition and add another implementation only for an authorized current consumer.

### BUILD-I01

**Compilation decomposition preserves global semantic closure and shared guest state.**

- **Authority:** [docs/research/compilation-unit-architecture.md](../../compilation-unit-architecture.md) [docs/research/compilation-unit-contracts.md](../../compilation-unit-contracts.md)
- **Qualification representation / mechanism:** Proposed owned summaries/artifact ABI/support ownership; production still emits one module.
- **Concrete observation:** Source inspection confirms whole-group context and analysis dependencies. Linux hand-written mechanism tests are documented; native BUILD.1-V attempt was queued without runner.
- **Independence:** Hand-written mechanism probes do not exercise translated guest semantics or independently establish recovery closure.
- **Execution environment:** Historical Linux mechanism evidence; native target probe blocked in retained record.
- **Negative controls:** Proposed stale dependency, wrong ABI, duplicate shared support and omitted-edge controls; no production unit implementation to qualify.
- **Observation completeness:** Bounded mechanism inventory only; no native translated cross-unit corpus.
- **Provenance:** Research proposal and retained attempt identities; no native result manufactured.
- **Applicability to pinned baseline:** Proposal remains unimplemented at baseline.
- **Retained evidence:** [docs/research/compilation-units/validation.md](../../compilation-units/validation.md) [docs/research/compilation-units/evidence/build1v/README.md](../../compilation-units/evidence/build1v/README.md) [compiler/src/lift/lift.cpp#L1148](../../../../compiler/src/lift/lift.cpp#L1148)
- **Limit and justified conclusion:** A split IR/C file or successful native link is not semantic equivalence.
- **Recommended next action:** Qualify one-unit versus two-unit translation with shared state, tails, callbacks and faults before optimization/cache expansion.

### BUILD-I02

**Backend inputs own all data they need after LLVM context and module release.**

- **Authority:** [docs/program-architecture.md#compiler-interfaces-and-publication](../../../program-architecture.md#compiler-interfaces-and-publication) [docs/research/compilation-backend-lifetimes.md](../../compilation-backend-lifetimes.md)
- **Qualification representation / mechanism:** [cli/src/commands/lift_execution.cpp](../../../../cli/src/commands/lift_execution.cpp) [compiler/src/output/executable.h](../../../../compiler/src/output/executable.h) [compiler/src/output/executable.cpp](../../../../compiler/src/output/executable.cpp)
- **Concrete observation:** All60 retained Linux paired cells replayed successfully;28 existing replay-validator tests passed. Current source transfers serialized owned inputs before resetting LLVM owners.
- **Independence:** Retained object/IR bytes are independently compared; phase counters and unretained tools have declared limits.
- **Execution environment:** Historical Linux cross-Mach-O object capture; no native execution in this replay.
- **Negative controls:** Replay-validator tests reject changed source, receipts, counts, objects and incomplete identity; applicable existing tests passed.
- **Observation completeness:** All60 registered cells/30 pairs replayed; retained IR comparisons cover five inputs, not every possible program.
- **Provenance:** Archive SHA256 ffba3050167ce44dcd515f30ceae25438c6d98796cec9dec9fcd9d249b3d5c6c; documented measured-source bundle restored.
- **Applicability to pinned baseline:** Historical producer22702b8 integrity passed; current ownership source inspected separately.
- **Retained evidence:** [docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz](../../compilation-backend-lifetimes/linux-object-22702b8.tar.xz) [docs/research/compilation-backend-lifetimes/replay.py](../../compilation-backend-lifetimes/replay.py) [docs/research/compilation-backend-lifetimes/test_replay.py](../../compilation-backend-lifetimes/test_replay.py)
- **Limit and justified conclusion:** Some counters/tool declarations cannot be reconstructed from unretained binaries. Owner destruction is not allocator page return or native guest qualification.
- **Recommended next action:** Preserve ownership boundary; measure actual live frontend/backend memory on the selected consumer.

### BUILD-I03

**Compilation success, execution success, timeout and inapplicability remain separate results.**

- **Authority:** [docs/research/compilation-backend-lifetimes/followup-validation.md](../../compilation-backend-lifetimes/followup-validation.md) [docs/research/compilation-scalability/evidence-validation.md](../../compilation-scalability/evidence-validation.md)
- **Qualification representation / mechanism:** Capture completion and comparison reports keep per-cell compilation/execution applicability.
- **Concrete observation:** Raw native follow-up:40 compilation passes;24 finite execution passes;8 deep guest-stack failures;8 compilation-only not-run cells;16/20 full pairs passed; overall failed.
- **Independence:** Audit recounted raw results rather than relying on prose; expected arithmetic alone cannot overcome the checked stack failure.
- **Execution environment:** Retained native Darwin ARM64 producerff12dd3; no new execution.
- **Negative controls:** Matching failure and unrun execution cannot be counted as equivalence; existing validators document these controls, not rerun here.
- **Observation completeness:** All paired result/comparison/completion JSON records inspected; every raw profiler sample was not revalidated.
- **Provenance:** Archive SHA256 f7a2b8923e5c7bd7f99b336bf87c8f6c2954912aededdf0ca1c0bb80424f4287; producer explicit.
- **Applicability to pinned baseline:** Historical evidence establishes a measured limitation; no baseline-wide semantic pass.
- **Retained evidence:** [docs/research/compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip](../../compilation-backend-lifetimes/followup-validation/native-ff12dd3-attempt1.zip) [docs/research/compilation-backend-lifetimes/followup-validation/native_capture.py](../../compilation-backend-lifetimes/followup-validation/native_capture.py) [docs/research/compilation-backend-lifetimes/followup-validation/test_native_capture.py](../../compilation-backend-lifetimes/followup-validation/test_native_capture.py)
- **Limit and justified conclusion:** Twenty identical compiled object pairs are not twenty qualified execution pairs.
- **Recommended next action:** Keep failed outcomes; qualify stack/profile changes with an actual executable workload.

### BUILD-I04

**Scalability conclusions match measured shapes, environments and sampling uncertainty.**

- **Authority:** [docs/research/compilation-scalability.md](../../compilation-scalability.md) [docs/research/compilation-resource-model.md](../../compilation-resource-model.md)
- **Qualification representation / mechanism:** Bounded generator/capture/ledger distinguishes phase work, native process lifetime and sampled RSS.
- **Concrete observation:** 188 historical BUILD.0 trials include158 successful compilations,20 timeouts,10 admission failures; largest connected synthetic case99995 instructions.
- **Independence:** Input shapes and capture contract are retained; audit inspected summary/ledger/report rather than replaying188 captures.
- **Execution environment:** Historical native target compiler measurements; no commercial workload or new scaling experiment.
- **Negative controls:** Profiler calibration, missing child accounting and process-retirement controls are documented. Current process-supervision fixes are separate from old captures.
- **Observation completeness:** Complete reported trial inventory; representative summary inspection, not exhaustive raw-sample verification.
- **Provenance:** Measured producer2eeb9ebf71a980068490abc70602b061ef30b84e is distinct from current source.
- **Applicability to pinned baseline:** Historical frontier only; cannot promise current costs or large-game capacity.
- **Retained evidence:** [docs/research/compilation-scalability/native-2eeb9eb-evidence.zip](../../compilation-scalability/native-2eeb9eb-evidence.zip) [docs/research/compilation-scalability/execution-ledger.json](../../compilation-scalability/execution-ledger.json) [docs/research/compilation-validation-reliability.md](../../compilation-validation-reliability.md)
- **Limit and justified conclusion:** Non-atomic aggregate RSS may double-count shared pages or miss peaks; input bytes/instructions/graph shape are different axes.
- **Recommended next action:** Attribute frontend revisits and measure one real application before choosing a budget/partition/cache algorithm.

### HOST-I01

**Actual runtime-facing native types, calls and descriptor bindings obey the selected native ABI.**

- **Authority:** [docs/host-architecture.md#target-sensitive-llvm-and-native-abi](../../../host-architecture.md#target-sensitive-llvm-and-native-abi)
- **Qualification representation / mechanism:** [compiler/src/output/darwin.cpp](../../../../compiler/src/output/darwin.cpp) [compiler/targets/darwin-arm64.json](../../../../compiler/targets/darwin-arm64.json)
- **Concrete observation:** Current source validates actual typed C-witness layouts, attribute/call shapes and accessor-bound descriptor fields, including optimized forms.
- **Independence:** Native compiler ABI witness supplies an independently produced physical layout; structural agreement is not guest semantic proof.
- **Execution environment:** Current source plus historical HOST1/HOST1a Linux/native reports; audit did not execute ABI tests.
- **Negative controls:** Decoy/wrong accessor, function signature/attribute/layout and post-optimization mismatches are documented tests.
- **Observation completeness:** Target-sensitive binding inventory inspected; full archive/test inventory not replayed.
- **Provenance:** Historical HOST1 native run48132348039 records66/67 sanitizer checks, with build_config failure; later correction has different source identity.
- **Applicability to pinned baseline:** Current validation implemented; old native pass subsets do not certify later corrections.
- **Retained evidence:** [docs/research/host-portability/host1-validation.md](../../host-portability/host1-validation.md) [docs/research/host-portability/host1a-validation.md](../../host-portability/host1a-validation.md)
- **Limit and justified conclusion:** A triple or symbol-name match alone would be inadequate; current stronger checks still need applicable native execution.
- **Recommended next action:** Retain exact binding checks and close native qualification of changed consumers through existing CI.

### HOST-I02

**Published native output uses checked compatible objects/archives and does not overwrite its source input.**

- **Authority:** [docs/host-architecture.md](../../../host-architecture.md) [docs/program-architecture.md#compiler-interfaces-and-publication](../../../program-architecture.md#compiler-interfaces-and-publication)
- **Qualification representation / mechanism:** [compiler/src/output/executable.cpp](../../../../compiler/src/output/executable.cpp) [compiler/src/output/darwin.cpp](../../../../compiler/src/output/darwin.cpp)
- **Concrete observation:** Private staging snapshots runtime/startup inputs, checks actual Mach-O/archive members and target/deployment provenance, then checked final publication.
- **Independence:** Byte/object metadata checks independent of a filename; no fresh native load or adversarial filesystem experiment here.
- **Execution environment:** Source-level current inspection; historical host tests.
- **Negative controls:** Wrong platform/deployment/object/archive identity and input/output alias controls are present.
- **Observation completeness:** Selected publication paths inspected, not every operating-system failure path.
- **Provenance:** Runtime archive member source/header/options identities and tool properties carried into validation.
- **Applicability to pinned baseline:** Current source checked; application deployment/code-signing and reproducible persistent cache not implemented.
- **Retained evidence:** [docs/research/host-portability/host1a-validation.md](../../host-portability/host1a-validation.md) [compiler/src/output/executable.cpp](../../../../compiler/src/output/executable.cpp)
- **Limit and justified conclusion:** Artifact publication identity is not a semantic partial-recompile key or a general crash-durable transaction guarantee.
- **Recommended next action:** Keep staging/provenance checks; define application packaging only when a selected consumer requires it.

### PATCH-I01

**A transformed artifact binds original bytes, derived bytes, plan, provenance and affected semantic dependencies.**

- **Authority:** [docs/binary-transformation.md](../../../binary-transformation.md) [docs/research/binary-modification-contracts.md](../../binary-modification-contracts.md)
- **Qualification representation / mechanism:** PATCH1/1a bounded research model and history replay, no production transformation stage.
- **Concrete observation:** Correction report covers equal bytes with different plans/provenance and bounded-work controls; baseline G10 correction prevents reusing old admission-hole conclusions.
- **Independence:** Independent model/replay and diagnostic controls are recorded; audit inspected source/reports, not full raw replay.
- **Execution environment:** Linux model/history evidence; no native unchanged/changed guest demonstration.
- **Negative controls:** Wrong original/derived identity, plan mismatch, same bytes/different provenance, exhausted work and changed history.
- **Observation completeness:** Bounded data/whole-MOV model, not arbitrary modification, insertion or executable mutation.
- **Provenance:** Retained exact model/source/history identities; not every chain independently replayed here.
- **Applicability to pinned baseline:** Proposed bounded contract; adoption wording needs reconciliation and model evidence does not implement PATCH2.
- **Retained evidence:** [docs/research/binary-modification/patch1/validation-patch1a.md](../../binary-modification/patch1/validation-patch1a.md) [docs/research/binary-modification/patch1/README.md](../../binary-modification/patch1/README.md)
- **Limit and justified conclusion:** No production semantic-equivalence or partial-recompile qualification.
- **Recommended next action:** Implement only a selected precompile transformation consumer; preserve full provenance and executable stability.

### COMP-I01

**Comparative claims and reusable components retain source, license, platform and observation scope.**

- **Authority:** [docs/research/daisy-comparative-investigation.md](../../daisy-comparative-investigation.md) [docs/research/pcrecomp-comparative-investigation.md](../../pcrecomp-comparative-investigation.md) [docs/research/runtime-component-sourcing-research.md](../../runtime-component-sourcing-research.md)
- **Qualification representation / mechanism:** Pinned source comparisons, component sourcing and independently described experiment limits.
- **Concrete observation:** Daisy source-only comparison and pcrecomp bounded/corrected observation claims remain separate from Forge production; provider leaf effects expose result-only false equivalence.
- **Independence:** Source inspiration is not an independent execution oracle; no external application run was reproduced by this audit.
- **Execution environment:** Historical source/reference investigations; new primary provider documentation checks only.
- **Negative controls:** Existing reports reject broad certification and document incorrect/missing observation effects; no new comparative campaign.
- **Observation completeness:** Representative named mechanisms and dependencies, not every external implementation path.
- **Provenance:** Exact comparative revisions are recorded in baseline/application reports; mutable provider docs dated9December2026.
- **Applicability to pinned baseline:** Architectural constraints remain useful; no imported production capability.
- **Retained evidence:** [docs/research/runtime-leaf-qualification/strcmp-findings.md](../../runtime-leaf-qualification/strcmp-findings.md) [docs/research/runtime-leaf-qualification/fp-findings.md](../../runtime-leaf-qualification/fp-findings.md) [docs/research/pcrecomp/translation-and-certification.md](../../pcrecomp/translation-and-certification.md)
- **Limit and justified conclusion:** License/source availability and supported upstream platform do not prove a native Forge adapter is suitable.
- **Recommended next action:** Choose an application/provider boundary, then qualify ownership/ABI/effects and redistribution requirements.

### CI-I01

**Required stages and failed/incomplete producers cannot silently yield a qualified merged capability.**

- **Authority:** [docs/testing.md#hosted-macos-runners](../../../testing.md#hosted-macos-runners) AGENTS.md#coverage-obligations [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml)
- **Qualification representation / mechanism:** Existing stage receipts and regression-gate require actual native/reference owner observations and preserve failed reports.
- **Concrete observation:** Baseline push run 48412475259 remained in progress. At 17:27:41 EST its three macOS job summaries were successful while the Windows executable reference was still running; current artifacts were not replayed. Source inspection shows three ordinary macOS allocations and no docs-only/draft skip guard.
- **Independence:** GitHub status is an execution-management observation, not a semantic oracle or retained evidence replacement.
- **Execution environment:** Read-only workflow/status inspection; no dedicated dispatch/rerun.
- **Negative controls:** Missing/incomplete stage and wrong producer/configuration checks exist in existing runners/evaluators; no gate bypass was introduced.
- **Observation completeness:** Current workflow and selected job summaries inspected; no audit claim that every merged PR gate passed.
- **Provenance:** Exact workflow at pinned commit and separately identified run; PR79 inspected at its own revision.
- **Applicability to pinned baseline:** Ordinary current CI may later supply evidence; an in-progress run cannot close this dated audit snapshot.
- **Retained evidence:** [docs/research/reference-process-reliability.md](../../reference-process-reliability.md) [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml)
- **Limit and justified conclusion:** Runner contention is a blocker; a merged research report or cross-object generation is not native execution.
- **Recommended next action:** Coordinate audit publication with maintainer and use existing native gates to close selected production obligations.

## Cross-track gaps that remain outside present qualification

No retained evidence inspected here closes ordinary multi-module Windows execution, dynamic loading/unloading, general SEH/unwind, complete CPU feature/FP/vector state, guest threads with a coherent shared-memory policy, general VM commitment/guard growth, or ordinary file/socket/GUI/audio services. Some have detailed proposed contracts; some have meaningful standalone native or model observations. Their absence is primarily an implementation or architectural integration gap, not proof that their research validators are wrong.

No named real application or long-running game profile was qualified by this audit. Long-duration correctness requires explicit scenario/checkpoint/effect and resource observations in addition to local instruction, ownership and native artifact checks. Fresh current-source native evidence should first close the selected bounded production profile; expansion should be driven by a chosen application.

The audit did not discover a new demonstrated false-pass defect in the sampled corrected qualification machinery. It did find concrete scope/applicability gaps, operational coupling and unimplemented consumers. Uninspected evidence paths remain unknown. The findings therefore distinguish required future validation from claims of an already reproduced correctness failure.
