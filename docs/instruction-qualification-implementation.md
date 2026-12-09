# CPU.3b and CPU.3b.1 implementation and validation

The later [CPU.3f scalability pilot](research/cpu3f-implementation.md) measures and
reduces repeated owner/source reads within one validation operation. Its generated
campaigns remain supplemental execution diagnostics; the existing evaluator,
reviewed input domains and named acceptance requirements retain their authority.

For the later managed memory-event consumer, see the
[CPU.3e implementation report](research/cpu3e-implementation.md). It extends this
same association/evaluator system with existing `guest_process` owner receipts,
five bounded claims and separate native Dev/Sanitize baseline/O2 cells. It does
not replace ordinary differential or independent v3 evidence requirements.

## Baseline and scope

Implementation starts from `main` at
[`ba7b67f806896349065ead040185287b59294144`](https://github.com/RecastIR/forge/commit/ba7b67f806896349065ead040185287b59294144),
which contains merged CPU.3a/CPU.3a.1 PR #65 and FS.1 PR #66. The CPU.3a source
audit remains pinned to `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`, and the selected
pilot producer remains `9e6d5b325b09b059ccfb9f59c25bf6e1d9699107`. All 39 audited
instruction-support source identities match the implementation baseline.

The [authoritative contract](instruction-qualification.md) adopts CPU-QD1–12 and
CPU-D9. This change adds test-side associations, validation, reporting and an
ordinary evidence consumer. It changes no production instruction admission,
semantics, execution ABI, memory authority or direct LLVM lowering.

The original CPU.3a report, seven probes, six receipts, capture ledger, source
and support inventories, original producer, comparison policy and supplemental
validation records are unchanged. Its 49 support categories remain historical
audit categories with unknown whole-category qualification. The retained pilot's
2,320 scalar observations and zero observed mismatches are historical results,
not new observations produced by CPU.3b's offline validation.

CPU.3b.1 continues from reviewed PR #68 revision
[`fd9699ef06b71e23b6fabe4bade1fecbb9494d97`](https://github.com/RecastIR/forge/commit/fd9699ef06b71e23b6fabe4bade1fecbb9494d97).
It closes ordinary observation-contract binding, fresh hosted named acceptance,
and precise failure accounting. The original baseline, adopted CPU-QD1–12,
CPU-QI identifiers and bounded inventory are retained. No production compiler or
runtime source, instruction support, fixture input or expected value changes.

The final integration includes `main` at
`4726d08f9c27431ac1067423f9a8346ac30bc6c6`. Its existing BUILD instrumentation
changed `compiler/src/lift/lift.cpp`, one of the historical audit's 39 files.
Consequently, the original inventory still validates at its recorded audit
revision, while its current source applicability correctly reports that path as
changed. CPU.3b.1 preserves the audit and does not refresh or promote it. The
CPU and BUILD Linux validation steps both remain after resolving their insertion
conflict; current main's other changes are preserved.

The first hosted correction run exposed a checkout prerequisite in that merged
BUILD check: a full main checkout does not contain the four original producer
revisions after a squash merge. The existing Linux historical-validation step
now fetches those exact ledger SHAs before replay. Its validation and required
outcomes are unchanged; missing history still fails. The separate native CTest
suite remains hermetic and needs no additional fetch or allocation.

## Implementation decisions

### One companion to the existing case owners

[`qualification-associations.json`](../tests/differential/qualification-associations.json)
contains 10 bounded identities, 53 obligations and 11 associations. Seven
consume the original pilot, two describe exact ordinary-test projections, and one
records the source-established unsupported neighboring form `SHR m32,CL`.
The ADD and SHR instruction claims also reference the ordinary cases as optional
complementary evidence, without duplicating those cases.

The companion owns form scope, semantic obligations and case relationships.
Pilot and differential cases still own inputs and expectations; existing
receipts and execution artifacts own captured outcomes. The compiler has no
dependency on these files or on research tooling.

[`qualification.py`](../tests/differential/qualification.py) checks structural
consistency and derives separate current and historical outcomes. It preserves
individual obligations and configuration rows. Mandatory cases are conjunctive
within their declared obligation/configuration edges, so multiple cases can be
required and different cases can cover complementary configurations. Optional
passes never replace missing mandatory evidence. Applicable contradictions in
additional configurations remain visible and block qualification.

The validator accepts no manually maintained qualification-success field. The
repeatable `--require-qualified FORM_ID` option enforces current qualification for
explicitly named expansions, leaving unrelated existing debt inspectable.
Review still determines whether the selected form scope, effects, references,
equivalence arguments and architectural exclusions are sufficient.

### Reuse execution validation

[`qualification_evidence.py`](../tests/differential/qualification_evidence.py)
is a narrow adapter, not a second execution validator. Full historical inspection
calls the existing CPU.3a.1 ledger validator, including original producer replay,
execution/artifact consistency, applicability and negative controls. Missing
history or retained files remains unavailable evidence. Contradictory retained
records are rejected. The adapter never rewrites receipts or selects whichever
reference happens to agree.

The ordinary cases resolve through the existing manifest and enabled-definition
readers. The standalone CLI has no ordinary execution artifacts to reopen and
reports those evidence cells as missing. An enabled fixture is not an execution
receipt.

The existing `regression-gate` additionally requests a qualification report from
`coverage_report.py` immediately after its normal hosted validation. The adapter
consumes that fresh in-memory result, with exact source revision, native
producer, fixture publication, Wine reference, result digest and distinct
baseline/O2 artifact relationships. There is no trusted summary-file import.
The coverage owner exposes artifact identities only after its existing variant
checks pass; its original coverage and execution requirements are preserved.

Successful complete hosted validation can establish both ordinary observation
claims at Debug/Release × baseline/O2/Wine. Those claims cover the original
fixture inputs and projections only:

| Observation claim | Exact scope |
| --- | --- |
| `x86-64.observation.differential-flag-add` | Six arithmetic flag projections from the existing `flag_add` case; no ADD destination result or full-state claim |
| `x86-64.observation.differential-shift-dword` | The existing `shift_dword` result and four declared flags; no AF/OF or full-register-preservation claim |

A failed owner gate imports no positive ordinary evidence. CPU.3b.1 preserves
validated negative facts at the scope the owner established: fixture/variant
comparison or native-stage failure, shared fixture/build failure, reference
incompatibility, or broader build/producer failure. Missing/skipped evidence is
unavailable. A broader failure is retained in `owner_outcomes` and can fail the
form without manufacturing independent failures in baseline and O2. A fixture
comparison failure does not localize a defect to each projected flag. Original
owner errors are copied before later qualification acceptance errors are added,
so ordinary regression and qualification failure remain separate.

### Conservative applicability

Original receipt scopes and historical outcomes remain intact. Current
applicability separately checks those recorded producer files and broad
production trees, plus an explicit CPU.3b requirement over `.github`, `tools`,
`requirements-build.txt` and `conan`. The additional scope catches changes to
orchestration, instrumentation, LLVM/reference setup and compiler profiles that
the original receipt scopes did not fully cover.

The existing revision helper performs these comparisons. Changes require
reassessment, not a semantic-regression finding. Current-HEAD reports include
staged, unstaged, removed and untracked files in the applicable scopes. Reports
identify the resolved target commit. No dependency graph or automatic selective
requalification is introduced.

### Reviewed obligations

[`qualification-baseline.json`](../tests/differential/qualification-baseline.json)
stores per-form contract digests, not expected values or execution outcomes.
It catches removal or weakening of forms, observations, configuration/reference
requirements, comparison policies and restrictions. A comparison against the
reviewed Git base catches coordinated changes to both the association and local
baseline unless an exact old/new digest transition and reason are recorded.
That record requires review; it does not certify approval. The baseline follows
the existing `CODEOWNERS` convention with `@ziflex` as owner.

CPU.3b.1 extends that footprint to reviewed ordinary observation contracts.
The two existing cases each have one versioned contract in the existing
association document; the ADD/SHR instruction associations and bounded observation
associations reuse those same records. Contracts store identities and semantic
scope, without copying implementation, inputs, expected results or receipts.
The new `qualification_observations.py` helper reads the existing owners and
compares their content identities using the existing SHA-256 helper.

The reviewed source scope includes the complete shared integer assembly file
(initialization, leaf/finish and flag-projection macros), Windows driver and
local input/stream headers, native decimal-pair harness, applicable build rules,
case readers, target/reference observer implementations and exact comparison
helpers. Relevant case definitions are hashed per existing case/configuration,
and the manifest and its input declaration remain with their current owners.
This conservative explicit scope includes the reference runner's transitive
capture/image inputs; it introduces no dependency inference engine.

A changed identity is listed with reviewed and current values. Fresh matching
execution stays visible as an execution outcome but cannot satisfy the obsolete
observation contract. The report derives reassessment/staleness without claiming
an instruction defect. Replacements retain the previous version unchanged and
require exact old/new contract IDs and digests with a reason, alongside the
affected per-form baseline transitions. These records expose intended review;
they do not assert that a maintainer has approved it. Fresh evidence remains a
separate requirement after an accepted transition.

### Hosted CPU-D9 acceptance

The existing `regression-gate` now explicitly selects both bounded ordinary
observation claims using repeatable `--require-qualified` arguments to
`coverage_report.py`. This workflow argument list is the supported PR-visible
selection mechanism. Instruction-support PRs add their actual instruction-form
IDs to it; neither passing observation automatically qualifies its enclosing
instruction. Unrelated historical debt is still reported without becoming an
implicit required claim.

The path passes the owner's freshly validated in-memory result through the
existing adapter, `evaluate()` and `require_qualified()`. There is no imported
asserted-success JSON or alternate status evaluator. Unknown, non-admitted,
incomplete, failed, unavailable, stale and incompatible selected claims fail the
acceptance requirement. Both reports retain selected identities/kinds, derived
obligations and exact failures. Coverage records `ordinary_gate` separately from
the final gate, so ordinary regression success cannot conceal failed acceptance.
The reports remain in the existing artifact even when acceptance fails. No native
job or macOS allocation is added.

The existing differential/executable coverage baselines, enabled cases, fixture
inputs, expected streams and the `differential` CTest identity are unchanged.

## What the initial reports establish

The standalone full historical report was generated successfully with all
recorded source history available. Its seven pilot consumers each derive
historical `partial` qualification: passing projections do not discharge their
remaining obligations. Their current status is `stale` because the conservative
source scope includes the test and orchestration changes made by CPU.3b.

| Report view | Pilot consumers | Ordinary projection claims | Unsupported neighbor |
| --- | --- | --- | --- |
| Structural-only inspection | Evidence not validated; `unqualified` | Definitions only; `unqualified` | Admission `unsupported`, qualification `unknown` |
| Full standalone historical inspection | Historical `partial`, current `stale` | No imported ordinary artifacts; `unqualified` | Admission `unsupported`, qualification `unknown` |
| Fresh successful hosted ordinary validation | Historical pilot validation explicitly not run; `unqualified` | `qualified` for the two exact `observation` claims after all six required configurations pass | Admission `unsupported`, qualification `unknown` |

The hosted row states the evidence-dependent result; the publication PR records
whether the final hosted run actually obtained it. A qualified observation does
not qualify the enclosing ADD or SHR instruction form. Reported claim kinds and
restrictions make that distinction explicit. None of these views promotes the
49 historical categories or establishes an x64 certification percentage.

Remaining gaps include ADD parent/other-register preservation and encoding
equivalence; alias non-destination and flag preservation; input-dependent SHR
AF/OF behavior; sequence helper semantics; and memory store occurrence, full
write sets, faults and partial commitment. Native-store occurrence is not
inferred from a scalar-equivalent optimized stack readback.

## Initial CPU.3b validation

The commands and measurements in this section describe the original CPU.3b
implementation at `fd9699ef`; CPU.3b.1 results are recorded separately below. Research
history was fetched explicitly; no current files were substituted for missing
recorded Git objects.

| Check | Result |
| --- | --- |
| `python3 -B tests/differential/test_qualification.py` | 46 passed; identity, association, observation scope, status/configuration accounting, reviewed-baseline changes and explicit expansion gates |
| `python3 -B tests/differential/test_qualification_evidence.py` | 30 passed; adapter, hosted bridge, provenance/applicability, failure and publication controls |
| `qualification.py --structural-only --format json --base-ref ba7b67f806896349065ead040185287b59294144` | Passed; no historical evidence success inferred |
| `qualification.py --format json` | Passed; seven historical partial/current stale claims, missing ordinary execution evidence, unsupported neighbor retained |
| `python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py` | 27 passed, zero skipped |
| `python3 -B docs/research/test_evidence_revisions.py` | 21 passed, zero skipped |
| `python3 -B docs/research/guest-instruction-qualification/validate_evidence.py` | Passed; all six original outcomes retained, original producer contracts and supplemental controls validated |
| `python3 -B docs/research/guest-instruction-qualification/inventory.py` | 39 source identities and 49 bounded categories verified; all whole-category statuses unknown |
| `python3 -B docs/research/guest-instruction-qualification/validate_sources.py` | 107 historical revision/path identities, 81 pinned links, 38 relative links, 12 decisions and primary-source metadata verified |
| `python3 -B tests/differential/test_manifests.py` | 6 passed |
| `python3 -B tests/differential/test_coverage.py` | 38 passed after integration |
| `python3 -B tests/differential/test_differential.py` | 50 passed; one additional case-insensitive-filesystem control skipped on this case-sensitive filesystem |
| `python3 -B tests/differential/reference/test_runner.py` | 17 passed |
| Changed Python AST and workflow YAML parsing | Passed |
| `git diff --check` | Passed |
| Production source, original CPU.3a evidence, enabled case/manifest and existing coverage-baseline comparison | Unchanged |

Optional upstream content caches were not supplied to `validate_sources.py`;
upstream metadata checks passed, but no new external downloads or cache-content
verification are claimed.

Local `make format-check` could not run because CMake is absent. `make lint` and
`make test CONFIG=Debug` could not run because their required build presets and
toolchains are unprovisioned. These attempts are unavailable checks, not passes.
The publication PR records final-head hosted builds, CTest, sanitizers, formatting,
static analysis, reference jobs and regression-gate results separately from
historical qualification.

### Incremental cost

Local elapsed measurements include Python startup and run serially, without
native instruction execution or network access. Structural reporting was measured
five times; each new test suite three times. These are small local measurements,
not CI wall-time or scalability projections.

| Operation | Median | Observed range |
| --- | ---: | ---: |
| Structural report with reviewed-base comparison | 0.148 s | 0.103–0.158 s |
| 46 accounting/contract controls | 0.183 s | 0.182–0.234 s |
| 30 adapter/ordinary-bridge controls | 1.443 s | 1.362–1.528 s |
| Full historical report, one run | 3.162 s | Single observation |

The three lightweight operations sum to about **1.77 seconds** by their measured
medians. They run in an existing Linux verification job and as three CTest
entries; no dedicated native job or fourth ordinary macOS allocation was added.
Full historical validation remains opt-in. Ordinary report generation reuses
the existing gate's already-required artifact validation and needs no new native
execution. Hosted step timings remain available in the publication run.

## CPU.3b.1 validation

The final local correction was checked after integrating the main revision
recorded above. All synthetic records remain test-only. The full historical
report validates retained observations; it is not a new native capture.

| Check | Result |
| --- | --- |
| `python3 -B tests/differential/test_qualification.py` | 70 passed, including 24 new observation identity/review transition controls |
| `python3 -B tests/differential/test_qualification_evidence.py` | 42 passed, including 12 new failure-attribution controls |
| `python3 -B tests/differential/test_coverage.py` | 46 passed, including eight hosted named-claim/report-preservation controls |
| Structural reports with `--base-ref fd9699ef06b71e23b6fabe4bade1fecbb9494d97` and `--base-ref origin/main` | Passed; both observation contracts apply; the reviewed-head comparison exposes four form and two observation transitions |
| Full historical qualification report | Passed; seven pilot consumers retain historical `partial` / current `stale`; ordinary execution absent in this standalone view; no category promotion |
| CPU.3a validator regression tests | 27 passed, zero skipped |
| Historical evidence revision tests | 21 passed, zero skipped |
| Capture ledger validation | All six original outcomes, producer identities, selected five configurations / 2,320 scalar observations and supplemental v2 controls preserved |
| Support inventory at recorded audit revision | 39 source identities and 49 categories verified; all categories remain `unknown` |
| Support inventory at current HEAD | Reassessment required: upstream BUILD changed `compiler/src/lift/lift.cpp`; this is a source applicability failure, not a semantic failure or a rewritten audit |
| Historical source inventory | 107 revision/path identities, 81 pinned links, 38 relative links and all 12 decision IDs verified; optional upstream caches not supplied |
| Manifest validation and tests | Passed; six tests |
| Differential infrastructure | 50 passed; one existing case-insensitive-filesystem control skipped on this case-sensitive host |
| Fixture shape, reference runner, provider-pair reference and fatal-reference tests | 25, 17, 22 and eight passed respectively |
| Inherited BUILD historical test after restoring exact producer revisions | One test passed, all four retained capture categories validated; no skips |
| Changed Python syntax at the Python 3.9 grammar, workflow YAML, relative documentation paths, all CPU-QD/CPU-QI IDs, `git diff --check` | Passed |
| Production sources, original CPU.3a artifacts, ordinary inputs/expectations and coverage baseline relative to integrated main | Unchanged |

Local `make format-check` remains unavailable because CMake is not installed.
`make lint` and `make test CONFIG=Debug` stop at the existing missing-preset
checks. These are unavailable local checks, not passes; final-head hosted
quality, native Dev/Sanitize, reference and regression results are recorded in
PR #68. No intentionally failing workflow is published to demonstrate rejection.

### Correction cost relative to CPU.3b

Three serial wall-clock samples per operation were measured on the same local
host, including Python startup. The original measurements use an isolated
checkout of `fd9699ef`; corrected measurements use the integrated correction.

| Operation | Original median | Corrected median | Difference |
| --- | ---: | ---: | ---: |
| Structural report and reviewed-base comparison | 0.182 s | 0.140 s | -0.042 s |
| Accounting/contract controls, 46 to 70 tests | 0.239 s | 1.862 s | +1.622 s |
| Evidence-adapter controls, 30 to 42 tests | 1.400 s | 1.989 s | +0.590 s |
| Existing coverage suite, 38 to 46 tests | 1.999 s | 2.812 s | +0.813 s |
| Three CPU.3b structural operations combined | 1.821 s | 3.992 s | +2.170 s |
| Including the existing coverage suite | 3.820 s | 6.803 s | +2.983 s |

These small local samples do not estimate end-to-end hosted runtime. The
correction adds no native execution or hosted job. The two observations share
the existing Debug/Release baseline/O2/Wine evidence; expanded hermetic controls
run in the already registered CTest suites and existing Linux validation step.

Independent review corrected two integration details before publication: the
reviewed source scope now includes transitive reference capture/image inputs,
and the adapter snapshots original owner errors before the acceptance path adds
its own failures. Negative controls exercise both. Shared assembly initialization
and projection helpers, case definitions, manifests, native/reference observers
and comparison changes all require explicit reassessment, even with otherwise
consistent fresh successful records.

## Self-review and limits

Independent implementation review found and corrected two accounting errors
before publication: a failed supplementary configuration could be ignored, and
a target configuration could be mislabeled with a reference variant. Focused
negative controls now reject both. Review also identified that definition-only
ordinary associations were insufficient to demonstrate actual evidence reuse;
the fresh hosted bridge supplies that bounded consumer.

Synthetic records are explicitly confined to validator tests. They are not
published as instruction evidence. Baseline changes and structural success do
not establish truthful semantic scope, sufficient oracle independence or valid
architectural exclusions; maintainer review remains responsible for those
judgments.

Generated native payloads and ordinary hosted artifacts retain their existing
retention limits. Recorded identities and validated text observations are not
cryptographic execution attestation. CPU.3c still owns independent reference
execution after target failure and additional observations; CPU.3e owns concrete
fault/retry qualification. No new execution-state or memory-ordering policy is
introduced.

### Memory and resource safety

Production owners, borrows and lifetimes are unchanged. The implementation reads
existing records and Git objects; the existing historical validator owns and
cleans its temporary producer snapshots. New hermetic controls use disposable
temporary directories. Hosted qualification borrows the coverage owner's fresh
validated in-memory result and writes a separate report; it does not execute
guest code or acquire production runtime resources. Native sanitizer evidence
belongs to the ordinary hosted run and is not replaced by Python test success.
