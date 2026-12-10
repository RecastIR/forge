# Investigation coverage, validation and limits

**Investigated source:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`, December 9, 2026. All conclusions concern that revision unless explicitly identified as provisional PR #79 research. This document records what was inspected and what the inspection cannot establish. It does not award qualification or replace the owning ledgers.

## Track coverage

Each row combines normative/proposed contract inspection with actual production consumers or the absence of the proposed consumer. Source lists and provenance are expanded in [baseline](baseline.md). Finding IDs identify material integration issues; an empty defect list is not a claim of exhaustive correctness.

| Track | Contract and actual consumer traced | Integration coverage and disposition |
| --- | --- | --- |
| ARCH | Guest machine/platform/ABI decisions; target configuration/resolution; image admission and decoder construction. | Native-only selection versus guest admission, freeze points, widths, provider composition, future x86 and host scenarios. F002; future behavior explicitly deferred. |
| HOST | Native target request, target-C ABI probe and binding checks, per-member archive records, owned archive snapshots, product/startup and native memory/output mechanisms. | Shared C ABI authority, guest/native separation, BUILD link compatibility, IO mechanism ownership. Completion integrity participates in F004; no second host admitted. |
| MEM | AddressSpace allocation/backing/view/page-state/transaction owners; guest resolver/copies, reserve/release, executable source admission and image planning. | CPU events, EXEC lifetime, CONC aliases, IO operands, PATCH stability. F003/F004 future obligations; latest G10 source and outstanding evidence distinguished. |
| EXEC | Managed register/run/close state transitions, core root entry/leave and shared result, generated call/return guards, callback and fault qualification. | Normal/terminal paths, stack retirement, initializer termination, future quiescence/resumption/retained work. F004; corrected replay is not fresh integrated qualification. |
| CONC | Managed admission restriction, direct versus mediated consumers, shared-scalar experiment and broader concurrency protocols. | Population membership, overlapping widths, byte-storage lifetime, reentry/revocation cycles and shared resource domains. F003; conditional native experiment remains BLOCKED in retained status. |
| CPU | Qualification ownership/claims plus representative integer, operand, memory, register/context, call/return and REP/effect lowering. | Definedness versus native optimization, fault phase, width/guest features, sequence claims and independent reference provenance. No exhaustive instruction-by-instruction re-audit. |
| REC | Function/group/graph ownership, discovery/leaf overlap rejection, target/caller facts, proof revocation and current emitter consumers; shared-block pilot. | Shared-tail identity, blocks versus function projections, unresolved targets, closure before BUILD and PATCH invalidation. F001; no new production sharing support. |
| BUILD | Current frontend/module handoff to NativeCompilation/PublicationIdentity; proposed summaries/units/manifests/cache; historical resource experiments. | All-track semantic/configuration dependencies, shared support, cross-unit ABI, source protection, global resource terms and conservative reuse. F001/F006/F008; unit extraction and cache absent. |
| RTP | Accepted direction and proposed provider/occurrence/domain mechanisms; current service catalogue, Win32/CRT state and callbacks; leaf/stateful/provider-pair studies. | Domain cardinality, initialization/finish, state/error sharing, source identity and naming. F005/F009/F010 and F004/F006; no provider registry or multi-image production path. |
| IO | Proposed IO.2a reconciliation, resource and operation studies; production captured standard handles, synchronous output and CRT finishing. | Grants versus storage, provisional duplication, cutoff/settlement/publication, memory A/B and provider finishing. All new G02–G17 gates open; two bounded history checks incomplete. |
| FS | File identity/sharing/namespace/cursor/partial-effect contracts and standalone native/model validation; current absence of ordinary file APIs. | First-call path and failure, pending/live share conflicts, shared cursor duplication and late guest copyback fault. Cheap historical replay completed; all 24 source-applicability results changed. |
| NET | Winsock/socket/attempt identities, readiness and error policies, closure and native evidence validator. | IO resource/grant and EXEC lifetime handoffs; bounded sync/nonblocking first profiles; no production sockets. F007 concerns result/applicability interface, not false acceptance. |
| PATCH | Original/derived/plan/receipt identity, finite transformation transaction, staging/output limits and model; normal PE owner and current G10 consumers. | No mutation of borrowed/live executable state; normal re-admission; conservative BUILD invalidation and equal-bytes/different-plan provenance. Production derived-input seam absent. |
| CI | Ordinary workflow triggers and independent stages, claim evaluator, associations/observation transitions, shared historical-revision helper and owner validators. | Source/producer/reference applicability, missing history versus contradiction, cross-track classification and maintenance cost. F007/F008; no workflow requirement or registry changed. |
| COMP | Pinned Daisy and pcrecomp reports, retained observations and limitations, Rosetta and earlier lifting/coverage research. | CPU feature consistency, external-tool orchestration, workload/rights boundaries and large-application feasibility. No new upstream experiment or competitor capability assertion. |

### Additional architectural subsystems

| Subsystem | Boundary inspected | Explicit limit |
| --- | --- | --- |
| PE loader/metadata | Immutable parsed source, relocations, entry/import inspection, executable loader gates and dependencies. | Parsing a TLS/unwind/DLL fact does not admit executing it. No complete Windows loader implemented or simulated by this audit. |
| TLS and guest thread state | Primary managed thread identity, dynamic TLS/service and compatibility state placement. | No guest-visible managed thread-creation/scheduling support, static TLS lifecycle or foreign-thread guest callback qualification; lower-level core thread-record APIs exist. |
| Exception and nonlocal control | Exception-scope analysis, terminal propagation, EXEC state/continuation distinction. | No structured exception/unwind/resume or arbitrary native-stack abandonment proof. |
| Guest stack and native frames | Owned bytes/marks, root access lifetime, RSP/effect changes, future guard policy and host recursion. | No new guard-growth or deep-recursion execution; larger guest reservation would not bound host stack use. |
| Service ABI and memory effects | Shared native signatures, guest-address/callback values, provider state and memory borrowing. | No host-native ABI or pointer-width passthrough into the guest. Not every individual service implementation was exhaustively reviewed. |
| Diagnostics/inspection/CLI | Readiness projections, source/address provenance, typed stage inputs and current output handoff. | Diagnostic identifiers do not become mutable memory, execution or cache authority. No user-interface testing. |
| Output publication | Physical source identity, owned staging and link inputs, previous-output preservation and atomic replacement. | No crash-durable multi-file transaction or protection from every hostile concurrent filesystem actor is claimed. |
| Native provisioning/products | Root CMake/component ownership, target profile, runtime archives and deployment configuration. | No fresh toolchain install, archive build, linker run or target probe. |
| Rights and ecosystem | Existing licensing/sourcing/preservation distinctions and application integration scope. | No legal opinion, distribution rights approval or new third-party source/license audit. |

## Requirement coverage map

| INT.1a obligation | Deliverable and coverage |
| --- | --- |
| Pinned independent investigation and source authority | [baseline](baseline.md): exact revision, state vocabulary, all tracks, accepted/rejected/deferred alternatives, historical provenance and separate #79 revision. No INT.1b material consulted. |
| Significant authorities and ten lifecycle dimensions | [authority matrix](authority-matrix.md): 36 concepts, two keyed tables covering owner/representation/admission/consumers/mutation and lifetime/synchronization/invalidation/failure/retirement. |
| Systematic cross-track reconciliation | [interaction matrix](interaction-matrix.md): producer/consumer and lifecycle/qualification contracts, including all eight requested intersections and BUILD/CI closure. Nonapplicability is explicit. |
| Eighteen concrete end-to-end walkthroughs | [scenarios](scenario-walkthroughs.md): all 18 requested cases, current stop point, proposed path where needed, identities/authority, failures and evidence limits. |
| Dependency kinds and cycles | [dependency analysis](dependency-analysis.md): 35 classified edges, two scoped graphs, five cycle analyses and overly broad prerequisite challenges. Not a roadmap. |
| Quality, alternatives and practical feasibility | [architecture challenges](architecture-challenges.md): existing rationale/evidence, credible alternatives, costs/lost guarantees/migration and large-application limits. |
| Stable findings and required fields | [findings](findings.md) and [machine-readable register](findings.json): ten source-bound findings with severity, confidence, current/future applicability, alternatives, owner, resolution, dependencies and empirical questions. |
| Explicit uncertainties and resource compliance | This document and PR description: actual check outcomes, omitted empirical work, no new native qualification and no dedicated hosted execution. |

## Bounded checks actually performed

Commands below run from the repository root. The revision argument is the audit baseline, not the register's original implementation-baseline field. Scratch output files are investigator intermediates and are not introduced as canonical evidence.

### Instruction qualification structure

```sh
python3 -B tests/differential/qualification.py \
  --structural-only \
  --base-ref 9f292d082051d93e8e5ef4d34335fce8ecc363fc \
  --format json
