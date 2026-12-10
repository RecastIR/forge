# INT.1a findings

All evidence is pinned to `9f292d082051d93e8e5ef4d34335fce8ecc363fc`. Each source reference also records that revision in [findings.json](findings.json). This is an analytical register for INT.2; it adopts no architecture and changes no production mechanism.

**Result:** 0 Critical, 2 High, 6 Medium and 2 Low findings. No current production semantic defect was demonstrated. High severity is reserved here for foundational future integration risks; it is not a claim that a refused profile is currently unsafe.

| ID | Severity | Classification | Finding |
| --- | --- | --- | --- |
| [INT-A-F001](#int-a-f001) | High | architectural contract gap | Shared source instructions and native definition identity are not reconciled |
| [INT-A-F002](#int-a-f002) | Medium | demonstrated provenance gap | Image-validated guest selection is disconnected from recovery |
| [INT-A-F003](#int-a-f003) | High | architectural risk | The shared-scalar candidate has no enforceable all-alias population transition |
| [INT-A-F004](#int-a-f004) | Medium | architectural contract gap | Execution outcome and retirement integrity lack a unified completion contract |
| [INT-A-F005](#int-a-f005) | Medium | demonstrated contract inconsistency | Provider cardinality conflicts between runtime occurrence and state domain |
| [INT-A-F006](#int-a-f006) | Medium | architectural underspecification | Guest-visible executable naming is not an explicit artifact dependency |
| [INT-A-F007](#int-a-f007) | Medium | demonstrated interface inconsistency | Research evidence owners expose incompatible missing-history and applicability interfaces |
| [INT-A-F008](#int-a-f008) | Medium | maintainability and scalability risk | Whole-file observation scopes create cross-track review and requalification coupling |
| [INT-A-F009](#int-a-f009) | Low | documentation contract inconsistency | Provider-loop wording reverses the named pending execution state |
| [INT-A-F010](#int-a-f010) | Low | documentation status inconsistency | RTP labels a content digest as implemented although the PE snapshot has no digest identity |

## Reading the register

Confidence concerns the cited observation or missing contract, not certainty that a future implementation will fail. A counterexample to an unqualified extension is not an executed defect. Prior awareness distinguishes existing owner gates from newly identified inconsistencies. Dependencies are resolution relationships, not a replacement implementation roadmap. Only the basename reuse finding has Medium confidence because the existing broad initialization-input requirement may already be intended to include it.

## INT-A-F001

### Shared source instructions and native definition identity are not reconciled

**Severity:** High · **Confidence:** High · **Class:** architectural contract gap.

**Tracks:** REC, BUILD, PATCH, ARCH.

**Applicability:** Future integration of block-oriented recovery with compilation units and partial reuse. The present function-owned monolithic pipeline remains coherent; initial units could preserve exclusive-body admission independently.

**Prior awareness:** Known open: REC section 4.3 and ARCH3-D11 already identify the disagreement. This audit independently traced both contracts and the current consumer.

**Exact baseline evidence**

- [`docs/research/block-oriented-code-recovery.md` — `### 4.3 BUILD identity reconciliation`](../../../../docs/research/block-oriented-code-recovery.md?plain=1#L197) — Explicit unresolved amendment.
- [`docs/research/block-oriented-code-recovery.md` — `| Instruction interpretation |`](../../../../docs/research/block-oriented-code-recovery.md?plain=1#L150) — Image/context instruction and shared views.
- [`docs/research/compilation-unit-contracts.md` — `| Instruction |`](../../../../docs/research/compilation-unit-contracts.md?plain=1#L101) — Body-qualified instruction proposal.
- [`docs/research/compilation-unit-contracts.md` — `| Membership |`](../../../../docs/research/compilation-unit-contracts.md?plain=1#L157) — Unique unit ownership of complete bodies.
- [`compiler/src/lift/recovery.h` — `class RecoveredFunctionGroup`](../../../../compiler/src/lift/recovery.h?plain=1#L228) — Current group owner.
- [`compiler/src/lift/lift.cpp` — `emitGroup(`](../../../../compiler/src/lift/lift.cpp?plain=1#L1148) — Current native definition construction.

**Conflicting or missing contract**

- REC makes instruction identity independent of function membership; a discovered entry may split a block without changing the source instruction version.
- BUILD still includes body identity in Instruction and makes Region body-relative. It also correctly requires one owner of each native definition.
- The proposed amendment has not been adopted into BUILD. Source sharing and context-specialized native realization need different identities.

**Concrete scenario.** Two admitted roots A and B share tail T. Discovery of B adds incoming-state knowledge without changing T bytes. A body-qualified source key duplicates or renames T; deduplicating native code solely by an image/RVA key instead merges potentially different incoming-state proofs. A naive implementation using those identities as complete cache keys could reuse a proof with the wrong root/caller set, violating BUILD's separate snapshot and dependency requirements.

**Consequences**

- Ambiguous summary, invalidation and coverage ownership when shared-source recovery and partitioned emission compose.
- Either redundant analysis or unsound source/native deduplication if the ambiguity is resolved implicitly in separate implementations. No such cache exists in production today.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Separate shared source interpretation from context-qualified realization | One source instruction version with graph/body membership and proof-context revisions; each emitted definition still has one BUILD owner. | Amend the existing REC/BUILD contracts together, then migrate their bounded models before production consumers use the shared graph. | None; native sharing remains conditional on identical required semantics. |
| Retain exclusive body ownership and explicitly reject sharing | Smaller implementation, but rejects a real recovery category the REC investigation is intended to admit. | Record the deliberate admission restriction and its application cost. | Coverage and recovery flexibility, not silent correctness loss. |

**Proposed owner:** REC and BUILD jointly; ARCH records the relationship and PATCH supplies content changes.

**Required resolution**

- Adopt one source/graph/proof/realization mapping before BUILD summaries, units or reuse consume the REC shared graph; independently scoped units can preserve current exclusive-body admission.
- Specify split, new-root, conflicting-decode and changed-caller invalidation without treating unchanged bytes as unchanged knowledge.
- Require one native definition owner and explicit cross-unit declarations for every qualified realization.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** Use the existing shared-tail/split/conflicting-entry fixtures to compare source IDs, proof revisions and native owners before and after a new root. No new campaign is needed to choose the identity contract.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F002

### Image-validated guest selection is disconnected from recovery

**Severity:** Medium · **Confidence:** High · **Class:** demonstrated provenance gap.

**Tracks:** ARCH, HOST, CPU, REC, BUILD.

**Applicability:** Current internal API/provenance weakness; future interpretation extensions. No current target disagreement or miscompilation is established.

**Prior awareness:** Known open: ARCH.4 explicitly specifies this seam, while ARCH3 decisions remain pending. HOST.1 is now present at this audit baseline.

**Exact baseline evidence**

- [`compiler/src/target/configuration.h` — `const GuestInterpretation &guest()`](../../../../compiler/src/target/configuration.h?plain=1#L73) — Native result exposes a default guest tuple.
- [`compiler/src/target/configuration.cpp` — `ResolvedTarget resolveNativeTarget`](../../../../compiler/src/target/configuration.cpp?plain=1#L201) — Native-only construction performs no image admission.
- [`compiler/src/target/configuration.cpp` — `ResolvedTarget resolveTarget`](../../../../compiler/src/target/configuration.cpp?plain=1#L205) — Combined route validates and copies request.
- [`compiler/src/lift/recovery.cpp` — `const Triple guestTriple`](../../../../compiler/src/lift/recovery.cpp?plain=1#L1494) — Decoder independently chooses fixed x64 interpretation.
- [`docs/guest-architecture.md` — `### Selected representation and ownership`](../../../../docs/guest-architecture.md?plain=1#L623) — Proposed owner-correct remedy.

**Conflicting or missing contract**

- Native-only resolution returns the same type with a publicly readable default GuestInterpretation despite having inspected no image.
- Recovery constructs its decoder from independent constants rather than the validated selection.
- Accepted ARCH.2 requires coherent selected interpretation; the concrete ARCH.4 handoff is specified but not implemented.

**Concrete scenario.** A caller obtains resolveNativeTarget().guest() and sees a normal Windows x64 tuple without any ParsedImage validation. Recovery separately chooses x64 today, so the values happen to agree; a later mode or feature extension can change one path without changing the other.

**Consequences**

- The type does not distinguish requested/default facts from image-admitted facts.
- A future extension could consume a plausible but unvalidated selection or let recovery and admission diverge.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Implement the bounded ARCH.4 admitted view through the existing tuple | A small factory-restricted guest value and explicit absence in native-only results; no second selector or profile registry. | Reuse HOST request types, pass an owned immutable selection to recovery, preserve detached backend lifetimes. | None. |
| Keep compiled-in specialization while refusing additional interpretation consumers | Safe current fallback; the provenance debt remains explicit. | Do not expose the default as admission and do not add a second guest configuration authority. | Extension readiness until the handoff is implemented. |

**Proposed owner:** ARCH/compiler admission, with HOST retaining native configuration and REC consuming the admitted value.

**Required resolution**

- Accept the applicable ARCH3/ARCH.4 decision scope.
- Bind every recovery construction path to the same image-admitted selection.
- Keep guest-only recovery independent of native TargetMachine lifetime and preserve all current entry modes.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** Future bounded tests should reject raw/default/native-only values as admitted recovery inputs and prove lifetime independence. This audit performed source tracing only.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F003

### The shared-scalar candidate has no enforceable all-alias population transition

**Severity:** High · **Confidence:** High · **Class:** architectural risk.

**Tracks:** MEM, CPU, CONC, EXEC, IO, RTP, HOST.

**Applicability:** Future same-process guest concurrency or retained native access. The current managed single-chain profile is excluded.

**Prior awareness:** Known conditional gate: CONC.2a explicitly leaves arbitrary byte storage and all-alias admission open; native scalar qualification is separately blocked.

**Exact baseline evidence**

- [`docs/research/shared-scalar-memory/semantics.md` — `An admitted direct population`](../../../../docs/research/shared-scalar-memory/semantics.md?plain=1#L98) — Homogeneous width/alignment/lifetime conditions.
- [`docs/research/shared-scalar-memory/semantics.md` — `Even successful typed-object experiments`](../../../../docs/research/shared-scalar-memory/semantics.md?plain=1#L159) — Arbitrary guest byte-storage lifetime remains unresolved.
- [`docs/research/shared-scalar-memory/README.md` — `Native macOS ARM64 qualification remains`](../../../../docs/research/shared-scalar-memory/README.md?plain=1#L15) — Conditional experiment and missing native capture.
- [`compiler/src/lift/memory.cpp` — `Memory::load`](../../../../compiler/src/lift/memory.cpp?plain=1#L169) — Current ordinary generated access.
- [`runtime/src/core/guest_memory.cpp` — `accessGuest(`](../../../../runtime/src/core/guest_memory.cpp?plain=1#L157) — Checked native-copy consumer.
- [`docs/guest-memory-architecture.md` — `### Requirements for future concurrent execution`](../../../../docs/guest-memory-architecture.md?plain=1#L829) — Canonical future access/retirement requirements.

**Conflicting or missing contract**

- The direct candidate requires same-width exact-range conflicts, truthful alignment, stable object lifetime and participation by every alias and consumer.
- Production includes byte storage, ordinary scalar IR, checked copies and independent runtime consumers. A backing ID does not by itself prove that external physical bytes do not alias.
- No production admission or transition protocol establishes these population conditions for arbitrary guest binaries.

**Concrete scenario.** One future thread stores a qword, another writes its upper byte through an alias, and a native service copies a buffer over that location. Selecting atomic operations independently by instruction width, or locking only the service, does not establish the common access discipline required by the candidate.

**Consequences**

- Replacing ordinary loads with atomics and removing the managed-thread gate would not establish guest concurrency correctness.
- A homogeneous scalar result cannot qualify mixed-width overlap, native copies, byte-object lifetime or concurrent revocation. This is not a claim that all mixed-width LLVM atomics are universally undefined.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Coordinated byte/event fallback with proved direct populations | Simpler complete participation argument; potentially higher runtime cost until proved fast paths are added. | Keep one MEM backing and route every conflicting generated/runtime/native consumer through the chosen discipline. | No guest guarantee should be lost; performance may decline. |
| Pinned compiler extension plus all-alias transition protocol | May retain more direct accesses; adds exact compiler, storage-lifetime and transition qualification obligations. | Specify admission, population changes, drain and fallback before broad sharing. | Portability beyond the qualified compiler/profile. |
| Restrictive whole-population admission | Small supported profile; may refuse ordinary programs mixing sizes or copies. | Prove restrictions across all consumers and diagnose refusals explicitly. | Application coverage, with no silent semantic weakening. |

**Proposed owner:** CONC access discipline with MEM authority, CPU events, EXEC quiescence and participating IO/RTP/HOST owners.

**Required resolution**

- Choose a complete fallback and population membership/transition contract.
- State storage-object lifetime and external-alias obligations independently of logical backing identity.
- Preserve current single-chain admission until both the contract and applicable native evidence exist.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** A future bounded matrix must cover byte/dword/qword overlaps, aliases, runtime copies, alignment and population transitions under controlled schedules and optimized native code. A native CONC.2a scalar run alone cannot close the finding.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F004

### Execution outcome and retirement integrity lack a unified completion contract

**Severity:** Medium · **Confidence:** High · **Class:** architectural contract gap.

**Tracks:** EXEC, MEM, IO, RTP, HOST, CONC.

**Applicability:** Current diagnostic limitation; prerequisite for retained operations, resumption, selective abandonment or carrier reuse after failed cleanup.

**Prior awareness:** Explicitly known in EXEC.2b Cleanup errors and host integrity; independently traced through current public result and IO terminal phases.

**Exact baseline evidence**

- [`docs/research/managed-fault-retirement-qualification.md` — `## Cleanup errors and host integrity`](../../../../docs/research/managed-fault-retirement-qualification.md?plain=1#L214) — Four independent completion facts remain unresolved.
- [`runtime/src/core/process.cpp` — `runtimeFailure(leave)`](../../../../runtime/src/core/process.cpp?plain=1#L477) — Root leave may replace prior result.
- [`runtime/src/managed_process.cpp` — `active->windows.streams->finish`](../../../../runtime/src/managed_process.cpp?plain=1#L395) — Native finish failure replaces returned/exited result.
- [`runtime/include/forge/process.h` — `typedef struct forge_rt_process_result`](../../../../runtime/include/forge/process.h?plain=1#L54) — Single public result representation.
- [`docs/guest-io-architecture.md` — `### Terminal sequence`](../../../../docs/guest-io-architecture.md?plain=1#L918) — Internal seal, settlement and public completion are distinct.

**Conflicting or missing contract**

- The internal terminal result stops guest execution; native settlement and public completion follow later.
- The current result channel can replace the guest outcome with a root-leave or finishing failure, but cannot retain primary outcome, secondary retirement outcome, remaining integrity and readmission eligibility together.
- IO retained-work lifetimes cannot be inferred from a single final result kind.

**Concrete scenario.** A guest returns or requests exit, then native finishing fails. Reporting only the runtime failure loses the original guest outcome; reporting only the guest result would conceal a retirement problem. In a future retained operation, unresolved ownership must also forbid release/readmission independently of either result.

**Consequences**

- Diagnostics and future lifetime decisions can become conflated across EXEC, provider finishing and IO settlement.
- No safe current root-leave failure was reproduced. Fault paths skip stream finishing, so this is not evidence that normal finish overwrites a guest fault or violates the internal execution seal.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Versioned owned completion envelope | Represents all four facts explicitly but needs compatible ABI evolution. | EXEC remains the sole outcome owner; resource owners contribute settlement facts. | None if old ABI meanings are preserved. |
| Preserved primary result plus owned retirement diagnostic query | Smaller ABI surface; query lifetime and failure/readmission semantics must be explicit. | Retain diagnostics past terminal publication without granting execution authority. | None; a query must not hide incomplete ownership. |

**Proposed owner:** EXEC and HOST, with MEM/IO/RTP providing settlement and integrity facts.

**Required resolution**

- Choose the representation and rule for unsafe or unknown retirement.
- Do not extend forge_rt_process_result in place or create another terminal authority.
- Specify which carrier/environment can be reused and which must be quarantined or rejected.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** Design deterministic safe finish/retirement failure controls that preserve the original outcome, report incomplete ownership, forbid late guest writes and reject unsafe subsequent admission. Internal metadata corruption is not a supported guest failure fixture.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F005

### Provider cardinality conflicts between runtime occurrence and state domain

**Severity:** Medium · **Confidence:** High · **Class:** demonstrated contract inconsistency.

**Tracks:** RTP, ARCH, BUILD, IO.

**Applicability:** Proposed provider selection and composed runtimes. Current fixed Forge services do not encounter a selection conflict.

**Prior awareness:** New cross-section inconsistency identified by this audit; both statements remain proposals within RTP.3.

**Exact baseline evidence**

- [`docs/runtime-provider-architecture.md` — `A runtime occurrence is served by one provider implementation.`](../../../../docs/runtime-provider-architecture.md?plain=1#L183) — Occurrence-wide cardinality.
- [`docs/runtime-provider-architecture.md` — `| **Runtime occurrence** | It is the scope`](../../../../docs/runtime-provider-architecture.md?plain=1#L280) — Domain-level selection granularity.
- [`docs/runtime-provider-architecture.md` — `The rule constrains each domain, not each runtime occurrence.`](../../../../docs/runtime-provider-architecture.md?plain=1#L291) — Explicit permission for multiple providers in an occurrence.
- [`docs/runtime-provider-architecture.md` — `| A4 |`](../../../../docs/runtime-provider-architecture.md?plain=1#L52) — Accepted smallest coherent semantic/ownership boundary.

**Conflicting or missing contract**

- Identity relationships require one provider implementation per runtime occurrence.
- Component selection explicitly allows independently provided components in one occurrence when semantic/state closures are disjoint.
- The plan cannot enforce both cardinalities without a stated interpretation.

**Concrete scenario.** One CRT occurrence keeps allocator, errno, streams and termination with provider A, while an independently qualified stateless strcmp comes from provider B. The domain-level rule admits it; the occurrence-wide relationship rejects it. Splitting the occurrence to satisfy the latter would wrongly alter sharing.

**Consequences**

- Conflicting selection behavior and unnecessary provider duplication or rejection at the first mixed composition.
- An implementer may accidentally make configuration selection determine guest state sharing.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Make provider assignment per coherent state/effect domain | Matches A4 and the detailed selection rule; requires a precise domain closure for the selected component. | Amend the relationship sentence and diagrams, preserving original occurrence sharing. | None; cross-domain transfer still needs an explicit qualified contract. |
| Require one implementation for every occurrence | Simpler resolution but forbids the documented independent stateless substitution. | Explicitly revise component-selection examples and justify the stricter scope. | Composable component reuse; not memory safety. |

**Proposed owner:** RTP, with ARCH and BUILD consuming the settled plan relationship.

**Required resolution**

- Select one cardinality and update the same existing provider contract in an owner change.
- Include a mixed stateless/stateful example and a negative shared-domain override example.

**Finding dependencies:** None; the owner dependencies above still apply.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F006

### Guest-visible executable naming is not an explicit artifact dependency

**Severity:** Medium · **Confidence:** Medium · **Class:** architectural underspecification.

**Tracks:** BUILD, RTP, PATCH, HOST.

**Applicability:** Future persistent artifact/support reuse; current compilation has no cache and produces the selected name normally.

**Prior awareness:** New cross-track source-to-identity handoff identified here. Broad process-initialization requirements may accommodate it, but no explicit naming dependency is specified.

**Exact baseline evidence**

- [`compiler/src/lift/image_memory.cpp` — `group.image().module().path.filename().string()`](../../../../compiler/src/lift/image_memory.cpp?plain=1#L1341) — Basename emitted into named artifact.
- [`runtime/src/compat/win32/process_parameters.cpp` — `std::optional<std::string> executableIdentity`](../../../../runtime/src/compat/win32/process_parameters.cpp?plain=1#L15) — Fallback name enters guest process inputs.
- [`runtime/src/compat/win32/process_parameters.cpp` — `ProcessParameters::buildCommandLine`](../../../../runtime/src/compat/win32/process_parameters.cpp?plain=1#L126) — Command line and argv identity consumer.
- [`docs/research/compilation-unit-contracts.md` — `| Immutable image content |`](../../../../docs/research/compilation-unit-contracts.md?plain=1#L68) — Content identity intentionally excludes path/display name.
- [`docs/host-architecture.md` — `native pointers and wall-clock timestamps are provenance`](../../../../docs/host-architecture.md?plain=1#L533) — Broad statement treating paths as provenance.

**Conflicting or missing contract**

- Physical source location is correctly excluded from reusable content identity.
- The current compiler derives a guest-visible executable name from that location and emits it in shared support.
- The default runtime identity affects command line, argv[0] and startup title unless startup.executablePath overrides it. The identity proposals do not explicitly classify this projection as semantic configuration.

**Concrete scenario.** Byte-identical inputs named a.exe and b.exe share a content digest. A cache that treats all path information as provenance can reuse a.exe support for b.exe, yielding the wrong default C:\a.exe guest identity. This is a counterexample to an incomplete future key, not an observed cache defect.

**Consequences**

- Potential incorrect support reuse or nondeterministic guest startup observations.
- Conflating physical path and guest naming would instead cause unnecessary recompilation when an input merely moves.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Explicit selected guest executable identity in support/startup configuration | Keeps byte content path-independent while binding the actual observable name only where consumed. | Document the current fallback, key the support product by the selected value, and preserve caller overrides. | None. |
| Supply the identity entirely at runtime | May maximize compiled-code reuse, but changes default packaging/startup responsibilities. | Version or preserve named-artifact behavior and define the startup input source. | Existing implicit naming behavior unless intentionally preserved. |

**Proposed owner:** BUILD support-product identity with Win32/RTP process-input ownership; PATCH retains separate content provenance.

**Required resolution**

- Classify source-path-derived guest naming as semantic configuration, separate from physical publication identity.
- Document how explicit startup overrides affect reuse and which product owns the default.
- Add the dependency to the existing BUILD contract before caching support artifacts.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** Later compile identical bytes under two basenames and with/without explicit executablePath; compare support identity and defined guest command-line/argv/title observations. Static dataflow establishes the present dependency.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F007

### Research evidence owners expose incompatible missing-history and applicability interfaces

**Severity:** Medium · **Confidence:** High · **Class:** demonstrated interface inconsistency.

**Tracks:** CI, IO, FS, NET, RTP.

**Applicability:** Current research validation and future cross-track qualification aggregation. No false native success or unsafe guest execution is demonstrated.

**Prior awareness:** New integration classification mismatch; existing IO reconciliation already records the operational need to restore retained history.

**Exact baseline evidence**

- [`docs/research/evidence-revisions.md` — `**Incomplete (exit 2):**`](../../../../docs/research/evidence-revisions.md?plain=1#L51) — Shared missing-history convention.
- [`docs/research/evidence-revisions.md` — `## Applicability`](../../../../docs/research/evidence-revisions.md?plain=1#L70) — Separate target/source applicability contract.
- [`docs/research/guest-filesystem-qualification/validate.py` — `except (MissingEvidence, FileNotFoundError)`](../../../../docs/research/guest-filesystem-qualification/validate.py?plain=1#L1007) — FS preserves incomplete status.
- [`docs/research/guest-io-qualification/validate.py` — `except MissingEvidence as error`](../../../../docs/research/guest-io-qualification/validate.py?plain=1#L345) — IO preserves incomplete status.
- [`docs/research/guest-networking-qualification/tool/qualify.go` — `hosted synthetic merge object unavailable`](../../../../docs/research/guest-networking-qualification/tool/qualify.go?plain=1#L991) — NET wraps missing history as generic error.
- [`docs/research/guest-networking-qualification/tool/qualify.go` — `os.Exit(1)`](../../../../docs/research/guest-networking-qualification/tool/qualify.go?plain=1#L2140) — NET generic CLI failure exit.
- [`docs/research/guest-networking-qualification/tool/qualify.go` — `case "validate":`](../../../../docs/research/guest-networking-qualification/tool/qualify.go?plain=1#L2113) — NET ledger validation has no target applicability operation.

**Conflicting or missing contract**

- Shared history guidance separates contradictions (1), missing evidence/history (2) and applicability to a target revision.
- IO/FS implement that distinction; NET returns exit 1 for missing Git objects as well as contradictions and offers a different validation surface.
- An aggregate consumer cannot treat similarly named validation commands or exit codes as interchangeable qualification results.

**Concrete scenario.** A fresh checkout lacks an archived synthetic merge. IO/FS can classify that as incomplete; the NET command exits with the same code it uses for malformed or contradictory evidence. Treating every exit 1 as a semantic contradiction would corrupt the cross-track status report.

**Consequences**

- Misclassification, unnecessary incident investigation or track-specific branching in integration tooling.
- Historical validation success cannot be promoted to current applicability simply because another owner exposes a combined command. The inspected NET code still rejects bad provenance.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Compatible result adapter at each existing evidence owner | Small common status vocabulary while retaining track-specific semantic validators and languages. | Preserve old receipt/producer interpretation; distinguish CLI compatibility from historical evidence schema. | None. |
| Explicit track-specific interpretation in the integration consumer | Works initially but duplicates classification knowledge and must never infer applicability from an absent field. | Document the mapping and unavailable states; do not create another source-of-truth ledger. | Uniform tooling; no safety guarantees need be lost. |

**Proposed owner:** CI evidence-contract owner with IO/FS/NET validators.

**Required resolution**

- Specify historical integrity, source applicability, native-stage availability and qualification as separate result dimensions.
- Classify absent history as incomplete/unknown without rewriting preserved captures.
- Define an explicit applicability result or unsupported status for every aggregate consumer.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** Use a disposable shallow/missing-object history and then a restored retained revision; require incomplete to become inspectable history without changing the recorded execution outcome. No native rerun is needed.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F008

### Whole-file observation scopes create cross-track review and requalification coupling

**Severity:** Medium · **Confidence:** High · **Class:** maintainability and scalability risk.

**Tracks:** CI, CPU, BUILD, MEM, HOST.

**Applicability:** Current evidence maintenance and future growth. Conservative invalidation is safe; this finding does not assert a false pass or propose bypassing CPU-D9.

**Prior awareness:** Existing conservative-scope tradeoff, quantified at this exact integrated baseline; CPU.3f already improves computation but does not remove contract churn.

**Exact baseline evidence**

- [`docs/instruction-qualification.md` — `This is a conservative source scope`](../../../../docs/instruction-qualification.md?plain=1#L241) — Intentional whole-file observation scope.
- [`tests/differential/qualification-associations.json` — `ordinary.arithmetic.flag_add.memg10ci.v1`](../../../../tests/differential/qualification-associations.json?plain=1#L12542) — Current arithmetic contract binds broad build/observer files.
- [`tests/differential/qualification-baseline.json` — `"observation_changes"`](../../../../tests/differential/qualification-baseline.json?plain=1#L4163) — Retained successor transitions.
- [`docs/research/cpu3f-scalability/README.md` — `The principal suite cost was repeated catalog loading`](../../../../docs/research/cpu3f-scalability/README.md?plain=1#L71) — Already measured and reduced computation cost.
- [`docs/research/mem-g10-executable-coherence.md` — `all 26 form semantics`](../../../../docs/research/mem-g10-executable-coherence.md?plain=1#L602) — Cross-track preservation/transition work at G10 integration.

**Conflicting or missing contract**

- Relevant shared sources are bound as complete files to avoid unsound inferred dependency precision.
- An unrelated registration in a shared build file can require new observation contracts and fresh execution for otherwise unchanged cases.
- At this baseline there are 26 claims, 139 obligations, 207 retained observation contracts but only 18 active contracts; the two registry files total 2,493,249 bytes. These are exact structural counts, not evidence of semantic coverage.

**Concrete scenario.** Changing tests/CMakeLists.txt for an independent owner changes a file bound by current arithmetic observation contracts. Updating expectations or current digests alone is rightly insufficient, so successor records and maintainer review propagate beyond the semantic change. Concurrent tracks repeatedly pay that cost.

**Consequences**

- A wider review surface, merge conflicts and disproportionate scarce-runner demand as independent tracks grow.
- The audit does not measure reviewer time or claim superlinear current execution cost; CPU.3f already removed substantial redundant hashing.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Small owned observer/build source boundaries plus reviewed dependency closures | Can reduce unrelated invalidation, but a missed helper becomes a correctness risk. | Measure actual churn first; extract real ownership boundaries and append new reviewed contracts without editing historical records. | None if every semantic/build dependency is retained and negative controls prove it. |
| Retain broad scopes and improve operation-local processing and review views | Safest immediate scope; continuing review and native requalification costs remain. | Reuse CPU.3f operation-local snapshots and produce owner-local diffs, not another qualification authority. | None; efficiency remains limited. |

**Proposed owner:** CPU/CI observation owners, with BUILD consumers of shared build boundaries.

**Required resolution**

- Do not narrow source scopes merely to get green status.
- Quantify transition fan-out and maintainer/runner cost before deciding an extraction.
- Keep historical contract immutability, explicit reassessment and current execution requirements.

**Finding dependencies:** None; the owner dependencies above still apply.

**Further evidence:** Use repository history to count active-contract successors per semantic versus unrelated build change, then compare a bounded ownership extraction with deliberate helper mutations. No native benchmark or automatic dependency-inference project is authorized by this audit.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F009

### Provider-loop wording reverses the named pending execution state

**Severity:** Low · **Confidence:** High · **Class:** documentation contract inconsistency.

**Tracks:** RTP, EXEC.

**Applicability:** Current architecture documentation consumed by future native provider implementations; current dispatch loops are correct.

**Prior awareness:** New wording inconsistency identified against the current implementation.

**Exact baseline evidence**

- [`docs/runtime-provider-architecture.md` — `If a result is pending, **stop dispatching**`](../../../../docs/runtime-provider-architecture.md?plain=1#L571) — Ambiguous/inverted instruction.
- [`runtime/src/core/process.cpp` — `forge_rt_status checkPendingExecution`](../../../../runtime/src/core/process.cpp?plain=1#L434) — Pending means zero/no terminal result.
- [`runtime/src/compat/crt/initterm.cpp` — `if (execution->result.kind)`](../../../../runtime/src/compat/crt/initterm.cpp?plain=1#L47) — Actual loop stops on nonzero terminal kind.
- [`runtime/src/compat/crt/termination.cpp` — `if (instance->managedExecution->result.kind)`](../../../../runtime/src/compat/crt/termination.cpp?plain=1#L101) — Termination loop uses same rule.

**Conflicting or missing contract**

- The provider checklist says to stop if a result is pending.
- The named runtime pending state is zero/no terminal outcome; both referenced loops stop when the kind is nonzero.

**Concrete scenario.** A new provider implements the checklist literally using a zero result.kind after a normally returning callback and stops before later valid callbacks. Using the opposite branch could also obscure the required stop after a terminal callback.

**Consequences**

- Avoidable ambiguity at a correctness-critical callback boundary; no change to the actual loops is required.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Use the exact terminal predicate in the existing provider contract | Small documentation correction: continue while pending, stop once a terminal result exists. | Owner updates canonical RTP wording; this audit only records it. | None. |

**Proposed owner:** RTP documentation with EXEC terminology.

**Required resolution**

- Replace the ambiguous sentence with a direct terminal/nonzero-kind rule and retain the existing no-reentry-after-seal invariant.

**Finding dependencies:** None; the owner dependencies above still apply.

**Disposition:** Open for INT.2 reconciliation.

## INT-A-F010

### RTP labels a content digest as implemented although the PE snapshot has no digest identity

**Severity:** Low · **Confidence:** High · **Class:** documentation status inconsistency.

**Tracks:** RTP, BUILD, PATCH, REC.

**Applicability:** Current architecture provenance description and future content-addressed consumers. Existing snapshot ownership and publication protection are unaffected.

**Prior awareness:** New current-state inventory correction; the conceptual need for future content identity is valid.

**Exact baseline evidence**

- [`docs/runtime-provider-architecture.md` — `**Current:** the snapshot digest and captured physical file identity.`](../../../../docs/runtime-provider-architecture.md?plain=1#L153) — Overstated implemented representation.
- [`compiler/src/pe/input.h` — `class InputFile`](../../../../compiler/src/pe/input.h?plain=1#L13) — Descriptor/physical identity owner.
- [`compiler/src/pe/input.cpp` — `InputFile::read()`](../../../../compiler/src/pe/input.cpp?plain=1#L52) — Owned buffer snapshot acquisition.
- [`compiler/src/pe/image.h` — `class ParsedImage {`](../../../../compiler/src/pe/image.h?plain=1#L195) — Snapshot owner contains UniqueID, buffer, metadata; no digest member.
- [`docs/research/compilation-unit-contracts.md` — `| Immutable image content |`](../../../../docs/research/compilation-unit-contracts.md?plain=1#L68) — Future explicit content digest/length contract.

**Conflicting or missing contract**

- RTP marks snapshot digest as Current.
- InputFile and ParsedImage own an immutable byte snapshot and captured physical UniqueID, with no digest representation or digest computation in the inspected PE input path.
- Research hashes and future BUILD/PATCH content identity must not be treated as an existing compiler artifact key.

**Concrete scenario.** A future consumer reads the RTP inventory and assumes ParsedImage exposes a reusable content key, then substitutes its physical ID or invents a second local hash authority when the promised digest is absent.

**Consequences**

- Misleading implementation status and pressure to introduce duplicate identity machinery.
- No current publication alias-protection defect follows: physical identity serves a different valid purpose.

**Alternatives and migration**

| Alternative | Tradeoffs | Migration | Guarantees lost |
| --- | --- | --- | --- |
| Correct the Current row and defer digest materialization to its existing consumer | Keeps status truthful without introducing unused hashing. | Name owned snapshot plus physical identity today; the PE input owner supplies future content identity to BUILD/PATCH consumers. | None. |

**Proposed owner:** RTP source inventory and PE input/snapshot identity owner; BUILD/PATCH consume it for artifact/transformation identity.

**Required resolution**

- Correct the representation status; retain the distinction among bytes, digest, physical identity, guest name and live occurrence.

**Finding dependencies:** None; the owner dependencies above still apply.

**Disposition:** Open for INT.2 reconciliation.
