# Investigation coverage, validation and limitations

## Scope and file boundary

The audit starts at `9f292d082051d93e8e5ef4d34335fce8ecc363fc` and publishes only the thirteen requested files in `docs/research/architecture-integration/int1b/`. It does not change production behavior, canonical architecture, shared indexes, decision registers, qualification registries, CI definitions or acceptance requirements. It does not use INT.1a emerging conclusions. Provisional PR79 was read at `2412343fa01da3f052721af02fcefd1df05ff212` and remains outside the baseline.

The 132-row matrix and 37-invariant register are comprehensive across significant lifecycle categories; **source-path and evidence inspection are sampled, not exhaustive execution**. An absent production location means no implementation was found in the stated source/extension-point search. It is not a formal whole-repository proof of absence.

## Coverage by task requirement

| Requested area | Audit coverage | Limit |
|---|---|---|
| Baseline, canonical documents, decisions, reports, source, profiles, providers, tests, registries, ledgers, CI, defects and COMP | [Baseline inventory](baseline.md); tracked-file inventory; code and report cross-checks; known issue93 correction distinguished from open issue status | Not every historical commit, discussion or issue was read; no INT.1a conclusions used |
| Binary admission and interpretation | 12 BIN rows plus INT02/PATCH and HOST/BUILD dependencies | No parser fuzzing or fresh native malformed-image campaign |
| Code recovery | 16 REC rows; production entry/leaf/indirect gates and REC.1a specimen/unknown-remainder review | No implementation of block-oriented recovery or exhaustive real-binary closure proof |
| CPU semantics | 20 semantic rows plus 6 qualification rows; exact registry counts and selected emitter/observer review | No full x64 form/context denominator, new opcode support or broad campaign |
| Guest memory | 17 rows; current identity/reservation/backing/protection and G10 paths; sampled ledgers and CONC traces | No fresh Darwin VM execution, broad pressure test or full commitment implementation |
| Guest execution | 15 rows; activation/call/return/terminal/retirement contracts and historical replay attempt | No guest SEH/unwind/thread implementation or fresh integrated native acceptance |
| Runtime and OS | 17 rows; current catalogue, RTP and IO/FS/NET studies, full historical IO ledger validation | FS/NET/RTP package validators were not all rerun; no ordinary translated file/socket consumer |
| Application-facing behavior | 10 APP rows; ten-level ladder and concrete source-based candidate/provider requirements | No named application's exact Windows binary/closure or native run was established |
| Compilation and publication | 13 BUILD rows; ownership/publication source, full 60-cell Linux replay, raw native paired-result recount, BUILD0 measurements | No new compilation, large-binary experiment, partition planner or cache |
| Cross-cutting composition/operations | 6 INT rows; ARCH/HOST/PATCH/CI/COMP, observation and deployment boundaries | No new target, full graphics provider integration or distribution qualification |
| Maturity and findings | Four independent dimensions on every capability; 20 findings with classification, references, dependencies and validation | No aggregate percentage, priority score or artificial Critical finding |
| LLVM/native assumptions | 18 scoped assumptions; exact LLVM 23.1.5 source, Microsoft and Apple primary documents | No LLVM rebuild, backend proof or exhaustive optimizer audit |
| Feasibility/scalability | Measured synthetic frontier separated from projected application costs; runtime/evidence decision measurements specified | Commercial-scale performance and long-duration stability remain unknown |

## Existing tracks examined

| Track | Representative sources and evidence | Inspection depth |
|---|---|---|
| ARCH | Guest architecture/composition decisions/current walkthroughs | Canonical/source/structural inventory; no new future-target implementation |
| CPU | CPU0/3a–3f.1, selectors, associations, baseline, source contracts, campaign archives and workflow requirements | Deep metadata/raw-report inspection plus bounded structural/control tests |
| MEM | Memory architecture, native backing ledger, MEM2b reservation source/tests, G10 correction | Source/ledger/negative-control inventory; no new native backing execution |
| EXEC | Execution research, process/activation/fault paths, EXEC2b.2 native archive and strengthened replay | Raw historical receipt review and actual source-applicability refusal |
| CONC | Shared-scalar semantics, summary, source/artifact manifest and raw O0/O2 traces | Independent 153-artifact/21-source digest check and all 96 atomicity trace recomputations |
| RTP | Bootstrap/sourcing, leaf/stateful captures, provider contracts and provider-pair reference | Production catalogue/source and selected raw summary/receipt review; no complete RTP replay |
| IO | Resource and operation architecture/reconciliation/captures | Complete registered historical receipt validation, original failures retained, mutation/self-checks |
| FS / NET | Filesystem and networking models, Windows/Darwin receipts, reconciliation | Selected raw receipts and source/negative-control definitions; full validators not rerun |
| REC | Production recovery/leaf ownership and REC1/1a pilot/specimen | Source and retained structural/rejection scope; no fresh production recovery execution |
| BUILD | BUILD0/0c/1/1a, runtime-independent owner boundary, unit proposals, native follow-up | Full60-cell historical replay, 28 controls, raw 40-cell native compilation/execution accounting; broader 188-trial archive not fully replayed |
| HOST | Canonical ABI/target/archive contracts and HOST1/1a validation | Production call/binding/publication inspection and historical report/receipt scope; no full native rerun |
| PATCH | Contract/header/adoption scope, PATCH0/1/1a correction and G10 integration | Source/model/control/history review; no full raw replay or production transform |
| CI | Current workflow, CPU-D9, reference-process and measurement reliability, run status, provisional CI4c | Definitions/receipts/status read only; no dispatch/rerun or gate change |
| COMP | Daisy, pcrecomp, Rosetta lessons and runtime sourcing | Exact historical comparative sources/scopes; selected current provider primary documents; no comparative application execution |

