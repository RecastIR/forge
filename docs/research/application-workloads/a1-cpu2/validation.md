# A1.CPU.2 local validation and limitations

Status: local implementation candidate; **CPU-D9 native qualification is pending**.
This record preserves the original pre-authorization local observations.
The subsequent authorized run, its failures and additional local corrections are
recorded in [hosted qualification](hosted-qualification.md) and [follow-up](followup.md).
The inspected base is `d180526b10b5eab2ec470d9bc9688802b03aa2af`. Production
implementation first appeared in `5e3f94165321bb267db0ddc40a7d5255fa4d47a5`.
The final tested source and publication boundaries are recorded in
[`evidence/sources.json`](evidence/sources.json). A later evidence-only commit
must not be relabeled as the producer of earlier observations.

The machine is Linux x86_64 (kernel 6.18.64, glibc 2.41), with five available CPUs,
18 GB memory and a 32 GB filesystem. Local tools are GCC 14.2, Python 3.12.14,
CMake 4.5.1, Ninja 1.13.2, pinned LLVM 23.1.5 and Unicorn 2.1.4. The offline
inventory uses Go 1.27.4. LLVM archive SHA-256 is
`c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`;
Go archive SHA-256 is
`7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`.
No build, toolchain, runner assignment or optimization policy was changed.

## Results

| Check | Actual outcome |
| --- | --- |
| Core Dev regression selection | 19/19 passed, including decoder/operand/proof, integer semantics, existing IMUL, definedness/sequence observations, fixture manifests, qualification structure/adapters, coverage and compilation-summary controls. |
| Compilation summary | All original 257 controls retained and passed under the unchanged 30-second CTest watchdog (12.52 s in the final selection). |
| ASan/UBSan | Core selection 7/7 passed; updated operand test rerun also passed. Core and unit/proof/lowering components instrumented and exercised; prebuilt LLVM is not instrumented. |
| Runtime owner | Unsandboxed `runtime_contract` and the existing `runtime_memory_qualification` trace suite passed (the latter in 33.41 s). The sandboxed run aborted under the host signal policy; that failed observation is retained. |
| Managed owner validators | 111 qualification adapter tests, 22 event-owner controls, and all 35 reference controls passed with the pinned readobj configured. Nine native Windows reference validation controls passed. These are validator tests, not Windows executions. |
| Semantic expectations | Independent integer formulas check all 130 vectors and 22 projections each, including reversed subtraction and negative-immediate zero-extension mutations. |
| Ordinary supplemental execution | 11,440/11,440 projections matched: 2,860 × Debug/Release × baseline/O2. Actual production IR was verified, ARM64 objects emitted, and explicitly retargeted Linux x64 objects executed. No macOS or native Windows execution is asserted. |
| Managed supplemental execution | All 130 new-form target observations matched (65 × baseline/O2). Full matrix remains **failed**: four original Linux baseline REP observations differ; 202/206 match. Cleanup success is not treated as an instruction pass. |
| Independent memory reference | v3 captures 31 fresh Unicorn effects (17 original, 14 new) and preserves five executed mutation controls. This supports the bounded managed owner, not native platform substitution. |
| Exact fixture builds | All 99 Debug and 99 Release Windows fixtures built using the unchanged pinned container. The new inventory verifies 260 linked target encodings and full immediate widths. |
| Frozen workload | Both original PE SHA-256 values match. All 724 sites, bytes and graph relationships reconcile. Debug unrecognized sites 9→0; Release 0→0. Original ledgers unchanged. |
| Checked lowering | Both frozen roots at RVA `0x1530` construct production checked IR, pass LLVM verification and O2 verification, and generate baseline/O2 ARM64 objects. No newly exposed lowering blocker. Objects were not executed on ARM64. |
| Historical qualification replay | No validation failures. All 314 historical observation objects preserved exactly; 19 successors and 10 new contracts proposed. Historical passes do not qualify changed sources. |
| Formatting and lint | `make format-check` passed. Full `make lint` correctly refused the reduced core-only compilation database (CLI/helper entries absent). Repository lint over all six changed C++ units passed; focused final unit lint also passed with advisory size/nesting warnings. |
| Required hosted observations | Native Windows x64, Wine and macOS ARM64 Dev/Sanitize baseline/O2 **not run locally**. Five CPU-D9 claims remain unqualified pending the authorized ordinary run. |

The new unit's decoder table and proof expectation loop retain function-size and
nesting advisories: splitting them into forwarding helpers would obscure the
related input/expectation table. No warning was suppressed. Explicit optional
checking and an exact positive displacement literal address actionable local lint
findings. Existing unrelated header warnings were not edited.

