# Qualification reconciliation

## BUILD applicability after integration

On December 10, 2026 the architecture closeout inspected integrated main
`9e85c3480c8ee4b53716a939a7c674a3bffad593` and the still-open BUILD successor.
Use the dates and tested revisions below when applying the older status entries.

| Publication | Tested producer and applicable result |
| --- | --- |
| INT.1b #96 | [48425406448, attempt 1](https://github.com/RecastIR/forge/actions/runs/48425406448/attempts/1), merge `d827b80919cb776dd08b473cc8f2b180ca3be337`. Sanitize's compilation-summary timeout and downstream gate failed. No production source changed in the audit. |
| BUILD.0d #98 | [48538871675, attempt 1](https://github.com/RecastIR/forge/actions/runs/48538871675/attempts/1), merge `5369a7a6f19204d60c8eb9e2fbf0498c7533171b`, same tree as reviewed head `7f860127`. Three macOS roles, required CTests, independent references and the aggregate passed. Two capture jobs were skipped. Integrated as `14c47073`. |
| INT.2 #97 | [48597154527, attempt 1](https://github.com/RecastIR/forge/actions/runs/48597154527/attempts/1) tested `3a2d0b3d7e7d4cccfb7984239ee6a241eec7c512` for head `2c50751c` against `92f28a49`. At the closeout inspection, macOS work was outstanding. The [checkout receipt](https://github.com/RecastIR/forge/actions/runs/48597154527/job/149332869898) identifies the producer. |
| Differential process owner #99 | [48582123207, attempt 1](https://github.com/RecastIR/forge/actions/runs/48582123207/attempts/1), head `77e190165c2fd0dde1b921a60917441f9497885a`, tested merge `58980c153065480bb9fd8c3e641b6bc2e2275ba3`. Dev passed 79/79. Sanitize passed 78/79 and exhausted the 90 s lift watchdog at 90.0316 s. The aggregate failed. Release's 75 eligible fixtures and 150 retired variants retain their scope. Required hosted Debug evidence was unavailable, with 0/13 ordinary claims accepted and five managed claims lacking the required producer. [Owner assessment](https://github.com/RecastIR/forge/pull/99) |

