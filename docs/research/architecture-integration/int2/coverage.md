# Validation, omissions and resource consumption

## Scope

**Current acceptance:** D01–D12 are approved within their exact scopes and all
fifteen owner amendments are finalized. The sections below preserve the original
INT.2, INT.2a, preparation and connector-only publication cutoffs. Current resumed
checkout validation is recorded at the end of this report; older pending-status
and environment limitations are historical, not current gates.

### Original INT.2 scope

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

## INT.2a validation and publication

INT.2a is the focused evidence-preservation follow-up to reviewed `e4edf297`.
The earlier INT.2 results and `[skip ci]` publication history above remain
historical facts. This follow-up updates the nine requested reconciliation
documents, adds evidence-preservation.md and retains evidence in existing EXEC
and CPU locations. It does not change any production source, ABI implementation,
qualification predicate/registry, workflow, independent audit snapshot or
canonical owner proposal pending approval.

| Check | Actual result / limitation |
| --- | --- |
| Artifact availability and complete-byte verification | All ten original artifacts available and unexpired; all ten match fresh API sizes/digests. Three subsequent-main artifacts downloaded and verified. |
| Exact retained inventory | Four ZIPs, 815 directly inventoried members; full 166-file native runs and complete five-report original regression ZIPs preserved. All per-member and package hashes checked. |
| Eight original results | Original JSON bytes retained separately from new replay outputs; no regeneration or summary substitution. |
| Clean offline comparator replay | 8/8 passed, 40 matching observations each; every result byte-identical to its original. Only documented retained files/source closure present; no artifact download or hosted-context impersonation. |
| Existing v3 owner scenario replay | Four native runs each pass 36 records / 18 scenario contracts / 196 input occurrences. No native executable run. |
| Bounded negative controls | Eleven complete-procedure rejections: seven by the unchanged comparator, four by pinned original-result `cmp`. Standalone comparator identity limit explicitly retained. |
| Subsequent CI reconciliation | Exact-main run 48426558754 attempt 1 passed all 16 jobs and its bounded ordinary/managed named acceptance. INT.1b's own failed Sanitize/regression run remains unresolved. |
| CI.4c retained research | Existing validator exit 0 for zero experiments/environments/interpretations/minutes. No lifecycle qualification inferred. |
| Audit integration simulation | No conflicts; exact independent audit directory identities and all reviewed INT.2 owner changes preserved. No branch/PR merged. |
| Independent evidence review | Rechecked all 13 source archive digests, 705 selected artifact members, 815 retained member hashes, complete native inventories and eight original/replay pairs; requested and verified inclusion of replay-output archive checksums. |
| Architectural acceptance | Twelve precise material scopes pending; no approval reference/date invented, no owner status promoted. |
| Application and INT.3 work | 132 capability rows and six conditioned slices preserved; no candidate build, roadmap or new track. |

Evidence plus provenance, replay results and checksums occupies **6,787,075
bytes (6.473 MiB)**. Original artifacts reverified:
89,982,163 bytes; additional downloads: 44,932,868 bytes. Final package-selection
pass used 1.254399 seconds wall / 1.156161 seconds process CPU, 94,164 KiB peak
RSS. Eight comparison subprocesses used 0.925223 seconds wall / 0.921177 seconds
child CPU. Four owner replays used 0.194280 seconds wall. Eleven comparator
controls used 0.989053 seconds wall. The full identified replay/control interval
was 2.594771 seconds wall. These measured phases are not total task wall-time
claims. Full commands/outputs and environment limits are in the owner validation
record linked by evidence-preservation.md.

**Dedicated hosted experiments/reruns: 0. Local native executions, candidate
builds and broad campaigns: 0.** Historical runs inspected here are not charged
as new INT.2a executions. Ordinary PR publication is separate: this task permits
ordinary checks but does not authorize dedicated experiments or reruns. Its
actual run/revision/results and runner usage must be recorded after publication;
pending, failed or skipped checks are never represented as passed. At this local
prepublication checkpoint no INT.2a hosted allocation has been requested.

