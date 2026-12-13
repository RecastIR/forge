# R7 qualification applicability

**No successor activated.** The [assessment](assessment.py) compares integrated main `c2d0bf9`, consolidated R6.1 `356a631`, reconciliation `34dcad2` and the implementation named by `WORKER_REV`. The output identifies full revisions, the worker executable, review sources and the exact old and new hashes. Python still owns production qualification, independent producer verification and aggregation.

[F1](f1.md#source-bindings) records the subsequent publication changes and their separate assessment. Keep the original hashes and observations below tied to their measured revisions.

## Reviewed identities

The [R6.1 ledger](../tool-r6-1/evidence/qualification.json) supplies the 402 historical paths and their [R6 predecessor](../tool-r6/evidence/qualification.json). The 17 protected content hashes, 459 observation objects, form digests and 36 links between 29 selected contracts and 29 forms remain bound to the original review. The selected contracts reference 134 distinct files. Their applicability changes as follows.

| Drift from integrated main | Contracts affected | Attribution |
| --- | ---: | --- |
| Six inherited differences | 29 | Makefile, CTest registration, coverage tests, lift inventory, process inventory tests and native oracles. R7 changes the Makefile, nested test scratch registration and coverage tests again. |
| Seven further differences | 29 | Native test action, build workflow, host comparison, coverage reporting, producer evidence, native qualification and test shell. |
| Three further differences | 19 | Ordinary differential execution, evidence and negative suite. These files are outside the ten managed memory-event observation lists. |

This gives 16 changed sources for each ordinary contract and 13 for each managed memory-event contract. “Managed” in that historical catalog refers to memory observation, independently of the R7 build-directory choice. The assessment checks each contract's exact changes against both validators. A common list for all 29 would lose that distinction.

**Prospective review.** Reconstruct the file map by combining the nonempty entries of `live-guard.json` under `sources` with `outside_guard` in the assessment. The latter includes inherited controls and the R7 scripts listed under `review`. The file count and SHA-256 of canonical compact JSON with sorted keys cover that union. The separate guard digest also binds directory entries. Git expansion of the application roots checks the sealed inventory, including the interpreter probe and both project dependencies, CMake and Conan inputs, fixtures, independent comparators, quarantine checks, Go packages and vendor tree. Worker records identify any additional offline, lifecycle and stage receipts cross-checked. Review scripts may postdate the tested executable. Generated registrations, configuration and runtime products require their own per-run evidence.

The [recomputed ledger](evidence/qualification.json) covers **1,919 files** at SHA-256 `c114a39fa0e965aba1dc58e0f8642ef05b1b590b0fca0a5d655dfc1634a48732`. The sealed guard contains 1,800 files and 264 directory entries. The other 119 files include 14 R7 review inputs. The application projection SHA-256 is `04843d7cb03d2ef18b79ea868330efd57854d5bcbaa793d14b4f88ef3553573e`. Bootstrap selects eight project files and worker compilation selects 54 on each of the four targets. Standard library hashes are separate.

Both validators reported all 29 selected contracts changed, with zero validation errors. The structural view has 29 stale, two unqualified and one unknown form. Historical readback validates the retained pilot at its original scope and reports 31 stale forms and one unknown. None of these results restores current applicability.

## Effects on other owners

Reconciliation imports four applicable A2.REC.2a paths from main, covering jump-table recovery, its assembly fixture and integration and unit tests. The assessment separates these from R7 edits. The pilot sees all four. BUILD.0, BUILD.1a and the native follow-up see the compiler change. R7 adds the two new Python files in `cmake/` and changes both the workflow and test registration in all three scopes. BUILD.0 and the follow-up also bind the Makefile. These are source changes only. BUILD.1-V remains open.

The 102-file native differential set contains the same CTest registration path. Its hash changes again for managed scratch isolation. All five memory-event owner lists see both the revised registration and the native action change. Shared-scalar, compilation-units and block-recovery retain the inherited Go module difference. The shared-scalar launcher is independently covered by the sealed inventory. See `owners` for each declared set, including the broader pilot scope, at all four revisions.

## Regression check and next review

Main passed 59 coverage and 66 qualification-evidence methods. The consolidated base reproduced all 13 inherited assertion failures. Nine are in eight coverage methods, including separate missing and unavailable subtests. Four are in qualification evidence. Changed observer identities make otherwise current claims stale and affect acceptance and derived counts. The assessment requires exact agreement between R7 and the base on ordered methods, cases, subtests, assertion expressions and results. It rejects errors, skips and changed assertions. The emitted `regression` section retains the failures. A successful comparison still leaves those suites failing.

Run from the review checkout with `OUT` pointing to a private directory containing the six verbose logs named `{main,base,r7}.{test_coverage,test_qualification_evidence}.log`, the two validator reports `structural.json` and `historical.json`, and `live-guard.json` from the tested implementation. Export the full tested commit as `WORKER_REV`.

```sh
python3.12 -B docs/research/tooling-architecture/tool-r7/assessment.py > "$OUT/qualification.json"
```

Before any change of authority, independently review the 29 old-to-proposed observation mappings and the additions beyond their frozen source lists. Preserve every old object and record each proposed replacement, owner, reason and applicable configuration. Obtain fresh evidence for the reviewed producer and executable identities, rerun ordinary and managed comparisons, validate the pilot at its recorded scope and repeat independent aggregation and both regression suites. Resolve settlement and build-reuse obligations separately. Only a later approved qualification change can activate successors.

## Publication recheck

Main advanced independently to `d162439b4e30b2feffe8c388c75e24e6527afcff` during publication. [A2.REC.2b](../../application-workloads/a2-rec2b/README.md) changed the documentation index and added 19 files under its research directory, including separate opt-in probe controls. These 20 paths are disjoint from the complete R7 map. A fresh comparison of all 1,919 hashes against Git objects at `6d005b47928c343c4856bef88873e4dcd4975cc6` matched the tested and review files. All 17 protected hashes matched on both branches. The original sealed job and performance records remain pinned to their observed revisions. There was no additional application campaign.

The new baseline `ca72ffde1b1bfd1a8182158c81dde465b6f3f264` reconciles the first baseline with current main. Its tree `408e4b4ee129030d8eae661331fa4cc9d92eb015` equals the clean merge of `356a631` and `d162439`. R7 integrated that exact baseline in `6d005b4`. The [R7-only comparison](https://github.com/RecastIR/forge/compare/ca72ffde1b1bfd1a8182158c81dde465b6f3f264...codex/tool-r7-build-owner) excludes both application increments.

Both verbose commands in [reproduction](validation.md#reproduction) ran again on current main and the reconciled candidate. The ordered method digests matched. R7 still matched the consolidated base on every failed case, assertion expression and result. Both validator invocations from [the regression step](checks.sh) ran with `--base-ref d162439b4e30b2feffe8c388c75e24e6527afcff` at `6d005b4`. All contract rows, form status counts, pilot statuses and validation results matched the original assessment. The table hashes the raw local streams before path normalization.

| Run | Result | SHA-256 |
| --- | --- | --- |
| main test_coverage | 0 failures in 59 methods | `630aa88653816ba8060355c2351ccdb310f045bebef4eb218a85429277d17e38` |
| r7 test_coverage | 9 failures in 59 methods | `9da5d17f8c5e48126810d1b0e7b707d407ca078ee86c3a00ff97ac050f73e81e` |
| main test_qualification_evidence | 0 failures in 66 methods | `6c66d6622863d5691ca7042221d41ca4bb88243fe6b3cddcfd48619f798dbe75` |
| r7 test_qualification_evidence | 4 failures in 66 methods | `647d0a8192751476944e6b7a7becd8f2b2f048c2b59f1fdac4d5ac8aeae65f02` |
| structural | 29 changed contracts | `6d4a3d5baa6d82d83f0f0868914d549aa96b8c98491204cc4b9c21324b412b46` |
| historical | 29 changed contracts | `ced71615331d54ac28d74b0bbae099fa6bc7835730569cb7cefa3a7c893e1edd` |