**Retained risks and decisions.** The historical intermittent runtime-contract failure
(F1) has an unresolved predicate. Preserve all 64 trials, assertions, timing and
diagnostics. Recurrence fails qualification. The historical 90.0371 s lift timeout,
the later passing #98 qualification and the 90.0316 s #99 recurrence are distinct
observations. Keep all 27 cases, independent oracle calls and the watchdog.
The approved summary deviations cover only the recorded samples: the original
four, then 23.2187/26.5813 s for the reviewed implementation, 25.0718/15.3216 s
(median 20.1967 s) for 48565946312, and 20.9959/18.6750 s (median 19.83545 s)
for 48582123207. The 257 controls, median ≤15 s, individual <20 s and 30 s
watchdog continue to apply. [Original four samples](../../compilation-validation/build0d/publication-48464197662.md)
· [Scoped maintainer decisions](https://github.com/RecastIR/forge/blob/77e190165c2fd0dde1b921a60917441f9497885a/docs/research/compilation-validation/build0d/maintainer-decisions.md)
· [Final sample disposition](https://github.com/RecastIR/forge/pull/99)

**Implementation gate.** CI.5 owns execution-policy correction in the infrastructure
slot. Preserve the primary exit, signal, interruption or timeout separately from child
reaping, group absence and cleanup errors. Reserve the leader through destructive
signaling and fail qualification on unconfirmed retirement. Exact successor approval
covers the identities reviewed. Integration and complete applicable native evidence
are still required for the corrected observer. Keep the existing restriction on
expanding self-hosted use. CI.5 retains the runner allocation for that work.
[Process-owner evidence](https://github.com/RecastIR/forge/blob/77e190165c2fd0dde1b921a60917441f9497885a/docs/research/compilation-validation/build0d/compound-outcomes.md)

This report reconciles INT-R004, INT-R005, INT-R006, INT-R009, INT-R010,
INT-R011, INT-R014 and INT-R021. Its conclusions concern named observations and
exact producers. The existing owner validators, claims and ledgers retain
authority; this document supplies interpretation and traceability only.

## Result dimensions

The recommended common vocabulary is an adapter/reporting contract, not a new
validator framework. A result needs all six dimensions below. Absence of an
owner-supported applicability operation is itself `unsupported assessment`,
never an implied unchanged result.

| Dimension | Values and meaning |
| --- | --- |
| Historical integrity | Valid retained record; contradictory record; incomplete because a record/producer object is unavailable. A valid record may describe failure. |
| Original observation | Passed, failed, incomplete/unavailable, deliberately inapplicable, or not executed. Never replace this with today's validator exit code. |
| Source applicability | Existing-owner `unchanged`, `changed`, `requalified`, `unknown`; or explicitly unsupported assessment. Applies only to the declared source scope. |
| Environment applicability | Recorded native/reference platform, compiler, configuration, instrumentation and execution conditions match the claimed profile, do not match, or are unknown. Source equality does not answer this question. |
| Current qualification | Qualified only for the claim and all its required observations; otherwise partial, unqualified, failed, or unknown under the owning mechanism. A fresh exact-revision gate result is separate from source-current retained evidence. |
| Outstanding observations | Explicit missing configuration, semantic observation, independent reference, boundary control, current exact-run receipt or empirical experiment. |

`Historical validation passed`, `historical observation failed`, `missing
historical producer`, `current source changed`, `required execution unavailable`,
`incomplete observation`, `contradictory evidence`, `qualified bounded capability`
and `unsupported applicability assessment` therefore remain distinguishable.
An exit code alone cannot faithfully represent all of them. This follows the
existing [historical evidence mechanism](../../evidence-revisions.md) and
[instruction qualification contract](../../../instruction-qualification.md).

### Existing owner mapping

| Owner | Current mechanism and interpretation | Minimal convergence recommendation |
| --- | --- | --- |
| CPU | `qualification.py`, `qualification_evidence.py`, observation associations and existing coverage owner derive bounded claim results. Structural mode supplies no execution. | Retain per-form/obligation/configuration outcomes and producer binding. Expose the six dimensions without a second claim ledger. |
| MEM | Memory event captures use CPU's owner adapter; backing/reservation studies have their own source-bound receipts and design-only limits. | Preserve production-path versus standalone experiment scope and exact direct/checked/alias restrictions. |
| EXEC | V3 native manifests and scenario contracts, retained streams, producer instrumentation, plus the existing reference comparator. | Separate terminal/lifecycle observation from successful-path independent comparison, and both from cleanup/integrity policy. |
| IO | Resource and operation validators separate historical integrity from source applicability; missing history exits 2. Current-profile enforcement can reject changed applicability. | Retain original failed receipts; report whether a failed command means unavailable history, contradiction or required-current applicability failure. |
| FS | Historical inventory and producer-contract checks retain failed observations; applicability returns per-receipt status. A successful command can report every current source scope changed. | Read per-receipt results, not just exit 0. |
| NET | The Go qualification tool rejects missing hosted merge objects but currently uses generic exit 1; no equivalent target-applicability operation was found in the inspected interface. | Owner-specific adapter should distinguish missing history and report applicability assessment unsupported until implemented. Do not infer current support from historical `validate`. |
| BUILD | Existing replay validates historical cells, build/execution applicability and failed/incomplete pairs separately. | Preserve compilation-only cells, failed stack runs and original compiler/measurement limitations. |
| HOST | Native ABI/product witnesses and source-bound qualification reports distinguish object checks, native execution and target profile. | Do not equate a matching triple or tree with every deployment or ABI observation. |
| PATCH | Existing model/provenance validators bind original/derived bytes, plan and history; no production transformation pipeline exists. | Model integrity remains distinct from production semantic equivalence and native qualification. |

The minimal recommended change is shared terminology plus small owner adapters
where a real aggregate consumer needs them. Existing validators and historical
schemas remain intact. No adapter, registry or CI gate is implemented here.

## Exact runs and producer identity

| Run | API association | Actual tested producer | Observed result |
| --- | --- | --- | --- |
| [48412475259](https://github.com/RecastIR/forge/actions/runs/48412475259), attempt 1 | Push of shared baseline | `9f292d082051d93e8e5ef4d34335fce8ecc363fc` | Completed success; all sixteen listed jobs successful; native Dev/Sanitize JUnit inventories each contain 76 tests, zero failures/skips. |
| [48413697546](https://github.com/RecastIR/forge/actions/runs/48413697546), attempt 1 | PR #79 head `2412343fa01da3f052721af02fcefd1df05ff212` | Synthetic merge `39dd33d1e32ea6fbf4d25c3a33ba5f219325f858` | Completed success; all sixteen jobs successful; Dev/Sanitize each contain 79 tests, zero failures/skips. |
| [48426558754](https://github.com/RecastIR/forge/actions/runs/48426558754) | Push of current main `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | Its own producer; not replaced with either earlier run | At the 18:35 EST publication check on 2026-12-09, thirteen listed jobs were successful, including Dev and Presets; Sanitize and Windows executable reference were running. The regression gate had not completed. No current-main qualification is inferred from these job statuses. |

The native evidence records Darwin ARM64, `macos-26`, macOS 26.7.2 build
25G332, runner image `20261130.0538.1`, Xcode 26.6, SDK 26.5 and pinned
LLVM 23.1.5. The ordinary differential reference is the separately produced
pinned Wine path; selected CPU independent references also include native
Windows. These are distinct evidence roles. No Windows-on-ARM native reference
or Linux production host is inferred.

Read-only inspection included the baseline and CI.4c gate logs, native producer
and JUnit inventories, memory event receipts, ordinary/managed qualification
reports, native retirement manifests/streams, independent Windows and Wine
retirement captures, source scopes and Git trees. The reports do not claim a
complete local replay of all ordinary differential artifacts or all sixteen job
logs.

### Downloaded artifact provenance

Every ZIP below was downloaded through the connected GitHub artifact endpoint,
hashed locally and matched to the API's SHA-256. Archives were inspected as data;
no contained program was executed. These are existing GitHub evidence artifacts,
not a second committed evidence store.

| Run | Artifact / ID | Verified ZIP SHA-256 |
| --- | --- | --- |
| 48412475259 | `regression-coverage` / `16342042098` | `f8979186158dc20c4b3f4758860d29039aa4624b164aea8cd8b38a69ee4b8931` |
| 48412475259 | `native-timings-dev-a1` / `16341258787` | `feb10a3429de1ae85c68375dac933807e3df43be61230963849c0ca894868428` |
| 48412475259 | `native-timings-sanitize-a1` / `16342236066` | `d17cd707cff7a749054b83001880a8982d57dda8fd0a334fb6e8a14439a93b79` |
| 48412475259 | `execution-retirement-windows-a1` / `16342845004` | `88491d5a123750ebdf9cd88611db6ca7a4a557fb2808c5a87725784fe6149e02` |
| 48412475259 | `wine-crt-stream-observations-a1` / `16341957058` | `16fb3e73b1bbd6e3c67125678e403280118176265b5e032343634e6bd700ea78` |
| 48413697546 | `regression-coverage` / `16343672812` | `5b91290b1cae495a0286ebbaacf45f87978b5a3bf71240993e4b6c23c15c022b` |
| 48413697546 | `native-timings-dev-a1` / `16342497321` | `7d7b8066f1ff4abc879e08af89a6e96081c7e7ca4a638d7c1c13ff97b1dc0a52` |
| 48413697546 | `native-timings-sanitize-a1` / `16342442353` | `80c5cd7e54ea3196907d97792422ca7ad4fc656315af088201ee31332070f293` |
| 48413697546 | `execution-retirement-windows-a1` / `16343625555` | `550dc03fdcf9501c8f2392e08dcbb7de4de65079eb297055765d3e552c264ec9` |
| 48413697546 | `wine-crt-stream-observations-a1` / `16340824445` | `50f5d596b2e189bc838cfd52d915c69b4a96c2fde65ec8f5f16ebcf493dfe288` |

The ordinary and managed reports explicitly preserve producer run IDs
`48412475259-1-9f292d082051d93e8e5ef4d34335fce8ecc363fc` and
`48413697546-1-39dd33d1e32ea6fbf4d25c3a33ba5f219325f858`. The API's
PR-head association must not replace the actual tested merge in those receipts.

## Bounded CPU and memory claim acceptance

Both completed gates report ordinary regression passed and named acceptance
passed, with zero validation failures. `coverage.json` has 93 fixtures and 75
enabled cases. Those counts are inventory, not the number of qualified
instruction forms or applications.

The inspected [baseline gate job](https://github.com/RecastIR/forge/actions/runs/48412475259/job/148720589444)
and [CI.4c gate job](https://github.com/RecastIR/forge/actions/runs/48413697546/job/148727872516)
select the following claim IDs explicitly with the existing repeatable
`--require-qualified` options. The retained reports, rather than a job's green
summary alone, establish each selected claim's result.

The exact thirteen ordinary selections are:

| Claim ID | Kind |
| --- | --- |
| `x86-64.observation.differential-flag-add` | Observation |
| `x86-64.observation.differential-shift-dword` | Observation |
| `x86-64.observation.differential-observe-add-byte` | Observation |
| `x86-64.observation.differential-observe-mov-ah` | Observation |
| `x86-64.observation.differential-observe-mov-ax` | Observation |
| `x86-64.observation.differential-observe-mov-eax` | Observation |
| `x86-64.observation.differential-observe-shr-dword` | Observation |
| `x86-64.sequence.differential-sequence-alias` | Sequence |
| `x86-64.sequence.differential-sequence-carry-borrow` | Sequence |
| `x86-64.sequence.differential-sequence-flag-preserve` | Sequence |
| `x86-64.sequence.differential-sequence-shift` | Sequence |
| `x86-64.sequence.differential-sequence-join` | Sequence |
| `x86-64.sequence.differential-sequence-stack` | Sequence |

Each is `qualified` for its declared projection, inputs, restrictions and
separate required Debug/Release baseline/O2/reference observations. Passing a
projection does not qualify its setup helpers or every encoding of the named
operation. The independent CPU report still reports seven selected leaf/pilot
claims as partial. The deliberately corrupted `mov.ah` failure-control report
retains `failed`; it is an expected control, not ordinary production failure.
INT-B-F001 is therefore discharged only for the absent post-audit evidence of
these exact bounded claims. Its wider qualification and denominator concerns
remain.

The five independently selected managed claims in `cpu3e-memory-events.json`
are also `qualified`, with complete Dev and Sanitize owner captures and
`validated-v2` stage binding:

| Claim ID | Bounded meaning |
| --- | --- |
| `x86-64.observation.managed-scalar-faults` | Selected scalar fault/result/effect observations |
| `x86-64.observation.managed-exact-width` | Named exact-width access boundaries |
| `x86-64.sequence.managed-prior-store` | Earlier committed store remains visible before later fault |
| `x86-64.observation.managed-rep-progress` | Declared REP partial-progress observations |
| `x86-64.observation.managed-crossing-rejection` | Current rejection/fault boundary; no successful crossing-load support |

CPU.3e's claims do not become arbitrary fault continuation, guest SEH, stack
growth, crossing store/RMW/atomic or general architectural-state qualification.
CPU.3f's deterministic/randomized campaign infrastructure and preparation
controls also do not become a completed native campaign: the workflow explicitly
runs bounded generation/replay controls and leaves larger campaigns opt-in.
The retained correction reports remain supplemental Linux observations with no
automatic qualified cells. Ordinary CI does not discharge that separate
obligation.

### MEM.G10

The baseline run discharges the report's wait for a complete corrected ordinary
production-target workflow in the current immutable-executable scope. The
retained `lift` test output explicitly passes the writable root/callee/leaf and
specialized-target tests and both independent writable-target diagnostic oracle
methods. `runtime_contract`, `runtime_process_admission`, `guest_process`,
`guest_indirect`, `executable_readiness` and the ordinary gate also pass.
The same relevant CTests pass under the CI.4c tested producer.

This includes the specialized positive/rejection inventory described by
[MEM.G10a](../../mem-g10-executable-coherence.md): fifteen admitted IR
configurations, fourteen isolated writable-target rejections and two excluded
jump-target controls. An earlier gate may reject an excluded target before a
downstream writable-code condition; the evidence does not pretend otherwise.
The corrected shared runtime backing checks and alias controls are exercised by
the native runtime tests. No hostile embedding-host mutation or unknown physical
alias is claimed to be enforced; external backing stability remains the trusted
host's explicit lifetime obligation.

INT-B-F020 remains a deliberate compatibility restriction even after this
bounded qualification. Applications needing JIT, unpacking into executable
memory, self-modification or unsupported mutable backing still reject. An
application-driven desire to run one does not authorize weakening admission.

## EXEC.2b.2 integrated evidence

Each of the four downloaded native captures contains a complete
`forge.execution-retirement-manifest.v3`, 36 records, eighteen paired
raw/instrumented IR configurations and 196 input occurrences. The scenarios
are `direct`, `before_call`, `indirect`, `runtime`, `runtime_then_fault`,
`callback`, `repeat`, `repeat_down` and `exit_root`. Both baseline and optimized
IR variants have actual retained observations. The owning `guest_process`
CTest is successful in each matching native inventory.

| Producer run | Native configuration | Manifest SHA-256 |
| --- | --- | --- |
| 48412475259 | Dev, Debug | `a38827287e61a4f25b38a31c61f742a3fac823fe2d3f2a032169b84d0b9674c5` |
| 48412475259 | Sanitize, Debug | `2cf801acea1ba91efd7239d7f3b2a32a77ced62d645d053ec79578871fad33af` |
| 48413697546 | Dev, Debug | `ec04653d42d029a51bb8e36b1902eec44806245247665e5a996dfbcf751099b3` |
| 48413697546 | Sanitize, Debug | `743c2c2640a55b67d69e2917a3772bee5bce54ce5e110e2723ff4549f584c16d` |

These are fresh integrated v3 records relative to the audits' missing-current
observation. They supersede the need to promote the older v2 Release traces
through a source-applicability waiver. The original old-source rejection remains
correct and the old traces stay unchanged.

The successful Windows/Wine workflow stages **capture** the independent
successful-input references. Their JSON explicitly says
`comparison_performed: false`. Inspection found no `--compare-native` invocation
in that workflow. INT.2 therefore used the existing comparator, read-only, to
compare the retained artifacts:

```sh
python -B tests/differential/reference/execution_retirement.py \
  REFERENCE.json OUTPUT --compare-native NATIVE_RUN_DIRECTORY
```

All eight comparisons passed: two producer revisions, each with Dev/Sanitize
and Windows/Wine references. Each result has forty matching actual observations.
Baseline artifacts were compared from the exact baseline checkout; CI.4c
artifacts were compared from current main's identical owner sources. No source
checks, identities or recorded results were modified. This closes the missing
independent **successful direct, indirect, runtime and initializer
result/effects/last-error comparison**, within the comparator's existing scope.
It is local revalidation/comparison of retained executions, not a new native run
or an assertion that the CI workflow itself performed those comparisons.

The Windows references came from native Windows Server 2022 AMD64; Wine is
separate comparative evidence. Neither supplies independent Windows observation
of every terminal fault/retirement internals. The sanitizer producer explicitly
records `generated_objects_sanitized: false`: the harness, runtime and compiler
are built/linked with the sanitizer configuration, but LLVM-generated guest
objects are not thereby ASan/UBSan-instrumented. Baseline/O2 and paired
observer-removal checks retain their separate roles.

INT-B-F017's stale historical replay and missing-current integrated evidence
concerns are now separated and narrowed by this evidence. INT-A-F004 and
INT-B-F018 are **not** closed: none of these runs establishes the policy for
primary success/fault followed by cleanup failure, unknown retirement,
environment corruption or renewed admission. Their architectural amendment and
future controlled-failure observations remain required. Repeated successful
terminal execution is not a cleanup-failure experiment.

## Applicability from baseline through CI.4c to main

The shared `History`/`Observation` comparison and existing managed
`memory_source_applicability` function were used without changing their rules.

| Evidence | Historical integrity / original result | Source applicability at `cc59162` | Environment and current qualification boundary | Outstanding |
| --- | --- | --- | --- | --- |
| Baseline thirteen ordinary claims | Published gate report and ZIP identity valid; named acceptance passed at `9f292d0` | Changed broad owner scope; current observation-contract references have successors | Original Darwin/Wine environments remain recorded; no execution reassignment to CI.4c/main | Use new producer observations and preserve original report |
| Baseline five managed claims | Hosted report accepted both captures; original result qualified | Changed `tests/CMakeLists.txt` and `tests/fixtures/generate.py` | Source change prevents reuse as current qualified cells by merely relabelling the receipt | CI.4c successor receipts supply their own observations |
| CI.4c ordinary and managed claims | Original gate passed at `39dd33d`; ZIP/report/producer identities inspected | Unchanged existing source scopes at `cc59162`; full trees identical | Source-current retained production-target observations; keep original producer. The hosted exact-run admission contract remains exact-run, not a generic cross-commit replay promise | Main's own gate status is reported independently; no synthetic “run at cc59162” |
| Baseline v3 retirement | Complete native manifests and successful local Windows/Wine comparisons | Current generator differs, so old-source applicability remains changed | Historical v3 evidence discharges the baseline gap only | Use CI.4c producer for current owner scope |
| CI.4c v3 retirement | Complete native manifests; current existing comparator accepts all paired inventories and Windows/Wine comparisons | Exact owner sources match main, verified by comparator | Bounded integrated retirement and successful-path comparison applicable to identical owner sources; no cleanup failure/resumption claim | Future lifecycle policy and its failure observations |
| Specialized CONC | Historical Linux homogeneous scalar observations remain valid in original scope | No applicable complete native concurrency capture is established here | Ordinary native memory tests do not execute the specialized all-alias/mixed-width protocol | Native scalar experiment and separately chosen complete sharing discipline/qualification |
| CI.4c lifecycle | Empty archive validates structurally | No native observation exists to apply | No environment/qualified lifecycle result | Native Windows and retained Wine research arms; C02–C04 remain provisional |

A local invocation of `qualification.py --require-memory-event-hosted` was
attempted for each producer's Dev/Sanitize pair. Both exited 1 with “managed
native producer is from another run, revision or future attempt”: the local
reconciliation process is not the recorded hosted run. That is a blocked
hosted-context replay, not a failed native memory observation. INT.2 does not
spoof `FORGE_TEST_RUN_ID` or weaken the exact-run binding. It relies on the
actual hosted report for original qualification, separately evaluates recorded
source applicability, and leaves main's own gate distinct.

The current structural validator passes against the common audit baseline:
twenty-six forms, 139 obligations and eighteen source-current active contracts.
Its no-execution output must not overwrite the successful hosted reports.

## Historical resource and I/O restoration

INT.1a's exit-2 incomplete results and INT.1b's subsequent successful historical
validation are compatible. They concern different availability of the exact
producer objects, not different judgments of the same available evidence.

| Inventory | INT.1a limitation / restoration | INT.2 existing-validator result | Original observations and current boundary |
| --- | --- | --- | --- |
| IO.1a resources | Missing `7c31b61fe1841988121960b59ad195b116302c8e`; INT.1b also restored `80fda348d65009ccc80e17779408183e2ecdd51e` and `b25ea30b18134c3f2c28824c7eedcf48c3ac6614` | `historical --require-native`, exit 0; eleven captures plus one preflight rejection | Eight captured passes, three captured failures; CRLF checkout preflight remains rejected before qualification. All eleven current applicability records are changed. |
| IO.1b operation lifecycle | Missing local producer `24d45a344e4a854b9370bf47aac42720afa3ce8e`; restored by the committed `local-producer.bundle` | `historical --require-profiles --require-model-traces`, exit 0; twelve receipts | Eleven passed, one Windows closure-predicate failure. `applicability` with required current profiles exits 1 for missing current source applicability; that is not corrupted historical evidence. |
| FS historical inventory | INT.1a already validated the historical inventory | `applicability --require-native --require-model-v2 --target cc59162`, exit 0 | Twenty passes and four failures across 24 records; all 24 source-applicability results changed. Command success does not mean current native filesystem qualification. |

The INT.2 clone already had the restored resource/IO objects from the complete
local source used to initialize it; no new observation was created. The existing
restoration mechanism is reproducible:

```sh
git fetch origin 7c31b61fe1841988121960b59ad195b116302c8e \
  80fda348d65009ccc80e17779408183e2ecdd51e \
  b25ea30b18134c3f2c28824c7eedcf48c3ac6614
git fetch docs/research/guest-io-qualification/evidence/local-producer.bundle \
  refs/heads/research/io1b-local-producer
python -B docs/research/guest-resource-qualification/validate.py historical --require-native
python -B docs/research/guest-io-qualification/validate.py historical \
  --require-profiles --require-model-traces
```

The first three objects still depend on their availability from the existing
remote/object history. An unavailable object remains incomplete; never substitute
HEAD. Prefer a small derived restoration manifest or improved existing owner
documentation listing producer, existing bundle/ref, required observer revision,
command, environment and expected completeness. Add a bundle only where an
otherwise unreachable producer needs durable preservation in the existing
evidence location. Do not create another historical evidence store or make
restoration imply current qualification.

## Observation dependency precision and sustainability

[Baseline measurements](baseline.md#registry-transition-measurements) now show
238 retained contracts, eighteen active references, 7,682 source digests over 68
paths and 2,802,236 combined registry bytes. The old 207/18/6,685/2,493,249
measurements remain correct for the shared baseline. They do not measure ISA
coverage, reviewer time or native campaign cost.

CI.4c is a concrete example of cross-track renewal: one `tests/CMakeLists.txt`
change renews all eighteen active scopes, while a shared generator change renews
five managed scopes and rejects old retirement replay. This conservative
invalidation is correct under today's contract. Matching generated bytes or
test success alone cannot waive a dependency. No scope, registry or validator
is changed by INT.2.

| Option | Smallest useful form | Necessary correctness condition | Measurement before expansion |
| --- | --- | --- | --- |
| Owner-specific build recipe | Extract a real owner build boundary from shared registration | Track compiler/tool identity, flags, linkage, observer and configuration paths actually affecting that owner | Number of unrelated versus semantic successors avoided; review effort and native renewals |
| Scoped fixture generation | Explicit generation inputs or a separately owned generator for an existing consumer | Include every helper, metadata/layout rule, reference wrapper and code-generation option; retain adversarial helper-edit invalidation | Same fixtures under changed relevant/unrelated helpers; false-negative/false-positive invalidation counts |
| Consumer dependency inventory | Reviewed explicit dependency closure beside the current owner | Never infer absence of dependency solely from unchanged output or convenient file boundaries | Reviewable closure size, transition fan-out and maintenance time |
| Shared immutable source identities | Reuse stored bytes/digest identities, preserving each contract's dependency edges | No cached successful validation across changes; original contracts remain replayable | JSON size, parse/hash/Git time, cold replay cost and diff readability |
| Derived index/normalization | Disposable lookup/diff view of existing registries | Existing registries remain authority; index cannot approve observations or omit history | Repeated lookup/review bottleneck demonstrated before new infrastructure |

Use invocation-local batching already implemented by CPU.3f. A new persistent
cache or framework is not justified by registry size alone. The decisive
measurements are transition causes, active-claim fan-out, reviewer effort,
runner minutes consumed by actual renewals, cold replay time, missing-history
frequency, and false-negative tests under relevant semantic/observer/build
mutations. No relevant source dependency may be removed for convenience.

## Supplemental correction: crossing-load scope

The immutable INT.1b matrix contains an internal disagreement: CPU-19 describes
implemented managed crossing-load handling, while MEM-08 describes the
accessible-cross-row rejection and missing MEM-Q11 implementation. Source and
actual current claim scope resolve it in favor of the narrower statement.

`forge_rt_resolve_process_scalar` returns storage only when one non-stack segment
contains the full access. `forge_rt_report_scalar_boundary` sets
`FORGE_RT_UNSUPPORTED` when all requested bytes are accessible but the scalar
crosses rows. Partly inaccessible accesses report the first failing byte.
[Current resolver](../../../../runtime/src/core/guest_memory.cpp) and
[CPU.3e scope](../../cpu3e-implementation.md) agree with the retained
`managed-crossing-rejection` observations. MEM-Q11 accepted the direction for
future loads; it did not implement their success. INT-R014 records this
correction without rewriting either audit. Crossing stores, RMW and atomic
expansion remain separately restricted and unqualified.

## Validation and limits

| Check | Result and boundary |
| --- | --- |
| Existing CPU structural check against `9f292d0` | Passed; no execution inferred. |
| Existing resource historical inventory | Passed eleven captures and preflight rejection with original failures preserved. |
| Existing IO historical inventory | Passed twelve receipts; original failed closure observation preserved. |
| Existing FS applicability inventory | Passed historical validation; all 24 current applicability results changed. |
| Existing resource applicability | Exit 0 with all eleven records changed. |
| Existing IO required-current applicability | Exit 1; all required native/model current profiles unavailable under changed source scope. |
| Existing CI.4c archive validator | Exit 0 for zero experiments/interpretations/runner minutes; no lifecycle qualification. |
| Existing EXEC retained-reference comparisons | Eight commands passed, forty comparisons each; no new execution. |
| Local hosted memory replay attempts | Blocked by exact hosted-context requirement, exit 1; actual hosted reports preserved as the original results. |
| Existing source applicability functions | Baseline managed/ordinary changed; CI.4c tested producer unchanged at actual INT.2 parent. |
| ZIP digest and producer inventory inspection | Ten downloaded ZIPs match API digests; original producer/run/attempt identities retained. |

No native program, broad campaign, dedicated workflow, rerun, new application or
sanitizer run was executed by this reconciliation. Already-running main/PR CI is
not INT.2 runner consumption. Historical checks do not authenticate unretained
binaries beyond their existing receipt scope. CI artifacts can expire; the
immutable IDs, digests and existing replay interface above identify the evidence
used, and missing future downloads must be reported as unavailable.

## INT.2a chronological addendum

This later observation preserves the earlier 18:35 EST cutoff above. On the
subsequent API inspection (2026-12-10 00:01 UTC, December 9 19:01 EST),
[main run 48426558754](https://github.com/RecastIR/forge/actions/runs/48426558754)
had completed successfully at 23:54:48 UTC, attempt 1. Its actual tested revision
is `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`, independently recorded by its
native producers and regression report. All sixteen jobs succeeded, including
macos-dev, macos-sanitize, macos-presets, Windows/reference stages and the
[regression gate](https://github.com/RecastIR/forge/actions/runs/48426558754/job/148770616570).
No later applicable run appeared in the inspected recent-run inventory.

The original regression archive `16348013329`, Dev archive `16345589654` and
Sanitize archive `16348302669` were downloaded, fully digest-verified and selected
into existing owner retention. Their complete metadata and retained members are
in [evidence preservation](evidence-preservation.md). Original archive and
selected package identities are distinct. Main's own `coverage.json` reports
revision/run `48426558754-1-cc591629aa864ebe3d7fdba9ea71fc079ccfc401`, target
`macos-arm64`, ordinary gate and named acceptance passed, zero validation
errors, 93 fixtures and 75 enabled cases. Its original ordinary acceptance list
contains the same thirteen exact claims above, all qualified. Its managed report
contains the same five exact qualified claims with both required captures.
All eighteen active observation contracts use their `.ci4c1.v1` successors;
the old `.memg10ci.v1` records remain historical and are not relabeled.

Both main native receipts are Debug, with distinct Dev/Sanitize preset and
instrumentation identities. Each JUnit inventory reports 79 tests, zero failures
and zero skips, and preserves the relevant MEM.G10 and guest_process test output.
The original environment/toolchain inventories remain in the producer records.
`generated_objects_sanitized` is false. The original bound runtime/harness/compiler
sanitizer configuration is not a claim of instrumented generated guest objects.

This discharges the **previously outstanding exact-main ordinary CI acceptance
at `cc59162` for those bounded claims**, separately from source-current CI.4c
evidence. It does not rebind old observations, qualify this documentation PR's
future producer, create another retirement matrix cell, qualify general ISA or
CPU.3f native randomized campaigns, admit concurrent guest execution, establish
complete sharing or cleanup-failure behavior, or prove application compatibility.

The existing CI.4c archive validator was run again and returned exit 0 with
zero experiments, environments, interpretations and runner minutes. The ordinary
input artifact is still preparation only. C02–C04 and lifecycle research remain
provisional; no research dispatch or rerun occurred.

Separately, [INT.1b run 48425406448](https://github.com/RecastIR/forge/actions/runs/48425406448)
at PR head `2132dfff` finished with failure. Its Sanitize log records
`compilation_scalability_summary` timing out at 30.05 seconds, with one failed
CTest out of 76; `/bin/ps: Operation not permitted` also appears, but this
co-occurrence alone is not a proven root cause. Regression acceptance failed
with missing full-suite evidence and a failed managed gate. These original logs
are retained. The successful main run is not a substitute publication result
for #96. Repair/rerun/merge authorization remains outside this evidence task.

### Durable support for the original INT.2 conclusions

The original eight comparison JSON outputs, full four native inventories,
Windows/Wine records and exact source closure are now durably retained under
the existing EXEC evidence directory. All eight were reproduced offline with
40 matches and exact byte equality; no expiring artifact is a replay prerequisite.
All native records and scenario inventories remain complete. Seven negative
controls fail the comparator and four coherent identity substitutions fail the
mandatory comparison with their pinned original result. The standalone
comparator's historical-selection limitation is explicitly documented; it is not
silently described as enforcing an expected producer or reference by itself.

The supporting CPU owner package preserves complete original report inventories,
native test/producer receipts and applicability outputs. It supports historical
inspection and integrity, not full offline hosted owner requalification with
omitted executable/object payloads. No hosted execution context was spoofed.
Existing resource/IO/FS evidence remains in its owner location with original
failed outcomes and current source limitations unchanged.

## INT.2b publication-status addendum

This observation supersedes only the earlier live CI cutoff, not any original
result or producer identity. At **December 9, 2026, 21:04:48 EST /
2026-12-10 02:04:48 UTC**, the three PRs remained draft/open/unmerged at the
reviewed heads and main remained `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`.

| Revision / publication | Run and attempt | Actual tested producer | Observed outcome |
| --- | --- | --- | --- |
| Main `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | [48426558754](https://github.com/RecastIR/forge/actions/runs/48426558754), attempt 1, push | Same exact main commit | Passed: all 16 jobs. Existing bounded qualification meaning above is unchanged. |
| #95 `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a`, base `9f292d082051d93e8e5ef4d34335fce8ecc363fc` | No pull-request run returned; reviewed commit contains `[skip ci]` | No execution observed | Not run; applicable publication requirements remain to be established. |
| #96 `2132dfffb85b8f19c5fbd5c8d060067eccb885ed`, base `9f292d082051d93e8e5ef4d34335fce8ecc363fc` | [48425406448](https://github.com/RecastIR/forge/actions/runs/48425406448), attempt 1 | `d827b80919cb776dd08b473cc8f2b180ca3be337` from checkout log | Failed: 12 successful, 2 failed, 2 skipped jobs. Sanitize and regression-gate failed. |
| #97 reviewed INT.2a `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf`, base `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | [48438425888](https://github.com/RecastIR/forge/actions/runs/48438425888), attempt 1 | `0476ca01e6f2a508dec56ed28c8ab5f6dc2f8c00` from checkout log | Failed: 12 successful, 2 failed, 2 skipped jobs. Dev and regression-gate failed; Sanitize passed. |

The [#96 Sanitize job](https://github.com/RecastIR/forge/actions/runs/48425406448/job/148739505660)
records `compilation_scalability_summary` timeout at **30.05 seconds**, with
75 of 76 CTest tests passing. Its
[regression gate](https://github.com/RecastIR/forge/actions/runs/48425406448/job/148759267894)
failed ordinary acceptance for missing full-suite evidence and managed-memory
acceptance. These remain failures at their original producer.

The [#97 Dev job](https://github.com/RecastIR/forge/actions/runs/48438425888/job/148785348707)
records the same test timing out at **30.02 seconds**, with 78 of 79 CTest tests
passing. Its independent CPU target/control steps also failed: the log reports
missing `build/dev/producer.json`, followed by
`ValueError: independent control lacks forge-baseline/cpuq_add8`. The
[#97 regression gate](https://github.com/RecastIR/forge/actions/runs/48438425888/job/148803262796)
failed independent CPU-control verification, ordinary acceptance and
managed-memory qualification. This addendum records all those publication
failures without claiming a new production defect or diagnosing their cause.
BUILD.0d owns the recurring compilation-test investigation and correction.

The live repository inventory showed no queued or running workflows and no
published BUILD.0d PR/clearly identified branch. It cannot observe unpublished
work or grant a runner reservation. INT.2b therefore publishes documentation
with `[skip ci]` and requests no workflow or rerun. This updated head has no
passing final-head publication evidence; the failed INT.2a run does not become
its run. After BUILD.0d's validation and authorized integration, establish the
applicable audit publication treatment and coordinate final #97 checks at their
actual head/base/tested merge. Rerunning an older attempt is not evidence for
that later integration.

No qualification predicate, workflow, scheduling, watchdog or source-applicability
registry changes in INT.2b. Architectural approval, a GitHub mergeability flag
or main's successful run cannot discharge another revision's publication gate.
The [integration record](integration-readiness.md) retains each pending action.

## INT.2b architectural acceptance and BUILD.0d coordination

**Historical publication at `b5e32e3fc3e512d07e6232c4e90c124755a95adb`.**

The maintainer accepted D01–D12 on December 9, 2026 EST ([maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)). D09 establishes reporting distinctions and D10 permits investigation, not removal or narrowing of any existing dependency. No historical receipt, source-applicability assessment, original outcome, qualification registry or predicate changes. The previous in-progress or failed run cutoffs remain history. [BUILD.0d PR #98](https://github.com/RecastIR/forge/pull/98), head `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`, has ordinary run [48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159) in progress at finalization inspection. Its results and eventual source-applicability changes are not assumed or independently regenerated here. This documentation-only finalization holds CI for BUILD.0d's priority; all applicable final-head checks remain outstanding. Preserve original producer identity and reassess after authorized integration.

## INT.2b current publication checkpoint

**Heads inspected December 9, 2026, 21:55:12 EST / December 10, 02:55:12 UTC;
BUILD and #97 publication refreshed at 22:02:19 EST / 03:02:19 UTC.**
This updates live publication status only. It does not rewrite any original
producer, result, source-applicability conclusion or required qualification.
All four PRs below are draft, open and unmerged. Main and both audit heads still
match the task-preparation revisions. The intervening #97 acceptance publication
is preserved as the parent of this continuation.

| Publication | Exact inspected revision | Remaining publication obligation |
| --- | --- | --- |
| Main | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | [48426558754](https://github.com/RecastIR/forge/actions/runs/48426558754), attempt 1, passed for this exact main. It qualifies no other head. |
| INT.1a #95 | `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a` | No workflow returned for this head; reviewed publication skipped ordinary CI. Establish its revision-specific publication treatment after BUILD.0d, before separately authorized merge. |
| INT.1b #96 | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` | [48425406448](https://github.com/RecastIR/forge/actions/runs/48425406448), attempt 1, remains failed. Sanitize's 30.05 s compilation timeout and downstream gate failure retain their original tested producer. Resolve applicable publication evidence after BUILD.0d. |
| INT.2a #97 historical execution | `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf` | [48438425888](https://github.com/RecastIR/forge/actions/runs/48438425888), attempt 1, remains failed at tested merge `0476ca01e6f2a508dec56ed28c8ab5f6dc2f8c00`. Dev's 30.02 s compilation timeout and missing-producer/control/gate failures above remain visible. |
| #97 preparation and acceptance publication | Preparation `9d5c1b6a19c83015917cdc4da493b66acdd75c69`; acceptance `b5e32e3fc3e512d07e6232c4e90c124755a95adb` | Both were published with `[skip ci]`; no passing final-head publication is claimed. This documentation continuation keeps the hold. After BUILD and audit integration, reconcile actual main, verify audit identities/owner scope and coordinate applicable final-head checks. |
| BUILD.0d #98 | `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` | [48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159), attempt 1, remains **in progress**, with macOS Dev **failed** and Sanitize running. Native acceptance and authorized integration remain BUILD-owned prerequisites. |

At the latest cutoff, eleven listed BUILD jobs succeeded, including the combined
macOS presets job [148849297491](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148849297491).
macOS Dev [148850135759](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135759)
**failed**; its failed steps are `Run ./.github/actions/native-test`,
`Observe independent CPU baseline, O2 and Unicorn outcomes`, and
`Retain deliberate target failure with independent CPU reference`.
Sanitize [148850135755](https://github.com/RecastIR/forge/actions/runs/48457315159/job/148850135755)
was still running; two listed capture jobs were skipped. The overall run had no
final conclusion. This status observation does not diagnose a new cause or
establish native performance headroom. BUILD.0d / its BUILD.0d.1 follow-up own
the failure investigation and acceptance assessment; INT.2b neither duplicates
that work nor imports the unmerged branch. No workflow was returned for #97's
`b5e32e3…` publication head.

When BUILD's validated correction is explicitly integrated, inspect the actual
merged source-applicability contracts and retain original producers. No
qualification metadata is regenerated here. Neither the local historical replay
nor an eventual BUILD pass supplies #95/#96/#97 revision-specific publication
evidence. Steps 3–11 of the [controlled sequence](integration-readiness.md#controlled-integration-sequence)
remain applicable, with separate audit and #97 merge authorizations outstanding.