Remaining review/integration requirements are explicit maintainer approval of
the twelve scopes, scoped canonical finalization, audit publication/merge
authorization, reconciliation with actual integrated main, applicable checks and
separate INT.2 merge authorization. PR #97 stays draft and unmerged.

### INT.2a document and dependency verification

The focused integrated check passed: 14 reconciliation deliverables, all 30
originals and 23 items, 12 decision IDs/dispositions, exact original severity and
confidence, 132 capability IDs with every reviewed row byte-preserved, 26
scenarios, and both acyclic dependency graphs (26 register edges and 46 planning
edges). All 169 local links/fragments and 120 immutable references to 36 Git
objects resolve. The complete PR scope is 36 documentation/evidence files:
14 reconciliation files, 15 original owner amendments and 7 new owner evidence
files. The INT.2a delta changes no canonical owner file. Original JSON finding
and item bytes are retained; the new readiness section is additive.

The exact shell block published in evidence-preservation.md was independently
executed from a second clean temporary directory and passed all eight comparator
calls and byte comparisons. This additional instruction-verification run used
1.204583 seconds wall / 1.204564 seconds child CPU. The integrated
document check used 0.511021 seconds wall / 0.241385 seconds self
CPU / 0.254263 seconds child CPU. These inexpensive checks are separate
from the preserved first replay/control measurements. An initial narrow
capability parser omitted two taxonomy prefixes; using the full exact-ID grammar
confirmed all 132 rows without editing any capability. `git diff --check` and
all six retained-file checksum checks pass. No native build or broad test suite
was required for this documentation/evidence-only delta.

## INT.2b preparation validation and resources

**Historical preparation at `9d5c1b6a19c83015917cdc4da493b66acdd75c69`,
before explicit acceptance.** The following records its actual observations;
the accepted finalization and resumed-checkout results follow separately.

INT.2b prepares acceptance and controlled integration from reviewed
`7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf`. It does not infer architectural
approval from the task, evidence-review outcome or CI. All twelve current
decision records identify the exact recommended scope, null accepted scope /
approval reference / date, conditions/exclusions, separate implementation and
qualification obligations, empirical questions and existing authoritative
owners. The fifteen owner documents remain unchanged while approval is absent.

### Evidence integrity and exact documented replay

The shell block in [evidence-preservation.md](evidence-preservation.md) was
extracted unchanged and executed from the repository root with `bash -x`, with
inherited `FORGE_*` and `GITHUB_*` variables removed. The exact extracted block
has SHA-256
`8a911295c81d9caec3f2dc31e5d04df63a411593a52390962e347d9cd61a93cd`.
It uses a clean temporary directory and only committed retained evidence and
historical source prerequisites. No native executable or hosted artifact
download is part of that procedure.

| Check | Result |
| --- | --- |
| Retained package identities | Four ZIP sizes/digests and exact member sets pass: retirement 677, historical sources 26, supporting 60, original replay 52; total 815 members. |
| Top-level and source identities | All six committed checksum entries, 24 historical source Git blob IDs and two raw producer commit IDs pass. |
| Complete original regression archives | All three retained complete ZIP digests and all 15 nested original report-member hashes pass. |
| Historical comparison matrix | 8/8 pass, each with 40 matches and 36 native records; every new output byte-identical to both its original INT.2 output and retained INT.2a replay. |
| Post-replay integrity | All 703 extracted retirement/source members rechecked; all seven retained files unchanged before/after. Original negative-control outputs preserved; controls not rerun. |
| Audit preservation | Reviewed INT.1a tree `8aa97ac5f7232dba8c58e892b216721878f6d860` and INT.1b tree `fbdadf7ee34534ce620316b427f083c69eeea9ff` match exactly. Neither audit branch or directory edited. |

The machine-readable `int2b.offline_replay` record in
[reconciliation.json](reconciliation.json) retains the four package/seven file
identities, eight original/new output digests, procedure identity, results,
resources and limits. The original owner packages, preservation JSON, validation
JSON and checksums are not rewritten. The original comparator's historical
selection limitation remains: verify package/member identities and compare
against the pinned original result. Historical replay does not establish
current-source native qualification or recover omitted original container
archives. No additional comparator or evidence framework was introduced.

