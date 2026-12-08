# Compilation scalability investigation (BUILD.0)

**Audited baseline:** `2f27727a35f56a1d9977e38c3af7a4a58bffe594` (accepted IO.1a).
**Target:** Windows x64 input, native macOS ARM64 output.
**Measurement revision:** `2eeb9ebf71a980068490abc70602b061ef30b84e`.
**Original summary/model revision:** `a54c379b061c7661e793ead8a428cab9b3a7c3b6`.
**Evidence validation:** [BUILD.0a closure](compilation-scalability/evidence-validation.md),
with exact validation revision and outputs in the execution ledger.
**Status:** native hosted baseline captured and independently checked: 188 trials,
158 successful native compilations, 20 timeouts and 10 admission failures.
The largest successful connected workload recovered 99,995 instructions.
No million-instruction compilation or complete-application feasibility is established.

The investigation started from the then-current `main` baseline above. During
execution, `main` advanced through CPU.0 documentation to MEM.2a.3 revision
`b2a44e51a89b0093dcbe1584e7ca401eb0993846`. That change leaves compiler sources
and public runtime ABI headers unchanged but changes the linked runtime archive.
Later CPU.3a and FS.1 research additions advanced `main` to
`ba7b67f806896349065ead040185287b59294144`; that delta changes only documentation
and research evidence. The PR integrates this revision and preserves both new
research-index entries alongside BUILD.0.
Integration checks against newer `main` do not remeasure or transfer this
baseline's link, artifact-size or resource results to the new runtime.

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
variation within the admitted small-input range. Data and independent-function
families do not grow recovered instruction count. Explicit function/body/fanout/data controls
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
detection has sampling/polling latency. A successful timeout or memory-budget
group kill can precede completion of child teardown. The observer confirms that
no live group members remain within a bounded cleanup period; these cleanup
observations do not enter compilation RSS samples or process peaks. Failure to
drain, denied observation and real signal errors still reject the receipt.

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
external optimization; O0 and O2 therefore share that construction metric. The
total also includes counters, readiness checks, startup validation, destruction
and inter-stage work. The named stage sum therefore
need not equal the total. Parent CPU excludes external tools; those processes
have separate observations. Per-process CPU readings are sampled cumulative
values, so short processes can be missed and a final sample can precede exit.
Exact child CPU attribution to each stage is not established. The separate
root `wait4` CPU value is retained with its waited-descendant accounting scope;
the [pinned XNU source assessment](compilation-scalability-llvm.md#darwin-resource-accounting)
explains its scope and distinguishes CPU accumulation from maximum RSS. The
observed `xcrun` initialization counterexample below means this capture must
not label root `wait4` CPU as complete process-tree CPU.

### Variability and overhead

The small and medium target series runs three independent compiler processes
per configuration. Optimization order alternates between repetitions. Larger
targets are attempted once under the explicit resource budget. Three samples
provide descriptive spread, not a confidence interval or an asymptotic proof.
The observer requests a 20 ms interval by default; achieved cadence is reported
below. Counts and boundary sampling add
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
Ordinary PR validation runs lightweight accounting/generator, live observer and
profile-contract tests; it never runs the scale matrix. Live process-observer
checks run outside the existing network-denying compiler/CTest sandbox, matching
the repository's native CTest observer arrangement. The guarded compiler/test
invocation is unchanged. An inability to observe processes fails the live check
instead of being treated as a successful measurement.

## Retained native evidence and environment

The [native capture](https://github.com/RecastIR/forge/actions/runs/47943319433)
completed on 2026-12-07. Its 188 matrix cells took 913.0 seconds including
workload generation and between-cell recording. Both 12-cell calibration
experiments passed afterward. All requested targets were attempted; no cell
was omitted by the experiment-start cutoff. The matrix contains 85 successful
O0 and 73 successful O2 compilations, with no sampled-memory-budget stop.

| Evidence | Purpose |
| --- | --- |
| [Native text evidence archive](compilation-scalability/native-2eeb9eb-evidence.zip) | 770 byte-preserved records plus capture metadata: original results/receipts, profiles, scans, logs, input manifests, component source/license closure, calibration, build configuration and original captured summary. |
| [Recomputed summary and scenarios](compilation-scalability/native-2eeb9eb-summary.json) | Current summary validation, all 84 workload/configuration groups, descriptive distributions, stage metrics and qualified resource scenarios. |
| [Historical/source verification](compilation-scalability/native-2eeb9eb-verification.json) | Passed historical integrity with committed producer and compiler/CLI contracts. Source changes since measurement are reported separately; the historical performance results do not qualify the current linked runtime. |
| [Execution ledger](compilation-scalability/execution-ledger.json) | Exact runs/revisions, archive-path setup failure, observer test integration and cleanup-race findings. |
| [Repeat with failed validation](compilation-scalability/native-177c453-validation-failure.zip) | A later native repeat, retained unchanged after its independent summary gate rejected one timeout cleanup observation. Excluded from aggregate resource models. |
| [Second repeat with failed validation](compilation-scalability/native-673631e-validation-failure.zip) | Original records from the follow-up timeout-cleanup failure, including the permission error. Excluded from aggregate resource models. |
| [Final observer qualification](compilation-scalability/native-a36f45f-observer-qualification.zip) | 770 unchanged original records, three API snapshots and capture metadata from `a36f45f`. Independently qualified cleanup; separate from canonical performance measurements. |
| [BUILD.0a validation and limits](compilation-scalability/evidence-validation.md) | Raw-profile binding, expected-cell reconciliation, failure validation, historical contracts and four-capture replay. Numeric canonical results and architecture decisions remain unchanged. |

The original hosted ZIP is 25,164,036 bytes, SHA-256
`965b965932e50302284e186ddc8e1a84eace85a0e52da68c07fde0567b668f76`.
It was independently hashed, and all 923 listed file hashes were verified
before reducing it to text evidence. The retained ZIP is 2,012,624 bytes,
SHA-256 `4039ef4b01a4668e69ed7cd419e07113f436bb1c57a7b05e1b48ebfb4752eb0c`.
Large synthetic assembly, PE/object/executable bytes are omitted from that
retained subset; their original hashes and reproducible producers remain.
The driver had already removed matrix products after recording their sizes and
hashes. The 24 calibration executables were independently rehashed and parsed
before omission; each workload produced identical executable bytes across all
12 profiling/sampling/repetition combinations. No translated program was run.

The original captured `summary.json` is historical. The separately linked
recomputation uses the revised frontend/whole-unit scenario, and records its
own summarizer digest. Raw measurements were not rewritten to obtain it.
Offline integrity checks do not authenticate remote API metadata or rehash
unretained binaries. Producer/compiler/tool binary versions and identities are
recorded, but the tool binaries themselves are not retained.

To inspect the committed evidence without provisioning a native toolchain,
extract into a fresh directory and keep derived products outside it:

```sh
python3 -m zipfile -e \
  docs/research/compilation-scalability/native-2eeb9eb-evidence.zip \
  build/tmp/compilation-scalability-evidence
python3 -B tests/benchmarks/compilation/verify.py \
  --directory build/tmp/compilation-scalability-evidence --history . --target HEAD \
  --output build/tmp/compilation-scalability-verification.json
python3 -B tests/benchmarks/compilation/summarize.py \
  --experiment build/tmp/compilation-scalability-evidence \
  --output build/tmp/compilation-scalability-summary.json
```

Use a checkout containing the recorded measurement and postprocessing commits;
missing history is an incomplete verification, not success. `--target` compares
committed source identities and does not validate uncommitted edits or establish
performance equivalence after a runtime/toolchain change. The report preserves
its starting baseline even as other project tracks advance `main`.

| Configuration | Captured value |
| --- | --- |
| Native host | `VirtualMac2,1`, Apple M1 (Virtual), ARM64; 3 vCPUs; 7 GiB installed RAM; 16 KiB pages |
| Operating system | macOS 26.7.2, build 25G332; Darwin 25.6.0, `xnu-12377.161.15.701.48~2/RELEASE_ARM64_VMAPPLE` |
| Xcode / SDK / linker | Xcode 26.6 (17F113); SDK 26.5 (25F70); Apple `ld` 1267 |
| Forge build | Apple Clang 21.0.0 (`clang-2100.1.1.101`), Release, `-O3 -DNDEBUG -stdlib=libc++ -std=c++20 -arch arm64`; sanitizers off |
| LLVM tools | 23.1.5, source revision `392dfff97d29b59d77e5cac6d4b6ef2585fe7117` |
| Build/observer | CMake 4.5.1, Unix Makefiles; Python 3.12.10 |
| Compiler-resource guard | Requested 30 s per cell, 4 GiB sampled process-group RSS, 20 ms requested sampling interval |
| Initial / final load averages | 17.764 / 29.442 / 16.461; then 4.250 / 8.578 / 12.815 |

This is native Darwin ARM64 execution in a hosted VM. It is not a physical
consumer-machine qualification, nor evidence of an otherwise idle host. Inputs
were freshly generated but caches were not flushed. Hardware, scheduling,
resident-page behavior and observer interference limit transfer of absolute
times and RSS estimates to other machines.

## Observed compilation costs

Unless explicitly identified as the later repeat, the tables and models below
use the canonical `2eeb9eb` capture. Unless a row states otherwise, values are medians of three successful
processes. RSS means the descriptive maximum of parent lifetime HWM and the
sampled process-group RSS estimate. It is not unique physical memory.

### Connected workloads near the 10,000-instruction target

The instruction/function columns are actual successful O0 recovery counts.
A timed-out O2 cell has no final recovered count; the adjacent O0 count is not
promoted into an O2 observation.

| Family | O0 recovered instructions / functions | O0 wall, s | O0 RSS, MiB | O2 wall, s | O2 RSS, MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wide | 9,997 / 588 | 1.805 | 187.6 | Timeout, 3/3 | Uncompleted |
| Deep | 9,497 / 500 | 1.405 | 122.3 | Timeout, 3/3 | Uncompleted |
| Dense | 10,855 / 141 | 5.052 | 415.7 | Timeout, 3/3 | Uncompleted |
| Large body | 10,000 / 1 | 8.254 | 148.5 | 2.255 | 132.0 |
| Branch-heavy | 9,999 / 1 | 0.891 | 166.3 | 1.179 | 144.2 |
| Recursive calls | 9,149 / 416 | 0.713 | 103.3 | 2.941 | 166.2 |

At the approximately 3,000-instruction target, O2 wall medians were **3.523 s
wide, 7.729 s deep and 18.477 s dense**, at actual counts 2,993, 2,847 and 3,463.
Their corresponding approximately 1,000-instruction medians were 0.560,
1.654 and 3.574 s. These increases outpaced instruction-count growth in this
small observed range. They establish sensitivity to topology and optimization;
they do not establish an asymptotic complexity. `opt` was still observed in all
nine approximately 10,000-instruction timeouts for these families.

Optimization is not uniformly a compilation penalty. In the 10,000-instruction
single-body case, O0 code generation took **7.910 s**, while O2 optimization took
1.567 s and code generation 0.274 s. O2 reduced the native object instruction
section from 181,696 to 40,276 bytes. Those observations support investigating
LLVM work per admitted unit, not removing optimization globally.

### Largest successful connected workloads

The 100,000-target cases below were single trials, so no variability estimate
exists at these sizes. Their O2 counterparts all timed out.

| Family | Recovered instructions | Functions / blocks / call edges | Wall, s | RSS estimate, MiB | Largest timed phase |
| --- | ---: | ---: | ---: | ---: | --- |
| Wide O0 | 99,995 | 5,882 / 5,882 / 5,881 | 17.910 | 1,189.7 | Code generation, 12.718 s |
| Deep O0 | 94,997 | 5,000 / 5,000 / 4,999 | 14.221 | 1,021.0 | Code generation, 10.931 s |
| Recursive O0 | 91,649 | 4,166 / 12,496 / 4,166 | 9.846 | 845.5 | Code generation, 7.338 s |

For wide O0, the independently measured parent HWM was 553.578 MiB and the
largest sampled `llc` process value was 1,054.438 MiB. The process-group estimate
was 1,189.703 MiB. Adding all four independently observed process peaks,
including Clang and `ld`, would instead produce 1,682.828 MiB, which was
**not measured simultaneously**. The parent
retains source/module owners while waiting for backends, but RSS changes during
that wait do not identify object destruction or allocator/OS residency effects.

Frontend cost also depends on topology. Wide group analysis grew from **0.0233 s
at 9,997 instructions to 3.0737 s at 99,995**, while deep group analysis at
94,997 instructions took 0.0824 s. This approximately 132x timing growth for
10x input is an observed warning sign, not proof of quadratic behavior. Source
inspection identifies caller reprocessing in `proveCallFlow`/`returnEffect` as
a candidate to instrument. That attribution has not been experimentally isolated,
and no production optimization or algorithm change is made here.

A complete phase example for the 99,995-instruction wide O0 trial follows.
`—` means there was no wholly contained process-group scan for that phase.
Parent CPU excludes external tools; the total and serialization/verification
work also include instrumentation.

| Phase | Wall, s | Parent CPU, s | Parent RSS at end, MiB | Sampled group peak, MiB |
| --- | ---: | ---: | ---: | ---: |
| Input parsing | 0.000141 | 0.000141 | 2.8 | — |
| Function discovery | 0.000485 | 0.000488 | 5.1 | — |
| Recovery | 0.034180 | 0.034078 | 89.8 | — |
| Group analysis | 3.073725 | 3.062695 | 122.6 | 100.5 |
| IR construction | 0.234608 | 0.234262 | 539.1 | 453.3 |
| IR verification | 0.278511 | 0.277896 | 545.2 | 545.1 |
| IR serialization | 0.891348 | 0.887249 | 553.5 | 553.5 |
| Optimization | Not run at O0 | — | — | — |
| Code generation | 12.717679 | 0.003246 | 135.9 | 1,189.7 |
| Native linking | 0.110941 | 0.000812 | 136.2 | 211.0 |
| Publication | 0.000145 | 0.000148 | 136.2 | — |

A boundary RSS can exceed a sampled stage peak: the scan series can miss the
boundary and short-lived maxima. The table does not reinterpret either value
as an exact stage-local maximum. See the full summary for all phase distributions,
parent lifetime peaks, root accounting and temporary disk observations.

### Amplification and throughput

The denominator for IR/native code ratios is actual recovered guest machine-code
bytes, excluding unrecovered bytes such as inter-function padding. Reachable
padding instructions remain counted. Native object **instruction-section**
bytes are used below; whole object/executable sizes remain separate counters.
Memory/function is an average including fixed and shared costs, not a measured
per-function allocation.

| Workload / mode | RSS KiB / guest instruction | RSS KiB / recovered function | LLVM instructions / guest instruction | Text IR / guest code bytes | Native object text / guest code bytes | Guest instructions / s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Wide 100k O0 | 12.18 | 207.12 | 25.82 | 419.95x | 45.50x | 5,583 |
| Deep 100k O0 | 11.01 | 209.10 | 25.16 | 375.99x | 36.28x | 6,680 |
| Recursive 100k O0 | 9.45 | 207.83 | 21.73 | 318.10x | 20.07x | 9,308 |
| Dense 10k O0 | 39.21 | 3,018.78 | 84.06 | 980.79x | 138.79x | 2,149 |
| Large body 10k O0 | 15.20 | 152,048 | 19.02 | 299.96x | 7.27x | 1,212 |
| Large body 10k O2 | 13.52 | 135,152 | 19.02 | 299.96x | 1.61x | 4,435 |

For wide 100k, 288,221 recovered guest bytes became 121,037,151 text-IR bytes,
a 14,076,024-byte native object and a 13,869,352-byte final executable. The
sampled temporary logical peak was 135,113,175 bytes. Dense 10k emitted 912,481
LLVM instructions from 10,855 guest instructions, and its sampled temporary
logical peak was 66,967,669 bytes. These are workload-dependent amplification,
not universal conversion factors.

Optimization can erase much synthetic work: branch-heavy 10k shrank from
161,672 O0 object-text bytes to only 280 O2 bytes. Recovery counts remain 9,999
in both successful configurations. That result is a further reason not to use
synthetic native-code ratios as predictions for complete applications.

### Catalogue, image-storage and upstream controls

At the million target, independent functions retained **62,500 catalogue entries**
but recovered only one function and **16 instructions**. Native O0/O2 wall times
were 0.325/0.425 s and RSS estimates 75.4/49.6 MiB. The data-heavy million target
contained **64,000,000 unused data bytes**, also recovering 16 instructions;
O0/O2 took 1.566/0.637 s with 120.7/109.7 MiB RSS estimates. These controls show
input/catalogue growth without a million-instruction recovery claim. Small-cell
link/startup cost and sampling variation obscure a precise catalogue or image
storage slope; they do not justify claiming constant parsing cost.

Both pinned musl source variants compiled successfully in all 12 native trials.
Source O0 recovered 55 instructions, two functions, nine blocks and one call
edge; source O2 recovered 39 instructions, two functions, six blocks and one
edge. Independent disassembly counts agree after excluding inter-function
padding. Source O2 has only one `.pdata` row, yet the leaf callee is present and
recovered. Median O0/O2 Forge times were 0.138/0.245 s for source O0 and
0.089/0.180 s for source O2. These custom-entry component probes do not close the
complete-application corpus obligation.

## Experimental frontiers, variability and measurement limits

All **10 admission failures** are `LIFT_FUNCTION_SIZE`: large-body and
branch-heavy targets 100k/1M, and wide target 1M, under both configurations.
The existing 64 KiB function window was preserved. Partitioning LLVM modules
would not by itself change that guest admission rule.

All **20 timeout trials** exited after a group kill and have no completed final
profile. Thirteen still showed `opt`; dense 100k O0 still showed `llc`; six
million-target cases showed only the driver. The exact unfinished phase of
those six is unavailable. Recursive 1M had growing temporary data (about
526/738 MiB at the last O0/O2 scan), making serialization plausible from source
order, but aggregate disk scans do not prove the filename or completed phase.
No generator count is substituted for missing recovered counters. The highest
sampled RSS of any trial was 3,614.1 MiB in timed-out deep 1M O2; none crossed the
4 GiB sampled guard before its timeout. This does not establish the memory
needed to complete those inputs.

Repetition shows material variability. Examples of min / median / max wall
seconds are wide 10k O0 **1.770 / 1.805 / 2.003**, deep 3k O2
**6.797 / 7.729 / 8.896**, dense 3k O2 **16.574 / 18.477 / 20.759**, and large-body
10k O0 **7.929 / 8.254 / 14.297**. All three repetitions had the same outcome
within every repeated group; there are no mixed-success groups in this capture.
Successful-only statistics still describe only the observed admitted region.
A projection cannot override a larger input's recorded timeout or rejection.

### Achieved memory sampling and CPU scope

The matrix recorded 19,410 scans with **39.59 ms median scan duration** and
**40.30 ms median spacing**, despite a 20 ms requested interval; the slowest scan
lasted 886.62 ms. Of 1,653 successful named non-total phase intervals, **1,328
(80.3%) had no wholly contained process-group scan**. All parsing, discovery,
recovery and publication intervals lacked such a scan; group analysis lacked
one in 152/158 successful trials. Parent CPU, RSS boundaries and lifetime HWM
remain available. There is no measured stage-local process-group peak for those
missing intervals. The observer's approximately 99% busy-wall fraction is time
spent scanning/waiting concurrently, not 99% CPU utilization or a measured 99%
slowdown.

A concrete CPU counterexample prevents treating root `wait4` as a complete
process-tree total. The first musl O0/O0 trial observed `xcodebuild` below
`Forge -> xcrun -> sh` at 0.98 s CPU and 96.91 MiB individual RSS, while root
`wait4` reported only 0.149428 s CPU and 39.17 MiB maximum RSS. The group sampler
captured 112.98 MiB and 1.2266 s wall for the invocation. The exact helper/reaping
cause was not established. Keep root accounting and sampled descendant readings
separate; exact aggregate CPU, especially cold external-tool initialization,
remains a measurement obligation.

### Measured profiler/sampler perturbation

The actual production CLI was tested at O2 with profiling and sampling toggled
independently. Each cell below has three successful repetitions. All twelve
outputs for a given input were byte-identical. The matrix driver has different
diagnostic rendering, so these ratios are not a driver-specific correction.

| Recovered instructions | Neither enabled, s | Profile only, s | Sampler only, s | Both enabled, s | Both/neither |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 0.3074 | 0.2538 | 0.2739 | 0.3253 | 1.058x |
| 10,000 | 1.5021 | 1.4222 | 2.1916 | 1.8865 | 1.256x |

At 10,000 instructions, adding the sampler gave median wall ratios **1.459x**
without profiling and **1.327x** with profiling. Its achieved median scan
spacing was about 64 ms. At 1,000 instructions the unsampled/unprofiled range
was 0.271–1.667 s, and some profiling-only ratios were below one. Three trials,
load/cache changes and different completion polling do not isolate a stable
profiling-only overhead. Sampling perturbation is material; do not call it
negligible or subtract a fixed factor from the matrix. A lower-overhead native
observer and quieter repeated captures are required for precise time qualification.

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

## Large-application scenario methodology

`summarize.py` calculates scenarios at 100,000, 1,000,000, 5,000,000,
10,000,000 and 25,000,000 guest instructions. These are illustrative scales,
not application categories or compatibility claims. Each homogeneous synthetic
family and optimization configuration has its own observations; catalogue-only,
data-only and external component inputs are excluded from instruction-scaling
fits. Input parameters, actual recovered sizes, repetitions, fit coefficients
and descriptive residual statistics remain in the machine-readable summary.

With at least three actual sizes, the calculation fits a nonnegative linear
description and shifts its intercept to cover the observed medians. That is an
observed-data envelope, not an upper bound. With fewer sizes it uses the maximum
observed average bytes/instruction only as an illustration; fixed startup costs
remain in that ratio. Neither method establishes asymptotic behavior. The
0.5x/1x/2x slope alternatives show assumption sensitivity, not confidence limits.

Let `M(N)` denote the monolithic RSS-estimate projection, `F(N)` the parent
lifetime peak at the end of group analysis, and `G(N)` the current parent RSS
at that boundary. The principal hypothetical partitioned scenario is:

```text
P(N, U, workers) = max(F(N), G(N) + workers * M(min(N, U)))
```

The default illustrative unit budget `U` is 10,000 instructions with one worker.
This deliberately overlaps some fixed/global costs in each whole-unit footprint;
it does not infer a separately measured backend allocation category. Global
recovery and analysis still scale with `N`. No partitioner, serializable summary
boundary or scheduling implementation exists in this task, and an oversized
function or dependency group may not fit `U`.

The earlier boundary-subtraction calculation is retained separately as a
cancellation-sensitive reuse scenario. Recovery and analysis owners can be
destroyed before external backends run. Subtracting their earlier RSS from a
later peak can therefore conceal genuine backend memory. That alternative is
not the principal planning result and is not a lower or upper bound.

Final linking/publication of all unit objects and future cross-unit overhead are
unmodelled. A full compilation must also fit those phases. A scenario component
below the displayed budget does not override observed admission failures,
timeouts, sampled memory stops, unknown recovery or unresolved cross-unit
semantics. None of these calculations proves that a particular commercial game
or other complete application can compile.

The illustrative OS/other-application reserve is `max(3 GiB, 20% of installed
RAM)`. It is configurable headroom, not a measured OS requirement or an estimate
of currently free memory. RSS also does not measure every form of memory pressure.

| Installed RAM | Illustrative reserve | Compilation budget |
| ---: | ---: | ---: |
| 8 GiB | 3 GiB | 5 GiB |
| 16 GiB | 3.2 GiB | 12.8 GiB |
| 32 GiB | 6.4 GiB | 25.6 GiB |
| 64 GiB | 12.8 GiB | 51.2 GiB |
| 96 GiB | 19.2 GiB | 76.8 GiB |
| 128 GiB | 25.6 GiB | 102.4 GiB |

### Numerical scenarios and RAM comparisons

The table below uses the wide/deep/recursive **O0** series, each with four
successful sizes reaching about 100,000 recovered instructions. Ranges are the
minimum/maximum across those three different topologies at the default 1x slope;
they are not statistical uncertainty intervals. The hypothetical unit budget is
10,000 instructions, one worker. Even these are long extrapolations at the larger
scales, with only one repetition at each largest observed point.

| Guest instructions | Illustrative scale | Monolithic RSS scenario, GiB | Partitioned displayed components, GiB |
| ---: | --- | ---: | ---: |
| 100,000 | Small | 0.91–1.19 | 0.27–0.30 |
| 1,000,000 | Medium | 8.67–11.21 | 1.35–1.58 |
| 5,000,000 | Large | 43.18–55.75 | 5.99–7.27 |
| 10,000,000 | Very large | 86.30–111.42 | 11.78–14.38 |
| 25,000,000 | Stress scenario | 215.69–278.44 | 29.18–35.73 |

Those classifications are illustrative. The split scenario deliberately retains
a growing global term; it does not predict constant total memory. At 25M even
its displayed components exceed the 32 GiB host's illustrative 25.6 GiB compiler
budget. Bounded LLVM units alone therefore do not establish the long-term goal.

The following comparison reports only which **listed scenario components** fit
the illustrative budgets. It does not certify an executable or a complete link.
“All three” refers to wide/deep/recursive O0, not all workload families.

| Installed RAM / compiler budget | Largest listed monolithic scale below budget in all three scenarios | Largest listed split-component scale below budget in all three scenarios | Mixed cases at the next listed scale |
| --- | ---: | ---: | --- |
| 8 / 5 GiB | 100k | 1M | None; all three split scenarios exceed budget at 5M |
| 16 / 12.8 GiB | 1M | 5M | Split 10M: wide below, deep/recursive above |
| 32 / 25.6 GiB | 1M | 10M | None; all three split scenarios exceed budget at 25M |
| 64 / 51.2 GiB | 1M | 25M | Monolithic 5M: deep/recursive below, wide above |
| 96 / 76.8 GiB | 5M | 25M | None at the next listed monolithic scale |
| 128 / 102.4 GiB | 5M | 25M | Monolithic 10M: deep/recursive below, wide above |

Other families change the picture substantially: dense O0's descriptive 1M
scenario is **35.35 GiB monolithic / 2.50 GiB split components**, fitted from only
three successful sizes ending at 10,855 instructions. Its 100k target already
timed out. O2 wide/deep/dense have only two successful sizes; their machine-readable
models are explicitly average-ratio illustrations dominated in part by fixed
costs, not accepted planning coefficients. In particular, a proposed 10k O2 unit
already exceeded the observed 30-second limit for those topologies. The complete
summary retains every family, optimization, 0.5x/1x/2x sensitivity and RAM budget.

The actual evidence therefore supports a direction, not a capacity guarantee:
control LLVM-unit growth, preserve and eventually reduce/account for global
analysis state, and select worker counts only after measuring real unit costs.
Guest instruction count alone is inadequate; LLVM expansion, call topology,
block complexity, optimization configuration and selected image data matter.
Linear time projections are especially tentative given the observed wide-root
analysis growth. Existing admission limits, unresolved phases of killed runs,
final-link cost, residency/compression and the hosted observer's perturbation
prevent a stronger feasibility conclusion.

## Verification, safety review and remaining obligations

The original native capture build and the four focused CTest groups (`fixtures`,
`lift_command`, harness, summary) passed. Original local postprocessing validation passed
54 harness/verification tests (51 hermetic and three live observer tests) plus
exact LLVM 23.1.5 formatting. The retained archive checks
passed, all 158 successful recovery counts match their declared expectations,
and the 24 calibration output hashes and Mach-O headers were independently
checked. Native macOS static analysis passed; its earlier preset run exposed a
missing `--profile` entry in the CLI help expectation, now corrected without
changing compiler behavior. Ordinary native CI also exposed that its inherited
Seatbelt sandbox denies `/bin/ps` execution. The three live observer tests now
run as a required outer step while hermetic tests remain inside the unchanged
offline boundary; assertions were preserved and permission-denial propagation
gained a portable test. The execution ledger records the precise native
capture and postprocessing checks. The [PR checks](https://github.com/RecastIR/forge/pull/63/checks)
bind integration, sanitizer and quality results to each published revision;
an old successful test is not substituted for a later implementation check.

BUILD.0a adds independent raw-observation, experiment-inventory, unsuccessful
outcome, calibration and historical-contract checks. Its **146** local tests
passed, including three live observer tests and a four-capture replay. The
[validation results](compilation-scalability/build-0a-validation.json) bind those
results and regenerated reports to the validator revision. Both failed repeats
remain failures, the final observer capture is independently qualified, and all
canonical numeric groups and resource scenarios remain unchanged. Local LLVM
formatting and static analysis were unavailable in the BUILD.0a execution
environment; the existing required hosted quality gates validate the published
revision.

### Repeat validation failure and timeout variability

The later [native repeat at `177c453`](https://github.com/RecastIR/forge/actions/runs/47952198496)
completed all 188 cells and both calibrations. Its producer reported 162
successful compilations, 16 timeouts and 10 admission failures in 799.7 seconds.
The independent summary then rejected `recursive-100000-O2-r1`: its final
post-timeout process scan saw a group that disappeared before `killpg`, which
reported `ESRCH`. The exception was incorrectly retained as an observation
failure. All original records and that validation error remain in the linked
archive; this repeat is excluded from aggregate models.

The first correction handled only group disappearance at the final cleanup
signal. A [second native repeat at `673631e`](https://github.com/RecastIR/forge/actions/runs/47958170019)
completed 188 cells (158 reported successes, 20 timeouts, 10 admission failures)
and both calibrations in a matrix wall time of 874.2 seconds. The same timeout
cell reported `EPERM` in its resource-observation error list. The root had exited
with signal 9;
the final two group RSS samples were zero, but zero RSS does not establish that
every child had finished exiting. The original permission error is preserved,
and this whole capture also remains excluded from aggregate models.
The [pinned Darwin source review](compilation-scalability-llvm.md#darwin-timeout-teardown)
identifies a plausible teardown race; it does not establish the exact failing
call site or kernel/libc behavior on the hosted runner.

This prompted review of post-signal cleanup. The final protocol distinguishes a
successfully requested group kill from confirmed completion of child teardown. After an accepted timeout or
memory-budget signal it polls for a group with no nonterminal members, with a
two-second deadline checked between process-table scans. Darwin's individual
`ps` call retains its five-second timeout, so this is not a strict two-second
wall bound. The observer does not send a redundant signal merely because root
reaping finishes first. It records cleanup separately and requires observed
completion; it does not infer completion from zero RSS or suppress `EPERM`.
An unexpected child after normal root exit, failure to drain, permission or I/O
failures, and process-table observation errors still fail validation. Hermetic
regressions distinguish these paths and ensure cleanup does not fabricate RSS
samples or process peaks. Production compiler code is unchanged.

This repeat also exposes sensitivity near the wall limit: one wide 10k O2
trial reported successful completion in 29.756 s, and all three deep 10k O2
trials completed in 28.083–29.532 s; the corresponding canonical trials timed
out. These are preserved observations from a capture with failed overall
validation, not a replacement fit or a newly qualified capacity threshold.
The 30-second guard and instrumentation conditions must therefore remain part
of every interpretation of the timeout tables.

### Memory and Resource Safety

`CompilationProfile` owns only numeric observations, optional counters and a
bounded-by-stages vector. It does not retain input, CFG, analysis or LLVM borrows.
Optional non-owning profile pointers are invocation-scoped; phase objects finish
before that owner dies and use stable indices across vector reallocation.
Native text-byte counts are collected during the existing Mach-O verification
pass, with checked accumulation; no second parsed object outlives its buffer.
The CLI total phase ends after compilation-owned objects unwind.

The tests cover profiled/unprofiled IR equality, actual counts, successful and
failed phase completion, diagnostics/output preservation and input/output alias
rejection. Observer subprocesses have isolated process groups; timeout cleanup,
including live external children, is exercised by live observer tests. Source review
traced snapshot/COFF, CFG/source-byte, analysis/call-site and module/context
relationships without changing their production ownership. This is not a
claim of allocator-level attribution or new semantic qualification.

Reviewed non-fatal maintainability notices include the profiler's graph-shaped
nested counting loop, default enum storage, the externally named LLVM
`raw_ostream` declaration and repository-standard `#pragma once`. The counting
loop keeps one traversal and one set of counters; enum storage is not replicated
per guest instruction. No warning was suppressed and no existing validation was
weakened. Sanitizer coverage is reported only by the final native CI receipts.

### Explicitly open

- **Million-instruction recovery/compilation:** none completed with an actual
  million-instruction profile. Preserve the 64 KiB admission restriction and
  diagnose interrupted frontend/emission phases before raising resource budgets.
- **Physical consumer-hardware qualification:** repeat on quieter native macOS
  ARM64 systems with measured available memory and swap/compression/footprint
  context. The hosted 7 GiB VM is not an 8–128 GiB machine series.
- **Lower-overhead observation and full CPU accounting:** qualify a native process
  observer, exact external-tool CPU collection and intermediate phase receipts
  that survive termination; short phase peaks remain unmeasured in this capture.
- **Attribution:** instrument wide-root worklist/revisit traffic and LLVM pass/
  backend costs. Current timings identify areas for separately reviewed tasks,
  not confirmed allocation leaks or a proven optimizer defect.
- **Partition correctness and final linking:** execute the BUILD.1/2 contracts,
  oversize policy, shared-image and recursive-call experiments before treating
  any split scenario as an implementation result. ThinLTO experiments remain
  explicitly unrun in the companion assessment.
- **Complete open-source applications:** expand the licensed, pinned corpus as
  CPU/recovery/RTP/IO compatibility permits. Two musl component variants do not
  close the baseline's complete-application gap.
- **Persistent reuse:** whole-toolchain invalidation, fine-grained negative
  dependencies and interruption-safe publication remain design requirements;
  no persistent cache or resumable compiler is implemented here.
