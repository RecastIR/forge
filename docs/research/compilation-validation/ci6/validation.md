# CI.6a local measurements and replay

[Findings](README.md) · [Budget proposal](architecture.md) ·
[Per-method timings](methods.json) · [Trial and product identities](local.json)

## Protocol

Source `0caf52fc65e2f6529742cf5d445767f8248ce068`, clean at measurement.
One Mac14,6 arm64 host, macOS 26.7.3 (25G342), 12 logical CPUs, 96 GiB,
Xcode 27.2, SDK 27.2, CMake 4.5.1, LLVM 23.1.5, Python 3.12.16 and Unicorn
2.1.4. Cached dependencies only. The hosted machine, Xcode, concurrent
workload and scheduling differ. No new hosted time was consumed.

For `p=dev` and `p=sanitize` the focused build ran these commands from
the checkout with the existing LLVM and Python environment selected.

```sh
make provision PRESET="$p" CACHE_ONLY=1
make configure PRESET="$p" BUILD_TESTING=ON
cmake --build "build/$p" --target forge lift_contract process_harness abi_service_harness forge_runtime -j3
```

Build sequences passed in 85.15 and 94.79 s respectively. A signedness
warning at `compiler/src/lift/operands.cpp:179` remains in unchanged code.
Initial configuration selected Python 3.15. Before any trial, configuration
was repeated with `CMAKE_ARGS="-DPython3_EXECUTABLE=$VIRTUAL_ENV/bin/python"`
and the configured command and products were recorded. Each original trial
selected `^guest_process$` through CTest with its fixture, Debug configuration,
no empty selection, 1 MiB output limits, JUnit and the outbound IP restriction
in `trial.sh`. Each used a fresh run ID and fresh managed and retirement
destinations. Three Dev and two Sanitize workers were available. Only these
two dependent tests ran. No other CTest overlapped.

The original trials alternated Dev then Sanitize within each round. U1 and
U2 used the unchanged invocation. P1 and P2 included a temporary Python
observer writing flushed, numbered records with monotonic nanoseconds around
unittest methods, nested subtests, batches and existing synchronous calls.
It introduced no additional wait, poll or signal. P1 captured these records
but `runpy` temporarily changed the script name, so the repository profiler
did not activate. P2 explicitly activated the existing
[CTest profiler](../../../../tools/ctest_profile/sitecustomize.py) as well.
This independently counted the 904 calls and measured fixture generation.
The detailed sidecar has 10,137 events per original profiled run. It is
opt-in research data, too large for routine JUnit output.

| CTest body, seconds | U1 | P1 | P2 | U2 | Minimum local margin to 120 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev | 66.1806 | 61.0675 | 62.9299 | 64.1814 | 53.82 |
| Sanitize | 80.8651 | 75.5520 | 78.4928 | 76.9473 | 39.13 |

All four profiled inventories matched exactly. Relative to the two unprofiled
means, profiled means differed by −3.18 s (−4.88%) and −1.88 s (−2.39%).
Warmup, order, the two observer configurations and ordinary variability
confound that difference. This sample cannot resolve the overhead or support
a speedup claim. The existing suite varied by 5.11 and 5.31 s locally.
The two historical failures remain censored.

## Where the time went

Ranges across P1 and P2, seconds per suite. Method totals include everything
under the method. Operation times run from launch through return. Nested
spans are alternative views of the same time. Do not add across these views.

| Measurement | Dev | Sanitize |
| --- | ---: | ---: |
| Managed method | 23.42–23.86 | 27.96–28.60 |
| Retirement method | 9.29–9.39 | 11.31–11.94 |
| Tail transfers | 2.88–3.14 | 3.71–3.88 |
| Scalar crossings | 2.47–2.65 | 3.24–3.36 |
| Inspection | 1.02 | 1.69–1.71 |
| Recovery and lifting | 2.53–2.58 | 4.38–4.41 |
| Standalone verification | 0.54–0.57 | 0.53 |
| Optimization | 2.51–2.52 | 2.41–2.47 |
| Native objects | 4.61–4.62 | 4.46–4.47 |
| Native links | 9.06–9.14 | 11.88–11.91 |
| Guest processes including launch and capture | 31.89–33.96 | 40.52–43.47 |
| All child constructors | 1.77–1.78 | 1.67–1.68 |
| All `communicate` intervals | 50.49–52.41 | 64.20–67.15 |
| Python `wait` intervals | 1.84–1.85 | 1.79–1.84 |
| 396 recorder saves | 6.07–6.12 | 5.92–5.98 |
| 1,791 file identity calls | 1.55–1.59 | 2.50–2.53 |
| 196 trace checks | 0.006 | 0.006–0.007 |
| Independent reference including preparation | 0.19–0.20 | 0.19 |

The longest local nested subtest was the Sanitize P2 `before_call`
retirement root (1.325 s across its four realizations). The longest direct
call was 0.440 s in the baseline `write32` guest under
`test_scalar_stack_boundaries`. Individual subcases can be reconstructed
by matching nested enter/leave records and their launch/exit intervals.
In `methods.json` each span gives count, inclusive total and maximum seconds.
Child CPU is a delta of user plus system time for terminated children.

Construction gives a partial startup measure. Pipe reads, execution, exit
and waiting overlap inside `communicate`. The 2,707 Python wait calls per
profile include checks after completion and cannot count kernel reaps.
Method return includes unittest cleanup. The timers cannot separate guest
CPU from loader startup, pipe settlement, process exit or final teardown.
There is no process-owner trace from the two historical timeouts. The
independent reference execution itself took 0.054–0.059 s locally. Replaying
both original evidence readers took 0.331–0.436 s per trial after CTest.

