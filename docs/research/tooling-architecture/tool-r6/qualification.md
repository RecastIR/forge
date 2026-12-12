# R6 qualification applicability

**Python remains authoritative.** The [read-only assessment](assessment.py) found the same 13 failed assertions as accepted R5. The [ledger](evidence/qualification.json) records the source membership, observations, assertion details and their attribution. Neither candidate qualifies the current observation contracts. No successor was created or activated.

## Revisions and inputs

| Role | Revision |
| --- | --- |
| Original main and historical comparator | `137e807786a8c94cd017415fd80c4fbf3cadbdb3` |
| Current integrated main after #119 | `02fd39b6a05bc034179c6054aa9e26334de2f6ac` |
| Accepted R5 | `016ab9f7830195a8ef5ed9c9ee91b33e6c5a6ce9` |
| First reconciliation | `2e8e43f926b931a668c428a0989ff0ba4258cef1` |
| Reconciliation including #119 | `9c9271e5d6d26e79b993e2b3977f4cae4644ecea` |
| Tested R6 implementation | `9e8739a30a2cf245ee425096a96d5f0528b45e73` |

The [A2.REC.1 merge](https://github.com/RecastIR/forge/pull/119) changed 42 paths. All 42 match the new reconciliation at the tested R6 revision. Of those, 41 files match current main byte-for-byte. The shared testing guide preserves the two previously reviewed tooling edits and all 16 lines added by #119. Replaying the three-way file merge yielded the same blob, `630c89138a52b9103bd7c9bc8cc6543deca36ca5`.

None of those 42 paths overlaps the tooling review set. Six compiler and test paths fall in the pilot's broader source scope. They are shared with current main, leaving the four inherited pilot differences. The original and current main source assessments matched apart from the base revision. The interpreter probes retain their original identities. Their registration, fixture and comparison inputs remained byte-identical.

The prospective review contains **399 paths**. It retains all 377 hashes at their [R5 reference revision](../tool-r5/evidence/qualification.json) for comparison and adds five Go files, ten R6 review and handoff files, and seven existing build or provisioning inputs. The ledger distinguishes newly included paths from changed bytes. It separately lists review scripts added or edited after the tested revision. Those scripts supply controls and measurements. The sealed worker and the source guard are pinned to the implementation above.

The active, review, guard and compilation sets overlap.

| Set | Observation |
| --- | --- |
| Active qualification inputs | 134 paths, four inherited differences from integrated main |
| Review controls and comparison sources | 139 paths, including the original Python workflow, registrations, [interpreter investigation](interpreter.md), R5 replay and R6 live controls |
| Observed sealed source guard | 159 files and 27 directory names matched independently enumerated paths and digests, including `Makefile`, `CMakePresets.json`, `cmake/workflow.py` and the isolated handoff |
| Compiler inputs on Darwin arm64 | Eight bootstrap files across two packages. The worker compiled 52 files across six local and three upstream packages, including 23 upstream sources |
| Independent A2.1 preservation check | All 61 application payload paths matched integrated main, accepted R5, reconciliation and tested R6. Both QR Go files participate in the tooling guard |

The offline build, protected replay, lifecycle and live job identified the same worker, SHA-256 `518c6680e20f1cfb3bdba37f5df0d72b4d4d348b8332a7dff217fc0fc9c1850a`. This observation applies to the tested session inputs. Each new revision requires a new sealed job.

## Regression attribution

| Suite | Original and current main, each | Accepted R5 | R6 |
| --- | --- | --- | --- |
| `test_coverage.py` | 59 passed | 51 passed, 8 failing methods and 9 failed assertions | Same failures |
| `test_qualification_evidence.py` | 66 passed | 62 passed and 4 failed assertions | Same failures |

Both R6 suites exited 1. The comparison checked the ordered identities of all 125 methods across all four trees, then matched every failed case, subtest, assertion expression and result against the R5 ledger. No new failure or skip appeared. The coverage method for incomplete or incompatible selected evidence accounts for two assertions.

The four inherited changes are `Makefile`, `tests/differential/test_coverage.py`, `tests/integration/lift_inventory.py` and `tools/native_oracles.py`. Each affects all 29 selected observation contracts, spanning 36 links to 29 forms. They change observer identity, which makes previously current claims stale and affects acceptance counts. R6 changed none of those files. The older module change remains visible to the shared-scalar, compilation-units and block-recovery input sets. Native differential and managed source sets retain their earlier identities.

Both validators exited 0 with no validation failures. Structural validation reported 29 stale, two unqualified and one unknown form. Historical validation retained the pilot at its recorded identity and reported 31 stale and one unknown form. The same 17 protected file hashes and 459 retained observation objects remain accounted for.

An earlier sandboxed attempt at `163a9ce` stopped during the independent reference control with signal 4 in Unicorn 2.1.4's `init_cache_info`. A focused native rerun passed and the full native suite reproduced the four inherited failures. Both final regression suites ran to completion on the authorized Darwin arm64 host at the tested revision above.

## Reproduction

Use the review checkout for the assessment. Export `I`, `CURRENT`, `R5` and `W` as the original main, current main, accepted R5 and tested R6 views respectively, plus a private external `OUT`. Use the pinned Python 3.12 environment with Unicorn 2.1.4. Run these commands in each view, setting `label` to `i`, `current`, `r5` or `r6`. Record both statuses, including the expected nonzero statuses for candidate views.

```sh
python3.12 -B tests/differential/test_coverage.py -v > "$OUT/$label.test_coverage.log" 2>&1
python3.12 -B tests/differential/test_qualification_evidence.py -v > "$OUT/$label.test_qualification_evidence.log" 2>&1
```

Run both validators in the clean tested view. The assessment also consumes that revision's independently obtained `offline.json`, `lifecycle.json`, `stage-session.json` and `live-guard.json` from the same private output area.

```sh
base=02fd39b6a05bc034179c6054aa9e26334de2f6ac
(cd "$W" && python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json) > "$OUT/r6.structural.json"
(cd "$W" && python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json) > "$OUT/r6.historical.json"
python3.12 -B docs/research/tooling-architecture/tool-r6/assessment.py > "$OUT/qualification.json"
```
