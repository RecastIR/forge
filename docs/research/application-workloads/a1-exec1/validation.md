# Local validation and resource record

This preserves the original pre-allocation candidate record on Linux x86-64. It is
**not** a native macOS ARM64 qualification record. Its pending-authorization and
zero-allocation statements describe that original snapshot. The subsequent
[authorized hosted attempt and correction](hosted-qualification.md) record actual
macOS/Windows observations, the failed mandatory quality gate and current blockers.
The tested implementation is `7a39dede041e1505df2047a29d45044c49a83f0d`.
The final fixture run began with a clean worktree. [Producer](evidence/producer.json),
[source identities](evidence/sources.sha256), [raw lossless receipts](evidence/local-receipts.zip),
[archive inventory](evidence/archive.json) and [actual native Linux observations](evidence/native-linux.json)
retain the binding. A later evidence-only commit does not replace this tested producer. Original failures remain in the retained
logs; subsequent successful checks do not replace them.

## Actual checks

| Check | Result |
| --- | --- |
| Isolated core build | Passed with LLVM 23.1.5, CLI disabled, `-fno-rtti` matching the downloaded LLVM package |
| Ordinary fixture build | All 95 Debug and 95 Release PEs built and passed byte reproducibility; workspace linked instruction shape passed |
| Workspace Linux execution | Eight products: Debug/Release × preferred/rebased image × baseline/O2; four cases per occurrence, 32 successful invocations; complete raw before/after bytes and independently specified full64 results match |
| Native adverse controls | Each product passes checked-copy, permission, identity, claim, initialization/alignment and terminal trap controls in owned processes |
| Wine | Actual final focused Debug and Release captures pass the ordinary reference owner; Wine is not native Windows |
| LLVM | All fixture baseline/O2 modules verify and generate ARM64 objects; supplemental execution uses explicit Linux x64 realization |
| Frozen Release | Original hash matches; checked IR, immutable table, complete .bss workspace, selected base and rebased ARM64 realization verified; baseline/O2 products generated, no zlib invocation |
| Corpus/A1 wire | Twelve acceptance-mutation tests pass; original corpus identity and all complete payload hashes match; wire is 111,950 bytes, separately checks reserved byte; synthetic checksum serializer tests do not claim zlib results |
| Independent reference boundary | Two workspace and four existing IMUL synthetic producer/cleanup/stream/PE-join controls pass |
| Focused CTest | 11/11 passed, including runtime contract, fixture shape, coverage, qualification structure/validation/evidence, workspace and IMUL controls and checked lowering |
| Existing memory qualification | `runtime_memory_qualification` passed (26.19 seconds) |
| Existing execution observation/style | `execution_observation` and `cpp_style` passed |
| Historical replay | Original pilot ledger validated, including 2,320 scalar observations and original rejected/incomplete captures; no current ordinary evidence imported or qualification inferred |
| Structural qualification | Passed against exact d180526 baseline; 19 proposed observation successors, 24 dependent form transitions; all active source identities match |
| Sanitizers | Clang 23.1.5 ASan/UBSan runtime contract passed; baseline and O2 workspace execution with instrumented runtime and observer passed |
| Formatting/lint | `make format-check` passed; focused clang-tidy has no errors; advisory nesting/length warnings reviewed below |

## Preserved failures and limitations

`windows_differential_runner` retains two errors in
`test_normal_exit_stops_descendant_writers` (statuses 0 and 1): the process owner
cannot confirm group absence before its deadline in this Cloud environment. The
same failures persist outside the sandbox. `windows_reference_lifecycle` retains
one error in `test_denied_process_listing_still_completes_and_cleans_up`; cleanup is
unconfirmed. No process owner, assertion or cleanup requirement was weakened.
These are broader-suite failures, not successful resource retirement observations.

The first sandboxed `runtime_contract` aborted at the console signal-policy assertion
in `runtime_console_process.cpp:1471`. The identical binary passes outside the
sandbox. Its ASan/UBSan build also passes there. The initial GCC sanitizer build
failed on existing `critical_section.cpp` constexpr pointer comparison; the successful
instrumented build uses Clang 23.1.5, without changing production source.

`make lint LINT_DATABASE=build/tmp/core-dev/compile_commands.json` rejects the reduced
core database because CLI and full-build helpers are absent. Focused clang-tidy on
`tests/support/workspace.cpp` passes with advisory function-size warnings: a bounded
pairwise duplicate-ID check, the explicit finite address-control matrix (84 lines),
and main's lexical resource-retirement scope. Their ownership and error paths were
reviewed; no suppression or assertion reduction was added. Full managed lint and
macOS Dev/Sanitize execution remain hosted obligations.

Development failures retained in logs include malformed local test selectors, a
reference CLI argument error, an initial sanitizer helper import error, the original
file-input analyzer findings corrected before final validation, missing original
historical commits (fetched by exact identity), and Docker storage/permission failures.
The reference image initially could not read mode-600 copied scripts. Local read bits
were restored; subsequent pinned-image rebuilding exhausted the 32 GiB Docker VFS
filesystem. Task-created broken image/cache cleanup freed space. The final two Wine
captures passed. No shared runner policy or remote resources were changed.

ASan/UBSan instrument the locally built host runtime and native workspace observer.
Generated guest objects and prebuilt LLVM are **not instrumented**. The instrumented
execution therefore checks the host portions exercised by the real translated route,
not complete guest-object or LLVM instrumentation.

## Reproduction commands

