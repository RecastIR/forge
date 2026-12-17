# TOOL.2d.2r · Integrated authority reconciliation

**Python remains authoritative.** This review uses [integrated A1.EXEC.1](https://github.com/RecastIR/forge/commit/8ad875fa00ec1c9030191f0a828325993e09a683). The [earlier 2g implementation](https://github.com/RecastIR/forge/commit/4112dd46760a8581c5348811d3c6d67d65df01be) and [drift assessment](https://github.com/RecastIR/forge/commit/fd346e789b313d09f4f29c9b4aeea6312c910fab) remain available for replay. Their cutover is suspended. No current shell, consuming composite or workflow calls the Go reader or its provisioner. No allocation or successor has been authorized.

The three integration conflicts were resolved against the qualified shell, Python gate and stage regressions. The candidate imports only the ordered selections into the Python gate. The isolated stage fixture also copies the selection loader and JSON. All other Python gate logic, CMake preflight, producer and aggregate checks, actions for consuming jobs, workflow callers and watchdogs retain integrated behavior. The unused provisioning action and explicit Make target remain available for separate validation. The v2 verifier, lock lifetime, source enumeration, assembly restriction and digest verification are unchanged. A pre-reconciliation receipt cannot be reused.

## Authority matrix

| Boundary | Current decision owner | Required observation and shadow limit |
| --- | --- | --- |
| [Mandatory names](../../../../tools/ctest-junit/selections.json) | Shared ordered data, independently read by Python and embedded by Go | Native adds workspace_observations and workspace_reference at the front and guest_process_managed after guest_process. Both filters and both loaders match the integrated ordering. Seven Release names, three behavior names and three lift groups retain their order. |
| [Complete configuration](../../../../tools/native_oracles.py) | Python NATIVE_TESTS and configured_commands | Native has 57 mandatory plus 32 additional configured tests. Match all 89, even if the same name disappears from XML and inventory. Release has exactly seven. Registration never defines mandatory status. Go only sees the selected policy and report. |
| [Preflight](../../../../cmake/workflow.py) | Python before CTest | Require the requested preset, reject repeated and rerun-failed execution, capture selected JSON with the actual configuration and filter, reject duplicate keys, verify fixtures, lift and process commands, then preserve inventory.json. |
| [Shell stages](../../../../tools/test-forge.sh) | Existing Python CLI via the shell | Keep run ID, worker and platform checks, managed capture location, full native selection, 1 MiB passed and failed output limits including Release, matched native timeout, report cleanup, timing, independent Xcode, layout and lint. A failed native Make uses Python for diagnostics only and returns the original failure. Release checks Make explicitly. |
| [Process configuration](../../../../tests/integration/process_inventory.py) | Python | Exactly one ordinary process group for Release. Both process and managed groups for Dev and Sanitize. Bind fixtures, PE directory and configuration, Python command, tool and product paths, SDK, architecture, linker flags, sanitizer, working directory, shared lock, skip code, dependencies and CTest timeouts. Reject extra aliases or mixed products. |
| [Process execution](../../../../tests/integration/process_execution.py) | Python | Verify observed launcher and command digest including the narrow Darwin framework case. Claim one exclusive guest-process.active marker and a fresh run/group progress directory. Preserve bounded progress and incomplete prefixes. Never infer settlement from elapsed time, lock release, PID, progress or a successful sibling. An unsettled build requires a fresh root. |
| [Method receipts](../../../../tests/integration/process-inventory.json) | Python | Expect 27 ordinary and retirement methods and one managed method. Validate ordered selection, each exact method summary and digest, final inventory digest, one terminal record and final newline. Preserve failed or interrupted observations. Go does not interpret these records. |
| Producer binding | Python process.results | Require exact receipt fields, nonempty run, preset, command digest, artifact hash shape, positive ordered integer nanosecond bounds, duration within CTest time plus 0.01 s, common run and preset, non-overlapping intervals and native versus Release role. Bind them to the actual configured commands and requested run and preset. |
| Budgets and stage notes | Python | Positive finite durations. Ordinary target 75 s, managed 50 s, combined 125 s, Release 45 s. Targets flag review. Hard limits are 95 s, 65 s and 160 s combined. Success reports include fixture time, span and gap. Failure notes report incomplete CTest times and possible forced cleanup. Preserve stderr and GitHub summaries. Go success is silent. |
| [XML facts](../../../../tools/ctest-junit/parse.go) | Python ElementTree for admission | Go exposes attributes including time, first direct stdout and stderr, and failure, skipped and error markers. It loses repeated stream counts and later text. First-stream facts cannot establish process stream uniqueness or absence of truncation. |
| Stream policy | Python | For every mandatory occurrence, concatenate direct text across all matching stream children before testing truncation. Check stdout and stderr. Process cases require exactly one stdout and at most one stderr. Deterministic projection still uses first direct text and the last present occurrence. Go only sees first direct text. |
| Generic report checks | Python CLI | Exact-once successful mandatory observations, eligible lift completion and both truncation scans. Actual gate also requires every configured execution to run successfully and rejects extras. Go checks mandatory status and lift output, with no configured input or process authority. |
| [Producer record and verify](../../../../tools/host_evidence.py) | Python | Recompare configured tests with preflight, reject unsettled ownership at record, require nonempty deterministic streams, complete executed multiset, archive and Mach-O identities. Reopen retirement manifest, 36 records and producer, managed v2 capture, independent reference, source and product identities. Bind XML, inventory and memory evidence digests and verify again. Historical mode cannot admit a current split producer. |
| [Trial](../../../../tools/qualify-native-ctest.py), [matched hosts](../../../../tests/differential/compare_hosts.py), [aggregate](../../../../tests/differential/coverage_report.py) | Independent Python readers and qualification owners | Keep full projection and rereads, host and attempt compatibility, workspace baseline and O2 comparisons, independent Windows and Wine inputs, managed evidence, original failed attempts and aggregate claim checks. A successful mandatory verdict never admits a producer. |

The [reviewed XML subset and diagnostics](diagnostics.md) remain distinct contracts. The Go reader rejects unsupported encoding, version and DTD inputs, reports a typed D02 missing-name error, and classifies D04 invalid lift inventories as input-access failures. It retains stricter integer checks where Python numeric equality differs. Generic error precedence, Python missing-list ordering, truncation versus process errors, summary timing and CLI status cannot be inferred from a matching Boolean. Go evidence projection cannot represent bound commands, process receipts, stream multiplicity or complete configured execution.

## Current behavioral corpus

[Driver](current.py) · [Per-case observations](current.json) · [Validation record](reconciliation-results.json)

The driver verifies the [CI.6c.3 split archive](../../compilation-validation/ci6c3/archive.json), individual members and the [attempt-2 closure](../../compilation-validation/ci6c3/attempt-2/closure.json). It checks the tested producer `4229677841f8036888e3594e48a7541e592ee59c` and tree `41d735b66dd9d28c2e242dfd32341422ffd52e62`. The native inputs came from run 48956426210 attempt 1. The failed Wine capture and failed first aggregate are still part of the evidence. Attempt 2 reused those native products and passed after the standalone reference and aggregate reran. These are historical producer observations, never a qualification of this checkout.

The Python gate from 8ad875f and the reconciled Python gate consumed identical bytes with the recorded run ID and preset. Both produced identical exit, stdout, stderr and stage notes on **54 cases**. Each report was also read independently by the protected Go facts and policy commands. All first-stream facts matched the declared Go projection. That projection loses information required for admission.

| Preset | Original accepted by both | Altered rejected by both | Python rejected and Go accepted |
| --- | ---: | ---: | ---: |
| Dev | 1 | 8 | 22 |
| Sanitize | 1 | 0 | 1 |
| Release | 1 | 5 | 15 |

The 38 mismatches are reproducible counterexamples to standalone replacement. The corpus includes missing or interrupted process output, timing, mixed identity, changed command, preset, lock, missing sanitizer, interval overlap, excess streams, late and split truncation, altered configuration, incomplete and unexpected nonmandatory execution, the new mandatory names, and ordinary status and truncation controls. Mutations use temporary copies. Originals are checked before mutation. The current corpus exercises report validation offline, without native execution or reissuing any product evidence.

A separate set of 14 current lazy-acquisition controls repeats seven operations with a missing lift inventory and with a FIFO. Both Python revisions agree on filters, Release, Release on Dev, native without eligible lifts and in-process projection. Go facts match the first-stream projection. **Release on Dev** is a deliberate difference in both layouts. Even without a preset, Python rejects the extra managed process and restricts Release to its exact inventory. Go accepts the mandatory subset as in the older contract. These two auxiliary observations are outside the 54 preset-bound cases.

## Revised 2g handoff

**Design proposal only.** Require independent approval before changing the gate. Keep the Python command as orchestrator. It owns the preset and run, preflight, XML access and failure classification, process receipts and full configured admission, timing and reporting. Preserve Python-only diagnostic inspection after failed Make. Producer admission and aggregate verification continue to reopen evidence independently.

1. First review a lossless stream contract. Either expose ordered direct texts and multiplicity in a separately reviewed parser change, or leave all stream policy in Python. The narrow initial split should leave it in Python. Preserve D01–D04 and adversarial mixed-error ordering.
2. Limit a future protected Go request to the ordered generic mandatory execution and eligible lift verdicts. The existing whole-policy CLI combines truncation and a final exit, so it cannot serve this split unchanged. Require a reviewed result carrying per-name omissions and typed errors. Do not put process receipts, clocks, inventory decisions or watchdogs in Go.
3. Python combines generic omissions with its process decisions in canonical order, checks all stream text and complete configuration, and emits one authoritative diagnostic and summary. Preserve precedence when process and generic errors coexist. Bind both reads to the same immutable report bytes for that operation. A missing, malformed or stale child result must fail closed without fallback. Avoid cross-operation caches.
4. Require exact current-corpus parity at the composed Python boundary, including ordering, diagnostics, stage records, failed-report retention, interruption and ownership controls. Recheck D14 receipt scope if any new executable input appears. Reassess process count and installed cost on evidence before choosing delegation.
5. Keep `python3 -B tools/native_oracles.py --suite release --ctest-regex` unchanged. Separate 2f review still needs exact LF and regex ordering, Make doubled-dollar export, shlex, preflight and CTest selector equality, configured and executed inventories and fixture expansion.

## Reproduction

Use clean separate worktrees for 8ad875f (MAIN) and [accepted 2b.1](https://github.com/RecastIR/forge/commit/00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec). Keep the tested producer object above, the original PR 46, 48 and 65 heads and the serial producer `266b3377029bb005b3edf36969c9b497425c5a00` accessible. Use the [pinned offline environment](boundary-validation.md#reproduction). Run these commands from the candidate after installing the official verified compiler.

```sh
base=8ad875fa00ec1c9030191f0a828325993e09a683
d=docs/research/tooling-architecture/junit-integration
p=docs/research/tooling-architecture/junit-policy
receipt=$(make --no-print-directory tools-ctest-junit) || exit "$?"
python3.12 -B "$p/selection_checks.py" --binary "$PWD/build/tools/bin/ctest-junit"
python3.12 -B "$d/current.py" --receipt "$receipt"
python3.12 -B "$d/proposal.py" "$base" --baseline-checkout "$MAIN" --receipt "$receipt" >build/proposal.json
cmp "$d/transitions.json" build/proposal.json
python3.12 -B tests/integration/test_ctest_junit_provisioning.py -v
python3.12 -B tests/differential/qualification.py --base-ref "$base" --structural-only --format json >build/structural.json
python3.12 -B tests/differential/qualification.py --base-ref "$base" --format json >build/historical.json
```

The 40 selection controls pass. The Make and CTest probe registers the integrated 89 names with decoys and a fixture and checks both exact filters. Reproduce prior comparisons, mutations, lazy controls and probe tests **in the 00e7906 worktree with its own 54-name binary** using [the reviewed commands](selection.md#portable-validation). Do not feed the 57-name candidate to a frozen 54-name expectation, regenerate historical declarations or rewrite the original records.

The shell syntax, CI and matched-host workflow lint, local documentation links, worker validation, nested worker environment and native evidence fixture checks passed. Linux amd64 validation passed all 31 v2 lifecycle controls, full Go module tests, vet, gofmt, reader race and three bounded 15-second fuzz checks. Historical replay passed 53 frozen cases, 29 parser/XML, 87 policy, 34 inventory and precedence, 14 lazy controls, 29 mutation rejections including 17 compiled mutants, three retained A1.CPU.2 comparisons and 11 probes. Historical comparison and both compiled mutation records matched their archived bytes.

The [ten Python suites](validation.md#reviewed-commands) plus process inventory, workspace and workspace reference discovered 444 tests. There were 17 optional skips for missing LLVM tools and fresh captures. All 15 process inventory, 12 workspace and two workspace reference tests passed on both main and candidate. Main passed all 59 coverage and 66 qualification-evidence checks. The candidate has nine coverage and four qualification-evidence failures. [Exact results](reconciliation-results.json) match the earlier failing assertions, but the [current binding assessment](qualification.md#recomputed-applicability) is independently grounded in the new 29 owners. No qualification assertion was modified or suppressed. Structural validation and historical replay passed without validation failures.

No Darwin allocation, hosted run, native qualification, successor activation, filter migration or cutover. The [remaining campaign](qualification.md#allocation-proposal-only) requires separate maintainer approval and a final frozen scope.