### Memory and resource safety

Sanitize built and exercised the Forge CLI and compiler through inspection
and lifting, plus the C++ process and ABI support objects and runtime linked
into translated executables, with ASan and UBSan. Python, Unicorn, prebuilt
LLVM tools and the translated instructions generated directly by `llc`
do not acquire C++ source instrumentation from the link flags. The increased
time in Forge tools, linking and guest processes is consistent with this
configuration. Hosted slowdown also affected external tools. A fixed
sanitizer multiplier cannot explain timing across hosts.

Each unittest owns its temporary products. Each interpreter borrows immutable
fixtures and build products and owns its own metadata cache. The managed
recorder owns a fresh capture tree and verifies identities across copying.
Retirement records retain distinct invocation and observation identities.
The prototype transfers no open stream, pointer, PID, temporary file or
mutable result. All ten local runs passed the existing managed reader and
retirement replay. No new sanitizer diagnostic was observed. These checks
do not exercise the differential descendant cleanup path or prove settlement
after forced CTest termination.

Across ten timed CTest invocations, `/usr/bin/time -l` reported 755.58 s
wall, 390.47 s user, 141.38 s system and a largest reported maximum resident
set of 323,256,320 bytes. Aggregate process-tree memory was unavailable. Eight
fixture runs are included. The two separately measured prototype fixture
runs add 5.774 and 5.802 s. Build, replay and lint are separate. Local trial
directories including products occupied about 2 GiB.

## Disposable partition

`partition.py` generated a private CTest file outside the checkout from the
original configured command. Only discovery was filtered. The fixture ran
once per preset. The two fresh interpreters shared a resource lock, used
one worker, retained the detailed observer and had 95 and 65 s trial limits
plus a conservative 120 s CTest stop time for both together. No registered
test, required inventory, workflow or timeout changed.

| Prototype | Process | Managed | Sum | Margins to proposed group limits | Margin to proposed sum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev | 37.7382 | 23.4674 | 61.2056 | 57.26 / 41.53 | 98.79 |
| Sanitize | 48.7374 | 28.7931 | 77.5305 | 46.26 / 36.21 | 82.47 |

The original order within each selection was preserved. All batches,
subtest parameters, expectation digests, guest occurrences and command
outcomes matched after accounting for exactly two new inspections.
`test_rebased_writable_alias` reads `image.exe` and the managed selection
reads `stack.exe` in their own caches. The split made 623 + 283 = 906 calls.
Fresh launches are the price of independent caches. One trial per split
only demonstrates feasibility. It does not estimate reliability, cumulative
overrun behavior or full-run overlap under the proposed lock.

## Checks and retained data

The [local bundle](local-validation.zip) has 149 entries including
`files.sha256`. Its SHA-256 is
`ade216a1dfd803f6b0e6b65fe2e455288c5a3ffe00d94386b7072b0083233e89`.
It includes the commands, build logs, configured inventories, observer
versions, raw JUnit, progress, resource logs, recorder documents, retirement
manifests and producer metadata. Large generated local binaries and artifact
trees were checked in place and omitted. A full artifact replay would need
fresh products. The fifth hosted archive is preserved separately.

- At the same source bytes, `make format-check` and
  `make provision PRESET=lint CACHE_ONLY=1` followed by `make lint`
  passed. Full clang-tidy ran on 157 translation units with three workers
  in 166.40 s. Existing advisory diagnostics are in `checks/lint.log`.
  The base was `451cb43ea53a6bb6622287350cacacec411176dc`.
- `checks/index.tsv` records exact commands and exit codes. Ten repository
  modules ran 444 tests, 436 passed and eight initially skipped for lack
  of a reference capture. Rerunning `test_memory_event_reference.py` with
  `--capture` using the `reference` member of Dev P2 passed 35/35,
  covering all eight. Three diagnostic comparison tests also passed,
  including omitted, duplicated and reordered records and truncated tails.
  The one-second reporting control intentionally timed out.
- Structural and historical qualification checks with the main base passed.
  The existing JUnit and host readers rejected the failed Sanitize inventory
  and accepted Dev for the fifth allocation. Individual capture validation
  cannot authorize a failed producer. No new full workflow, Windows/Wine
  comparison, Release smoke, SBB diagnostic, runner experiment or workload
  execution was attempted.

To reproduce the comparisons from the checkout, set `U` to a fresh extraction
of the ZIP and `V` to an empty scratch directory. Use the inspected Git
objects. The history reader verifies all eight original archives, including
each available member manifest. These commands passed with byte-identical
inventory, timing, binding and historical projections.

```sh
C=docs/research/compilation-validation/ci6
E=docs/research/application-workloads/a1-exec1/evidence
(cd "$U" && shasum -a 256 -c files.sha256)
python3 -B "$U/profile_report.py" "$U/local" "$V/methods.json" > "$V/inventory.json"
cmp "$V/inventory.json" "$C/inventory.json"
cmp "$V/methods.json" "$C/methods.json"
python3 -B "$U/compare_split.py" "$V/inventory.json" "$U/local/dev-split" "$U/local/sanitize-split"
python3 -B "$U/test_profiles.py" "$U/local" "$V/inventory.json"
T="$V" python3 -B "$U/bindings.py"
cmp "$V/bindings.json" "$C/bindings.json"
T="$V" E="$E" python3 -B "$U/replay_history.py"
cmp "$V/history.json" "$C/history.json"
```