## Retained failed and unavailable observations

The raw local archive retains failed development observations and later corrections:
initial unbuilt test selection; initial registry assertions expecting the old
27-form count or old backend partition; a joint-owner synthetic test missing its
required provenance; a stale independent-reference source fingerprint; sandbox
signal/LeakSanitizer restrictions; and full lint's incomplete database refusal.
None is converted into a passing receipt. Historical replay initially lacked a
promisor Git object under restricted networking; read-only retrieval enabled the
successful replay.

Managed capture first failed to link `-lxml2`; explicitly selecting the installed
`libxml2.so.2` enabled execution. Its next two captures exposed incorrect *test
expectations*: later uninitialized accesses report the first invalid byte, and
write permission is checked before a read-only mapping's tail fault. Expectations
now follow existing owner rules, and the AND unmapped-tail control uses a mutable
mapping so that it tests the intended boundary. Production behavior was unchanged.
The four remaining REP baseline discrepancies are the previously recorded Linux
supplemental limitation in the original CPU.3e owner, outside these five forms.
They are retained as failures, without suppressing cases or changing qualification.

Building the complete sanitizer runtime with local GCC failed in unchanged
`runtime/src/compat/win32/critical_section.cpp:118` because instrumentation prevents
its function-pointer comparison from being a constant expression. The core-only
sanitizer suite succeeded. Runtime sanitizer execution remains a required native
hosted observation; local core sanitizers do not substitute for it. Wine is not
available locally, and no Wine runtime image was allocated during this task.

## Reproduction

Use the worktree root and the exact tool paths recorded in raw receipts. Logs and
individual commands are retained in `evidence/local-receipts.tar.xz`. Temporary
scripts in that archive reproduce supplemental inspection only and are not new
qualification authorities. The final byte inventory is directly reproducible:

```sh
export PATH=/workspace/toolchains/python/bin:$PATH
export LLVM_CONFIG=/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/llvm-config
cmake -S . -B build/tmp/core-dev -G Ninja -DFORGE_BUILD_CLI=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS=-fno-rtti \
  -DPython3_EXECUTABLE=/workspace/toolchains/python/bin/python \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DCMAKE_PROJECT_Forge_INCLUDE="$PWD/docs/research/application-workloads/a1-1/observe.cmake"
cmake --build build/tmp/core-dev --target memory_operand_contract imul_contract \
  integer_semantics lift_contract a1_static_observer runtime_contract -j3
ctest --test-dir build/tmp/core-dev --output-on-failure \
  -R '^(integer_semantics|windows_fixture_manifests|windows_fixture_manifest_validation|windows_fixture_shape|differential_coverage|instruction_qualification|instruction_qualification_validation|instruction_qualification_evidence|unicorn_reference_reset|architectural_observations|imul_reference|memory_operand_observations|imul_observations|sequence_observations|memory_operand_contract|imul_contract|lift_contract|compilation_scalability_summary)$'
GOCACHE=/workspace/toolchains/go-cache GOTOOLCHAIN=local GOENV=off GOWORK=off GOPROXY=off \
  /workspace/toolchains/go/bin/go run docs/research/application-workloads/a1-cpu2/inspect.go \
  -frozen build/tmp/a1-frozen -fixtures build/fixtures/windows-x64 \
  -observer build/tmp/core-dev/a1_static_observer -output build/tmp/a1-cpu2-inventory
python -B tests/differential/qualification.py --structural-only \
  --base-ref d180526b10b5eab2ec470d9bc9688802b03aa2af --format json
python -B tests/differential/qualification.py \
  --base-ref d180526b10b5eab2ec470d9bc9688802b03aa2af --format json
python -B tests/differential/test_memory_qualification.py
python -B tests/integration/test_memory_events.py
FORGE_MEMORY_REFERENCE_READOBJ=/workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/llvm-readobj \
  python -B tests/integration/test_memory_event_reference.py
make format-check
LINT_DATABASE=build/tmp/core-dev/compile_commands.json make lint
FORGE_LINT_SCOPE=full FORGE_LINT_JOBS=3 python -B cmake/lint.py \
  /workspace/toolchains/LLVM-23.1.5-Linux-X64/include \
  /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin/clang-tidy -p build/tmp/core-dev \
  compiler/src/lift/integer.cpp compiler/src/lift/operands.cpp \
  compiler/src/lift/group_analysis.cpp compiler/src/lift/lift.cpp \
  tests/unit/integer.cpp tests/unit/memory_operands.cpp
```

