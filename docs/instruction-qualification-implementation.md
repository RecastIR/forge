# CPU.3b implementation and validation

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

A failed owner gate imports no positive ordinary evidence. The adapter reports
that evidence as unavailable and retains the owner's exact failures without
guessing which unvalidated individual variant failed. A bridge failure also
fails the requested check while preserving the original coverage diagnostics.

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

## Local validation

All commands below were run against the implementation checkout. Research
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
