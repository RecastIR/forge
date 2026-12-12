# Offline dependency and compatibility replay

[The independent replay](offline.py) checked the worker at `c74154c1af48c7c5cc424d8e493471093f97a9b9` on Darwin arm64 with official Go 1.27.4 and CPython 3.12.16. The [record](offline.json) includes the target-specific compiler listings, selected file SHA-256 values, native executable metadata and comparator identities. It is observational. The trusted owner uses the [separate job protocol](lifecycle.md).

The [previous replay](https://github.com/RecastIR/forge/blob/5317db73804c12412d43e3f40baabf7ac44f2fd6/docs/research/tooling-architecture/tool-r4/offline.json) at `9e32f75ce38d11cb4d38991c02dccf0d85c90614` produced executable SHA-256 `f878f749b91a96d27ad5e9eec95fdff17939bd8dc4a59242da5cfc60d975e0d0`. After the integer conversion, signed zero and Unicode duration corrections, three compiled admission sources changed. All four package listings, approved dependencies, 100 diagnostic comparisons and historical outcomes remained stable. The new executable also passed the [full worker memory checks](resources.md#full-worker-memory-checks).

## Independent inputs and results

* The [original R2 verifier](../tool-r2/offline.py) ran from the clean acceptance revision `d9d34680da8c74ba06130c940926340472c2a4ad`. Its [contract](../tool-r2/contract.json) matched SHA-256 `5bb3ea884a6e20295ceacd4d89c17eae0299d6500446c75354186151c04b6465`. All R2 inputs and four original listings matched. The prepopulated module archive reproduced the approved origin, revision, archive hash and both h1 sums. The combined snapshot retained the reviewed module files, all 26 vendor files including license and manifest, the derived name profile and selection embed.
* Target discovery used `go list -deps -json -mod=vendor -trimpath -buildvcs=false ./ctest-junit` for Linux and Darwin on amd64 and arm64. The replay extended R2's local allowlist by exactly the input and admission packages. Each listing included four local packages with 20 Go files, one embedded selection and the same three external packages with 23 active Go files. The experimental SIMD source remained ignored. Darwin had 112 standard packages and Linux had 114. Only Darwin arm64 executed the worker in this replay.
* The native archive, installed tree and driver matched the approved distribution. Two successive native builds in a fresh private cache produced SHA-256 `ebdd7e54ced0214c5487ec7dee036c99148d8ce76441d5193155206ba3f89bd3`. Both reported the expected selection identity. Linked metadata contained the sole approved external module. The vendored executable omits its h1 string, so verification uses the independent archive and source checks.
* All 100 [R2 diagnostic cases](../tool-r2/diagnostics.py) matched the original #112 reader, expected XML dispositions and recorded ElementTree outcomes. Rejections preserved exit 4, empty stdout, diagnostic kind, path, code and byte anchor. The comparison uses structured fields, allowing different parser message text.
* A disposable copy replaced only the embed with the original 54-name selection. The historical comparator reproduced the independent original comparison SHA-256 `5432f54ad430fe2c9b7f44fae577e2377f29b3a8f832250617e9e8a1b27b3bce`. It checked 53 frozen dispositions, 21 supplemental cases, eight XML controls, 87 policy cases, 34 inventory and precedence controls, 14 lazy controls and three retained A1.CPU.2 reports. The inventory ledger verifies declared outcomes separately from the main digest. The original compiled mutations run in [historical replay](history.py). This temporary embed has no current admission authority.

## Reproduce

Use the [R2 checkout preparation](../tool-r2/validation.md#prepare-inputs) for clean `C`, `M` and `H` trees and their historical Git objects. Set `R2` to the separate acceptance checkout above. Build the original `C` and `H` tools on their own revisions with the verified driver. Set `HISTORY` to the fresh `historical.json` from the `reader` step of [history.py](history.py). That ledger must identify the current prebuilt historical executable and match the approved historical comparison. Supply the official archive itself as `GO_ARCHIVE` and the reviewed, already populated module cache as `MODULE_CACHE`. Keep the cache available only to the archive verifier. Compiler discovery and builds set GOPATH and GOMODCACHE to `/dev/null`, disable network resolution, workspace mode, CGO and automatic toolchain selection, and use the same vendored flags.

```sh
export C M H R2 HISTORY GO_ARCHIVE MODULE_CACHE FORGE_CTEST_JUNIT_GO
export WORKER_REV=c74154c1af48c7c5cc424d8e493471093f97a9b9
python3.12 -B docs/research/tooling-architecture/tool-r4/offline.py
```

The command prints a new record to stdout and leaves reviewed material untouched. This local replay issues no provisioning receipt, changes no active gate and claims no hosted execution.
