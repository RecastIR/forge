# Validation, omissions and resource consumption

## Scope

INT.2 is documentation, architecture and retained-evidence reconciliation.
The branch starts at `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`. Its intended
publication scope is thirteen reconciliation files and fifteen existing owning
documents. No production compiler/runtime behavior, ABI implementation,
qualification registry, validator or workflow is changed. The shared
documentation index is unchanged pending acceptance.

The audit snapshots remain at their reviewed revisions and are referenced
immutably rather than copied into this branch. Neither audit PR is modified or
merged by INT.2. Independent reviewers worked within this one task on bounded
evidence, lifecycle and delivery questions; no additional development track or
native campaign was started.

## Assignment coverage

| Requirement | Recorded result and location |
| --- | --- |
| Complete audit inputs and subsequent changes | [Baseline](baseline.md) pins all revisions, accounts for the sole intervening CI.4c commit's 32 files, and separates unchanged production source from changed observer contracts. |
| All original findings | [Register](reconciliation.json) contains all 10 INT-A and 20 INT-B IDs with exact original severity/confidence, explicit original-specific dispositions and bidirectional mappings to 23 items. Medium-confidence A006/B014 remain Medium. |
| Decision authority | [Decision register](decision-register.md) distinguishes prior accepted direction, prior proposals, assignment authorization, new recommendations, empirical questions and deferrals. All 12 entries identify acceptance status. |
| Qualification reconciliation | [Evidence report](qualification-reconciliation.md) distinguishes producer integrity, observed result, source applicability, execution environment, current status and required observations. Exact ordinary selections and retained failures are preserved. |
| Identity and guest admission | INT-R001/R002/R003/R012/R016/R019 and the BUILD, REC, program, guest, HOST and PATCH amendments distinguish interpretation, proof context, native ownership, startup naming and exact-snapshot reuse. |
| Shared-memory boundaries | INT-R004 and the MEM amendment assign authority across direct/runtime accesses, aliases, storage lifetime, populations, transitions, mixed widths, copies, ordering and quiescence. Mechanism choice remains open. |
| Outcomes and retirement | INT-R005/R006/R015/R023 and the runtime/RTP amendments distinguish primary outcome, seal, returns, retirement, settlement, cleanup, integrity, publication and readmission without competing terminal authority. |
| Providers and bounded I/O | INT-R007/R008/R020/R022 and RTP/IO amendments cover state-domain cardinality, frozen two-image composition, provider failure/retirement and the applicable IO.2a decisions for first synchronous files. |
| Sustainability and portability | INT-R010/R011 measure existing registry expansion and propose vocabulary/restoration documentation and dependency measurements without a new validator or evidence store. |
| Significant missing capabilities | [INT.3 handoff](int3-handoff.md) maps all 132 original capability IDs exactly once, including memory/stack, FP/vector, exception, TLS, multi-image, runtime, I/O, graphics, exhaustion, long-running and deployment gaps. |
| Application-driven delivery | [Application plan input](application-driven-delivery.md) records A0–A7, candidate selection and exact application qualification requirements; no candidate build or execution. |
| Simplification | [Simplification](simplification.md) assesses fifteen mechanism groups, their current obligations, simplest sufficient form, expansion trigger and guarantees. |
| End-to-end validation | [Scenarios](scenario-validation.md) contains all eighteen original walkthroughs plus the eight requested extra cases; each explains ownership, producer/consumer compatibility, failure/retirement, earliest unsupported mechanism and qualification. |
| Dependencies | [Dependency analysis](dependency-analysis.md) has 46 typed edges, 77 nodes, all seven requested classes and no cycle. The register's scoped dependency records are also acyclic. The six requested independent slices retain conditions. |
| Existing canonical ownership | [Amendment map](architecture-amendments.md) records fifteen owning-document changes, acceptance, migration, implementation and qualification obligations. The register is analytical, not a second architecture authority. |
| Publication | Dedicated draft PR only; no audit merge, INT.2 merge, final INT.3 schedule, workflow edit, rerun or new native execution. |

## Structural and independent review results

The independent register/delivery cross-review verified:

- All 30 originals, exact severity/confidence, complete reverse mappings and
  scoped original-specific dispositions.
- All 23 contiguous reconciliation IDs and references to 12 decision entries.
- Matching Markdown/machine-readable item and original-finding coverage.
- All 132 capability IDs exactly once, compared with the immutable INT.1b matrix.
- All 26 scenario sections, including the 18 original walkthroughs.
- All 46 planning edges and all seven dependency classes; the complete graph is
  acyclic, including conditional and delivery-preference edges.
- Every register dependency has a matching typed, nonempty scope. The register
  graph is acyclic, with 19 participating nodes.

Review found and corrected a naming/identity dependency cycle, overbroad
original-finding closure under the aggregate qualification item, conditional
FP/graphics continuation prerequisites, an ambiguous early completion after
unknown settlement, and incomplete scoping of the old blanket MEM.4 provider
prerequisite. It also corrected an obsolete MEM section link. These corrections
preserve single-chain and settlement gates; they do not add capability.