### Document, authority and integration checks

The bounded check compares all previous JSON fields with reviewed INT.2a,
including every original finding/item and the complete historical `int2a`
checkpoint. It verifies current acceptance-field completeness and consistency
with the Markdown scope/obligation tables, all capability IDs and byte-preserved
rows, scenarios, both dependency DAGs, owner paths, audit tree identities,
Markdown tables/links/fragments, immutable Git source references and diff scope.
The one-off document check remains outside the repository; it is not a
qualification validator or another architectural authority.

The integrated document check **passed** with no warnings or errors:

| Check | Verified result |
| --- | --- |
| Prior register preservation | All 15 prior top-level values unchanged, including 30 originals, 23 items, severity/confidence, reverse links and the complete INT.2a checkpoint. |
| Current decision records | All 12 unique D01–D12 records match the Markdown scopes/obligations and keep null acceptance fields; authoritative owners resolve. |
| Capability and scenario preservation | All 132 capability rows byte-identical to reviewed INT.2a and exact IDs match immutable #96; all 26 scenarios and their complete document unchanged. |
| Dependencies | Original 26-edge reconciliation DAG and 46-edge typed planning DAG unchanged and acyclic. |
| Owners and historical data | All 15 canonical owner documents and seven retained evidence files byte-identical to reviewed INT.2a; both audit trees match. |
| Scoped documentation references | 286 local links/fragments and 271 immutable references to 35 distinct Git path objects resolve. Other external URLs enumerated, not generically crawled. |
| Formatting | Valid JSON, consistent Markdown table widths/newlines, and `git diff --check 7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf` pass. |
| Publication scope | Exactly 11 documentation/JSON paths: ten in the existing INT.2 directory, including the new readiness record, plus pending-status navigation in docs/README.md. No owner contract, evidence package, audit snapshot, code, workflow, test or qualification registry changes. |

The one-off command was
`python /workspace/scratch/77132f011402/int2b-evidence-check/validate_documents.py`.
It used 0.586156901 seconds wall, 0.396534358 process CPU and 0.198908 child CPU,
with 30,012 KiB maximum RSS. Its scope and limitations are retained under
`int2b.document_validation` in the machine-readable register. A final narrow
link/whitespace pass after inserting this measured record checks the publication
tree; it does not repeat historical replay or add native work.

Independent canonical review checked all fifteen finalization locations,
including incompatible older tables/global statuses. It found and corrected a
missing PATCH owner in D02 and an analytical-map link incorrectly listed as a
canonical owner in D12's new JSON. A one-off evidence check initially expected
internal ZIP checksum files; inspection established that the existing
`int2a-preservation.json` owns the exact member inventory, and validation used
that unchanged manifest. No historical evidence or acceptance predicate was
modified to make a check pass.

The [readiness record](integration-readiness.md) preserves all eleven integration
steps and separates four statuses. Actual-main reconciliation and final accepted
owner consistency cannot be completed before approval, BUILD.0d integration and
the independently authorized audit merges. The historical conflict-free
simulation is not counted as those actual operations. No PR was merged.

### Measured resources and deliberately unperformed work

| Measured phase | Wall seconds | CPU seconds | Maximum RSS |
| --- | ---: | ---: | ---: |
| Exact published shell procedure, including extraction, checksums, eight comparators and eight original-result comparisons | 0.991192415 | 0.989376 child CPU | 22,124 KiB child maximum |
| Integrity/replay coordinator, including the preceding shell interval | 1.123740546 | 0.130334507 process CPU | 22,124 KiB |
| Separate nested original-regression archive verification | 0.125647919 | 0.125645169 process CPU | 38,048 KiB |

The coordinator's wall interval includes the shell replay; do not add those as
disjoint phases. These are measured bounded checks, not total task duration.
No C++ formatting/lint, compiler/runtime build, sanitizer execution or native
test suite was run: this delta changes documentation only, and the task requires
bounded local validation without additional native work. Markdown/JSON and
whitespace checks are recorded above. The recurring compilation timeout was
not reproduced or investigated in INT.2b; BUILD.0d owns that work.

