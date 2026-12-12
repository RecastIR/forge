# CI.6c.1 qualification consumer corrections

**F1 is corrected. F2 passes the local CTest producer-to-consumer regression.
F3 remains blocked on a focused macOS ARM64 link check.** This record supports
maintainer review of [draft PR #106](https://github.com/RecastIR/forge/pull/106).
The [CI.6c failure record](../ci6c/README.md) retains the allocation result.

## Source and integration

| Boundary | Git identity |
| --- | --- |
| Published failure record and correction parent | `29a43b9dc725f53790ee6f8264e833ec95d016d3` |
| Approved execution proposal | `835eae329f08230dd4b0be84eddd1c801a6db610` |
| Split owner implementation | `08b7cb87d52129e423d3bb383c58f583c8d4fb3f` |
| Approved allocation candidate | `8dbc580299ab26ae49ace1f506a6cf98aa61077d` |
| Allocation integration base | `9c55afbbfa141a3baaf2ffefcc9307586b54c081` |
| Allocation trigger | `46f49f14d340cf8c19c5705b1a23e8e1c44bfdc2` |
| Tested producer | `fba52ff3f6cf525c5937898db81709b2ebe24482` |
| Tested tree | `d66640d75955389d1dc2523d57bf2e92178b9fc4` |
| F1 correction | `2744563051a2e1a14a6b25b31e671296a5b09517` |
| F2 correction and local invocation source | `930aa4f6b374643ed4aa7d4cfeac0284b2bcc388` |
| Current main at reconciliation | `cd3a0bbe59dfc94000d8213194b713c0bbe07333` |
| Correction-only integration tree against current main | `367f07c96f36cf2bdff23f8fd6230a1985164c9f` |

The published head remains the correction branch's ancestor. The intervening
main commit merged TOOL.2d.1 research under
`docs/research/tooling-architecture/`. The correction-only integration tree is
conflict-free and matches all 134 recomputed source bindings. Main's separate
93 active source bindings also match its reviewed registry. Python remains the
qualification authority. [TOOL.2d.1](https://github.com/RecastIR/forge/pull/111)

## F1 — Windows reference host contract

The original `python3 -B tests/differential/reference/test_runner.py` ran
30 tests with eleven `AttributeError` results in CI and in a disposable local
copy of the published head. CI.6b moved `provider_pair.environment` and
`provider_pair.stream` inside `observe()` when the native evidence consumer also
started importing the retirement reader. The reference dependency remains lazy.
The test now patches the real `provider_pair.environment` dependency and checks
the requested backend and the captured environment.

Once execution reached the reader, four of the original tests exposed an
additional fixture defect. Their synthetic retirement producers listed only the
pre-split source set. They now include the split process owner's three existing
source bindings and still exercise the original comparison and rejection
assertions. All 30 original tests passed, with zero errors or skips. Real
Windows and Wine observations remain independent prerequisites.
[Original Windows fixture job](https://github.com/RecastIR/forge/actions/runs/48926454932/job/150478024385)

## F2 — Terminal command identity

[Command evidence](command-evidence.json) records the five complete configured
vectors, expected and reported digests, and the local CTest observations.
The failed allocation configured `/Users/runner/work/_temp/forge-python/bin/python`.
Replacing only that token with the path ending in
`Python.framework/Versions/3.12/Resources/Python.app/Contents/MacOS/Python`
reproduced every reported digest. The historical vectors from inside Python were
not logged. The reconstruction is independently corroborated by the pinned
CPython launcher, which preserves the launcher path for `sys.executable` and
sets `argv[0]` to the executing framework interpreter before replacing itself.
[CPython 3.12.10 launcher](https://github.com/python/cpython/blob/v3.12.10/Mac/Tools/pythonw.c)

### Proposed command-identity contract

The consumer still hashes the complete ordered CTest argument vector using the
existing compact JSON SHA-256. Direct invocations retain `sys.orig_argv`, including
a bare PATH name only when it resolves to `sys.executable`. For a Darwin CPython
framework invocation with differing interpreter paths, the producer verifies
that `sys.executable` and CPython's base executable resolve to the same versioned
framework launcher. It then requires the original first token to be the exact,
resolved Python.app executable belonging to that framework. A competing
`PYTHONEXECUTABLE` override, a conflicting base, or an unexpected rewrite fails
before group execution. The producer substitutes only the exact launcher string
from `sys.executable`. Argument spellings, order, script identity, flags,
selectors, fixture and product paths and linker arguments remain bound. The
consumer continues to obtain the command independently from CTest. Run, preset,
product hashes, source applicability, raw artifacts and completion checks are
unchanged.

The disposable fixture uses the actual process owner, terminal records and
CTest JUnit reader with a two-method test inventory. CTest 4.5.1 and Python
3.12.14 on Linux x86-64 exercised Dev ordinary and managed, Sanitize ordinary
and managed, and Release ordinary. Symlinked and direct interpreter paths,
paths containing spaces, `-B`, all ordered product arguments and the Sanitize
linker flag were preserved. Five observed vectors matched their independently
configured commands and were admitted. Changing a token, removing or adding an
argument, changing significant order, or changing run or preset rejected the
otherwise complete receipt. A controlled filesystem test covers the Darwin
framework path and conflicting executable inputs. A real Darwin framework
invocation is still required. This fixture supplies integration evidence for
command representation and admission, without claiming guest execution.

Historical replay used the exact tested producer's readers. All five historical
commands still fail strict admission. Dev, Sanitize and Release each replayed
36 retirement records and Dev and Sanitize each replayed ten managed families
with passing reference results. The raw outcome replays retain their own status.

## F3 — Shared-scalar O0 link

CI.6b changed `.github/actions/presets-quality/action.yml` for process evidence.
That path is in the existing scalar action's selection list and was the only
changed trigger dependency. The scalar sources, fixtures, pinned LLVM action
and host configuration are identical across the integration comparison. Earlier
CONC.2a presets jobs were cancelled before an assigned runner, so those runs
give no applicable native comparison. The accepted prior v2 bundle is Linux
x86-64. [CONC.2a history](../../shared-scalar-memory/evidence/README.md)

The failing receipt used Clang 23.1.5 at
`392dfff97d29b59d77e5cac6d4b6ef2585fe7117` and libc++ headers reporting
`_LIBCPP_VERSION=230105`. At `arm64-apple-macosx11.0.0`, `native.o` requested
`std::__1::__atomic_monitor_global`, `std::__1::__atomic_wait_global_table`, and
`std::__1::__atomic_notify_all_global_table` through `std::latch` and atomic
wait/notify. The pinned libc++ runtime implements those LLVM 22 ABI entry points.
The captured link selected Apple Clang 21.0.0, Xcode 26.6, linker 1267 and the
macOS 26.5 SDK. The expanded linker command already linked `-lc++ -lSystem`
with `-platform_version macos 11.0.0 26.5`. It consumed `native.o`,
`helpers.o`, and `atomic-access.o`. Only `native.o` is named in the unresolved
references. The immediate failure is the mismatch between the header-selected
ABI and the SDK-linked libc++ exports. The exact compile commands, tool and
source hashes, object hashes, Apple driver expansion and original stderr are
retained in the CI.6c archive.
[Scalar job](https://github.com/RecastIR/forge/actions/runs/48926454932/job/150478519606) ·
[Pinned libc++ definitions](https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/libcxx/src/atomic.cpp)

Local macOS ARM64 and the SDK were unavailable. Leave the trigger and command
plan intact pending focused verification. On an eligible Mac, inspect the
selected SDK stub exports and reproduce the retained O0 compile and link.
Then test selecting the Apple toolchain's matching libc++ headers with the
pinned Clang while preserving the target and link inputs. Record the selected
header identity, object undefined symbols, link expansion and native link
result. If a separately authorized runner is essential, one macOS ARM64 job
capped at five assigned minutes is sufficient for a framework CTest probe and
the two O0 link controls. This would decide whether the header selection
corrects the demonstrated ABI mismatch. Full O0 and O2 native scalar
observations still belong to the later qualification.

## Scheduling and failure propagation

| Preset | Ordinary seconds | Managed seconds | Combined seconds |
| --- | ---: | ---: | ---: |
| Dev | 26.837 | 20.612 | 47.449 |
| Sanitize | 70.788 | 35.768 | 106.556 |
| Release | 26.736 | — | 26.736 |

The Sanitize monotonic interval is 443.598 seconds. The original job log places
`compilation_scalability_summary` (20.25 s), `build_config` (338.45 s) and
`guest_image` (84.73 s) consecutively between the process groups. Their total
is 443.43 seconds, with about 0.168 seconds of residual across the distinct
measurement boundaries. The lock provided mutual exclusion and no scheduling
change was needed. Sanitize `runtime_memory_qualification` passed in 96.06 seconds.
The engineering targets and watchdogs remain 75/95 s ordinary, 50/65 s managed,
125/160 s combined, and 45/95 s Release ordinary.
[Sanitize job](https://github.com/RecastIR/forge/actions/runs/48926454932/job/150478118747)

F1 prevented mandatory Windows fixture production and reproduced in the Dev
and Sanitize native CTests at 88/89. Release ran 7/7, then failed native
command admission. F2 independently applied to all five groups and F3
independently failed the presets scalar step. Missing trusted fixture and native
producer inputs blocked independent differential and same-PE workspace
comparisons, all 26 mandatory negative controls, evaluation of all five managed
claims, and qualification of all nineteen ordinary claims. The aggregate also
recorded the missing `forge-baseline/cpuq_add8` input. Independent reference jobs
and the CPU and workspace acceptance requirements retain their original scope.
[Aggregate job](https://github.com/RecastIR/forge/actions/runs/48926454932/job/150487945780)

## Local preflight

Python suites used `python3 -B <path>` with Python 3.12.14, CTest 4.5.1,
Unicorn 2.1.4 and Ninja 1.11.1.4. The table names the executed suites and
identifies the isolated proposal inputs separately from the active registry.

| Existing owner or boundary | Executed preflight and result |
| --- | --- |
| Windows host contracts | `tests/differential/{test_manifests,test_differential,test_coverage}.py` and `tests/differential/reference/{test_runner,test_lifecycle}.py`. Passed. Run the lifecycle and differential suites with a disposable Linux child subreaper on hosts whose PID 1 leaves orphaned zombies. Warm-up runs exposed that host limitation. Coverage passed with isolated proposal registries. |
| Reference capture and readers | `tests/differential/reference/{test_provider_pair,test_amsg_exit,test_reliability,test_symbolize,test_entry_lifecycle}.py`, `tests/differential/test_fixture_shape.py`, and `test_validate_evidence.py` in the entry-lifecycle, multi-image-reference-qualification and reference-process-reliability research directories. Passed with applicable platform skips. The Wine execution suite requires the pinned Docker image, fixtures and capture outputs, unavailable in this workspace. |
| Process owner, CTest, native policy, quarantine | `tests/integration/{test_process_inventory,test_qualify_native_ctest,test_execution_observation}.py`. Passed. The genuine regression runs under `test_process_inventory.py`. The exact archived Dev, Sanitize and Release inventories passed configuration validation for 89, 89 and seven entries. |
| Hosted producer and qualification consumers | `tests/differential/{test_coverage,test_qualification,test_qualification_evidence,test_qualification_scalability,test_memory_qualification,test_memory_dependencies}.py`. Passed with one optional reference skip. Coverage and qualification-evidence needed the isolated successor projection to assert current eligibility. On the active registries their nine and four failures follow the expected stale bindings. The managed suite passed all 114 tests after retrieving its required Git blobs. |
| Memory and CPU evidence | `tests/integration/{test_memory_events,test_memory_variants,test_memory_event_reference,test_unicorn_reference}.py`, `tests/differential/{test_architectural_observations,test_sequence_observations,test_workspace,test_workspace_reference,test_imul_reference,test_imul_observations,test_memory_operand_observations,test_campaign}.py`, `docs/research/guest-instruction-qualification/test_independent_reference.py` and `python3 -B -m unittest discover -s docs/research/cpu3d-sequences -p test_inspect_ir.py`. Passed with optional LLVM/PE and platform skips. |
| Build wrapper | Six portable `BuildConfig` controls from `tests/integration/test_build.py` passed, covering native worker validation, nested worker environment, fixture metadata isolation, native qualification evidence, incomplete runtime-only diagnostics and named-preset refusal. Actual Dev, Sanitize and Release `make configure` reached the provisioning prerequisite. Fresh native registrations, LLVM-dependent wrapper controls and full lint are unavailable in this environment. |
| Scalar and Go | `go test ./...`, `go vet ./shared-scalar`, `gofmt -l shared-scalar` from `tools/`, and `tests/integration/test_tools_shared_scalar.py` passed with Go 1.27.4. Replayed scalar evidence and native refusal are covered by the offline bundle tests. No new macOS scalar execution was available. |
| Formatting and CI support | `cmake -DACTION=format-check -DFORGE_RUNTIME_ONLY=ON -P cmake/quality.cmake` passed whole-tree formatting with clang-format 23.1.5. Pinned fixture `clang-format --dry-run --Werror`, `git diff --check` and `tests/benchmarks/compilation/test_observer.py` passed. |

Structural qualification ran against both reviewed bases, with the original
registries and with isolated `--associations` and `--baseline` inputs. The
proposed inputs produced 58 transitions and 29 applicable bindings against
each base. The active inputs report 29 changed contracts, each due to the same
two changed source files. Historical and current qualification replay with
the proposed inputs returned no validation failures, with the retained pilot
ledger validated and ordinary case definitions kept distinct from execution.
No required negative control or independent input was removed.

## Qualification contracts and resource safety

[Proposal](proposal.json) gives exact source SHA-256s, all 29 successor
objects, and base-specific observation and form transitions. The producer and
its inventory regression are in every active source scope. The runner test
and scalar owner are outside those scopes. Every affected successor preserves
the semantic inputs, observation obligations, reference strength and comparison
policy. All 430 historical and current objects and both active registries are
retained byte-for-byte. The 29 proposed successors remain inactive.

The correction runs before the process owner claims a group. It neither
acquires subprocess resources nor changes reaping, destructive signaling or
the one-second cleanup deadline. The same test owner retains both the progress
stream and quarantine marker and releases them at the existing boundaries.
Admission and interruption controls verified that timeout, unsettled retirement
and late writes cannot publish completion or release an interrupted build.
The 27 ordinary methods, one managed method, 630 guest occurrences, shared
lock, original fixture and native inventories, runtime/compiler behavior and
A1.EXEC.1 workloads are unaffected. Current native sanitizer instrumentation
and execution were unavailable. The prior sanitizer result remains historical.

The archive checksum and all 1,834 member entries passed; together with the
checksum manifest this accounts for 1,835 files. The sixteen logs and 28
artifact ZIP identities remain in the archive. Historical Darwin EPERM
Disposition D, the supplemental Linux guard discrepancies and the separate
Linux sanitizer timeout retain their published dispositions. The failed CI.6c
allocation consumed 76 minutes 48 seconds of assigned macOS time. CI.6c.1 used
a local Linux sandbox and zero additional hosted allocation.

**Allocation recommendation.** Resolve the bounded Darwin command and scalar
link checks and review the proposed transitions before requesting another
ordinary allocation. An ordinary run still needs independent Windows and
Wine production, Dev and Sanitize producer acceptance, Release smoke, native
scalar capture, and the original aggregate controls. Contract activation,
hosted execution and A1.2 require separate authorization.
