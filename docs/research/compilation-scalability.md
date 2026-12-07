# Compilation scalability investigation (BUILD.0)

**Audited baseline:** `2f27727a35f56a1d9977e38c3af7a4a58bffe594` (accepted IO.1a).
**Target:** Windows x64 input, native macOS ARM64 output.
**Status:** instrumentation and source audit prepared; native observations are
being captured. No large-application feasibility claim is established by this
revision of the report.

This investigation measures the current compiler and defines the decisions
needed before partitioning. It introduces an opt-in profiler and research
harness, not partitioned compilation, a persistent cache, a new recovery rule,
or an additional supported platform.

## Findings established by source inspection

The current pipeline has several independently scaling owners. `InputFile` and
`ParsedImage` preserve the original file snapshot and observed PE facts;
`AnalyzedImage` owns the function catalogue; recovery owns reachable CFGs and
call sites; group analysis derives register, flag, address and image facts;
LLVM emission creates one module in one context. Recovery and analysis can
coexist with the growing module. The caller then retains the analyzed image,
context and complete module while spawning external optimization, code
generation and linking. The external tools execute sequentially, but each can
overlap the parent's retained memory.

The [ownership and architecture audit](compilation-scalability-architecture.md)
traces every owner, borrower, release point, duplicate representation and
partitioning constraint. These are demonstrated lifetimes, not a measured leak
or a conclusion that one allocation dominates all workloads.

The existing 64 KiB function-window admission bound is relevant to large-body
and very wide-root workloads. Other bounded analyses include inferred-leaf
instruction limits, branch-table limits and call-input proof budgets. The
harness retains restrictions and failures. It never raises an admission budget
or transforms a rejected workload into a smaller accepted one.

**Module partitioning alone cannot establish bounded total memory.** Snapshot,
catalogue, recovered graph and global analysis retention must also be accounted
for. SCCs can remain analysis components without necessarily becoming LLVM
compilation units; independently emitted bodies first require stable guest
state, call and address contracts.

## Harness and measurement contract

The opt-in harness is in
[`tests/benchmarks/compilation/`](../../tests/benchmarks/compilation/).
Its research driver calls the production PE-entry pipeline and existing native
publication APIs. O0 skips the optimizer and requests `llc -O0`; O2 invokes the
existing `opt -passes=default<O2> -verify-each` and `llc -O2` path. The production
CLI's compilation behavior is unchanged. `forge lift --profile` exposes the
same numeric instrumentation for independent use.

### Reproducible inputs

`workloads.py` produces SDK-free assembly, assembles with the pinned `llvm-mc`,
and links AMD64 PE32+ using `lld-link /timestamp:0 /opt:noref /opt:noicf`.
Every procedure has unwind metadata. An independent, bounds-checked PE
inventory verifies retained `.pdata` count, section storage and timestamp.
Generator parameters are not substituted for recovered instruction counts.

| Family | Independent variable and interpretation |
| --- | --- |
| Independent functions | Catalogue grows while only the entry is reachable. Input instruction count and recovered count deliberately differ. |
| Wide call graph | One root directly calls the remaining functions. Very wide roots can hit the existing per-function bound. |
| Deep call graph | A chain grows recovery and propagation distance; runtime stack feasibility is not measured. |
| Dense call graph | A forward DAG grows call-target incidences; `--fanout` can bound outgoing degree explicitly. |
| Large body | One procedure grows its instruction chain until admission or resource limits apply. |
| Branch-heavy | Repeated conditional joins grow CFG complexity. |
| Data-heavy | A fixed small reachable function and explicitly unused file-backed data distinguish snapshot storage from selected-image compilation. |
| Recursive groups | A root reaches ordinary-CALL cycles. Tail-recursive SCCs are a separate existing restriction. |

All scalar bodies use admitted integer instructions. A small writable seed
provides a guest-memory input to the scalar chain. Generated code is synthetic:
optimization effects and graph topology do not establish compatibility with a
commercial application. The harness independently checks catalogue,
reachable-function, instruction and call-edge counts on successful recovery.
A mismatch is a measurement failure requiring investigation.

