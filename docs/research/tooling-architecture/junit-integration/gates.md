# TOOL.2d.2g · Standalone mandatory gates

[Draft #112](https://github.com/RecastIR/forge/pull/112) is a combined candidate for independent review. Integrated main retains qualified Python authority. The 2g changes start at [accepted 2b.1](https://github.com/RecastIR/forge/commit/00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec). Main matched [cd3a0bb](https://github.com/RecastIR/forge/commit/cd3a0bbe59dfc94000d8213194b713c0bbe07333) at initial refresh. See the subsequent integration block below.

## Integrated main changed during review

**Blocked for integration and 2f.** At the final publication check, [A1.EXEC.1](https://github.com/RecastIR/forge/commit/8ad875fa00ec1c9030191f0a828325993e09a683) had integrated through PR #106. The branch implementation at [4112dd4](https://github.com/RecastIR/forge/commit/4112dd46760a8581c5348811d3c6d67d65df01be) is independently reviewable against 00e7906. It cannot replace the new main gate. A merge preview reported conflicts in test-forge.sh, native_oracles.py and test_coverage.py. No merge, history rewrite, import of application changes or hosted run was performed.

| Boundary | Required reconciliation |
| --- | --- |
| Ordered selections | Main now has 57 mandatory native cases in an 89-test complete inventory. Add workspace_observations, workspace_reference and guest_process_managed at their exact places under a new shared-selection review. The seven Release names are unchanged. Preserve the 54-name historical replay separately. |
| Process observations | Main binds process and managed group records to configured commands, durations, producer identities, inventory and non-overlap. Release also requires a process receipt. Truncation checks now join repeated stream elements. The accepted Go policy lacks these checks. |
| Shell and producer | Retain preflight, owner interlocks, local capture, failure summaries, progress artifacts, the added Release failed-output limit and full Python admission. Reconcile successful timing summaries with the silent reader contract. Keep the new Python producer, managed and independent workspace verification. Never remove these obligations by resolving a conflict in favor of the older caller. |
| Provisioning and replay | The cross-language Python source changed and gained process dependencies. Reassess source bindings and disposable checkouts before issuing new receipts. Keep v2, D14 and all archived result objects intact. Re-run controls against each historical authority and current positive and negative process evidence. |

**Observed difference.** A synthetic Release XML containing each of the seven names once with status run and no process stream returned 0 silently under the protected 2g reader. The integrated Python invocation with `--suite release --preset release` returned 1 and identified guest_process. This is a material admission difference even with identical filter bytes. Simply updating the embedded names or invoking Python again as fallback cannot resolve it.

On a clean 8ad875f worktree, coverage (59), qualification evidence (66), process inventory (15), workspace (12) and workspace reference (2) passed. Structural and historical replay returned zero. Reproduce from that checkout using the two qualification commands with `--base-ref HEAD` and the [footprint command](../junit-policy/footprint.py) with `--base HEAD`. Its 29 selected IDs and 29 form hashes changed. The [updated assessment](qualification.md#integrated-main-reassessment) distinguishes these identities from the pinned candidate. None of the 13 old assertion failures has been accepted as an expected result for a future reconciliation.

## Active caller inventory

The [historical inventory](consumers.tsv) describes the research base. This candidate update follows the same shell, Make, CMake and Actions edges. An AST scan of 300 candidate Python files found [17 direct importers](gate-results.json) of the five selection, admission, lift and fixture modules. Checked command strings, dynamic imports, Make exports and all eight workflows separately.

| Reachable operation | Candidate authority and frequency |
| --- | --- |
| [Native shell](../../../../tools/test-forge.sh#L118) | One common report call replaces Python validation for Dev and Sanitize. Full CTest runs before protected Go policy. Stages remain debug / dev_oracles and sanitize / sanitize_oracles. |
| [Release shell](../../../../tools/test-forge.sh#L138) | Python emits one filter. The second replaced report call runs protected Go policy after successful Make in the same release stage. Xcode uses its own CLI filters. |
| [Ordinary CI](../../../../.github/workflows/ci.yml) | Two native-test calls and one presets-quality call enable job-local provisioning. |
| [Matched compatibility](../../../../.github/workflows/bench-native.yml) | One native matrix call for Dev or Sanitize and one mutually exclusive presets call per selected host. Inventory, validate-only, trials and comparison acquire no reader. |
| [Producer](../../../../tools/host_evidence.py) | Python record and verify independently reopen native observations. Complete configured multiset, execution success, lift, deterministic streams, products and run identity remain mandatory. Presets record independent stage outcomes. |
| [Workers](../../../../tools/qualify-native-ctest.py) and [matched comparison](../../../../tests/differential/compare_hosts.py) | Python retains in-process projection and independent rereads. |
| [Aggregate](../../../../tests/differential/coverage_report.py) and [managed evidence](../../../../tests/differential/qualification_evidence.py) | Python retains producer verification, independent references, required selections and qualification. |
| Python validation CLI | Retained for controls, replay and future rollback review. No active standalone shell report invocation, retry or duplicate authority. The historical generator has no production edge. |

## Session lifetime

Use the [pinned installation](provisioning.md#developer-interface) and a stable checkout. For explicit reuse across local commands, run from the repository root on a supported native host.

```sh
export BUILD_ROOT='build'
FORGE_CTEST_JUNIT_RECEIPT=$(make --no-print-directory tools-ctest-junit) || exit "$?"
FORGE_CTEST_JUNIT_EXECUTABLE=$(python3 -I -B -c \
  'import json, sys; print(json.load(open(sys.argv[1]))["executable"]["path"])' \
  "$FORGE_CTEST_JUNIT_RECEIPT") || exit "$?"
export FORGE_CTEST_JUNIT_RECEIPT FORGE_CTEST_JUNIT_EXECUTABLE
./tools/test-forge.sh --native-dev
```

Both paths must be absolute. Either variable being set selects explicit mode, including empty values. An invalid pair fails without replacement. Supply a fresh pair after source, checkout, pin or binary drift. Unset both to return to automatic local provisioning.

- Worker checks precede side effects. Platform checks retain the Darwin arm64 requirement. With neither path supplied, local single-preset commands provision at the reached gate after successful Make. Release does so after Python filtering and Make.
- Local `--native` establishes the pair once after formatting and lint. Both native subshells inherit it. A setup error is saved for the oracle stage, leaving Dev Make or CTest failure primary. Native failure still stops its dependent operations.
- Recursive `--all` forwards the caller environment. Its `--native` child owns automatic provisioning. Reference and differential modes neither acquire nor consume a reader. Report paths remain relative to the configured absolute or repository-relative BUILD_ROOT. Spaces are supported.
- The [job action](../../../../.github/actions/ctest-junit-provision/action.yml) selects the verified pin and builds once offline in runner temp. Only successful step outputs enter the sandbox. Both variables are always set there and GitHub Actions forbids local recovery even when both are absent. The reader step tolerates failure solely to preserve diagnostics and independent work. The mandatory verification step propagates failure.
- [Native](../../../../.github/actions/native-test/action.yml) preserves inventory recovery and copies the log and receipt into the preset directory so the timing artifact keeps its expected root. Failed verification prevents producer recording and packaging. [Presets](../../../../.github/actions/presets-quality/action.yml) provisions only for an available Release configuration. Xcode, layout, lint and outcome recording remain independent. The log and available receipt join preset diagnostics. No cross-job binary transport.

Each report uses the existing v2 `run` operation, which verifies applicability and executable digest under the shared lock retained through reader exit. No detached verification, reader lookup, new framework, per-report compiler call or D14 revision. Ordinary consumption of the current closure makes no Go driver calls. The accepted full revalidation path remains available.

## Failure evidence

Previous XML is removed before Make. A failed native Make or CTest has only its build-stage row. Release explicitly checks cleanup, filter, Make and validation even under the conditional stage wrapper. Rejected current reports remain on disk. A successful reader is silent. Provisioning diagnostics identify the setup or verifier boundary even when the numeric exit overlaps reader rejection.

[Compatibility](diagnostics.md) preserves original text for missing and truncated results and typed diagnostics for D02, D04, XML and input failures. Only Release reader exits 3 and 4 append a separate CTest context line. Timing records retain the child code. Presets combine failures to exit 1. Invalid invocation returns 2 in a protected misuse control. Failed diagnostic writes return 5 and can leave no useful stderr. No retry is allowed.

The first archived A1.CPU.2 Dev report failed nonmandatory `entry_lifecycle_evidence`. The real mandatory gate passed it. Python admission rejected it. Independent changes to a passing report also rejected missing, duplicate, failed, skipped and unexpected nonmandatory observations at admission while standalone validation succeeded. No successful producer receipt was synthesized.

## Portable validation

[Machine-readable results and exact assertions](gate-results.json) · [Real gate controls](test_gates.py) · [Adapted probes](test_probe.py)

Linux amd64, Python 3.12.14, Unicorn 2.1.4, CMake/CTest 4.5.1 and official Go 1.27.4. Archive SHA-256 matched the reviewed pin. Provisioning ran with offline module settings and its network-denial control confirmed IPv4 and IPv6 socket creation failed. Independent tracing used a separate local run with process tracing enabled. No hosted jobs or runner minutes were consumed.

| Checks | Result |
| --- | --- |
| Lifecycle / new gate tests / existing probes | 31 / 10 / 11 passed. Real verifier, lock and executable in disposable checkouts. Native toolchain, Make test and CTest work isolated. Actual preset verification and lint step bodies exercised with the sandbox command substituted. |
| Selection / frozen / parser and XML / policy | 40 / 53 / 29 / 87 passed. Includes invalid selection handling and exact Release filter transport. |
| Inventory and precedence / lazy / retained A1.CPU.2 | 34 / 14 / 3 matched. Repeated live Python lazy controls passed. |
| Mutations | All 29 rejected, including 12 comparator defects and 17 compiled mutants. Principal comparison and both compiled mutation records matched the archived bytes. |
| Go | Full module tests, vet, gofmt, reader race and separate 15-second two-worker FuzzScanReport, FuzzMandatory and FuzzLift passed. |
| Build and workflow | Three BuildConfig controls passed for native worker validation, nested workers and qualification evidence. Runtime-only CTest listing intersected six native and two Release names. POSIX syntax, actionlint 1.7.9, YAML and caller checks passed. |
| Qualification | Structural and historical replay returned zero with no validation failures. The candidate assessment reports source drift. No protected change. |
| Quality | Runtime-only format check with clang-format 23.1.5, local documentation links and Git whitespace checks passed. |

### Process observations

One Linux trace of the session test counted successful execve calls and unique executing PIDs, including test shims, Git, the shell and Make. Counts exclude fixture setup and the initial build for supplied pairs. Automatic builds used a populated cache. Both recursive controls stop after an intentional reference failure following successful native work. These counts establish scope only. No performance campaign or speed claim.

| Invocation | Pair | Exec images | PIDs | Go driver calls | Go builds | Protected reads |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| --native | automatic | 77 | 65 | 9 | 1 | 2 |
| --all | automatic | 85 | 72 | 9 | 1 | 2 |
| --all | supplied | 53 | 44 | 0 | 0 | 2 |
| --native-dev | supplied | 24 | 20 | 0 | 0 | 1 |
| --native-sanitize | supplied | 24 | 20 | 0 | 0 | 1 |
| --native-presets | supplied | 34 | 29 | 0 | 0 | 1 |

### Reproduction and attribution

Use the [2b.1 environment and Go commands](boundary-validation.md#reproduction), omitting performance scripts. Keep the historical source objects for PRs 46, 48, 65 and serial producer `266b3377029bb005b3edf36969c9b497425c5a00`. Run the [2s comparison and mutation commands](selection.md#portable-validation), [ten Python suites](validation.md#reviewed-commands) and the following from a clean candidate root. For process counts, trace only `test_gates.py Gates.test_sessions` with `strace -f -s 550 -e trace=execve` where permitted, accounting for resumed calls and counting from each top-level shell entry. Set MAIN to a separate checkout of cd3a0bb. The workflow controls use PyYAML 6.0.3.

```sh
d=docs/research/tooling-architecture/junit-integration
base=cd3a0bbe59dfc94000d8213194b713c0bbe07333
receipt=$(make --no-print-directory tools-ctest-junit) || exit "$?"
python3.12 -B "$d/test_gates.py" -v
python3.12 -B "$d/test_probe.py" -v
sh -n tools/test-forge.sh
actionlint .github/workflows/ci.yml .github/workflows/bench-native.yml
python3.12 -B "$d/proposal.py" "$base" --baseline-checkout "$MAIN" --receipt "$receipt" >build/proposal.json
cmp "$d/transitions.json" build/proposal.json
```

The ten candidate Python suites discovered 410 tests. Eight suites passed with 17 optional skips across the memory suites for unavailable tools and platform evidence. Coverage (58 tests) and qualification evidence (66) passed on main. On accepted 2b.1 and 2g they returned the identical nine and four failures. Every case, subtest, expression and result matched the [2b assertion record](provisioning-results.json). Stale selected sources prevent qualified outcomes and change derived counts and failure precedence. No other failures appeared. No qualification assertion was excluded or changed.

The initial replay lacked the serial producer object. Fetching the original Git objects resolved it. The old shell probe assumed a single JSON line and failed on the required additional context. It now checks the raw diagnostic and exact context separately. The pinned formatter was initially absent and passed after installation. No historical inputs or unsuccessful observations were replaced.

## TOOL.2d.2f handoff

The only active Python CLI call in [the shell](../../../../tools/test-forge.sh#L142) is unchanged.

```sh
python3 -B tools/native_oracles.py --suite release --ctest-regex
```

A separate 2f review must reuse the same protected pair for filter and policy, establishing it before filtering. Prove the ordered anchored regex and single LF, command substitution stripping, doubled terminal dollar in raw Make input, single dollar after export, one quoted regex through shlex and CTest, and exact configured and executed names with fixture expansion and decoy rejection. Preserve the full native runs. Keep filter failure before Make and independent preset execution intact.

[Combined qualification](qualification.md#allocation-proposal-only) remains blocked on 2f, a frozen revision and explicit native authorization. Darwin installation, compiler identity, executable inspection, Rosetta and physical aliases, concurrent publication and consumption, installed costs, fresh configured and executed evidence, full LLVM quality, matched-host compatibility and independent aggregate and reference verification remain unexecuted. Portable controls establish no Darwin qualification.