The lifecycle/canonical review checked that selected-function results remain
full width; CI.4c interpretations require retained evidence review and explicit
acceptance; guest finishing cannot reenter after sealing; diagnostic observation
is not early managed completion; and proposals do not silently replace accepted
REC direction. The evidence review checked the narrower R009/R021 closure and
the candidate-specific status of the homogeneous scalar experiment.

Final integrated file, link, revision, whitespace and publication-scope validation
is recorded in the publication verification subsection below. These inexpensive
checks do not establish native correctness or architectural acceptance.

## Existing evidence checks actually performed

| Check | Actual outcome | Meaning and limit |
| --- | --- | --- |
| Existing CPU qualification structural validator at current parent, baseline comparison | Exit 0 | Registry/transition structure passes; no CPU execution and no broader form qualification. |
| Resource historical validation with native requirement | Exit 0 after existing producer restoration | Eleven retained observations: eight successful, three failed; separate checkout CRLF preflight rejection remains. Historical validation preserves all original outcomes. |
| Resource current applicability | Exit 0 with changed-source classifications | All eleven captures are source-changed. Successful classification is not current qualification. |
| I/O historical validation with profiles and model traces | Exit 0 | Twelve retained observations: eleven successful and one failed Windows closure-predicate observation. |
| I/O required-current applicability | Exit 1 | Required profile source scopes changed; no current-profile qualification claimed. |
| Filesystem applicability with native/model requirements | Exit 0 with changed-source classifications | Twenty-four historically valid records: twenty successful and four failed, all source-changed at the current parent. |
| Existing CI.4c archive validator | Exit 0 | Structurally valid empty archive: zero experiments, environments and interpretations. No lifecycle hypothesis qualified. |
| Existing EXEC Windows/Wine native comparator | Eight exit-0 invocations, forty matched observations each | Read-only comparison of already-retained data for two producers, Dev/Sanitize and two references. Successful result/effect/last-error paths only. |
| Managed-memory local replay, baseline and CI.4c artifacts | Two exit-1 refusals | Hosted run/revision context is required. No spoofed context, source rebinding or weakened replay. Hosted gates and artifact provenance were inspected separately. |
| Artifact integrity | Ten downloaded ZIPs, all local SHA-256 values match API digests | 89,982,163 bytes of retained artifacts inspected; no archived native program was executed. |

The bounded evidence-check log contains seventeen subprocess checks: fourteen
returned zero, two were the hosted-context replay refusals, and one was the I/O
current-applicability rejection. Result classification follows each validator's
meaning; exit zero is never equated with universal qualification.

Representative existing commands, with exact producer-specific inputs and
artifact identities recorded in [qualification reconciliation](qualification-reconciliation.md):

```sh
python -B tests/differential/qualification.py --structural-only --base-ref 9f292d082051d93e8e5ef4d34335fce8ecc363fc --format json
python -B docs/research/guest-resource-qualification/validate.py historical --require-native
python -B docs/research/guest-resource-qualification/validate.py applicability --revision cc591629aa864ebe3d7fdba9ea71fc079ccfc401 --require-native
python -B docs/research/guest-io-qualification/validate.py historical --require-profiles --require-model-traces
python -B docs/research/guest-filesystem-qualification/validate.py applicability --require-native --require-model-v2 --target cc591629aa864ebe3d7fdba9ea71fc079ccfc401
python -B docs/research/entry-lifecycle/validate_evidence.py
```

The retirement comparison used the existing
`tests/differential/reference/execution_retirement.py` with its `--compare-native`
argument. Input paths refer to extracted retained observations, not newly run
executables. Producer-specific replay used the exact existing source where
required; INT.2 introduced no validator.

## Deliberately unperformed or blocked work

No compiler/runtime build, new native qualification, randomized campaign,
dedicated macOS workflow, hosted rerun, candidate application execution or new
implementation track was requested. These are outside this assignment, not
successful tests. The existing hosted-only replay restriction was respected.

Ordinary CI does not settle specialized CONC research, complete native CPU.3f
campaigns, compound cleanup failures, unknown retirement, a new guest feature
profile, complete recovery, crossing-load support or an unbuilt application.
The legacy EXEC v2 observations remain source-inapplicable. Generated guest
objects in the inspected sanitizer artifacts were not sanitizer-instrumented.

The immutable INT.1b CPU-19 capability entry overstates current crossing-load
implementation relative to MEM-08. Current scalar resolution rejects accessible
multirow crossings with `FORGE_RT_UNSUPPORTED`; the qualified claim is
`managed-crossing-rejection`. The handoff corrects the assessment without
rewriting either original audit. BIN-02's future extensibility trigger likewise
does not defer the currently applicable guest-admission provenance correction.

Unresolved questions are bounded in the relevant decision, owner amendment,
scenario and handoff entries:

| Question | Smallest discriminating follow-up and admission boundary |
| --- | --- |
| Complete concurrent shared-access mechanism | Choose a candidate after reviewing the whole access inventory; test its actual alias/width/copy/transition/lifetime obligations. Homogeneous scalar evidence applies only to its candidate. Existing single-chain admission remains. |
| CI.4c raw-entry/termination semantics | Execute the existing frozen Windows/Wine lifecycle plan after prerequisite review; retain observer and specimen identities, termination cause, width and loader-worker outcomes. C02–C04 stay provisional. |
| Compound cleanup/retirement outcome | Controlled success+cleanup-error and guest-fault+cleanup-error scenarios, including known-consumed versus unknown outstanding obligations, safe diagnostic access and reuse refusal. No early public completion or guest reentry. |
| New feature/state or continuation consumer | Freeze its admitted instruction/state/ABI/provider profile and the required fault/continuation behavior before implementing or advertising it. No general SEH/CPUID/XGETBV claim. |
| First real application or frozen provider pair | Inventory exact source/binary/imports/stack/feature/data requirements before choosing its bounded implementation and independent observations. No application or multi-image support claim from a planned scenario. |
| Observation dependency precision | Measure relevant scope fanout, transitions, registry/parse/validation cost and omission sensitivity before any narrowing; retain current semantic/observer/compiler/configuration/build dependencies. |

The shared-memory candidate experiments and consumer-driven investigations have
cost bounds in their owner/decision entries, expressed as proposed work rather
than consumed resources. The existing CI.4c plan estimates 103 launches and
58 of a 60-minute runner budget. INT.2 spent none of that budget. Unknown costs
must be measured or approved when the bounded experiment is selected, not
represented as completed qualification here.

## Resource accounting

| Resource | Actual INT.2 consumption |
| --- | --- |
| Newly requested hosted runner executions/minutes | **0 / 0** |
| Dedicated workflows, reruns and retries | **0** |
| New native executions, application builds and randomized campaigns | **0** |
| Retained artifact downloads | 10 ZIPs, 89,982,163 bytes |
| Seventeen bounded local evidence checks | 6.825235 seconds aggregate wall time; 6.849773 seconds aggregate child CPU time |
| Separate source-applicability comparison | 0.351631 seconds wall time; 0.073934 seconds self CPU time; not conflated with child CPU |
| Initial delivery structural check | 0.027197 seconds wall time; 0.025354 seconds combined self/child CPU time |
| Independent register/delivery structural review | 0.013011 seconds wall time; separate corrected capability comparison 0.005027 seconds |
| Integrated document/register/reference validation | 0.372612 seconds wall time; 0.217568 seconds self CPU and 0.212823 seconds child CPU |

These measured subprocess intervals are not a fabricated estimate of total
research wall time, tool latency or previously consumed CI minutes. Existing
hosted runs were read, not requested by INT.2. Independent document reviews
consume no native runner slots and do not authorize other project tasks.

## Publication verification

The integrated local document/register check **passed**. It independently
verified the complete file inventory, original severity/confidence and reverse
mappings, required register fields/vocabularies, decision references, both
dependency graphs, capability/scenario coverage, changed-document links and
immutable Git references, audit tree identities and documentation-only diff
scope. Its result inventory is:

| Check | Result |
| --- | --- |
| Required reconciliation deliverables | 13 present |
| Finding/decision traceability | 30 originals, 23 items and 12 decisions; exact severity/confidence; complete scoped reverse mappings |
| Register dependency graph | 26 edges over 19 participating nodes; acyclic |
| Planning dependency graph | 46 edges over 77 nodes; acyclic; all seven classes |
| Capability/scenario coverage | 132 exact capability IDs with no duplicates; 26 scenarios |
| Local links and fragments | 154 checked in new documents and changed owner text; all resolve |
| Immutable repository references | 120 checked references to 36 distinct Git source objects; all objects and Markdown fragments resolve |
| Other external URLs | 22 enumerated; no generic network link crawl claimed. Primary GitHub run/PR metadata and candidate sources were inspected for the substantive claims. |
| Publication scope | Exactly 28 documentation/JSON files: 13 deliverables and 15 owning documents; no audit files, code, workflows, registries, validators or ABI implementations changed |
| Audit preservation | Both exact directory tree identities match the baseline record |
| Formatting | Valid JSON, consistent new Markdown table widths and final newlines; `git diff --cached --check` passed after correcting one extra EOF blank line |

The first integrated capability parser did not account for the table's titled
linked labels; correcting that parser made the exact-ID comparison pass without
changing capability entries. The staged whitespace check found and removed one
extra blank line at the runtime document's end. No semantic validation was
relaxed. These are one-off document checks kept outside the repository, not a
new qualification framework.

The final remote/source check at **18:35 EST on December 9, 2026** confirmed main
still at `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`, both audit PRs still open,
draft and unmerged at their reviewed heads, and both audit trees unchanged.
Current-main run `48426558754` was still in progress: thirteen listed jobs had
succeeded, with Sanitize and Windows executable reference running. No completed
regression acceptance was available. That cutoff is not a claim about its
eventual result.

Publication uses a `[skip ci]` commit because this assignment prohibits new
native qualification without explicit authorization. It does not change a
workflow or gate. Any skipped/pending publication checks remain unqualified;
the cited earlier runs belong to their actual producers. Before eventual merge,
the maintainer must accept material decisions, preserve both audit snapshots,
reconcile the resulting main and complete applicable publication checks.