## Actual local validation

Environment: **Linux x86_64**, kernel 6.18.64, glibc 2.41, Python 3.12.16. The audit environment did not have CMake/Clang/LLVM/Ninja provisioned for a Forge build. GNU reference operations invoked by the preparation-control tests are local supplemental harness behavior. Nothing below is a fresh macOS ARM64 production observation.

All commands below ran from the repository root unless the temporary capture path is explicit. The source branch remained pinned; restoring evidence objects did not change its checkout.

| Check | Exact command / action | Actual result | Wall seconds | Child CPU seconds |
|---|---|---|---:|---:|
| CPU structural qualification | `python -B tests/differential/qualification.py --structural-only --base-ref 9f292d082051d93e8e5ef4d34335fce8ecc363fc --format json` | Passed; all 18 active contracts source-current, no execution inputs |0.451|0.405|
| Historical CPU3a inventory applicability | `python -B docs/research/guest-instruction-qualification/inventory.py --target 9f292d082051d93e8e5ef4d34335fce8ecc363fc` | Expected rejection, exit 1; 11 scoped files changed |0.357|0.360|
| Campaign preparation controls | `python -B tests/differential/test_campaign_preparation.py` | 14 tests passed; real Linux reference execution with test-only compiler-stage substitutions |14.618|14.624|
| BUILD1a retained replay | `python -B docs/research/compilation-backend-lifetimes/replay.py --capture /workspace/scratch/509a063e0d78/int1b_parts/replay/linux-object-22702b8 --history . --output /workspace/scratch/509a063e0d78/int1b_parts/checks/build1a-replay.json` | Passed 60 cells; native guest qualification false |1.317|1.300|
| BUILD1a replay controls | `python -B docs/research/compilation-backend-lifetimes/test_replay.py` | 28 tests passed |0.465|0.427|
| Resource history, initial | `python -B docs/research/guest-resource-qualification/validate.py historical --require-native --self-check` | Exit 2 missing producer history |0.072|0.071|
| Resource history, first retry | Same command after restoring first missing producer | Exit 2; further missing producer objects identified |0.167|0.167|
| Resource history, complete | Same command after exact history restoration | Validator passed 11 receipts plus rejected preflight; three failed captures preserved |11.274|11.517|
| IO operation history, initial | `python -B docs/research/guest-io-qualification/validate.py historical --require-profiles --require-model-traces --self-check` | Exit 2 missing local producer history |9.684|9.856|
| IO operation history, complete | Same command after restoring documented bundle | Validator accepted 12-receipt inventory: 11 passed, 1 failed; 566 corruption instances and 35 accepted variations |23.513|23.883|
| EXEC2b.2 historical Release applicability | `python -B docs/research/managed-fault-retirement-qualification/replay_outcome_contracts.py /workspace/scratch/509a063e0d78/int1b_parts/runtime_checks/exec2b2-release/forge/forge/build/release/exec-retirement/run-8sev8qbg /workspace/scratch/509a063e0d78/int1b_parts/runtime_checks/exec2b2-release-replay.json` | Exit 1 before semantic replay: changed fixture-generator source |0.174|0.174|
| CONC independent recomputation | Read retained bundle/manifest/raw trace JSON; rehash 153 artifacts/21 sources and recompute 96 atomicity record counters | No digest/source/recomputation mismatch; 98,304 qualifying samples per configuration |0.080|0.080|
| Repository format check | `make format-check` | Blocked, exit 2: CMake absent; formatter did not execute |0.004|0.002|
| Repository lint | `make lint` | Blocked, exit 2: lint preset/tooling not provisioned; analyzer did not execute |0.065|0.053|

The measured bounded checks above sum to **62.240 s of command wall time and 62.919 s of recorded CPU time**, including failed applicability/bootstrap attempts and independent CONC recomputation. Reading the four CPU campaign report files and comparing their source hashes added approximately 0.12 s. The maximum recorded child-process RSS in the CPU check group was 65,352 KiB; it is a cumulative process high-water value, not simultaneous whole-audit memory consumption.

Repository cloning/fetches, static reading, source inventories, provider lookups, document generation/review and final documentation validation are not included in that subtotal. They were not all timed. Therefore it is not a claim of total investigation wall time, network cost or total peak RSS. No resource-intensive scalability experiment was run.

