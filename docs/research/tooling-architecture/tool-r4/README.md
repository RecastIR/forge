# TOOL.R4 · Completed CTest report admission

**Shadow only.** Python retains the active gate and all qualification decisions. This branch changes no workflow, CMake preflight, active caller, Release filter, protected qualification baseline or existing association.

[Sealed use](lifecycle.md) · [Independent validation](validation.md) · [Build and dependency evidence](offline.md) · [Resource limits](resources.md) · [Measurements](performance.md) · [Qualification impact](qualification.md) · [Remaining Python owners](python-inventory.md)

## Maintainer acceptance

On December 12, 2026, the maintainer accepted [TOOL.R4 at `5129679b441118edde7f1d2af4f664065e236924`](https://github.com/RecastIR/forge/commit/5129679b441118edde7f1d2af4f664065e236924) as the reviewed unified Go completed-report admission candidate. Acceptance covers the combined R2/R3 implementation, [authenticated xmltext dependency](offline.md), dependency-free bootstrap, typed admission package, single parse per report and [native Darwin arm64 sealed-session evidence](lifecycle.md#native-observations).

The maintainer accepted all [nine XML ceilings](resources.md) and the [JSON bounds](../../../../tools/internal/ctestadmission/config_json.go). The configured inventory allows 16 MiB and nesting depth 64. Each canonical inventory and each process or lift record allows 1 MiB and depth 32. Collections allow 4,096 members and integer conversion allows 4,300 decimal digits. The valid-JSON contract intentionally rejects bare `NaN`, `Infinity` and `-Infinity` even in ignored metadata.

The [717.53 MiB peak RSS](resources.md#full-worker-memory-checks) is a local observation. It guarantees neither a memory ceiling nor a safe concurrency level. Future integration must preserve per-operation accounting and assess aggregate memory across concurrent admissions.

The maintainer accepted the [measured performance trade-offs](performance.md). Evaluate future costs at the complete operation-owner boundary. Do not start another standalone launcher or parser optimization campaign. Carry the [virtual-environment Sanitize command-binding discrepancy](validation.md#local-quality-checks) into preflight integration as an existing environment compatibility finding. It reproduced on main, the common candidate and R4.

Keep [draft PR #118](https://github.com/RecastIR/forge/pull/118) unmerged. Preserve [historical mutable v2](#developer-compatibility), independent producer and aggregate verification, and all original [qualification records](qualification.md). Acceptance authorizes no active authority transition, successor activation, hosted allocation or production qualification.

## Reviewed inputs

| Role | Git identity |
| --- | --- |
| Common base | `5dd4d5718283af9f5621ff8b6ad5a69cc523ca77` |
| Suspended #112 and historical development checkout | `3e7fca9a113c5dadccb4b7405dcc48244a5f7440` |
| #116 R2 implementation and acceptance | `90d22331b387d1d013e54bd738929e5f08fb7cd6` and `d9d34680da8c74ba06130c940926340472c2a4ad` |
| #115 R3 implementation and acceptance | `20322692aa7d137442bea86fbe41de6f90a723e9` and `492e245234e0793cd0d406c2fb86c5c48cc62f0a` |
| Integrated Python comparator | `137e807786a8c94cd017415fd80c4fbf3cadbdb3` |
| Combined worker, lifecycle and qualification target | `c74154c1af48c7c5cc424d8e493471093f97a9b9` |

Both acceptance revisions were documentation-only. Two integration merges preserve their histories and the separate [R2 approval](../tool-r2/contract.json) and [R3 evidence](../tool-r3/README.md). The common branch stays at its reviewed identity. Main advanced from `1cc33fb` through #117. That QR inventory adds no new application requirement to [A1.EXEC.1](../junit-integration/reconciliation.md). The current ordered obligations remain 57 mandatory and 89 configured native tests, or seven Release tests. The [historical 54-name selection](offline.md) remains separate.

## Invoke in a sealed job

Use a new detached worktree and a separate private caller directory. Follow the [R3 bootstrap protocol](../tool-r3/README.md#job-protocol) at the exact **combined** revision, using a trusted entry script obtained from that Git object and the authenticated native Go 1.27.4 distribution. Retain the returned owner and receipt digests independently. In place of its sample filter call, from the detached repository root run

```sh
"$entry" run "$job" "$owner" "$session" "$receipt" -- \
  --admit --preset "$PRESET" --run-id "$RUN_ID" --inventory "$INVENTORY" -- "$REPORT"
```

Pass the completed regular report and its original configured CTest JSON capture as explicit paths outside the checkout. Supply the original nonempty run ID. The only presets are `dev`, `sanitize` and `release`. The authenticated checkout supplies the embedded suite and canonical process and lift inventories. There is no root or selection override. If set, `GITHUB_STEP_SUMMARY` names an external append destination. Capture the outcome before cleanup. On success **and** rejection, finish all consumers, retire with the caller-held capability, then release the worktree and private job as described in the [lifetime contract](lifecycle.md). Re-establish at every new revision, including a documentation-only revision.

### Developer compatibility

Mutable v2 remains available on historical dependency-free checkouts. Use [the v2 procedure](../junit-integration/provisioning.md) with #112 at the exact revision above, its own compiler, matching source tree and receipts. On the combined branch `make tools-ctest-junit` and [the old wrapper](../../../../tools/build-ctest-junit.sh) return an explicit `sealed_session_required` diagnostic. Archive and installed-Go checks remain available. The [v2 verifier](../../../../tools/provision_ctest_junit.py) remains unchanged. New mutable provisioning requires separate review. Local direct builds below serve only as controls.

## One report, one outcome

The [command](../../../../tools/ctest-junit/admit.go) binds the request and publishes one [typed outcome](../../../../tools/internal/ctestadmission/admit.go). The operation acquires the report once and invokes the shared strict reader once through EOF. It consumes immutable cases and streams directly. Process records are decoded when eligible, then reused for interval and command binding. There is no serialized intermediate report, subprocess per policy or operation-spanning fact cache.

1. Check the canonical selection in order. Require one successful occurrence of each mandatory name. Open the canonical lift inventory only for an eligible lift and retain the integer-only fixture checks. A malformed or interrupted process record counts against its mandatory oracle. A joint failure is attributed only after the individual groups are present.
2. Check truncation across all direct pieces within an occurrence and channel, stdout before stderr. Process observations require one stdout and at most one stderr. Preserve the first-stream projection for existing evidence consumers. Report missing oracles in selection order before opening the supplied configuration.
3. Validate the [configured suite](../../../../tools/internal/ctestadmission/config.go) independently of XML membership. Compare fixtures, dependencies, scheduling, skip codes and [exact product and command relationships](../../../../tools/internal/ctestadmission/config_process.go). Require successful, unique configured observations. Bind the previously validated groups to the unmodified command vector, preset and run.
4. Use the [canonical inventory](../../../../tests/integration/process-inventory.json) for method order, counts and digests. Require terminal completion, exact fields and the final newline. Positive integral nanoseconds stay exact through subtraction. Apply the 10 ms duration tolerance and reject overlapping groups. Enforce the 95 s ordinary and 65 s managed watchdogs and the combined 160 s cap. The 75 s ordinary, 50 s managed, 125 s combined and 45 s Release review targets only annotate the successful timings. Preserve fixture time, owner span and gap. Incomplete notes warn about forced cleanup.

The [producer digest](../../../../tools/internal/ctestadmission/digest.go) preserves original Unicode argument spelling and Python's compact sorted ASCII JSON including surrogate pairs. Only derived comparison paths use lexical POSIX rules. Exact integer conversion follows CPython 3.12, including integer negative zero and its 4,300-digit limit. Raw duplicate keys are checked across objects including ignored metadata. The valid evidence profile is UTF-8 JSON with scalar Unicode strings. Nonstandard bare NaN and Infinity tokens remain invalid even in ignored fields. Python can ignore those values. Recovery is restricted to matching a more specific field diagnostic. Malformed JSON outside the tested classes, alternate encodings and isolated surrogate escapes have no claim of universal Python exception equivalence.

| Worker exit | Effect |
| ---: | --- |
| 0 | Empty stdout, append success note if requested and write the note to stderr |
| 1 | Incomplete note and rejection, or summary-file failure. D02 uses a structured missing-name diagnostic |
| 2 | Invalid request |
| 3 | Acquisition, canonical inventory or resource failure |
| 4 | D01 XML rejection with byte anchor |
| 5 | Internal or output failure. Discard any partial output |
| 70 | Sealed launcher refusal before worker execution |

The [reader D01 and D02 decisions](../junit-reader/xml-compatibility.md) and [policy D04](../junit-policy/inventory-failures.md) remain applicable. V1 facts, generic policy, evidence and filter are distinct interfaces. Appending a summary is an external side effect. An OS error after a partial write cannot undo bytes already accepted by the filesystem. A typed acquisition, syntax or limit failure publishes no successful summary.

## Proposed next task · operation owner

Subject to separate authorization, consider an opt-in offline comparison at the owner of the completed CTest stage. Use retained preflight, report and run evidence from successful and failed Make invocations. Compare complete stage ordering, diagnostics, inherited environment, cancellation, output errors and session teardown, including preservation of the original Make failure even if the diagnostic call fails. Establish whether a real multi-operation caller benefits at local construction cost. Keep the Python gate authoritative, leave Release filter selection alone and require fresh owner and qualification decisions before changing a caller.

Preflight and CTest execution, guest settlement and BUILD.1-V, independent producer evidence, reference execution, matched hosts, trial and aggregate qualification each retain separate owners and evidence reads. A successful report proves none of those responsibilities. Native qualification, hosted allocation, successor activation, 2g and production cutover remain outside R4.
