# R4 qualification applicability

Python remains authoritative. [Assessment](qualification.json) records the local replay at `c74154c1af48c7c5cc424d8e493471093f97a9b9`, the combined implementation exercised by the [sealed lifecycle](lifecycle-r4.json). It also hashes the current review controls. It verifies every live guard file and every directly bound source against the tested revision. A new job must establish its own owner and worker at its own revision.

## Existing qualification evidence

[Integrated main](https://github.com/RecastIR/forge/commit/137e807786a8c94cd017415fd80c4fbf3cadbdb3) and the [common candidate](https://github.com/RecastIR/forge/commit/5dd4d5718283af9f5621ff8b6ad5a69cc523ca77) were compared with R4 on Darwin arm64, CPython 3.12.16 and Unicorn 2.1.4. The two suites ran with their original assertions. No test was skipped.

| Suite | Integrated | Common candidate | R4 |
| --- | --- | --- | --- |
| Coverage | 59 passed | 51 passed, 8 failing methods, 9 assertions | Same 9 failures |
| Qualification evidence | 66 passed | 62 passed, 4 failing methods, 4 assertions | Same 4 failures |

Each failure matches the case, subtest where applicable, assertion expression and result of the common candidate and [earlier reconciliation](../junit-integration/reconciliation-results.json). The JSON `regression` section retains the complete triples. The difference from integrated main is real. Changed observation contracts yield stale claims, block previously passing evidence and alter expected acceptance counts. On every selected contract the four whole-file changes already on the common branch are the Make target, the stage fixture in `test_coverage.py`, and the shared selection imports in `lift_inventory.py` and `native_oracles.py`. No R4 change adds to these four. No baseline, historical object, assertion, form association or successor was changed.

| Qualification mode | Validation failures | Existing forms | Historical pilot |
| --- | --- | --- | --- |
| Structural | 0 | 29 stale, 2 unqualified, 1 unknown | Not executed |
| Historical and current | 0 | 31 stale, 1 unknown | Validated |

Both modes exited 0 with no contract changes requiring review in the protected records. Both report the same 29 changed observations. The historical replay validates prior evidence at its recorded identity. It confers no current qualification. An earlier sandboxed evidence run at `bf2047e` stopped with status 132 during `IndependentSetupOwnerIntegration`. Its complete local rerun and the fresh run at `c74154c` outside that sandbox produced the same four failures. Only the completed run at the tested revision is counted.

## Proposed review boundary

[Recomputation](assess.py) starts from the integrated 459 observation objects, 29 active contracts and 134 active source files. The active contracts link to 29 forms through 36 contract–form pairs. The exact distinct union is `projection.projected_count` in [qualification.json](qualification.json). Its `paths` map and per-contract hashes bind current bytes. The count includes the earlier consuming edges, independent production and verification sources, current guard and executable review controls across the JUnit investigations and R1–R4. It excludes retired file locations, generated measurements and prose. `main_to_common` and `common_to_combined` retain changed or absent paths, including the moved policy and lift sources and retired compatibility file.

The guard contains 143 files and 24 directory names. It covers all of `tools`, the [reviewed dependency contract](../tool-r2/contract.json), the Python selection and lift consumers and the canonical lift and process inventories. The measured Darwin owner selected eight nonstandard source files. The worker selected 44 inputs including the embed and 23 upstream files. The assessment verifies their membership, records selected source hashes, dependency and executable identities, and preserves all 26 vendor files. The [lifecycle](lifecycle.md) separately binds compiler identity, linked modules, capability, receipt and job-local executable lifetime. Report and configured-inventory bytes are operation inputs.

The [A2.1 change on main](https://github.com/RecastIR/forge/commit/137e807786a8c94cd017415fd80c4fbf3cadbdb3) includes a separate QR workload. Its 44 paths under `tests/differential/workloads/qrencode` account for 44 of the 48 pilot-scope differences from main. The other four are the inherited coverage fixture, selection loader, lift consumer and v2 provisioning tests. Neither QR tool file is on the common branch. Integrating them later would change the broad guard and require a new assessment. Neither changes the selected gate or the method inventory here.

## Independent producer identities

Shared scalar (21 inputs), compilation units (20) and block recovery (21) each change only `tools/go.mod`. The offline import check found only their own three packages and `internal/research` beyond the standard library. Their tests passed with the verified compiler root explicit. The first trimmed test omitted `GOROOT` and failed to launch `bin/go` in `TestPinnedBuildRetainsObservableSourceIdentity`. The rerun supplied the real root required by that nested build. Keep historical receipts tied to their original source snapshots. New captures must record the changed module identity. All 102 native differential inputs and all five managed source sets (19, 26, 30, 31 and 34 paths) retain their hashes across all three trees.

## Reproduction

Use the clean integrated checkout `I`, common checkout `B`, and external results directory `OUT`. Run from R4 with the above Python environment and the verified Go distribution on PATH. Preserve nonzero command outcomes. For a byte comparison with this record, run the two qualification commands at the recorded tested revision, then run the projection with the current control sources.

```sh
MAIN=137e807786a8c94cd017415fd80c4fbf3cadbdb3
D=docs/research/tooling-architecture/tool-r4
for suite in test_coverage test_qualification_evidence
do
  (cd "$I" && python3.12 -B "tests/differential/$suite.py" -v) >"$OUT/tool-r4-i.$suite.log" 2>&1
  (cd "$B" && python3.12 -B "tests/differential/$suite.py" -v) >"$OUT/tool-r4-b.$suite.log" 2>&1
  python3.12 -B "tests/differential/$suite.py" -v >"$OUT/tool-r4.$suite.log" 2>&1
done
python3.12 -B tests/differential/qualification.py --base-ref "$MAIN" --structural-only --format json >"$OUT/tool-r4.structural.json"
python3.12 -B tests/differential/qualification.py --base-ref "$MAIN" --format json >"$OUT/tool-r4.historical.json"
python3.12 -B "$D/assess.py" "$I" "$OUT" >"$OUT/projection.json"
cmp "$D/qualification.json" "$OUT/projection.json"
(
  cd tools
  export GOROOT="$(go env GOROOT)" GOENV=off GOWORK=off GOTOOLCHAIN=local CGO_ENABLED=0 GOPROXY=off GOSUMDB=off
  go list -deps -trimpath -buildvcs=false -mod=vendor -f '{{if not .Standard}}{{.ImportPath}}{{end}}' ./shared-scalar ./compilation-units ./block-recovery
  go test -trimpath -buildvcs=false -mod=vendor -count=1 ./shared-scalar ./compilation-units ./block-recovery
)
```

No hosted trial, independent reference rerun, guest settlement, successor activation or producer admission follows from these checks. See the [remaining Python responsibilities](python-inventory.md).