The default series targets 1,000, 10,000, 100,000 and 1,000,000 input guest
instructions approximately; the hosted series also includes 3,000 to describe
variation within the admitted small-input range. Data and independent-function families do not
grow recovered instruction count. Explicit function/body/fanout/data controls
allow different one-variable experiments. Safety limits bound generator
products, individual child wall time, sampled compiler RSS and experiment
duration. An interrupted, rejected or unattempted case remains a distinct
machine-readable outcome.

### Resource accounting

The parent profile reports stage wall time, parent CPU time, current parent
RSS at both boundaries, and parent-process lifetime high-water RSS. Stage
durations use a monotonic clock; UNIX timestamps correlate them with external
scans. A lifetime high-water mark is **not** a stage-local peak. Failure
boundaries can be observed after local unwinding, and a killed process may
have no complete profile. Missing values remain `null`.

The external sampler launches each compiler in an isolated POSIX process
group and includes `opt`, `llc`, the Clang driver and linker descendants that
remain in that group. Linux reads `/proc`; Darwin reads `ps`. Every scan
retains its time window and group sum; a separate process inventory retains
each process's maximum observed RSS across scans. The reported group
value is the maximum of per-scan RSS sums; it is never the sum of independent
process peaks. Scans are non-atomic, so sequential short-lived children can
span a scan. Shared pages can be counted repeatedly and short peaks can be
missed. These are **RSS estimates, not exact simultaneous or unique physical
memory measurements**. Group escapes are outside this sampler's scope; the
current synchronous compiler tools do not intentionally detach.

Parent high-water RSS remains a separate scalar. A descriptive end-to-end
estimate takes the larger of parent high-water RSS and the sampled group sum;
it does not add those observations. `wait4` CPU and raw high-water fields are
retained with platform labels and are not interpreted as a simultaneous memory
sum. The external observer's own memory is excluded from the compiler group.
Its scan wall cost is recorded; post-exit cleanup cost is separate. Root exit
detection has sampling/polling latency.

Temporary disk measurement scans the dedicated publication directory, excluding
observer logs and workload generation. It reports logical and allocated bytes
and can miss a short-lived temporary. IR, bitcode, object and final output
sizes are recorded before production cleanup removes intermediates. Object
and executable file sizes include headers, symbols, relocations and data;
they must not be called code-only sizes.
`native_object_text_bytes` and `final_executable_text_bytes` separately sum
Mach-O instruction sections during the existing verification pass. They include
section padding/stubs; the final executable also includes startup/runtime code.

