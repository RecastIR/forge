# Local validation, failures and resource use

This is the retained **pre-allocation local record**. Its failures, resource
readings and limitations remain unchanged. Subsequent maintainer approval and
the single ordinary hosted run are recorded in
[hosted-qualification.md](hosted-qualification.md); later hosted success does not
rewrite the local outcomes below.

The local host is Debian 13 x86-64 in Cloud, with GCC 14.2 and the pinned upstream
LLVM 23.1.5 Linux X64 package. It is not the production macOS ARM64 environment.
Archive SHA-256 was verified as
`c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`.
The validated implementation and fixture sources were committed as
`f8331d0085618a66e2eba4621494c965ecb94a1e`; the source receipt matches that revision.
The isolated worktree is `/workspace/forge-a1-cpu1`. Original A1.1 files and both
workload PEs remain unchanged. [CPU-D9 record](README.md).

[Raw receipts](evidence/local-receipts.zip) retain successful and failed logs,
commands, original fixture build output and historical replay. The adjacent
[resource record](evidence/resources.json) retains measured wrapper elapsed times
and the original resource readings. [Source identities](evidence/sources.sha256)
bind this observation to its implementation, fixtures and observers. No raw
Windows/macOS execution evidence is fabricated or inferred from these files.

## Results

| Check | Actual local result |
| --- | --- |
| Core build | Passed in a disposable standalone Debug build with CLI disabled and `-fno-rtti`, matching the downloaded LLVM package. Managed Dev provisioning correctly rejected Linux x64; no production build policy was changed. |
| Decoder, classifier, proof, flags | `imul_contract`, `integer_semantics` and `lift_contract` passed. Five actual MC layouts, fifty malformed mutations, existing/unsupported multiply neighbors, six positive and thirteen negative sequences are covered. The distinct destination is deliberately unavailable at pair entry. |
| Final relevant CTest selection | **16/16 passed**, including fixture manifests/shapes, coverage, qualification structure and evidence controls, existing architectural/sequence observations, Unicorn reset, new reference/oracle controls and core lowering. |
| Sanitizers | The final **6/6** selected tests passed with ASan, UBSan and leak detection enabled. Forge core and the unit executables were instrumented; the downloaded LLVM libraries were not. An earlier sandboxed attempt failed because LeakSanitizer cannot operate under ptrace. The passing run used the same binaries outside that sandbox; no check was disabled. |
| Ordinary fixture build | The existing pinned Docker toolchain built all 94 Debug and Release PEs and verified reproducibility. The new fixture's twenty linked sites per configuration have opcode 69/full imm32. [Exact inventory](evidence/inventory.json), [MC layout](evidence/mc-layout.txt). |
| Supplemental execution | All **1,360** ordinary projections matched on Linux x64: 340 × two fixture configurations × baseline/O2. Another **72** dynamic-source sequence executions matched independent widened-integer expectations. These are not mandatory macOS or Windows results. |
| LLVM/native realization | Production IR verification and `opt -O2` passed. Both baseline and optimized ordinary fixtures generated macOS ARM64 objects. The unchanged frozen Release root also passed checked IR construction, verification, optimization and ARM64 object generation. No zlib execution occurred. |
| Qualification | Structural validation against the exact baseline passed. Final retained historical replay validated the original pilot ledger, 2,320 selected scalar observations and prior rejected/incomplete captures after fetching its missing original producer commits. The new instruction remains unqualified without its mandatory hosted observations. |
| Formatting/static analysis | Repository `make format-check` and `cpp_style` passed. Focused repository clang-tidy analysis passed on the three changed compiler units and both integer test units. Advisory function-size/nesting warnings in the mutation/proof controls remain: each keeps a coherent finite test matrix together. Pre-existing warnings are retained. |
| Frozen A1 re-inventory | Both SHA-256 values matched; all 724 selected sites and graph relationships reconciled with the original independent inventory. Only the ten IMUL classifier rows changed. Debug 14→9; Release 5→0. Original ledgers were not edited. |
| Required native qualification | **Not run**. Native Windows x64 and macOS ARM64 baseline/O2 evidence, ordinary Wine evidence for the new fixture, retained ordinary/managed acceptance and explicit transition review remain required. |

## Failed or unavailable broader checks

