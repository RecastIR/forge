# CI.LOCAL.0 · What can I submit after local validation?

**Proposal for intermediate reviews, 15 December 2026.** Start with the smallest check that can falsify the claim. A focused correction can go to review at L1. Recheck the combined tree at L2. Reserve acceptance for L3. Existing [project rules](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/AGENTS.md), owner reviews, execution permissions and holds still apply.

## Pick a level

Record the target, exact base, head and tree, changed paths **and consumers**, intended claim and outstanding obligations. Run from a clean, isolated checkout. For L1, require the intended positive and regression outcomes and all applicable repository checks before claiming review readiness. The recipes below are for future authorized tasks. This audit ran static checks only.

| Change and claim | Minimum check | Keep and decide |
|---|---|---|
| Candidate PR, prose only | **L1** · [Diff, links and input membership](#1-documentation) | Keep path list, binding assessment and checks. If a reader consumes it, follow that reader. |
| Offline reader, one corrected verdict | **L1** · [Verify intact evidence and challenge a private copy](#2-offline-reader) | Keep input hashes, canonical output, exits and exact refusal. Changed contract or writer → L2 and owner review. |
| Private wait boundary on #137 | **L1** · [Scripted Go checks](#3-scripted-wait-boundary) | Keep names, traces and settlement decisions. R1 and Darwin remain open. |
| Compiler or runtime correction | **L1** · [Focused regression and comparison](#4-compiler-or-runtime) plus applicable style checks | Keep fixture, tool and result identities. Shared semantics, configuration, observers or references → broaden before integration. |
| Combined candidate, next intermediate review | **L2** · Repeat affected L1 checks together. Add [owner recipes](#local-integration) for every affected consumer. | Keep complete receipts and gaps. Advance only within the demonstrated scope. |
| Consolidation to `main`, platform or qualification claim | **L3** · [Preflight and reconcile the actual integration](#5-consolidation-to-main) against the [job matrix](coverage.md#ordinary-pr-and-main-push) | Require the applicable independent producers, final gate and owner acceptance. Missing evidence blocks that claim. |

**Branch rule.** A PR into `codex/tool-r2-r3-base` and a push to an ordinary feature branch already leave these workflows idle. A PR into `main` or push to `main` selects Forge CI even for docs. Check the actual workflow and required checks before publication. [Events and skips](#cost-and-trigger-decisions)

**Stop rule at every level.** Preserve the first failure, exact command, exit, logs, measured limits, environment, identities and incomplete receipts. A missing prerequisite, skipped required check, stale input, unexpected refusal, timeout, cancellation, truncation or uncertain cleanup earns no pass. Distinguish a planned negative with the exact expected reason from a failure. Investigate before retrying. Preserve claims, markers, aliases and quarantines. Use a fresh isolated root for any separately authorized attempt. Keep results separate.

### Copy into a future Codex task

> State the target branch, base/head/tree, claim and affected consumers. Choose L1 for focused review, L2 for combined review or L3 for acceptance. Follow the linked owner recipes and applicable AGENTS.md. Run only authorized checks within existing limits. Retain command lines, exits, inputs, tool versions, original producer identities, complete receipts and failures. Report passed, failed and unrun checks with reasons and the next missing observation. Reassess on drift. Never grant platform credit for replay or infer gate success from a local run.

## Local integration

**Proposed L2 procedure.** Use the actual combined candidate and its comparison base. Repeat affected focused checks, then cover the union of changed producers and consumers. For an offline-only change use the complete owner replay and rejection controls. For bounded native changes select the affected stages below. Use the full sequence for changes spanning native, presets and differential behavior. If a required leg cannot run, report the narrower L1 result and hold the broader decision.

From the repository root use [Apple Silicon prerequisites](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/building.md#llvm-and-host-tools), [Python 3.12 and locked dependencies](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/building.md#python-and-conan), matching Xcode, LLVM, fresh ordinary build paths and [approved fixture images](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tests/differential/README.md#regression-ci-and-local-reproduction). Set `export FORGE_STYLE_BASE="$BASE"` to the exact comparison commit for the review. Otherwise [local style checks](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/cmake/style.py#L40-L48) default to the merge base with `origin/main`. Keep Actions output variables unset locally. Provisioning and workloads require their own authorization. Use cache-only provisioning (`CACHE_ONLY=1`) when restricted to an already populated Conan cache. No implicit downloads.

```sh
# Full local integration example, stop on the first failed command
set -eu
make provision PRESET=dev
make provision PRESET=sanitize
make provision PRESET=lint
make provision-fixtures
./tools/test-forge.sh --all
make provision PRESET=release
make provision PRESET=xcode
./tools/test-forge.sh --native-presets
```

- **Native only.** Provision the named preset, then use `./tools/test-forge.sh --native-dev` or `./tools/test-forge.sh --native-sanitize`. For both plus formatting and local lint use `--native` after Dev, Sanitize and lint provisioning. For Release and Xcode use the last three lines. For lint alone provision lint, then `make lint`. Preserve [required checks and fixture setup](coverage.md#native-and-quality).
- **Comparison only.** With tested tools and matching fixture inputs use `./tools/test-forge.sh --differential` for a complete local comparison under one new ID. To diagnose one leg use [individual stage recipes](coverage.md#comparisons-and-references). Keep the original publication and run identities. A changed single-case index requires a complete rerun before suite credit.
- **Pass criteria.** Require every selected command and applicable oracle to pass, complete matching inventories, expected positive and negative observations, and confirmed cleanup. Save source and dependency identities, environment differences, tool and input digests, timing TSVs, CTest inventory/JUnit/logs, process and memory receipts, applicable fixture exports, suite indices, results, streams, IR, cleanup and coverage reports. Keep raw evidence in the authorized evidence location. Document any untested host, independent check or semantic obligation.

### Why a successful `--all` is insufficient

**Source, both pins.** [Candidate dispatch](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tools/test-forge.sh#L144-L221) and [production dispatch](https://github.com/RecastIR/forge/blob/827e96d753a96bbbc25a75735c802431c7b38947/tools/test-forge.sh#L142-L218) call `--native` (format, lint, Dev and Sanitize) and `--references` (build, Wine and boundary tests). Both must succeed before `--executable-reference`. Only continued success runs [Debug, Release and negatives](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tools/test-forge.sh#L62-L88), accumulating failures. Finally `coverage_report.py --local-jobs` reconciles three local outcomes. [Local aggregation](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tests/differential/coverage_report.py#L819-L848) bypasses the hosted needs and producer checks.

**Concrete omission.** Neither branch calls `--native-presets`. Release **differential** uses Dev Forge. It cannot establish the seven native Release results, Xcode Debug and Release CLI checks, expected binaries or layout. After provisioning `release` and `xcode`, `./tools/test-forge.sh --native-presets` is the smallest existing combined check for those stages. Hosted [presets-quality](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/.github/actions/presets-quality/action.yml) also runs separate macOS analysis and conditional research checks.

Even with that command, use the [matrix](coverage.md) to account for the remaining obligations.

1. GitHub event and checkout, runner admission, actual images and variables, clean provisioning and cache behavior, network restrictions, concurrency, cancellation, resource limits, transfer and original attempt identity.
2. Linux structural and historical BUILD checks, platform analysis ownership, native observer checks, per-role layout, host records, tested binaries, timings and hosted memory receipts, and selected shared-scalar capture.
3. Independent CPU preparation, Darwin observations and deliberate failure, reset measurements, executable and research packaging, Linux fixture producer checks and fatal observer. Local Wine covers only the invoked comparisons.
4. Genuine Windows SDK, CPU, executable and fixture observations, extra pinned Wine replays and all requested termination, abort and VirtualQuery captures.
5. Independent artifact admission, host and analysis inventory verification, stage reconciliation, CPU control, ordinary and managed qualification and the hosted `regression-gate` itself. Reopening an archive only checks the recorded producer.

## Worked decisions

### 1. Documentation

**Source.** For this report on the candidate, set `BASE` to the pinned candidate and run `git diff --name-status "$BASE"...HEAD`, `git diff --check "$BASE"...HEAD` and `git status --short` after committing. Before committing inspect the working diff and all additions. Resolve relative links and verify immutable paths and line ranges against their Git objects. Check changed paths against [application roots](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tools/internal/ctestsession/source.go#L24-L48), [campaign sources](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tests/differential/campaign_evidence.py#L20-L46), [research triggers](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/.github/actions/shared-scalar-qualification/action.yml#L8-L25) and applicable manifests. These two Markdown files fall outside those bindings.

A file under `tests/` or `tools/`, including test data, can change the application digest. So can a file under a selected research subtree. The [Q4a checksum list](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/tooling-architecture/tool-r7-q4a/SHA256SUMS) even includes its README. Keep whole-tree identity, source-set membership and direct observation contract changes separate. If bound, identify affected receipts and rerun the owner checks or mark them outstanding. Never refresh a baseline to conceal drift.

### 2. Offline reader

**Source, candidate.** Set `PRISTINE` to the clean pinned checkout. Run from the changed checkout with the proposed edit committed and no local modifications. For a Q4a Python reader-only change, verify the [unchanged publication](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/tooling-architecture/tool-r7-q4a/reproduction.md) first. Compare the frozen inputs, expectations, evidence and challenge driver to that pin. A changed reader legitimately differs from the old whole-publication checksum. Keep that diff explicit.

```bash
set -euo pipefail
Q=docs/research/tooling-architecture/tool-r7-q4a
test "$(git -C "$PRISTINE" rev-parse HEAD)" = 482f269d84f4a676a0ca1b2a531c671f6e13fdec
(cd "$PRISTINE/$Q" && shasum -a 256 -c SHA256SUMS)
git diff --exit-code 482f269d84f4a676a0ca1b2a531c671f6e13fdec HEAD -- \
  "$Q/inputs.gz" "$Q/expected.gz" "$Q/evidence" "$Q/adverse.py" "$Q/plan.py" "$Q/model.py"
D=$(mktemp -d /private/tmp/q4a-read.XXXXXXXX)
mkdir "$D/bundle"
cp "$Q/inputs.gz" "$Q/expected.gz" "$D/bundle/"
cp "$Q/evidence/manifest.json" "$Q/evidence/traces.gz" "$Q/evidence/writer.gz" "$D/bundle/"
python3.12 -I -B -S "$Q/reader.py" verify "$D/bundle" "$D/verdicts.jsonl"
gzip -dc "$Q/evidence/verdicts.jsonl.gz" | cmp - "$D/verdicts.jsonl"
python3.12 -I -B -S "$Q/adverse.py" "$D/bundle" "$D/controls"
cmp "$Q/evidence/adverse.json" "$D/controls/adverse.json"
```

[The challenge](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/tooling-architecture/tool-r7-q4a/adverse.py#L27-L49) accepts intact `C24-clean` before removing a publication action. Require `missing-sync` to fail specifically at `publication-or-delivery/t3`. [Resealed foreign identity](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/tooling-architecture/tool-r7-q4a/adverse.py#L110-L142) must reach `trace-identity` despite a valid manifest. The harness must itself exit zero. A checksum error, exception or unrelated rejection fails the check. Retain both comparisons, challenge outcomes and logs. Historical [full run](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/tooling-architecture/tool-r7-q4a/README.md) at `ffc1f66f` covered 2,737 synthetic cases and 24 challenges. A reader replay establishes only reconstruction of those inputs. Writer, plan or policy changes require paired writer/reader checks, independent expectation review and [full, unit and omission recipes](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/tooling-architecture/tool-r7-q4a/reproduction.md) where applicable. No real capacity is demonstrated.

### 3. Scripted wait boundary

**Source, [#137](https://github.com/RecastIR/forge/pull/137) only.** Under separate offline authorization use [Q3b.1 unit mode](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b1/verification.md#commands-selection-and-limits) from that branch's root with its prescribed offline environment. Use `python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b1/verify.py unit` with the approved interpreter. The [runner](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b1/verify.py#L33-L59) pins the local toolchain, private caches, limits and anchored allowlists. Its [unit loop](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b1/verify.py#L122-L141) checks each named pass and rejects skips. Require `TestQ3b1Admission` and `TestQ3b1Bounded` in `reservedwait`, plus [expiry](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/tools/internal/cteststage/boundary_test.go) and [settlement, routing and drain](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/tools/internal/cteststage/retirement_test.go) in `cteststage`. Retain commands, sampled margins, the script trace and reasons. A closed handle alone cannot prove settlement. For changed shared behavior, include BUILD and private consumers and the applicable full, independent replay and omission controls. Reassess changed source maps before reusing any frozen harness.

**Historical.** [Amended V.0a](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/verification.md) at `92cd1076` used a fixed subject and synthetic orchestration. Its six helper releases and computed acknowledgements supply no live Make, CTest, process containment or platform credit. Do not substitute a changed checkout for the pinned reproduction.

**Outstanding.** The [research push](coverage.md#revision-differences) covers `reservedwait` on a special branch. [R1](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/continuity.md#r1--accepted-non-blocking-follow-up) requires ordinary automated CI to run the existing scripted `cteststage` tests directly on changes under either package, in an existing job with zero additional Macs. Demonstrate automated failure on omission of [the retirement-start clause](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/tools/internal/reservedwait/owner.go#L351) (`o.TimedOut && !o.limits.Enclosing.IsZero()`). Local success or an unrelated failure cannot close R1.

### 4. Compiler or runtime

**Proposed example.** For an integer lowering fix, add a failing regression for the exact form and a neighboring negative. With the [L2 prerequisites](#local-integration), use the matching unit and function-level [Unicorn CTest](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tests/CMakeLists.txt#L710-L717). For a relevant add case with validated Debug PE/Wine inputs, also exercise the [exported function against its Wine reference](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/tests/differential/cases.json#L1-L16). A different form needs its own affected fixture.

```sh
set -eu
make provision PRESET=dev
make test CONFIG=Debug BUILD_TESTING=ON CTEST_ARGS='-R "^(integer_semantics|differential)$$"'
make format-check
make provision PRESET=lint
make lint
make provision PRESET=sanitize
make test PRESET=sanitize BUILD_TESTING=ON CTEST_ARGS='-R "^(integer_semantics|differential)$$"'
./tools/run-differential.sh --fixture arithmetic/add_i64 --config debug --forge build/sanitize/forge
```

Require the regression to fail for the expected reason before the fix and pass afterward. Confirm fixture setup, actual execution and matching baseline/O2 observations. The focused CTests leave full native inventories outstanding. Keep the input, configuration, IR and stream hashes. For a shared lowering, runtime ABI, generator, manifest, harness or reference change, identify affected owners, regenerate affected inputs together and repeat the [full L2 sequence](#local-integration) on a fresh tree. Reassess reviewed observer contracts against the base, retaining previous and replacement identities. Escalate for fresh independent references when the old binding no longer applies. [CPU-D9](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/instruction-qualification.md#cpu-d9-instruction-support-pr-acceptance-gate) requires exact form IDs, obligations, configurations, independent evidence and hosted `--require-qualified` selections for support expansions. A passing observation cannot qualify an entire instruction.

### 5. Consolidation to main

**Proposed L3 procedure.** Follow the [hosted preflight](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/testing.md#hosted-qualification-preflight) and [integration identity procedure](https://github.com/RecastIR/forge/blob/827e96d753a96bbbc25a75735c802431c7b38947/docs/research/application-workloads/a2-crt1/hosted.md#integration-and-job-selection). Record event, base, reviewed head, trigger, actual integration commit and tree. Use `git show -s --format='%H %T %P' "$INTEGRATION"` on available objects. Check ordered base and head parents for a PR and equality with the reviewed integration tree. Use the push event's `before` for a push. If the integration is unavailable, leave selection unresolved. A branch-to-branch diff cannot settle it.

Evaluate the exact [two capture filters](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/.github/workflows/ci.yml#L265-L300), shared-scalar filter and quality ownership against the integration. Record contingent outcomes for runtime guards. Repeat on any base, head, integration, trigger, workflow or relevant input change. After an authorized normal run, reconcile actual selections, skips, attempts, transfers, fresh observations and [gate evidence](coverage.md#acceptance). Preserve raw artifacts, hashes, reports and owner decisions. Reject unexplained skips, missing IDs, wrong producers or outstanding required claims. No merge or launch is implied.

**Historical example, [#126](https://github.com/RecastIR/forge/blob/827e96d753a96bbbc25a75735c802431c7b38947/docs/research/application-workloads/a2-crt1/hosted/README.md).** Run [49135161482, attempt 1](https://github.com/RecastIR/forge/actions/runs/49135161482/attempts/1) recorded 16 passing jobs. Local Git confirms tested merge `c85788f7` had parents `d162439b` and trigger `cedf4d66`, tree `b7cab1ef`. Both filters match `runtime/include/forge/service_signature.h`. The query filter also matches `runtime/include/forge/runtime.h`. The [original index](https://github.com/RecastIR/forge/blob/827e96d753a96bbbc25a75735c802431c7b38947/docs/research/application-workloads/a2-crt1/hosted/artifact-producers.json) links fixture artifact `16685765070`, Sanitize Debug `16686721765`, Dev Release `16686497311` and negatives `16687021425` to their producing jobs. Query inputs `16686328533` led to separate Windows and Wine records. Gate artifact `16686638601` belongs to that attempt. Publication head `911a078d` and merge `827e96d7` share tree `1a8e011a`. The 14 evidence and documentation changes leave the original producer identity in place. The original local Sanitize timeout at 65.07 seconds remains unresolved despite a fresh pass. This is an example of lineage, with no credit for a future consolidation.

## Cost and trigger decisions

**Source.** [Forge CI](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/.github/workflows/ci.yml#L1-L20) has no path exemption. The [other seven workflows](coverage.md#manual-and-research) require manual dispatch or special research pushes. A draft alone supplies no exemption. New initial PR runs supersede earlier active runs for the same PR. Cancellations can still consume an allocation.

**External assumption, [GitHub skip instructions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs).** A qualifying `[skip ci]` commit message suppresses the covered push or pull_request event (head commit for the PR). A title alone is insufficient. Required checks can remain pending and block merging. Plan an authorized unskipped qualifying revision and repeat preflight when checks are required. Manual dispatch is separate. Actual branch protection and future repository variables remain unverified.

**Illustration, allocations only.** Assume three independently reviewed intermediate revisions and one final PR revision, with all three Mac roles starting once per eligible revision and no cancellation or retry. Four unskipped `main` PR runs cost 12 starts. Three candidate revisions plus one final run cost 3. Up to **9 starts** are avoidable against that counterfactual. Against the existing candidate workflow the extra savings are **zero**. An eligible final push to `main` adds 3 on either side. Actual starts, runner-minutes, queue delay and elapsed wall time are unknown. Job caps are ceilings, concurrent durations overlap, and waiting for capacity is separate.

**Historical only.** The [matched trials](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/ci-performance-audit.md#matched-local-qualification) compared [`e9e4618e` and `dd8af67d`](https://github.com/RecastIR/forge/blob/482f269d84f4a676a0ca1b2a531c671f6e13fdec/docs/research/ci3c-native-integration.json). All 16 trials passed their then-current 45 tests with matched products and fixtures. They establish a bounded native comparison on one development machine. Its extra capacity can conceal a hosted timeout. Do not extrapolate present costs, complete inventories or parity.

## Recommendation

| Option | Fidelity and ownership | Setup, isolation and likely time saved |
|---|---|---|
| **Use existing commands** | Same stage drivers and readers. Keep task selection explicit and gate authority hosted. | Existing prerequisites and fresh private workspaces, no runner registration or CI credentials for local stages. Avoid unnecessary broad runs. |
| Thin opt-in entry point | Could sequence presets after `--all`. Risks duplicating provisioning, conditions and failure rules. | Same local isolation and credentials. Saves typing. No demonstrated reduction in allocated jobs. |
| [act on macOS](https://nektosact.com/usage/runners.html) | Assume direct host execution and [limitations](https://nektosact.com/not_supported.html) for concurrency, job timeouts and cancellation. Cannot supply Windows or GitHub producer identity. | Maintain mappings, actions and token handling. Host execution shares machine state. Net time saving unknown. |
| Self-hosted Mac | Real orchestration on a different host profile. Requires runner and workflow approval, compatibility qualification and external producers. | Dedicated isolation, credential boundaries, patching, clean resets and capacity operations. Could shift queueing, with no demonstrated elapsed saving. |

**Smallest maintainer decision.** Try the [task instructions](#copy-into-a-future-codex-task) on the next intermediate change. **CI.LOCAL.1 is unwarranted now.** Reconsider a thin entry point only if documented omissions recur despite explicit recipes. Keep R1 with its existing owner. No new workflow interpreter, catalogue or policy change.

### Separate Darwin decision

**[Q3b remains refused](https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/allocation.md).** No authoritative reservation interface or bound inventory, independent hard containment of the owner, descendants and supporting work, or surviving authority to prevent further nested launches has been established. Five serial BUILD windows require `5 × (120 + 1) = 605` seconds before other preparation `P` against 600. The split witness leaves only 116 seconds for the fifth window.

Offline review can test refusal arithmetic, replay scripted boundaries and develop a conservative bound for `P`. An operator must establish authority, bind the host and prove containment and launch control. A budget decision needs an independently demonstrated donor with at least `5 + P` seconds spare after overhead. [V.0b](../tooling-architecture/tool-r7-q3b-v0b/README.md) finds no demonstrated donor and retains the refusal. No transfer, retry, custody borrowing or second window is proposed. Preserve the 45-minute wall limit, stop at 40, final five minutes for custody and both 2 GiB caps. Independent TOOL and BUILD reviews, a signed bound manifest and fresh authorization remain necessary.

Preserve both quarantines, protected originals and copies, claims, markers, aliases and prior failures including the open polling-cost observation. Settlement remains **UNCONFIRMED**. CUST-01 covers only six missing temporary originals. Keep #129 and #133 frozen and #132 intact. Nothing here authorizes inventory, allocation, integration or release.

[Comparison identities, reproducible static checks and limitations](coverage.md#comparison-and-checks)