Sanitize uses a separate disposable `build/tmp/core-sanitize` configuration with
`-DFORGE_ENABLE_SANITIZERS=ON`. No sanitizer disabling or leak-check suppression.
The existing managed supplemental caller uses a Makefiles core/runtime producer
with CLI and testing disabled, retaining `flags.make`, configuration and build logs:

```sh
python -B docs/research/cpu3e-memory-events/capture_linux.py \
  --llvm-bin /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin \
  --producer-build build/tmp/managed-producer \
  --xml2-library /usr/lib/x86_64-linux-gnu/libxml2.so.2 \
  --output build/tmp/a1-cpu2-managed-published \
  --report build/tmp/a1-cpu2-logs/managed-published-report.json \
  --archive build/tmp/a1-cpu2-logs/managed-published-evidence.zip \
  --tests test_memory_event_qualification
```

Its nonzero result is expected to remain visible for the known Linux REP
limitation; it is not a pass criterion waiver. The original A1.1
[reproduction procedure](../../../../tests/differential/workloads/zlib-adler32/README.md#rebuild)
recreates both frozen PEs without modifying inputs. For each configuration,
`lift_contract --emit-rebased-checked PE 0x1530 0x140000000` constructs IR;
`opt -passes=verify` and `opt -passes=verify,default<O2>,verify` validate it, and
`llc -filetype=obj` emits the module's ARM64 target. Raw IR and objects are retained.

## Memory and Resource Safety

MC register, subtarget and assembly owners outlive context/decoder borrowers;
operand layouts are checked before indexing and before proof/emission. Decoded
views remain alive through their consumers. No production allocation or ownership
transfer was added. Existing `GuestMemory::modify` resolves the complete RMW
access before mutation, while CMP/OR use checked reads. Exact-width stores,
initialization, origin and protected-return restrictions stay with their existing
owners. Tests cover invalid layouts, proof refusals, full memory/sentinels and
fault-boundary retirement. Generated guard traps are never resumed.

Managed invocation/backing/routing cleanup stays with `guest_process` and its
observer. Raw terminal outcomes and cleanup fields remain separate. Retained
P2 stack bytes are observed through the existing settled invocation owner, not
through post-fault register guesses. Native Windows process/pipes/Job ownership
stays with the existing lifecycle runner; corruption controls reject missing
settlement and wrong identities. Actual native Windows and macOS cleanup remains
unverified locally. The Go inventory closes its PE handles and bounds observer
processes by a 30-second deadline plus two-second wait delay.

## Resources, integration and remaining A1.2 blockers

[`resources.json`](evidence/resources.json) records measured elapsed times, tool
and container identities, retained bytes and disk snapshots. Some commands ran
concurrently; their elapsed times are not summed into a task wall time. Whole-task
CPU/RSS, Docker daemon CPU/RSS and network totals were not measured. No hosted
allocation, native experiment, automatic retry, native Windows or native macOS
execution was started. The requested next allocation remains one existing ordinary
pipeline, preserving three macOS jobs, all CI.5 lift groups, complete inventories,
257 summary controls, the 30-second watchdog and cumulative lift budgets.

Potential overlaps with A1.EXEC.1 are listed in the implementation record.
Its workspace initialization/backing identity/invocation/readback design was not
modified. No execution integration or A1.2 application qualification is claimed.
Remaining blockers are the five forms' required native qualification and the
separately owned selected-root invocation and workspace observations. Successful
checked lowering and zero classifier gaps do not close those blockers.

Publication preflight must recheck actual main, open PRs and workflow allocation.
The review request covers the exact pushed candidate and
[contract transitions](contract-transitions.json); it must precede opening the
new draft PR. A changed integration base requires reconciliation and affected
local revalidation before allocation. Leave the eventual PR draft and unmerged.

Final tested producer: `7336b608ecf380e25927df6e848c988c56692109`. Its fresh
ordinary capture matched all 11,440 projections; managed capture took 58.05 s
and retained only the four known original REP failures. The 35 independent-reference
controls passed with pinned `llvm-readobj` configured. A separate verbose summary
run records all 257 controls (12.07 s, unchanged 30 s watchdog) in
[`compilation-summary.log.gz`](evidence/compilation-summary.log.gz). The raw archive
contains 5,071 files / 248,350,957 uncompressed bytes in 4,413,580 compressed bytes
and took 60.61 s to package.

At the [publication preflight](evidence/publication-preflight.json), main remained
at the requested base, no runs were active or queued, and the only open PR was
draft TOOL.2a #105 at `8685416e291381b4e0bbdeabf8fe1ed751860cce`. No A1.EXEC.1 PR
was observed. This does not authorize or reserve allocation; recheck before opening
the draft PR after maintainer approval.