The broader 19-test CTest run passed 17 entries and failed two existing suites.
`windows_differential_runner` could not confirm process-group absence in
`test_normal_exit_stops_descendant_writers`, for both status 0 and status 1.
`build_config` failed its fresh core link with the downloaded LLVM package's RTTI
mismatch, and its standalone runtime execution aborted at
`runtime_console_process.cpp:1471`. The other seven standalone runtime tests passed,
including memory qualification. These failures are recorded; no owner/retirement
check, runtime assertion or production build configuration was weakened. The later
16-test selection is separately identified, not a replacement pass for these suites.

`make lint LINT_DATABASE=build/tmp/core-dev/compile_commands.json` rejected the
reduced database because it has no CLI and several full-build helper commands.
Full managed lint and production Dev/Sanitize execution require their supported
host configurations. The explicit five-unit repository lint invocation below passed;
it does not claim complete hosted analysis.

Local Wine reference attempts did not execute a successful observation. The first
Debug container creation exhausted the 32 GB filesystem; Release then could not
publish its staging directory. After recovery, both configurations failed because
this workspace's restrictive checkout permissions were copied into the image and
its non-root launcher could not read `/opt/forge/guest.py`. Restoring ordinary read
permissions on the unchanged COPY inputs triggered a pinned image rebuild, which
again exhausted local Docker VFS space. That failed image and task-created unused
build cache were removed. No Wine outcome is promoted to a pass. No further Wine
campaign or hosted retry was run.

Other retained development failures: missing `/usr/bin/time`; initial LLVM RTTI
link failure; proof-fixture completeness failure from using the parser mode that
omits exports; an expected word-form rejection classified by the existing prefix
check; structural/test counts and initial-contract transition bookkeeping while
adding the new claim; temporary-file failures during disk exhaustion. Disk cleanup
removed an extracted download and unused tool binaries; four tools required by the
LLVM CMake manifest were subsequently restored byte-for-byte from the same verified
archive. The archive's 1 GiB zstd window required an explicit decompressor limit.
These environment repairs did not change committed toolchain or runner policy.

## Reproduction commands

Run from the worktree root. `PATH` selected CMake 4.5.1, Ninja 1.13.2 and Python
with the repository's Unicorn 2.1.4 requirement; `LLVM_CONFIG` selected the pinned
LLVM archive. Substitute local absolute tool paths when reproducing.

```sh
export PATH=/workspace/toolchains/python/bin:$PATH
export LLVM_CONFIG=/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/llvm-config
cmake -S . -B build/tmp/core-dev -G Ninja -DFORGE_BUILD_CLI=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=-fno-rtti \
  -DPython3_EXECUTABLE=/workspace/toolchains/python/bin/python \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_PROJECT_Forge_INCLUDE="$PWD/docs/research/application-workloads/a1-1/observe.cmake"
cmake --build build/tmp/core-dev --target imul_contract integer_semantics lift_contract a1_static_observer -j3
ctest --test-dir build/tmp/core-dev \
  -R '^(integer_semantics|imul_contract|lift_contract|imul_observations|imul_reference|instruction_qualification.*|differential_coverage|architectural_observations|sequence_observations|windows_fixture_manifests|windows_fixture_manifest_validation|windows_fixture_shape|unicorn_reference_reset)$' \
  --output-on-failure
cmake -S . -B build/tmp/core-sanitize -G Ninja -DFORGE_BUILD_CLI=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=-fno-rtti -DFORGE_ENABLE_SANITIZERS=ON \
  -DPython3_EXECUTABLE=/workspace/toolchains/python/bin/python
cmake --build build/tmp/core-sanitize --target imul_contract integer_semantics lift_contract -j3
ctest --test-dir build/tmp/core-sanitize \
  -R '^(imul_contract|integer_semantics|lift_contract|imul_observations|imul_reference)$' --output-on-failure
./tools/build-windows-fixtures.sh --all
python3 -B docs/research/application-workloads/a1-cpu1/inspect.py \
  --frozen build/tmp/a1-frozen --fixtures build/fixtures/windows-x64 \
  --observer build/tmp/core-dev/a1_static_observer \
  --llvm /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin --output build/tmp/a1-cpu1-evidence
python3 -B docs/research/application-workloads/a1-cpu1/local_native.py \
  --llvm /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin \
  --core build/tmp/core-dev --output build/tmp/imul-validation
python3 -B tests/differential/qualification.py --structural-only \
  --base-ref cc558b9006bb65249f23e8e842377638cc35475d --format json
python3 -B tests/differential/qualification.py \
  --base-ref cc558b9006bb65249f23e8e842377638cc35475d --format json
make format-check
FORGE_LINT_SCOPE=full FORGE_LINT_JOBS=3 python3 -B cmake/lint.py \
  /workspace/toolchains/LLVM-23.1.5-Linux-X64/include \
  /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/clang-tidy -p build/tmp/core-dev \
  compiler/src/lift/integer.cpp compiler/src/lift/operands.cpp compiler/src/lift/lift.cpp \
  tests/unit/integer.cpp tests/unit/imul.cpp
```

