# Accepted decisions and implementation sequence

For current TOOL.R7 work use [Native qualification prerequisites](#native-qualification-prerequisites). Earlier delivery slots and priorities below record the original decisions.

## Alternatives and decision register

The current front doors are Make, CMake/CTest, focused commands, and Actions. A single new CLI would give common help and distribution, but would force unrelated Linux aggregation, Darwin process management and Windows references into the same binary build and version. Its size and cross-compilation cost would require measurement. Separate executables fit the existing five-command module and allow independent tests, lifecycle and platform dependencies. They require callers to select and build the right command. A hybrid front end could consolidate genuine shared configuration later; adding a second dispatcher now would duplicate Make and add bootstrap work. **Use focused binaries under one module, with existing developer entrypoints.** The shared-scalar binary is 5,359,378 bytes on the measured Darwin host. No size or latency claim is made for a hypothetical combined binary. [Module](../../../tools/go.mod) · [Developer front door](../../../Makefile) · [Measurements](validation.md)

On December 10, 2026, the maintainer accepted **TOOL-D01 through TOOL-D12** as written at reviewed commit `517505191a05c2816062f45b5a479eb4cefcf1ed`: “I explicitly approve TOOL-D01 through TOOL-D12 within their documented scopes, conditions and exclusions.” This acceptance applies to every row below. Its owner reviews, required evidence and cutover conditions apply when a change is implemented. [Maintainer acceptance recorded in PR #101](https://github.com/RecastIR/forge/pull/101#issuecomment-7602064209) · [Decision convention](../architecture-integration/int2/decision-register.md)

| ID | Problem, current practice and evidence | Alternatives and accepted decision | Consequences, exclusions, outstanding evidence and approver |
| --- | --- | --- | --- |
| TOOL-D01 | Python spans ecosystem hooks, semantic oracles and orchestration. Go already runs five experiments; the two thin shell launchers have only argument-forwarding responsibility. | Prefer Go for substantial new orchestration and justified migrations. Retain Conan hooks, the pinned Unicorn API, independent test/oracle implementations, small isolated utilities and historical producers. Evaluate complex shell by responsibility. | BUILD and test owners document the concrete reason for each exception when that component is touched. No language quota. Maintainer reviews default; owner supplies cost/coverage before a port. |
| TOOL-D02 | Existing `tools/go.mod` has one internal research package and a usable offline toolchain. NET uses its own module; PATCH and FS have independent invocation histories. | Extend the existing module; reject a new root module or importing historical programs wholesale. Keep command-local policy and existing source paths. | TOOL and research owners approve layout. New package needs a named consumer and tests; prove actual package/toolchain applicability on each selected host. |
| TOOL-D03 | CLI consumers include developers, Action steps and single-purpose native producers. | Choose focused executables with Make integration. A consolidated binary and a hybrid dispatcher remain documented alternatives. | TOOL/BUILD approve. Pay the per-tool build cost only on use. Measure binary, cold build, warm invocation and repeated calls before extending distribution. |
| TOOL-D04 | Hashing, timing and environment probes have both reusable operations and incompatible failure policies. The existing research library already shares file hashing. | Reuse exact mechanisms after comparing callers; keep contracts, error meanings and report policy with owners. Exclude a generic executor, shared evidence registry or package without a current consumer. | TOOL plus both callers approve extraction. Test failure paths, canonical bytes and transitive source scopes; source changes may require successors. |
| TOOL-D05 | BUILD.0c/0d.3/0d.3a distinguish group identity, exit observation, reaping and retirement. Go research runners have narrower contracts. | Keep current differential, profiler and reference owners. Require separate Darwin/Linux/Windows designs for any future migration. Reject generic `CommandContext` as proof of group settlement. | BUILD, differential and Windows reference owners approve their own replacements. Native adverse controls and scope-specific receipts required. Detached descendants stay outside POSIX containment. [Lifetime assessment](integrity.md) |
| TOOL-D06 | Presets, Conan config, fixture manifests, lift inventory and report schemas have independent owners. Default JSON decoding can change rejection and hash behavior. | Read existing inputs. Define typed structures and strict decoding beside the consuming command. Preserve existing args, environment precedence and canonical projections. | BUILD, fixture and schema owners review frozen compatibility corpora. Schema redesign needs separate review. No global configuration service. |
| TOOL-D07 | Qualification depends on source closures, producer/configuration, claims and historical applicability. Ordinary CI imports research modules. | Keep one authority per observation and independent reference/target producers. Preserve all historical and intermediate objects, including failed evidence. Register explicitly reviewed successors for observer changes. | Qualification owners and protected baseline reviewer approve exact identities; native, historical replay and aggregate evidence remain required as applicable. [Bindings](contract-bindings.tsv) |
| TOOL-D08 | Equal happy-path outputs can share a defect. `go run` already differs from a binary on rejection. | Freeze observable behavior and independent controls; compare byte-for-byte or by a predeclared contract. One authoritative implementation, bounded shadowing, explicit retirement. | Caller/producer owners approve the acceptance corpus and any intentional interface change. Include partial results, side effects and compound failures. [Procedure](integrity.md) |
| TOOL-D09 | Some workflows repeatedly use `go run`; production and standalone runtime use CMake. | Build a required tool once per applicable job/session into a repository-local build directory. Pin Go, isolate command caches and leave scheduling and build authority with current owners. | BUILD/CI approve integration after local replay and actual appropriate runner evidence. A Linux build or cache hit does not certify Darwin/Windows behavior. No new native allocation or mandatory Go installation for runtime-only consumers. |
| TOOL-D10 | The active module uses the standard library. Native process APIs could introduce a real dependency. | Prefer the standard library. Before adding any module/native binding, record required API, stdlib alternatives, license, maintenance, transitives, provenance/security, supported pinned toolchain and reproducible online/offline provisioning. | TOOL and platform owner approve the dependency and any updated source closure/lock. Defer dependency selection to the first concrete native consumer. |
| TOOL-D11 | Replacing gate, observer and producer together hides regressions; retained source has replay consumers. | Separate build foundation, low-risk reader, native producer/validator and final aggregate cutovers. Retire each old active path only after its retirement gate. Preserve historical implementations. | Maintainer sequences work; each component owner signs off on its corpus, rollback and zero remaining live consumers. Stop at any accepted boundary. |
| TOOL-D12 | Infrastructure could occupy both slots before the selected zlib computation is inventoried. INT.3 already defines the entry and evidence gates. | Slot A delivers the `adler32_z` inventory then selected-computation comparison. Slot B handles one justified tooling task or a demonstrated workload prerequisite. | Maintainer allocates the slots. Record binary, first failing stage, owner and smallest independent check before promoting a new blocker. No broader Go prerequisite for A1. |

## Accepted TOOL.1 scope

**Deliver one opt-in developer target that builds the existing shared-scalar tool once for offline validation.** The maintainer accepted this scope for a separate TOOL.1 change under D02/D03/D08–D10. Slot A remains available independently for the INT.3 zlib 1.3.1 `adler32_z` inventory under its existing entry gates. The developer consumes retained records; capture and Actions continue to have their existing producer and invocation contract.

1. Add an optional `make tools-shared-scalar` target. Resolve the configured `BUILD_ROOT` against the repository root (default `build`) and use `<BUILD_ROOT>/tools/bin/shared-scalar`. Require the existing `tools/go.mod` pin and exact `go1.27.4` with local toolchain selection. Set GOTOOLCHAIN=local, GOWORK=off, GOENV=off, GOPROXY=off and GOFLAGS empty for this developer build; verify the selected compiler reports go1.27.4. Ambient workspaces, overlays and a newer local installation must not silently change the tool. Invoke `go build -mod=readonly` from that module using a temporary sibling output and replace the destination after a successful build. Invoke the build on each explicit target call and let Go validate its compile cache. A failed rebuild returns failure; the documented command chain only runs the binary after that successful build. Make's default targets and runtime-only configuration acquire no dependency on this target.
2. Document an invocation from the repository root with explicit `validate --root "$PWD" --evidence "$capture"`. Users invoking the old command from `tools` can keep its `..` default. Preserve the current validator, arguments, schemas, source inventories and reports. Put binaries, caches, temporary inputs and new integration tests outside the three scanned source directories. The current checker inventories **every non-Markdown file** in `tools/shared-scalar`, `tools/internal/research` and the fixture directory, plus the LLVM action, `cmake/ci_host.py` and `tools/go.mod`. Even adding a test inside one of those directories changes replay applicability. [Source inventory](../../../tools/shared-scalar/capture.go)
3. Exercise first build, repeated build, source change in a disposable checkout, failed build, pre-existing stale product and concurrent invocations. A later command must never run a partial or stale build as a successful rebuild. Support existing Linux and Darwin developer configurations; source-bound replay remains tied to the observation's recorded host. Keep artifacts and caches local to a trusted checkout/job, keyed by OS, architecture, toolchain and dependency inputs. Do not distribute a cached producer binary as trusted evidence. A developer with the pinned toolchain and corpus must be able to build offline.
4. Compare prebuilt and incumbent invocations against the retained Linux v2 archive, missing evidence, duplicate/malformed JSON, modified sources/artifacts, and `--require-native` on the Linux corpus. Success must print the same report with 500 records. The native-refusal case must print that same report **before** exiting 1, and both paths must diagnose the refusal. Preserve the existing `go run` launcher at every established boundary that relies on its extra stderr line. The opt-in direct executable has its own documented native stderr; do not synthesize a second copy of the launcher trailer.
5. Run pinned `go test`/`go vet` on the touched packages, `gofmt -l` on any new Go code and applicable portable integration controls. Use race checking where a new mechanism actually introduces concurrency; exercise real resource lifetimes on their operating systems. Record cold/warm costs and compare outputs with independent expectations. No new shared package or third-party dependency is necessary. Accept only the opt-in developer interface; switching the capture workflow needs a separate source/applicability and producer review.

## Dependency-aware roadmap and delivery slots

| Stage | First independently reviewable unit | Entry, acceptance and stopping point | Relative cost |
| --- | --- | --- | --- |
| TOOL.1 · optional build | Existing Go consumer and build/replay checks above | The maintainer accepted the module, CLI direction and offline task scope. Stop after offline proof and developer documentation. | Small; no new native producer |
| TOOL.2a/2a.1 · reader corpus | Freeze the incumbent JUnit reader and correct type-sensitive, lift-adverse and replay-accounting controls. | Preserve original sources, cases and evidence; Python remains authoritative. | Medium; test-only research publication |
| TOOL.2b · Go JUnit parsing | Read-only XML parsing, testcase discovery, attributes, markers, streams, ordering, missing/empty values and typed parsed projection with input/parse diagnostics. | Compare parsed facts with the corrected corpus; feed existing Python policy at an explicit data boundary. No Go qualification decisions or active caller switch. Independent reader/producer review required. | Bounded parser comparison |
| TOOL.2c · oracle policy integration | Separately investigate mandatory selection, cardinality, execution, truncation, missing-oracle logic and lift-validator integration. | Use expanded adverse corpus; decide validator ownership separately and avoid duplicate lift inventory authority. Keep producer admission Python-owned until separately reviewed. | Medium; policy and owner review |
| TOOL.2d · qualified cutover | Reconcile consumers, old/new closures, contract successors, form digests, native evidence, historical replay and retirement. | Change authority only after explicit qualification and review; retain Python until then. | High; qualification and publication cost |
| Producer lifetimes and historical aggregate | Keep the former TOOL.2b/2c topics as separate later investigations. BUILD.1-V remains a prerequisite for runner reuse. | Do not combine these producers or final aggregate migration with JUnit parsing. | High; platform-specific evidence |
| TOOL.3 · remaining active orchestration | Evaluate BUILD workflow, complex fixture/stage shell, lint reports and research measurement separately. Start with a real second consumer and independently measurable maintenance benefit. | Independent of TOOL.2 where inputs, source closures and runner roles permit. Maintain the Conan and Python API exceptions. | Small to medium per consumer; native producer changes can be high |
| TOOL.4 · retirement | Remove a completed migration's active compatibility wrapper/dependency after caller audit, rollback review and retirement criteria. | Preserve original code in historical commits/bundles, original reports and failed observations. Review dependency removal against all other tools. Stop whenever remaining exceptions are justified. | Small per cutover; historical provenance is a prerequisite |

**Immediate A1 prerequisites** are the existing INT.3 release and qualification gates, pinned upstream source and MinGW toolchain, reproducible Debug/Release PE identity and inventory, and resolution of actual owner gaps before selected-computation comparison. **Parallel work** can use Slot B for TOOL.1 or a portable evidence corpus while Slot A inventories the unmodified zlib 1.3.1 routine. **Deferred work** includes wholesale build-wrapper consolidation, broad process ownership replacement and final aggregate migration. None is required to begin inventory on the evidence examined. TOOL.0 starts neither application implementation nor another native campaign. [INT.3 implementation sequence](../architecture-integration/int3/README.md)

## Native qualification prerequisites

**December 13, 2026 · TOOL.R7-Q3.0 amendment.** TOOL takes responsibility
for the [infrastructure work identified by A2.REC.2b.1c](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/decisions.md).
The application track retains compiler work and its semantic expectations.
This adds prerequisites to the [accepted migration direction](tool-r1/decisions.md#migration-roadmap)
while preserving previous decision records. See the [owner matrix](tool-r7/transition.md#native-qualification-amendment)
for authority and reuse boundaries.

**December 14, 2026 · Operational clearance accepted.** The maintainer
accepted the [independent review and final register](tool-r7-q3-0a-acceptance/README.md).
Require separate authorization for each heavy-work allocation and recheck
ownership, reservations and workspace separation before use. No step below
grants an allocation or starts the next step. Offline design requires
separate authority. Keep at most two concurrent development tasks in total,
including bounded compiler work, source analysis, architecture or portable
controls.

**December 14, 2026 · [Q3 and Q3a accepted](tool-r7-q3/decisions.md#q3a-review-findings).**
This section governs dependencies. Q3–Q8 are parent responsibilities.
Lettered increments split their work and may cross parent boundaries.
A parent closes only after all applicable increments are accepted. The
[historical crosswalk](tool-r7-q3/migration.md#historical-labels-only)
interprets earlier identifiers. At most one heavy allocation may run
across the two development slots. Inspect external obligations and physical
identities afresh even on a cleared host. No implementation has been authorized here.

| Package | Responsibility | Required evidence before advancement |
| --- | --- | --- |
| [TOOL.R7-Q3.0](tool-r7-q3-0/README.md) | Interrupted allocation settlement and host clearance | Historical settlement remains UNCONFIRMED. Preserve both claims and exclude both quarantines and their aliases. |
| [TOOL.R7-Q3.0a](tool-r7-q3-0a-acceptance/README.md) | Controlled recovery and operational clearance | [Phase B](tool-r7-q3-0a-recovery/README.md) independently reviewed and accepted within scope. CUST-01 covers only the six missing temporary retirement sources. No additional recovery required. |
| TOOL.R7-Q3 | Native suite process ownership and interruption safety | Map console, executable, stack and image lifetimes across interruption. Reserve before dispatch, latch failure, retain partial streams, prove direct consumption and family retirement, then release or quarantine. |
| Q3a | Architecture and interruption contract | Accepted for design only. The independent commitment model leaves coordinated rollback of all trusted evidence undetectable. |
| TOOL.R7-Q4 | Shared host-resource reservation and admission | Coordinate owner claims across jobs, builds and worktrees. Exclude conflicting or ambiguous operations through settlement. Preserve all existing owner restrictions. |
| [Q4a](tool-r7-q3/q4a.md) | Synthetic host reservation and independent replay | [Q4a and Q4a.1](tool-r7-q4a/README.md) accepted and integrated into the tooling candidate through [#136](https://github.com/RecastIR/forge/pull/136#issuecomment-7712805048). Private offline scope only. No live enrollment or operational activation. |
| [Q3b](tool-r7-q3b/README.md) | Platform lifecycle extraction | Private BUILD and sealed CTest adapters. [Q3b.1](tool-r7-q3b1/README.md) corrects the enclosing boundary, native workflow coverage and lifecycle replay, and supersedes the original offline campaign. [Accepted](tool-r7-q3b1/decisions.md#maintainer-acceptance) at `ee9d890` within its demonstrated private offline scope. That scope covers no live platform, hosted workflow, end-to-end admission or duration policy. Separately authorized platform evidence remains required. |
| [Q3b-V.0](tool-r7-q3b-v0/README.md) | Darwin ARM64 qualification readiness | Offline recording and replay only. [Allocation blocked](tool-r7-q3b-v0/allocation.md) pending preparation budget, containment proof, private inventory, independent review and separate approval. |
| [Q3b-V.0a](tool-r7-q3b-v0a/README.md) | Corrected qualification witnesses | Offline review ready. [Darwin allocation blocked](tool-r7-q3b-v0a/allocation.md) by unavailable inventory, preparation budget and missing containment proof. |
| Q3c | Delegated operation ownership | After Q3b. Prove sole ownership, cancellation, driver loss, pipe and scratch behavior with a synthetic caller under the Q4a grant. |
| Q4b | Supported caller enrollment and integration | After Q4a and applicable Q3b/Q3c proof. Verify platform guarantees, inventory entry paths and qualify the first adapter before admitting it. |
| TOOL.R7-Q5 | Cumulative budgets and complete independent receipt reconciliation | Charge setup through cleanup and publication once per original suite. Preserve order and require one complete disjoint set of independently expected methods, subtests, commands, products, streams and effects. Reject missing, repeated, skipped, stale, truncated or unsettled work. |
| Q5a | Obligations and independent receipts | Independently authorizable offline with frozen inputs. Require ordered occurrence definitions, companions and negative controls. |
| Q5b | Cumulative admission | Q4a and Q5a suffice for offline replay. Live use also requires Q4b, qualified mechanisms, cleared capacity and an explicit allocation. |
| TOOL.R7-Q6 | Fresh executable first-launch latency attribution | After applicable Q3–Q5 safety proofs and separate allocation. Compare controlled Python and Go invocations, preserving fresh publications, toolchains, variants, first and subsequent calls, semantics and observer controls. Attribute launch and collection intervals independently. |
| TOOL.R7-Q7 | Coordinated native scheduling and workload scalability | Use Q6 evidence. Cost companion delays, queue time, contention and workload growth against original suite targets and whole-job limits. Require a falsifiable improvement prediction and paired evidence before changing scheduling. Defer work that cannot fit. |
| TOOL.R7-Q8 | Combined infrastructure acceptance and qualification readiness | Offline delta review can start separately. Integrated acceptance requires Q7 and the preceding proofs. Review exact integration, producer identities, complete baseline and treatment pairs, repeatability, adverse controls, reference and aggregate verification, successor bindings and rollback. Require independent acceptance before a separate campaign. |
| TOOL.R8 | Production authority transition | Require Q8, successful qualification, owner sign-off and separate authorization per responsibility. Preserve historical replay and prove safe retirement of displaced callers. |

The [application paths](tool-r7-q3/migration.md#application-prerequisites)
retain the alternative of independently qualified shared infrastructure
under Python following the applicable safety and capacity proofs. Keep
#129 and #133 frozen. No additional infrastructure track belongs under A2.

Go-only active project-owned tooling remains the strategic objective.
**Go has not been demonstrated to remove the approximately 400 ms fresh
executable first-launch penalty.** The [retained measurements](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/attribution.md)
leave the mechanism unresolved. No comparison pair established a speedup.

Keep the original drivers and registrations first. Any proposed grouping
must preserve the [independent observations and budgets](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/architecture.md).
Account for 101 methods on #129 versus 100 on its main reference,
including 64 saved-dispatch executions per required configuration.
Recompute discovery and association impacts on the actual future tree.
Preserve Dev and Sanitize 89 each, selected Release 7, 3/2/1 workers,
four differential workers, 55/65/40 minute jobs, all command and suite
watchdogs, engineering targets, locks and independent qualification gates.
No new partition timers, retries or time transfers.

The A2 compiler findings and the prior watchdog investigation stay
accepted. Native F2 remains open. Keep A2.REC.2c and affected production
integration blocked until applicable prerequisites and separately
authorized qualification are satisfied. Strict AOT only.