```

**Result: exit 0.** Structural/association validation completed. The source counts were independently checked: 26 claims (6 instruction, 12 observation, 8 sequence), 139 obligations, 207 retained observation contracts, 18 distinct active association references, and 2,493,249 combined bytes in the association and baseline registries. Historical evidence is deliberately not validated in structural-only mode; emitted missing/unqualified cells are not a new measurement of runtime behavior. This check neither newly qualifies nor newly disqualifies instruction implementations.

### Resource-history applicability

```sh
python3 -B docs/research/guest-resource-qualification/validate.py \
  applicability \
  --revision 9f292d082051d93e8e5ef4d34335fce8ecc363fc
```

**Result: exit 2, incomplete.** Recorded producer `7c31b61fe1841988121960b59ad195b116302c8e` is absent from the local history. The validator explicitly refuses to substitute current files. This is unavailable history, not a demonstrated contradictory capture or failed resource behavior. No history restoration or new capture was attempted.

### IO-history applicability

```sh
python3 -B docs/research/guest-io-qualification/validate.py \
  applicability \
  --revision 9f292d082051d93e8e5ef4d34335fce8ecc363fc \
  --require-profiles --require-model-traces
```

**Result: exit 2, incomplete.** Archived producer `24d45a344e4a854b9370bf47aac42720afa3ce8e` is absent from the local history. The package documents restoration from committed bundles; this audit did not perform it. The exit occurred before a complete applicability report. No successful current IO replay is claimed.

### Filesystem historical integrity and applicability

```sh
python3 -B docs/research/guest-filesystem-qualification/validate.py \
  applicability \
  --evidence docs/research/guest-filesystem-qualification/evidence \
  --target 9f292d082051d93e8e5ef4d34335fce8ecc363fc \
  --require-native --require-model-v2