The frozen rebuild used the original [A1.1 capture procedure](../../../../tests/differential/workloads/zlib-adler32/README.md#rebuild)
with one Debug and one Release build; both reproduced the exact frozen hashes.
Its toolchain image was
`sha256:aa279ed50c7910b8212121a9ea3b6eb04aecd8f9fa1a5ce9dce97ecf6ed9eecf`.
The unsuccessful reference image was
`sha256:334290aac7f2c0ac00347526ec3b8f282a3db8cd5615be7bb8ba355c92402529`.
The local Wine commands were `./tools/run-windows-references.sh --config debug
--fixture arithmetic/imul_immediate` and its Release counterpart.

Checked Release lowering used:

```sh
build/tmp/core-dev/tests/lift_contract --emit-rebased-checked \
  build/tmp/a1-frozen/Release/bin/a1_adler32.exe 0x1530 0x140000000 \
  > build/tmp/a1-observation/Release.ll
llvm-bin/opt -passes=verify -disable-output build/tmp/a1-observation/Release.ll
llvm-bin/opt -O2 -S build/tmp/a1-observation/Release.ll -o build/tmp/a1-observation/Release-o2.ll
llvm-bin/llc -mtriple=arm64-apple-macos -filetype=obj \
  build/tmp/a1-observation/Release.ll -o build/tmp/a1-observation/Release-arm64.o
llvm-bin/llc -mtriple=arm64-apple-macos -filetype=obj \
  build/tmp/a1-observation/Release-o2.ll -o build/tmp/a1-observation/Release-o2-arm64.o
```

Here `llvm-bin` denotes `/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin`; the raw
commands used that absolute path. These objects were never executed.

## Resource consumption and ownership

No hosted allocation, native macOS run, native Windows run or dedicated experiment
was started. The requested next allocation is one existing ordinary pipeline with
its three existing macOS jobs. The additive Windows reference has two existing
20-second process deadlines; no scheduler or watchdog budget changes are made.

Measured wrapper elapsed times include: successful core build 77.58 s; instrumented
core build 157.65 s; broader CTest 329.60 s; final relevant CTest 46.76 s; final
instrumented CTest 7.59 s; five-unit clang-tidy 65.30 s; final supplemental execution
1.42 s. Full per-attempt readings, including failed Wine and provisioning attempts,
are in `resources.json`. Some commands ran concurrently. CPU/RSS readings use
`RUSAGE_CHILDREN` and can include earlier children inherited from the same shell;
they are not summed or asserted to be isolated per-command peaks. Whole-task wall
clock, Docker daemon CPU/RSS and network traffic were not measured. Disk usage
reached the 32 GB filesystem limit twice. The 1.2 GB LLVM archive was downloaded
twice and checksum-verified both times. Task-created unusable Docker images/cache
were cleaned after their failures; no production runner resource was consumed.

**Memory and Resource Safety.** MC register/subtarget/assembly information outlives
its context and decoder; decoded byte views remain live through validation. IR
values belong to the LLVM context and source reads precede destination writes.
Instrumented decode/proof/lowering tests passed. Windows process, pipes and Job
lifetime remain owned by the existing lifecycle implementation, including error
cleanup; this change adds receipt capture and validation, not another handle owner.
Synthetic corruption controls reject missing retirement, stream EOF and changed
identities. Actual Windows Job cleanup evidence remains a hosted requirement.
The broader POSIX retirement failures remain visible and are not an ownership pass.

## Allocation preflight

The final read-only preflight found current main still at
`cc558b9006bb65249f23e8e842377638cc35475d`, no in-progress or queued workflows, and
one open draft: [TOOL.1 PR #103](https://github.com/RecastIR/forge/pull/103), head
`603c2f3eabc6cda8c52c3e2d79e8d2894f404bdd`. Its ordinary attempt 1 failed in Wine
capture controls, leaving required differential evidence absent. That failure is
not an authorization to retry it or to relax this task's reference requirements.
No TOOL.2a PR was present. Allocation and the eighteen transition reviews are
pending; no A1.CPU.1 PR is opened before authorization.