Commands run from the isolated repository; `LLVM_CONFIG` points to the pinned package
and PATH includes the local CMake/Ninja venv. Raw logs retain individual failures.

```sh
cmake -S . -B build/tmp/core-dev -G Ninja -DFORGE_BUILD_CLI=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=-fno-rtti \
  -DPython3_EXECUTABLE=/workspace/toolchains/python/bin/python \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_PROJECT_Forge_INCLUDE="$PWD/docs/research/application-workloads/a1-1/observe.cmake"
cmake --build build/tmp/core-dev --target lift_contract runtime_contract runtime_memory_qualification a1_static_observer -j3
python3 -B tests/differential/fixture_images.py --provision
./tools/build-windows-fixtures.sh --all
./tools/run-windows-references.sh --fixture workspace/checked --config debug
./tools/run-windows-references.sh --fixture workspace/checked --config release
python3 -B docs/research/application-workloads/a1-exec1/local.py \
  --llvm /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin \
  --core build/tmp/core-dev --output build/tmp/workspace-candidate
python3 -B tests/differential/test_workspace.py
python3 -B tests/differential/test_workspace_reference.py
python3 -B tests/differential/test_imul_reference.py
python3 -B tests/differential/test_differential.py
python3 -B tests/differential/qualification.py --structural-only \
  --base-ref d180526b10b5eab2ec470d9bc9688802b03aa2af --format json
python3 -B tests/differential/qualification.py \
  --base-ref d180526b10b5eab2ec470d9bc9688802b03aa2af --format json
cmake -S . -B build/tmp/runtime-asan-clang -G Ninja -DFORGE_RUNTIME_ONLY=ON \
  -DFORGE_ENABLE_SANITIZERS=ON -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_C_COMPILER=/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/clang \
  -DCMAKE_CXX_COMPILER=/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/clang++
cmake --build build/tmp/runtime-asan-clang -j3
ASAN_OPTIONS=detect_leaks=1 build/tmp/runtime-asan-clang/tests/runtime_contract
make format-check
make lint LINT_DATABASE=build/tmp/core-dev/compile_commands.json
/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/clang-tidy \
  tests/support/workspace.cpp -- -std=c++20 -Iruntime/include
```

The sanitizer observer links each already-realized fixture object with
`-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`
and the instrumented `libforge_runtime.a`, then invokes through the same native
process owner and `workspace.accept`. Host/platform gates were not removed from
the ordinary macOS differential route. Supplemental `local.py` explicitly labels
its Linux products and uses production checked lowering and existing process ownership.

## Memory and Resource Safety

The observer owns its instance/thread and disjoint input/initialized/output buffers;
the generated module owns descriptor/rows/claim-backed storage. Checked copies borrow
these resources only during active tokens. Generated execution owns its own stack
and activation. A terminal trap leaves no fabricated in-process teardown record;
only the process owner can confirm retirement. Explicit close retains each failure,
and its destructor provides a fallback while the receipt stream remains live.
Registration and thread state are cleared only on observed successful retirement.

Resource consumption is local only: zero hosted allocations and zero dedicated
macOS campaigns. The [final measured fixture run](evidence/resources.json) used 5.223 seconds wall,
3.168 seconds child user CPU, 1.428 seconds child system CPU and 57,728 KiB peak
child RSS. It ran 46 build/inspection commands, eight products, 32 case invocations
and 32 control processes. At publication inspection no Docker containers were running;
5,347,790,848 bytes remained free of 33,770,192,896 filesystem bytes.
Initial provisioning and development attempts were not continuously timed; no total
CPU estimate is claimed. The environment has a 32 GiB filesystem; Docker VFS reached
exhaustion once, and about 5.2 GiB was free before final evidence packaging. The
verified LLVM archive was 1.2 GiB and the extracted selection about 8.1 GiB. LLVM
archive SHA-256 is `c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`.
Build concurrency was bounded at three; independent guest cases execute serially
within each admitted occurrence. Running task containers and final process outcomes
are inspected before publication. Unconfirmed broader-suite descendants remain
reported as unconfirmed; a later empty container list cannot erase those failures.

## Publication inspection

The [pre-publication snapshot](evidence/publication-check.json) found main unchanged
at d180526 and its CI run 48695469711 successful. Draft PR #105 (TOOL.2a) is open;
its original run 48698044230 is still active at that check. No A1.CPU.2 PR is visible.
This does not establish availability for a simultaneous allocation. A1.EXEC.1 has
launched no hosted workflow. Opening its draft PR requires the maintainer's explicit
allocation authorization and coordination with A1.CPU.2. The proposed 19 successors
and 24 form transitions are supplied for that review, not self-approved.

The exact focused CTest selection was:

```sh
ctest --test-dir build/tmp/core-dev -R '^(workspace_observations|workspace_reference|runtime_contract|lift_contract|checked_memory|memory_events|guest_process|windows_fixture_shape|imul_reference|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|differential_coverage)$' --output-on-failure
ctest --test-dir build/tmp/core-dev -R '^runtime_memory_qualification$' --output-on-failure
ctest --test-dir build/tmp/core-dev -R '^(execution_observation|windows_reference_lifecycle|cpp_style)$' --output-on-failure
```

Only 11 tests matched the first command, including its required fixture setup.
`guest_checked_memory` and managed `guest_process` native integration are unavailable
in this Linux core-only build and remain mandatory hosted checks. They are not counted
as local passes. The third command passed two entries and failed the existing lifecycle
entry as described above.
