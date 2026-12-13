# R7 qualification applicability

**No successor activated.** The [assessment](assessment.py) compares integrated main `c2d0bf9`, consolidated R6.1 `356a631`, reconciliation `34dcad2` and the implementation named by `WORKER_REV`. The output identifies full revisions, the worker executable, review sources and the exact old and new hashes. Python still owns production qualification, independent producer verification and aggregation.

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