**New INT.2b hosted allocations, ordinary workflows, dispatches, reruns, native
executions, artifact downloads, application builds and additional tracks: zero.**
Documentation publication uses `[skip ci]` to preserve BUILD.0d's runner
priority. Final-head ordinary checks remain outstanding, not passed.

The live CI inspection only reads historical runs. Its final allocation counts
also complete the earlier INT.2a in-progress accounting, without changing the
earlier cutoff: run 48438425888 assigned 14 jobs and consumed 5,462 aggregate
observed job-seconds, of which 4,579 were macOS job-seconds. Main run 48426558754
had 16 assigned jobs / 5,927 job-seconds / 4,941 macOS job-seconds; #96 run
48425406448 had 14 / 5,993 / 5,126 respectively. Skipped jobs with no runner are
excluded. These start/end elapsed sums are neither CPU nor billed time, and
none is new INT.2b consumption. Exact failures and producers are in the
[publication addendum](qualification-reconciliation.md#int2b-publication-status-addendum).

## Historical INT.2b connector-only finalization checkpoint

Published at [`b5e32e3`](https://github.com/RecastIR/forge/commit/b5e32e3fc3e512d07e6232c4e90c124755a95adb).
The following is the original session report; its checkout/replay limitation is
superseded by the resumed local validation below. Its measurements and original
cutoff remain historical.

The preparation results above are historical. On December 9, 2026 EST the
maintainer [explicitly approved D01–D12](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
within their documented scopes, conditions and exclusions, against preparation
head `9d5c1b6a19c83015917cdc4da493b66acdd75c69`. All fifteen owner amendments are
finalized: thirteen material owner amendments and AM13/AM15 factual scope/evidence
clarifications. No production or qualification requirement is changed.

The finalization session has GitHub connector access but no executable local
repository checkout. A read-only `git ls-remote https://github.com/RecastIR/forge.git HEAD refs/heads/research/int2-architecture-convergence`
attempt failed because the container could not resolve github.com. The
following bounded checks were performed on pinned text and Git objects using
in-memory JavaScript comparisons and GitHub Git-data reads. No permanent
validator or additional qualification mechanism is introduced.

| Check | Actual result |
| --- | --- |
| Approval completeness | 12/12 accepted; exact recommended scopes, exclusions, owner paths, implementation/qualification/empirical obligations unchanged; acceptance reference and date present. |
| Original finding/item preservation | 30 findings, 23 reconciliation items; all original fields preserved except the scoped canonical-correction disposition/status updates. INT.2a checkpoint and original replay records unchanged. |
| Capability and scenario preservation | All 132 capability rows byte-identical; all 26 scenario walkthroughs and index/body byte-identical, with an updated status preface. |
| Dependencies | 26 register and 46 planning edges retain their endpoints and are acyclic; the first-file decision annotation now reflects D08 acceptance. |
| Audit object identity | Both immutable audit directory trees match their reviewed IDs; no audit file or ref changed. |
| Retained historical evidence | Seven evidence-file blob IDs and sizes match INT.2a and preparation; no package, original output, replay output, checksum or provenance edited. |
| Owner-document review | All 15 owner documents inspected and amended; no remaining INT.2 proposed headings or pending-maintainer markers in those sections. Earlier BUILD identity and assembly rules, ARCH Alternative D prerequisite, RTP cardinality and frozen-pair roadmap, IO partial approval and PATCH status reconciled. |
| Documentation links | 1,468 relative inline owner paths, 596 owner-to-owner fragment references, 346 relative report/index paths, 98 report-to-report fragments, and 16 references to renamed owner anchors checked; no errors or warnings. Twelve compatibility anchors preserve older inbound references. |
| Register and map | Valid JSON; 15 amendment IDs and 12 distinct approval IDs present in the Markdown maps. |
| Publication | Documentation-only tree assembled from exact reviewed preparation parent; scope, all unchanged leaf objects and preservation verified before guarded branch update. No merge. |

Measured tool-inclusive wall intervals: register/graph checks 1.183 s,
historical Git-object checks 3.788 s, owner link checks 2.866 s, and
report/index link checks 2.246 s. These are elapsed intervals including connector
fetches, not CPU time, whole-task duration or runner use.

**Not run in this finalization session:** fresh execution of the documented
offline replay, decompression and member rehash, checkout-based full
`git diff --check`, C++ formatting/lint, builds, native qualification,
sanitizer tests, or hosted ordinary workflows. The earlier INT.2b preparation
actually replayed all eight comparisons with 40 matches per cell and byte-identical
original/replay outputs; these records and all underlying retained bytes are
preserved, but are not new execution results. A fresh checkout replay and
applicable final-head checks remain outstanding. No native behavior or
qualification change follows from documentation acceptance or Git-object equality.

BUILD.0d [PR #98](https://github.com/RecastIR/forge/pull/98) at
`fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184` had ordinary
[run 48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159)
in progress at inspection. INT.2b uses `[skip ci]` for this publication,
without changing workflows, predicates or required checks. Zero new hosted
allocations, workflows, reruns, native experiments or candidate builds
requested. The accepted integration boundary and all outstanding gates are
in [integration readiness](integration-readiness.md).

## INT.2b resumed checkout finalization

The executable checkout is available for this continuation. It retains the
reviewed INT.2a evidence, preparation `9d5c1b6…` and the published connector-only
acceptance checkpoint `b5e32e3…` as distinct history. The continuation reconciles
the latter publication before updating the same PR; it does not replace or
relabel that session's observations. Current machine-readable records reside in
`int2b_finalization`; `int2a`, preparation `int2b`, and
`int2b_published_acceptance` retain their respective historical meanings.

All twelve acceptance records carry the exact approved scope, reference/date,
conditions/exclusions, implementation and qualification obligations, unresolved
empirical questions and existing owners. All fifteen canonical amendments are
finalized, including earlier conflicting clauses rather than only appended
status labels. No entire earlier ARCH3, BUILD, RTP, IO or PATCH proposal register
is accepted beyond the named scope.

The reconciliation preserves all 30 original findings and their original
severity/confidence/conclusions/provenance, all 23 item identities and all twelve
decisions. Current canonical-correction dispositions reflect acceptance only.
All 132 capability IDs/order and all 26 scenarios remain. Eighteen capability
rows discharge or clarify only the approved decision scope; their exact
before/after dispositions and reasons are recorded in the existing JSON register.
The other 114 capability rows remain byte-identical to preparation. No row is
promoted to implemented or qualified. Both dependency graphs preserve their
26 reconciliation edges and 46 typed planning edges, endpoints and classes;
accepted decision gates are distinguished from still-open consumer mechanisms.

### Fresh historical replay and preservation

The exact unchanged shell block in [evidence preservation](evidence-preservation.md)
was extracted and executed again with `bash -x` in a clean temporary directory,
after removing inherited hosted-context variables. Its SHA-256 remains
`8a911295c81d9caec3f2dc31e5d04df63a411593a52390962e347d9cd61a93cd`.
The unchanged owner comparator, original packages and original outputs are the
only comparison authorities. Fresh outputs use a separate temporary directory.

| Check | Resumed-checkout result |
| --- | --- |
| Eight historical comparisons | **8/8 pass**, each with 40 matches and 36 native records. Every output is byte-identical to its original result and retained INT.2a replay. |
| Retained packages and source provenance | All four packages / 815 members, six checksum entries, 24 historical source blobs and two raw producer commit identities pass. |
| Nested original regression evidence | All three complete retained original ZIP identities/exact member sets and 15 report-member hashes pass. |
| Post-replay preservation | All 703 extracted retirement/source members rechecked; all seven retained repository files unchanged. Original negative controls and every previous output remain unchanged; no controls rerun. |
| Independent audits | Reviewed INT.1a tree `8aa97ac5f7232dba8c58e892b216721878f6d860` and INT.1b tree `fbdadf7ee34534ce620316b427f083c69eeea9ff` remain exact; neither branch/directory edited. |

Historical data replay establishes
preservation and reproducibility of those observations, not new native execution
or current-source qualification. Derived subsets cannot reconstruct omitted
original containers; package/member identity plus pinned original-result
comparison remain necessary. No comparator or historical evidence framework was added.

### Local validation and resources

A separate one-off documentation check outside the repository verifies accepted
scope/obligation equality against preparation, original finding metadata,
historical checkpoint equality, capability updates, scenario inventory, both
dependency graphs, owner references, immutable source objects, audit/evidence
identities, links/anchors, Markdown/JSON formatting and documentation-only scope.
It is not a qualification validator. The final measured result is recorded in
the current JSON validation entry and the completed check table below.

| Measured phase | Wall seconds | CPU seconds | Maximum RSS |
| --- | ---: | ---: | ---: |
| Exact documented shell replay | 0.923657158 | 0.918895 child CPU | 22,152 KiB child maximum |
| Replay/integrity coordinator, including that shell interval | 1.071506337 | 0.138975104 process CPU | 22,152 KiB |
| Separate result and nested original ZIP verification | 0.188307661 | 0.188282768 process CPU | 38,036 KiB |

Do not add the overlapping coordinator and shell wall intervals. These measure
bounded validation phases, not total task duration. Independent document review
checked the complete canonical changes and reconciled the intervening published
revision. It retained the latter's IO invariant-ledger status, RTP binding-pipeline
domain cardinality, REC D2 dependency status and conditional MEM.3/MEM.4 mapping.
Published fragment aliases remain valid; current links use accepted headings.

No C++ formatting/lint, build, sanitizer or native suite was run for this
documentation-only continuation. No additional native research, ordinary workflow,
rerun, artifact download, application build or development track was requested.
BUILD.0d owns compilation-test reliability and native performance acceptance.
Publication retains `[skip ci]` and leaves final-head ordinary checks outstanding.

### Completed document check

The final consolidated local check passed **241 checks, zero errors and zero
warnings** before inserting this measured report and refreshing live CI status.
It used
`python /workspace/scratch/77132f011402/int2b-finalization-check/validate_finalization.py`
in final mode. The one-off script and intermediate receipts remain outside the
repository; the measured result is retained in `int2b_finalization.document_validation`.

| Check group | Verified result |
| --- | --- |
| Acceptance and obligations | 12 exact approved scopes with complete reference/date, owner and remaining obligation fields; broader registers not promoted. |
| Historical traceability | 30 original findings, 23 items; exact historical INT.2a/preparation objects and five published acceptance checkpoint fields. |
| Handoff and dependencies | 132 ordered capability IDs, 18 documented acceptance updates, 26 scenarios, 26 reconciliation edges and 46 planning edges across seven classes; both graphs acyclic. |
| Owners and preservation | All 15 owner approval citations; seven exact evidence blobs; both exact audit directory trees. |
| Documentation references | 1,911 local links/fragments and 301 immutable Git references resolve. Other external URLs enumerated without a generic crawl. |
| Formatting and scope | 350 Markdown tables / 3,674 rows; valid JSON; `git diff --check` passes; 31 documentation paths only, including one related-owner link correction. |

The check took **2.071540136 s wall**, **1.852265135 s process CPU** plus
**0.246937 s child CPU**, with **37,936 KiB maximum RSS**. The first final pass
found two historical commit objects unavailable locally; fetching those exact
revisions resolved all 17 affected citations without changing their targets.
A narrow post-report link/format/scope pass checks the final publication tree;
historical comparisons and native execution are not repeated.

Independent review covered all fifteen canonical owners and the current
analytical records. Current acceptance is kept separate from the historical
pending status in each earlier checkpoint. Review confirmed no remaining material
scope contradiction, no implementation/qualification promotion, and no INT.3 start.
The live publication record now includes BUILD's failed Dev job and still-running
Sanitize job at 22:02:19 EST; INT.2b does not diagnose or repair BUILD-owned failures.
