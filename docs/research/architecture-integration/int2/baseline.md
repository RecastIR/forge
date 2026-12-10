# INT.2 reconciliation baseline

This is a bounded reconciliation of the two reviewed independent audits and the
changes since their common source baseline. It is not another unrestricted audit,
an architectural acceptance record, or a new evidence authority. Existing owners
remain authoritative. Windows x64 to native macOS ARM64 AOT remains the sole
production target.

## Exact inputs

| Input | Exact revision | Role |
| --- | --- | --- |
| Shared investigation baseline | `9f292d082051d93e8e5ef4d34335fce8ecc363fc` | Source investigated independently by both audits; MEM.G10 integration |
| [INT.1a, PR #95](https://github.com/RecastIR/forge/pull/95) | `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a` | Ten-file independent consistency/integration snapshot; ten original findings |
| [INT.1b, PR #96](https://github.com/RecastIR/forge/pull/96) | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` | Thirteen-file independent completeness/feasibility snapshot; twenty original findings |
| Task-preparation main and actual INT.2 branch parent | `cc591629aa864ebe3d7fdba9ea71fc079ccfc401` | Current main fetched before creating `research/int2-architecture-convergence`; includes CI.4c |
| [CI.4c, PR #79](https://github.com/RecastIR/forge/pull/79), final head | `2412343fa01da3f052721af02fcefd1df05ff212` | Final research/tooling branch incorporated by main |
| CI.4c ordinary CI tested merge | `39dd33d1e32ea6fbf4d25c3a33ba5f219325f858` | Actual producer recorded in run `48413697546` artifacts; distinct from the PR head |

Both reviewed audit commits have the shared investigation baseline as their sole
parent. At the final read-only publication check, 18:35 EST on 2026-12-09,
both PRs remained open, draft and unmerged at the exact requested revisions;
remote main still resolved to `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`.
Neither snapshot is incorporated by copying its directory
into INT.2 or by amending its branch. Use the immutable
[INT.1a navigation](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/README.md)
and
[INT.1b navigation](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/README.md)
while those PRs remain unmerged.

The preservation identities are:

| Tree | Git object ID |
| --- | --- |
| Reviewed INT.1a directory | `8aa97ac5f7232dba8c58e892b216721878f6d860` |
| Reviewed INT.1b directory | `fbdadf7ee34534ce620316b427f083c69eeea9ff` |
| Shared baseline complete tree | `3077d06a5071cc50425ed46e1b2a67efe9aec169` |
| CI.4c tested merge and actual INT.2 parent complete tree | `7f348f50831e13d1627a22bb8d38c7b5b2fe5608` |

Both audit directory tree IDs were rechecked at that publication cutoff and
were unchanged. The live PR heads matched the reviewed commits, so these tree
checks identify the live snapshots as well as the immutable review inputs.

The final CI.4c head, its tested merge, and current main have identical complete
Git trees. This establishes byte identity, not a new execution at main's commit
ID. The qualification report preserves the original run, attempt, producer,
environment, observation scope, and exact-commit gate boundaries.

## Intervening change inventory

`git log 9f292d0..cc59162` contains exactly one commit:
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`, “CI.4c: Investigate guest entry-point
return and process termination semantics (#79)”. Its complete delta is 32 files,
8,693 insertions and 75 deletions. No file under `compiler/`, `runtime/`, or
`cli/` changes. The runtime ABI and production admission/lowering behavior are
unchanged. Test generation, observations, workflow preparation and documentary
interpretation do change.

| Changed files | Effect requiring reconciliation |
| --- | --- |
| `.github/workflows/ci.yml` | Packages `entry-lifecycle-inputs` with producer/source/tool identities. Ordinary jobs do not consume this research input as a lifecycle observation. Existing ordinary claim selections remain. |
| `.github/workflows/entry-lifecycle-research.yml` | Adds a separate manual research workflow. Its existence and merge are not execution. INT.2 does not dispatch it. |
| `docs/README.md` | Adds research navigation only. |
| `docs/lifting.md`, `docs/runtime-architecture.md`, `docs/runtime-provider-architecture.md` | Adds Windows-entry-return assertions beside current full-width Forge results. INT-R006 reconciles these with selected-function versus raw PE-entry semantics and the still-empty research evidence. The wording cannot make every selected root a Windows process entry. |
| `docs/testing.md`, `tests/differential/README.md`, `docs/research/reference-process-reliability.md` | Separates explicit-process-exit ordinary fixtures from manifest-admitted entry-return research and describes the added harness/archive checks. |
| `docs/research/entry-lifecycle-semantics.md` | Records the fixture inventory, proposed C02–C04 conclusions, known gaps, integrity protocol and pending experiments. It is research, not an adopted production lifecycle expansion. |
| `docs/research/entry-lifecycle/SHA256SUMS`, `runs.json`, `findings.json`, `interpretations.json`, `corrections.json`, `producers.json` | Empty retained experiment/interpretation inventory with checksums. Zero consumed research runner minutes; no successful Windows/Wine experiment is inferred. |
| `docs/research/entry-lifecycle/build_archive.py`, `validate_evidence.py`, `test_validate_evidence.py` | Existing-history-based archive import, re-derivation, immutable evidence preservation and negative controls; no second history store. |
| `tests/differential/reference/entry-lifecycle/manifest.json`, `observe.c`, `observe_fake.c`, `ucrt-main.c` | Research launch inventory, native observer, scripted observer harness and job-built UCRT specimen. Scripted Win32 responses are harness validation, not native lifecycle observations. |
| `tests/differential/reference/entry_lifecycle.py`, `test_entry_lifecycle.py` | Input/producer admission, launch planning, observation parsing, failure classification and integrity controls. |
| `tests/fixtures/lifecycle/lifecycle.c`, `tests/fixtures/generate.py` | Adds the dedicated lifecycle specimen family and generation path. A shared generator byte change affects the existing managed and retirement source contracts even where their emitted fixture logic is textually unchanged. |
| `tests/CMakeLists.txt` | Registers three lifecycle checks: `windows_entry_lifecycle`, `entry_lifecycle_observer`, `entry_lifecycle_evidence`. This whole-file change affects all eighteen active observation contracts. |
| `tests/integration/test_executable.py`, `test_reference_entry.py` | Adds fixture-boundary and entry-disposition checks; preserves the distinction between intentional entry-return research and ordinary explicit exit. |
| `tests/differential/qualification-associations.json`, `qualification-baseline.json` | Retains the complete old inventory, records prior-branch history and eighteen `.ci4c1.v1` successors, with explicit transitions. It changes source applicability, not the semantic obligations or admission space. |

The grouped inventory above accounts for every changed file, including each
ledger, fixture, test and workflow. CI.4c's exact diff is available at the
[integration commit](https://github.com/RecastIR/forge/commit/cc591629aa864ebe3d7fdba9ea71fc079ccfc401).

## Audit effects by dimension

| Dimension | Reconciliation at the actual INT.2 parent |
| --- | --- |
| Findings | No production edit resolves REC/native identity, guest admission handoff, all-alias concurrency, cleanup outcome preservation, provider cardinality or unimplemented application capabilities. Later execution changes the bounded qualification findings, not their original snapshots. |
| Architectural decisions | Merge supplies no acceptance for ARCH3, BUILD1, IO.2a, PATCH or provisional CI.4c decisions. Assignment-authorized constraints are recorded separately from new recommendations. |
| Production behavior | Same compiler/runtime/CLI trees as the audit baseline. New tests can expose behavior; they do not implement process lifecycle, threads, continuation, crossing loads or multi-image execution. |
| Evidence applicability | Old `.memg10ci.v1` observer contracts remain historical. Eighteen current successors bind the changed build/generator bytes. Baseline observations remain valid at their producer but are not silently attached to current contracts. |
| Qualification contracts | Twenty-six forms and 139 obligations are unchanged after removing only the explicit observation-contract references for comparison. Required policies/configurations, restrictions and independent-reference roles are preserved. |
| Empirical questions | The CI.4c native/Wine lifecycle plan remains unexecuted in the retained ledger; specialized CONC and complete native CPU.3f campaigns also remain outside ordinary CI's inventory. |
| Operations | The ordinary workflow still allocates three macOS jobs. The project may have at most two active development tasks; INT.2 runs as the sole active task and requests no extra runner work. |

### Registry transition measurements

These are historical/source-inventory measurements, not support percentages.

| Metric | Shared baseline `9f292d0` | INT.2 parent `cc59162` |
| --- | ---: | ---: |
| Forms | 26 | 26 |
| Semantic obligations | 139 | 139 |
| Retained observation contracts | 207 | 238 |
| Active observation contract references | 18 | 18 |
| Source-digest entries | 6,685 | 7,682 |
| Distinct source paths in retained contracts | 68 | 68 |
| Combined associations/baseline bytes | 2,493,249 | 2,802,236 |
| Retained form changes / observation transitions | 468 / 354 | 532 / 403 |

All 207 baseline contract objects survive exactly. The 31 additions comprise
thirteen earlier CI.4c-branch historical contracts plus eighteen new active
successors. The latter change `tests/CMakeLists.txt` for all eighteen and
`tests/fixtures/generate.py` for the five managed contracts. Merely regenerating
digests is not acceptance; the changed observer/build scope remains subject to
the existing reviewed-transition rules. INT-R011 addresses the renewal cost.

## Subsequent CI and research status

The [shared-baseline run](https://github.com/RecastIR/forge/actions/runs/48412475259)
completed successfully after the audits' inspection cutoffs. The
[CI.4c PR run](https://github.com/RecastIR/forge/actions/runs/48413697546) also
completed successfully at its recorded tested merge. They are two distinct
executions and two distinct source-contract generations. The
[main push run](https://github.com/RecastIR/forge/actions/runs/48426558754) is
tracked separately; its then-observed state and the artifact inspection limits
are in [qualification reconciliation](qualification-reconciliation.md).

The successful CI.4c ordinary run produced `entry-lifecycle-inputs` artifact
`16341359695`, with ZIP SHA-256
`1085908199a82eb07156e9c625a3224263d15efad056f16d2fe5cc29a0de16bd`.
This is a producer input package, not a retained lifecycle experiment. The
existing archive validator returns success for a structurally valid empty
archive: zero experiments, zero environments, zero interpretations and zero
runner minutes. That outcome must not be displayed as lifecycle qualification.

C02–C04, raw-entry width/termination hypotheses and the loader-worker stall
remain empirical prerequisites. The existing experiment budget is 58 of 60
maximum runner minutes: source preparation 3, Windows 36, Wine 19, with 103
planned launches and no automatic retry. This is a proposed future cost, not
INT.2 consumption. No experiment was launched.

## Preservation and reproducibility

The reconciliation uses Git objects and immutable audit URLs rather than
depending on audit branches remaining unchanged. The following read-only checks
identify the relevant boundaries:

```sh
git log --format='%H %s' 9f292d082051d93e8e5ef4d34335fce8ecc363fc..cc591629aa864ebe3d7fdba9ea71fc079ccfc401
git diff --name-status 9f292d082051d93e8e5ef4d34335fce8ecc363fc cc591629aa864ebe3d7fdba9ea71fc079ccfc401
git diff --exit-code 39dd33d1e32ea6fbf4d25c3a33ba5f219325f858 cc591629aa864ebe3d7fdba9ea71fc079ccfc401
git rev-parse 1933248ec72dbe4ebc17f22b78f7b52dbb31be6a:docs/research/architecture-integration/int1a
git rev-parse 2132dfffb85b8f19c5fbd5c8d060067eccb885ed:docs/research/architecture-integration/int1b
```

The tested synthetic merge was restored with `git fetch origin
39dd33d1e32ea6fbf4d25c3a33ba5f219325f858`; this imports history without changing
the branch. Historical comparison used a detached scratch worktree at the exact
shared baseline. No archived native executable was run. The validation report
records successful checks and blocked hosted-only replays separately.

After maintainer acceptance and audit merges, compare the two directory tree
objects above against their merged paths, reconcile INT.2 with the resulting
main revision, and record actual decision acceptance before any INT.2 merge.
Neither an ordinary green run nor this reconciliation authorizes that merge.

## INT.2a integration readiness

INT.2a continues from reviewed PR #97 head
`e4edf297fc6bb7c364982bbc9dae425fed8ecda8`. Fresh remote inspection found main
still at `cc591629aa864ebe3d7fdba9ea71fc079ccfc401`; there is no intervening main
commit to reconcile. PRs #95/#96/#97 remain open, draft and unmerged. #95 and
#96 still have their exact reviewed heads and directory tree identities above.
Their complete diffs are ten files exclusively in `int1a/` and thirteen files
exclusively in `int1b/`; neither changes a canonical contract or shared index.

A local `git merge-tree --write-tree` simulation of main → INT.1a → INT.1b →
reviewed INT.2 found no conflicts. It wrote disposable Git objects only: no
branch ref, worktree, PR state or main integration was changed. The two-audit
tree is `c07788430bc3a9b8ad2d2fb6edd13a0c3361fa40`; the reviewed INT.2 integration
tree is `08724fd7f8ee6c15a16f89ba3d45da0c00a55b54`. Both audit directory IDs and
all 28 reviewed INT.2 paths remain byte-identical in that simulated result.
This is a readiness check, not authorization to merge or a replacement for
reconciling the actual resulting main after authorized audit integration.

| PR | Preserved head | Publication / integration disposition |
| --- | --- | --- |
| #95 INT.1a | `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a` | Unchanged reviewed snapshot; applicable publication checks and maintainer merge authorization remain required. A skipped publication is not a passing check. |
| #96 INT.1b | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` | Its own run 48425406448 failed Sanitize and regression acceptance; main's success does not replace it. No rerun or branch repair is performed here. |
| #97 INT.2 | Reviewed `e4edf297fc6bb7c364982bbc9dae425fed8ecda8`, followed by INT.2a | Evidence preserved; all twelve material decisions pending; ordinary publication status is recorded separately in coverage. Remains draft and unmerged. |

### Authorized integration sequence still required

1. Preserve the evidence and verify the eight original comparisons — completed;
   see [preservation](evidence-preservation.md).
2. Obtain explicit acceptance for the precise D01–D12 scopes — pending.
3. Finalize only approved canonical amendments — blocked on step 2; all fifteen
   prepared locations remain available for review.
4. Review/authorize merging INT.1a and INT.1b and resolve applicable publication
   gates — pending; neither audit is changed or merged by this task.
5. Reconcile INT.2 against actual main containing both audit snapshots — pending
   their authorized integration; the local conflict-free simulation is preliminary.
6. Verify both audit directory identities and final INT.2 integration scope
   against that main — preliminary checks pass; final check remains required.
7. Complete applicable publication checks — independently tracked in coverage;
   neither `[skip ci]` nor another revision's green run is sufficient.
8. Obtain explicit authorization to merge INT.2 — pending; no automatic merge.
9. Proceed to INT.3 only after the agreed integration boundary — not launched.

## INT.2b baseline and integration checkpoint

INT.2b starts from reviewed INT.2a
`7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf`. At the December 9, 2026,
21:04:48 EST / December 10, 02:04:48 UTC live check, main and both audit heads
still matched the exact task-preparation revisions above. All three PRs were
draft/open/unmerged, and both reviewed audit directory tree identities matched.
No main or audit branch was modified during this preparation.

The earlier INT.2/INT.2a sequences above retain their historical context. The
current [eleven-step controlled sequence](integration-readiness.md#controlled-integration-sequence)
adds BUILD.0d's validated and authorized integration before audit publication
disposition and merges, then reconciliation against actual resulting main.
The original INT.2 sole-task statement does not override the explicit INT.2b
assignment of BUILD.0d as its parallel task. No speculative integration tree is
treated as an actual merge or as evidence for a future head.

## INT.2b explicit acceptance checkpoint

The published preparation at `9d5c1b6a19c83015917cdc4da493b66acdd75c69`
was followed by explicit maintainer approval of D01–D12 within their documented
scopes, conditions and exclusions. The [approval receipt](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
was created at `2026-12-10T02:29:49Z`, dated December 9, 2026 (EST).
The twelve accepted dispositions and fifteen finalized canonical amendments
supersede the earlier pending status only. All earlier cutoffs, original
research results, producer identities and historical JSON checkpoints remain.

Architecture approval is separate from BUILD.0d native acceptance, publication
checks and merge authorization. BUILD PR #98 remains its owner's integration
prerequisite; no BUILD branch change is imported here. No audit branch or main
revision is changed. The current live CI and integration records, not these
historical cutoffs, determine the next controlled step. After authorized BUILD
and audit integration, reconcile against actual resulting main and verify both
preserved audit directory identities before #97's final publication checks.