Named stages are parsing, discovery, recovery, group analysis, IR construction,
verification, serialization, optimization, native code generation, linking and
publication. The LLVM instruction count describes the emitted module before
external optimization; O0 and O2 therefore share that construction metric. The total also includes counters, readiness checks, startup
validation, destruction and inter-stage work. The named stage sum therefore
need not equal the total. Parent CPU excludes external tools; those processes
have separate observations. Per-process CPU readings are sampled cumulative
values, so short processes can be missed and a final sample can precede exit.
Exact child CPU attribution to each stage is not established. The separate
end-to-end `wait4` CPU value follows waited-descendant accounting on Darwin;
the [pinned XNU source assessment](compilation-scalability-llvm.md#darwin-resource-accounting)
explains its scope and distinguishes CPU accumulation from maximum RSS.

### Variability and overhead

The small and medium target series runs three independent compiler processes
per configuration. Optimization order alternates between repetitions. Larger
targets are attempted once under the explicit resource budget. Three samples
provide descriptive spread, not a confidence interval or an asymptotic proof.
The observer samples every 20 ms by default. Counts and boundary sampling add
work only when profiling is enabled, except for small null-profile control
overhead. A focused sampled-versus-unsampled and profile-on/off calibration
remains part of interpreting tiny workloads.

## Reproduction

Use the repository's qualified macOS ARM64/LLVM 23.1.5 toolchain and ordinary
`release` preset. From a clean committed checkout:

```sh
make provision PRESET=release
make configure PRESET=release BUILD_TESTING=ON
cmake --build build/release --target compilation_scalability_driver forge lift_command --parallel 3
ctest --test-dir build/release --output-on-failure -R '^(fixtures|lift_command|compilation_scalability_harness|compilation_scalability_summary)$'
python3 -B tests/benchmarks/compilation/run.py \
  --driver build/release/tests/compilation_scalability_driver \
  --llvm-bin "$($LLVM_CONFIG --bindir)" \
  --startup build/release/libforge_startup.a \
  --runtime build/release/libforge_runtime.a \
  --out build/tmp/compilation-scalability-local
```

The output directory must be fresh. `manifest.json` binds the measurement
revision, binary and producer digests, host/hardware, SDK/compiler/LLVM
versions and exact harness configuration. The hosted evidence also retains
`CMakeCache.txt`, the native host/toolchain inventory and compilation commands
for the C++ build configuration. Per-input manifests bind source, PE bytes,
expected reachability and generator commands. `results.json` retains the
actual profile, scans, external processes, failure diagnostics and
amplification factors for every attempted cell. `completion.json` distinguishes
completion of the experiment from compilation success.

The [native research workflow](../../.github/workflows/compilation-scalability-native.yml)
is isolated to this research branch or explicit manual dispatch. It uses one
qualified native runner with a 45-minute job limit, a 20-minute cutoff for
starting new experiment work, 30-second cell limit and 4 GiB sampled compiler-RSS
budget. In-flight generation/compilation can finish after the work-start cutoff.
Ordinary
PR validation runs only hermetic accounting/generator tests and the focused
profile contract test; it never runs the scale matrix.

## External architecture and source inventory

The [LLVM and precedents assessment](compilation-scalability-llvm.md) separates
documented capabilities, source observations and unrun experiments. Its
[machine-readable source inventory](compilation-scalability-sources.json)
pins LLVM 23.1.5 to commit
`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`, records relevant primary-source
revisions/digests, and labels mutable documentation.

LLVM contexts/modules, bitcode, native objects and ThinLTO machinery are useful
building blocks. They do not define Forge's guest recovery proofs, invocation
state, address identity or invalidation dependencies. The architectural audit
evaluates monolithic, function, dependency, size-budgeted, guest-module and
hybrid units, including exceptional functions/groups and incomplete recovery.

## Decisions and proposed sequence

The [decision ledger and BUILD roadmap](compilation-scalability-architecture.md#6-decision-ledger-and-roadmap)
recommend establishing a stable unit contract and summary boundary in BUILD.1,
then a bounded prototype in BUILD.2. Conservative persistent artifacts follow
that proven boundary; resource-budgeted workers and ThinLTO experiments come
after correctness and retained-global-state accounting. Large-application
qualification requires a broader admitted application corpus.

BUILD research remains independently executable. Future implementation must
consume stable CPU/lowering semantics, recovery proofs, MEM and EXEC contracts,
CONC shared-image rules and runtime ABI/service identities. IO and RTP introduce
binding and initialization dependencies; they are not reasons to embed Windows
policy in a generic compilation scheduler or artifact store.

## Outstanding verification and interpretation obligations

- Retain native measurements and the exact tested source/host configuration.
- Quantify observed scaling, spread and amplification, including failed cells.
- Derive explicitly hypothetical large-scale scenarios with installed RAM
  separated from available compilation budgets; no scenario proves a specific
  application's feasibility.
- Measure instrumentation/sampler overhead on representative cases.
- Retain complete-application corpus qualification as open: the baseline audit
  found no qualified complete third-party application. Pinned musl component
  probes do not close that obligation.
- Run applicable formatting, lint, profile contracts and CI against the final
  proposed source. Source inspection is not native execution evidence.
