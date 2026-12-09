# Qualification infrastructure sustainability

## Assessment

At the pinned baseline, the CPU qualification design is substantially stronger than a test-count dashboard. It distinguishes instruction forms, semantic obligations, case associations, observation contracts, independent references, native configurations and evidence-derived claims. It also has growing source-coupling and historical-retention costs. The correct response is to measure and narrow reviewed dependencies where sound, not to bypass stale-evidence rejection or infer support from a passing structural check.

Authoritative rules are [docs/instruction-qualification.md](../../../instruction-qualification.md), [docs/instruction-qualification-implementation.md](../../../instruction-qualification-implementation.md), [AGENTS.md#coverage-obligations](../../../../AGENTS.md#coverage-obligations) and the existing [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml) consumers. This report does not change them.

## Baseline accounting

The audit independently counted the committed registries and active associations:

| Item | Count / size at the pinned baseline | Interpretation |
|---|---:|---|
| Registered forms | 26: 6 instruction, 8 sequence, 12 observation forms | Not 26 qualified x64 instructions; form kind and restrictions matter |
| Semantic obligations | 139 | Obligation inventory, not proof of all obligations |
| Retained observation contracts | 207 | Includes historical superseded contracts |
| Active contracts | 18 | Current selected observation identities, not 18 complete application profiles |
| Named required selections | 18 | The workflow selects bounded claims explicitly; debt outside those claims remains visible |
| Source digest entries in retained contracts | 6,685 over 68 unique paths | Historical repeated scope and identity accounting |
| `qualification-associations.json` | 1,549,183 bytes | Association metadata, excluding raw execution evidence |
| `qualification-baseline.json` | 944,066 bytes | Retained reviewed changes/transitions |
| Retained claim changes / observation transitions | 468 / 354 | Audit/history volume rather than implementation breadth |

Sources: [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json), [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json), [tests/differential/qualification.py](../../../../tests/differential/qualification.py), and [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml). The older CPU.3f prose count of 161 retained contracts is historical; substituting it for the pinned count would understate current metadata growth.

All eighteen active contracts had unchanged recorded source digests in the audit's structural check. Each binds broad shared files including root `CMakeLists.txt`, `cmake/llvm.cmake`, `tests/CMakeLists.txt`, shared operand support and `pe_layout.py`; individual scopes contain roughly thirty to thirty-nine files. Unchanged digests establish applicability of the recorded contract inputs, not the existence of current native observations.

The local `--structural-only` command passed in 0.451 s wall time and 0.405 s child CPU. Its output of 25 unqualified and one unknown form had **no execution inputs**. It is not a hosted qualification failure and cannot be used to erase separately retained native evidence. The audit deliberately does not compute a single percentage of completion.

## Independence, completeness and correction evidence

| Mechanism | Strength demonstrated by inspected source/evidence | Remaining limit |
|---|---|---|
| Ordinary observation contracts | Reviewed source/fixture/observer digests and explicit replacement transitions prevent a regenerated expectation from silently renewing a claim | Broad file scopes can invalidate independent observations for unrelated edits; a narrower scope needs an auditable proof of dependency |
| Reference producers | Independent Unicorn and GNU/Linux observations have distinct preparation/execution records; native reference body verification binds the actual linked reference object | Agreement can share a semantic assumption; neither GNU/Linux nor Unicorn replaces Windows process semantics or macOS target execution |
| CPU.3f deterministic and seeded input generation | Reproducible domains, seed/method identity, case counts and bounded reduction support replayable failures | Generated cases do not become form qualification until obligations/observations are explicitly reassessed |
| Campaign preparation independence | Correction captures retain available producers when another stage cannot prepare; fourteen local preparation-control tests passed | No fresh native ARM64 campaign was run by this audit |
| Baseline and O2 comparison | Selected claims observe architectural state and effects at both configurations | Matching scalar returns alone would miss unobserved flags, memory effects and fault prefixes; scope must remain explicit |
| Managed faults and effect observations | Explicit terminal/return records and negative controls constrain partial effects and retirement | Guest SEH, broad asynchronous faults and concurrent memory retirement remain outside the bounded profile |
| Historical source replay | Bundles and source digests can reconstruct unavailable local producer objects; validators fail closed when required history is missing | A clean clone may need documented bundles; historical pass and current applicability are separate operations |
| Required gates | CPU-D9 requires actual affected instruction forms, fresh owner evidence, exact selected requirements, and retained rejection reports | The gate is incremental, not a promise that all pre-existing instruction debt is closed; a merged PR need not have every unrelated gate green |

The raw CPU.3f correction archive [docs/research/cpu3f-scalability/correction/captures.tar.xz](../../cpu3f-scalability/correction/captures.tar.xz) was sampled by reading **all four** retained campaign `report.json` files and their source receipts. The complete run records 288 comparisons in each available reference/target configuration on Linux, with no macOS execution. The no-producer case retains both independent references; no-Unicorn retains GNU and both targets; no-assembler retains Unicorn and both targets. The reports explicitly set qualification effect to none pending observation reassessment. Ten recorded source dependencies differ at the INT.1b baseline. These are historical supplemental observations, not current native certification. [docs/research/cpu3f-scalability/correction/README.md](../../cpu3f-scalability/correction/README.md)

## Two concrete costs of conservative applicability

First, the last `memg10ci` contract successor rationale includes a shared summary-test scheduling change alongside actual observer changes. All active contracts pin build files that can change for reasons unrelated to a particular observation. Correct invalidation prevents stale evidence, but large batches of required regeneration can consume scarce native runner capacity.

Second, replaying the historical EXEC.2b.2 Release trace against the pinned checkout stopped on a `tests/fixtures/generate.py` digest change. Independent diff inspection found the change adds writable-code/stable-target fixtures; the retirement fixture emission is unchanged. The validator's rejection is correct under its whole-file contract. It is not evidence that the retirement trace is semantically wrong, and the audit did not grant a manual qualification waiver. A reviewed dependency boundary or explicit reassessment is the appropriate next step. [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md)

An analogous issue occurs when replay source commits are absent from ordinary branch history. IO and BUILD archives documented Git bundles; after restoring the documented objects, bounded historical replay could proceed. This is a distribution/reproduction burden, not evidence corruption. Consumers should be told which bundle and producer they need before a late replay failure.

## Cost model and scaling risks

Let `F` be admitted forms, `D` generated domains per form, `R` independent references, `C` native configurations, `S` semantic source scopes and `H` retained historical revisions. Execution cost grows with actual selected `(form, domain, reference/configuration)` combinations, not merely the number of opcodes. Metadata cost can grow with repeated source digests and historical transitions even when `F` is small. This is a planning model; no commercial-scale extrapolation is claimed.

| Potential cost | Current evidence | Decision needed before expansion |
|---|---|---|
| Repeated accounting over shared cases/contracts | CPU.3f introduced invocation-local source-hash batching and batched Git reads, with retained equivalence checks; no persistent cache or cached validation outcomes | Preserve semantic equivalence of optimized accounting; measure cold and warm cases at realistic inventory sizes |
| Reference startup/assembly per case | Campaign batching and exact reference-body verification reduce some repeated work | Keep per-case identity/completeness when batching; do not let preparation failure suppress available references |
| Native execution | Current CI has separate Dev/Sanitize obligations and retained reports | Select a bounded always-required core plus justified campaigns without silently dropping affected-form gates |
| Source-scope invalidation | Concrete broad-file and generator examples above | Review true dependency granularity; retain old contracts and reasons when narrowing/replacing them |
| Historical JSON and captures | About 2.49 MB in two registry files alone; over 116 MB under tracked `docs/` | Measure checkout/review/replay costs; consider content-addressed deduplication only with durable manifests and offline provenance |
| Failure reduction | Bounded reducer can make generated failures reproducible | Preserve original failure, seed, oracle and every reduction outcome; a reduced pass is not a diagnosis |
| Runner availability | Ordinary CI allocates three macOS jobs; user project capacity is constrained | Schedule existing gates and avoid redundant campaigns; queue state is a blocker, not a pass |
| Maintenance/review | Form aliases, obligation scope, shared observers and histories require human semantic review | Keep generated inventories derived from authorities; audit review effort as well as runtime |

The audit did not establish the point at which current metadata or campaign machinery becomes too slow. At 26 registered forms, the measured structural pass remains inexpensive. Therefore a wholesale replacement of the qualification system is not justified. The measured concern is broad renewal and maintenance cost, with an explicit risk of disproportionate growth.

## Recommended bounded changes for later review

Preserve CPU-D9 and fail-closed applicability. First measure which files and transitions cause the most renewed native observations. Then evaluate a reviewed semantic dependency manifest or generated-observer identity that can distinguish unrelated fixture additions without concealing relevant observer, ABI, toolchain or producer changes. Keep full historical identity and an adversarial stale-input control.

Make historical replay bootstrap requirements explicit in each retained manifest: producer commit, bundle or reachable source, observer revision, exact command, environment, instrumentation and expected completeness. Consider deduplicated immutable source/evidence storage only after proving current clean-clone replay remains possible. Do not delete failed or superseded observations to improve apparent size or pass rates.

For future campaigns, use a fixed inexpensive qualification core and separate bounded reproducible expansion/reduction budgets, subject to the existing gate obligations. A deterministic corpus, seeded exploration and application scenarios answer different questions; none should replace the others. Native jobs should be driven by affected semantics and a current consumer, not automatically by every documentation transition.

## Resource statement

This audit dispatched **zero dedicated workflows**, requested **zero reruns** and performed **zero native production-target executions**. Local Python replay and control-test costs are listed in [coverage](coverage.md); archived native job durations are historical producer costs, not this audit's runner consumption. Publication-related ordinary CI is reported separately and does not change the inspected baseline.