## Historical source restoration and replay boundaries

The documented BUILD source bundle was loaded with:

```sh
git fetch docs/research/compilation-backend-lifetimes/measured-source-22702b8.bundle refs/qualifications/build-1a-measured-source:refs/audit/int1b-build1a-source
```

The measured producer is `22702b812bb3fee7601e657c45c53b39d4786cc5`; the archive's SHA-256 is `ffba3050167ce44dcd515f30ceae25438c6d98796cec9dec9fcd9d249b3d5c6c`. The archive was safely extracted to the temporary `--capture` directory before replay; no archived native object was executed by that replay.

Resource/IO source restoration used:

```sh
git fetch origin 7c31b61fe1841988121960b59ad195b116302c8e
git fetch docs/research/guest-io-qualification/evidence/local-producer.bundle refs/heads/research/io1b-local-producer
git fetch origin 80fda348d65009ccc80e17779408183e2ecdd51e b25ea30b18134c3f2c28824c7eedcf48c3ac6614
```

The bundle supplies IO producer `24d45a344e4a854b9370bf47aac42720afa3ce8e`; the other three objects are historical resource producers. Existing validators were reused. Missing objects caused legitimate refusal before restoration, not an evidence waiver. The final receipts preserve failed observations rather than changing expected outcomes.

The native BUILD follow-up archive was inspected without running its binaries. Its SHA-256 is `f7a2b8923e5c7bd7f99b336bf87c8f6c2954912aededdf0ca1c0bb80424f4287`. CONC recomputation covered recorded atomicity counters/progress overlap and digest integrity, not an exhaustive protocol replay or new weak-memory experiment. CPU correction report inspection covered all four root reports and current source hashes, not every provenance control or a new generated campaign.

## Document validation and independent review

The final review checks required-file presence, 132 unique capability IDs, four independent maturity dimensions, required per-row fields, 20 contiguous stable finding IDs, valid severity/classification fields, baseline/external revision identity, agreement of Markdown/JSON finding titles and counts, repository-relative source existence/anchors, 37 invariant records and the allowed change boundary. `git diff --check` checks whitespace. These checks validate the audit artifact, not production behavior or the truth of every source claim.

Independent review of the consolidated drafts corrected real overstatements before publication: Linux recovery/sequence evidence labelled as native target evidence; selected root versus PE-entry semantics; bounded CRT behavior; single-thread static TLS; failed IO receipts; heap accounting within its budget; preservation of existing publication destinations; and proposed PATCH adoption. The reviewer partitions did not consult INT.1a. The completed artifact validation is recorded below.

**Passed:** all thirteen required files, 132 unique capability records, 37 complete invariant records, 20 stable findings with matching Markdown/JSON identities and severity totals, and 1,560 repository-relative source/heading/line references. No schema, path, anchor or scope errors were reported. The final recorded artifact check took 0.126 s wall time and 0.106 s Python CPU. `git diff --cached --check` passed on the actual staged additions. These are document checks, not production qualification.

## Explicit omissions and uncertainty

- No new Windows reference capture, native macOS ARM64 run, dedicated workflow dispatch, hosted rerun or broad randomized campaign.
- No C++ build, full CTest, sanitizer run, formatter execution or static analyzer execution in this environment. Existing native/sanitizer observations retain their original instrumentation and revision scope.
- No complete replay of every FS, NET, RTP, MEM, HOST, PATCH, REC or BUILD0 archive. Concrete samples and uninspected limits are identified in the invariant register.
- No full ISA/encoding/sequence-state completeness proof, arbitrary indirect target recovery, exception reconstruction or shared-memory formal proof.
- No exact binary admission inventory or runtime trace for the named real application candidates; no assertion that any candidate is supported.
- No measurement of million-instruction commercial workloads, realistic large process residency, guest thread scaling, event/API transition load or multi-hour correctness.
- No provider integration, license clearance, native packaging/signing implementation or adoption of another guest/native host.
- No general statement that every merged PR gate passed. Later CI results or commits may close individual gaps, but do not change the pinned audit without explicit reconciliation.

## Hosted runner consumption and publication

**Analytical audit:** zero dedicated workflows, zero reruns, zero new macOS ARM64 executions, **zero dedicated hosted-runner minutes**. Existing historical native captures and the already-running baseline CI are not charged to this audit. Ordinary PR CI can be triggered by publication because the pinned workflow has no docs-only/draft guard. Publication is coordinated separately if it would compete for unavailable runners; no CI requirement is modified or waived.

At **17:27:41 EST on 9 December 2026**, the baseline workflow’s three macOS jobs had completed successfully; PR79 still had three macOS jobs in progress. The audit’s draft publication may start ordinary CI and is being coordinated under task §15. No dedicated native run or workflow rerun is requested. Publication timing and any ordinary CI execution are reported in the PR; they do not change the pinned analysis.