```

**Result: exit 0.** The validator checked 24 historical records: 20 recorded passes and 4 recorded failures, with no required historical native-profile gap and with model-v2 present. **All 24 applicability results are `changed` at the audit baseline.** The four failures remain accurately represented; exit 0 means the historical inventory/validation requirements succeeded, not that every historical run passed or that the current source has native qualification. Changed paths include the shared evidence helper and owner capture/validation code.

### Report and source consistency

**Result: passed.** The final package has the exact ten required filenames; valid findings JSON; ten contiguous unique IDs and valid finding dependencies; matching severity totals and required fields; and all 52 recorded source anchors matching their exact baseline lines across 36 source files. The bounded checker resolved 770 local links, including 420 line/heading anchors, and checked 46 Markdown tables. It verified 36 authority concepts in both lifecycle views, 32 interactions in both contract/lifecycle views, 18 scenario headings and 35 dependency edges. No out-of-scope file change was found. Markdown titles/IDs agree with the register, and `git diff --cached --check` passed on the publication diff. These checks validate the report, not Forge's runtime behavior.

Three within-INT.1a investigators independently traced the memory/execution, recovery/build and resource/IO slices. A separate slice reviewer checked all ten draft findings against source, including counterexamples and current/future applicability. Corrections preserved BUILD's existing conservative reuse rule, assigned future content identity to the PE input owner, removed a false prerequisite between independent findings, and fixed exact source anchors. No INT.1b emerging conclusions were used.

## Resource use and publication policy

- Dedicated workflow dispatches: **0**.
- Hosted workflow reruns requested: **0**.
- Broad native builds, guest executions, target probes and qualification campaigns: **0**.
- Local checks: source/history inspection and the bounded structural/applicability/document checks above.
- Ordinary PR CI: the documentation publication commit carries **`[skip ci]`** to avoid consuming the constrained runner pool. Repository workflow definitions and required checks remain unchanged; skipped checks are not passing qualification.

The inspected ordinary workflow is triggered by pull requests to `main` and pushes to `main`; research workflows have other named branch filters or manual dispatch. No `pull_request_target` or `workflow_run` trigger was present in the inspected workflow inventory. The PR remains draft and unmerged. Post-publication run inspection is an operational check, not additional architecture evidence.

## Outstanding empirical questions

These are proposals for owner review, not automatically authorized campaigns or a replacement task schedule. The register carries each finding's narrower question.

| Question | Smallest useful future observation | What it would not establish |
| --- | --- | --- |
| Does a selected shared-access representation cover arbitrary guest byte storage and all aliases? | After the population/lifetime contract is chosen, controlled mixed-width overlapping access, aliased views, runtime copies and revocation under the exact backend/toolchain; independent architectural observations and bounded schedules. | A homogeneous scalar pass alone does not prove the general case or whole-process concurrency. |
| Can cleanup failure preserve the primary guest result and characterize environment integrity? | Safe deterministic failure controls at selected retirement/finish boundaries, retained ownership/effect traces and next-admission checks. | Deliberately corrupting internal metadata is not evidence of a safely admitted failure path. |
| How expensive are source closure and global proof convergence at application scale? | Attribute input/decode/graph/convergence/summary/support/backend/link phases separately on reproducible cohorts; retain process peak, phase overlap, failures and growth conditions. | Partition size, frontend destruction markers or a few scalar fixtures do not bound total RSS/time or establish asymptotic complexity. |
| Is a proposed cross-unit ABI equivalent on real translated calls and terminal effects? | A bounded admitted translated graph containing cross-unit calls, recursion/tail transfers, callbacks and terminal propagation, compared to the same semantic snapshot's one-unit path and independent reference where applicable. | Handwritten LLVM mechanics do not supply guest semantic equivalence. |
| Does narrowing evidence dependency scope preserve detection of relevant observer changes? | Compare representative semantic, build-profile, shared-observer and unrelated edits under current versus proposed reviewed scopes; keep historical producers and contracts. | Smaller registry files or faster hashing alone do not justify weaker provenance. |
| Does an immutable transformed result preserve admitted behavior under its selected semantics? | Production owned-buffer integration, original/modified fixtures with actual result/plan/receipt matching, ordinary admission and applicable native/reference execution. | A valid transformation receipt does not qualify the resulting guest. |
| Can larger guest stacks support deeper translated recursion or guard retry safely? | Selected PUSH/LEAVE/REP phase cases plus native recursion limits, retaining fault attribution and already-completed effects. | Guest reserve size and terminal result snapshots do not prove resumption or host-stack safety. |
| Which complete application paths determine practical feasibility? | Owner-selected real application cohorts, explicit loader/provider/API/input requirements, long-running externally observable scenarios and reproducible completion/failure reports. | Comparator claims or synthetic instruction counts do not establish commercial-game support. |

## Omissions and confidence boundaries

This audit is repository-wide by responsibility and integration surface, not an exhaustive proof of all source paths. It does not inspect every instruction encoding, every arithmetic lowering branch, every ABI field mutation, every historical receipt, every PR discussion or every operating-system edge case. It follows representative production paths and the specific contracts implicated by each finding. High confidence in a missing or contradictory contract is not high confidence that an unimplemented feature necessarily fails.

No upstream ISA/LLVM/platform specification was independently revalidated beyond the repository's pinned source/evidence research. The audit therefore challenges composition and documented consumer obligations without declaring new host-language or LLVM undefined behavior. No fresh Windows/macOS execution, sanitizer instrumentation, race detection, failure injection, performance measurement, native archive introspection or large-application run was performed. Existing sanitizer observations apply only to their recorded components and executed paths.

The #79 inspection covered the report/status/contracts at `ff5277f1cc469f559b7f219d5ae7ead22390a442`, not its whole tooling diff or a successful experiment. Its NATIVE-PENDING/WINE-PENDING conclusions remain provisional and outside the shared baseline. Later branch/main changes are not silently incorporated. Missing IO producer history and changed FS applicability remain visible, even though they do not prevent a source-based architecture audit.

The findings are not fixes, implementation authorization, architecture acceptance, a comprehensive support matrix or a new authoritative roadmap. INT.2 must reconcile the independent audits and obtain the appropriate owner decisions; empirical gaps remain with their existing owners. The current one-chain profile appears coherent at the inspected ownership and terminal boundaries, while large multi-image/game feasibility remains unestablished.
