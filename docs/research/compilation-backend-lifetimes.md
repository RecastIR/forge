# Publication identity and backend compiler lifetimes (BUILD.1a)

## Scope and evidence

BUILD.1a changes the ownership of the existing monolithic compilation path.
It detaches publication identity from the parsed image and introduces an owned
serialized-IR handoff. The CLI and opt-in scalability driver can destroy their
analyzed input, LLVM module and LLVM context before external optimization and
code generation. Existing publication APIs that borrow a caller's module and
image retain their borrowing contract.

The implementation baseline is
[`7cfd438fa77baa7feff14261b03a206b8738ffe5`](https://github.com/RecastIR/forge/commit/7cfd438fa77baa7feff14261b03a206b8738ffe5),
which includes merged BUILD.0/0b and BUILD.1. The architectural input remains
[BUILD.1 at `63193b2`](https://github.com/RecastIR/forge/commit/63193b20a68970af4890e26d45c1527db901a8d8).
The tested candidate source checkpoint is
[`22702b812bb3fee7601e657c45c53b39d4786cc5`](compilation-backend-lifetimes/measured-source-22702b8.bundle),
retained in a Git bundle for exact source-history restoration.
Subsequent evidence commits do not change the measured compiler or harness.
The [unit architecture](compilation-unit-architecture.md),
[contracts](compilation-unit-contracts.md) and
[resource model](compilation-resource-model.md) own the longer-term designs.
This change does not implement partitioning, semantic summaries, caching,
parallel compilation, additional guest/host platforms or analysis optimization.

The native target remains Windows x64 to macOS ARM64. Portable C++ tests and
Linux-hosted ARM64 Mach-O object generation are useful supplemental evidence;
neither executes a translated guest nor qualifies native macOS linking.
Unavailable native and reference checks remain open qualification obligations.
The [implementation validation record](compilation-backend-lifetimes/validation.md)
retains the exact portable test/quality scope, successful outcomes and blocked
LeakSanitizer/full-lint/native checks.
The [BUILD.1a.1 validation follow-up](compilation-backend-lifetimes/followup-validation.md)
records later consumer compatibility, stronger independent replay and current
qualification attempts separately from those original observations.

The bounded comparison completed all 60 planned object compilations and passed
independent replay. Every paired native object and complete compiler count
vector matched; a separate comparison also found exact textual IR equality on
all five inputs. The new release ordering was observed in all 30 candidate
trials. These fixtures did **not** demonstrate a material reduction in parent
residency or process-group peaks, and their timing variation does not establish
a speedup. [Measured results](#6-recorded-results)

## 1. Ownership audit

The baseline already destroys recovery and interprocedural owners when
`generateIR` or `generateExecutableIR` returns. BUILD.1a does not attribute those
existing release points to this change. The unnecessary overlap was the
caller's analyzed image and LLVM module/context surviving external backend work.
[Generation](../../compiler/src/lift/lift.cpp) ·
[Analysis ownership](../../compiler/src/analysis/analysis.h)

| Resource | Owner, borrowers and last consumer | Baseline destruction | BUILD.1a owning path |
| --- | --- | --- | --- |
| Input descriptor | `InputFile`; validation, physical identity and snapshot reads use the same descriptor | End of input parsing | Unchanged; no descriptor is reopened to recover source identity |
| Immutable input bytes | `ParsedImage` owns `MemoryBuffer`; the COFF reader, mapped ranges and decoded steps borrow it | `AnalyzedImage` destruction after publication | After generation returns, before IR serialization/backend; COFF still dies before its buffer |
| Physical input identity and path protection | Descriptor-derived `UniqueID`, captured absolute source path, diagnostic source spelling | Stored in `ParsedImage` through publication | Value-owned `PublicationIdentity`; no byte buffer, parsed image or analysis borrow |
| Parsed metadata and catalogue | `ParsedImage` and `AnalyzedImage`; recovery/analysis borrow const records | After publication | After completed generation; detached readiness and errors keep their own provenance |
| Decoder state | Recovered group/discovery owns decoder metadata; decoded operands borrow appropriate owners | Before generation returns | Unchanged |
| Recovered bodies and CFGs | Recovered group owns instructions, CFGs, call sites and recovery evidence | Before generation returns | Unchanged; no claim of streaming or incremental recovery |
| Group/interprocedural analysis | Generation's `prepared` analysis owns derived facts and borrows the recovered group | Before generation returns | Unchanged; no worklist/convergence change |
| Image plan | Group analysis owns selected bytes/effects; LLVM emission consumes them | Before generation returns | Unchanged; no extracted shared-support emitter |
| LLVM module | Caller owns `unique_ptr<llvm::Module>`; emission/verification/serialization borrow it | After external backend and publication | Explicit reset after successful serialization, before external tools |
| LLVM context | Caller owns context; module/types/constants borrow it | After module destruction at function exit | Explicit reset after module reset, before external tools |
| Serialized IR | Publication staging owns private `guest.ll` | Through backend, then staging cleanup | `NativeCompilation` owns the same role without source/LLVM borrows |
| Optimized bitcode | Private staging file produced by `opt` for O2 | Through codegen and staging cleanup | Same lifetime; O0 creates no optimized bitcode |
| Native object | Private staging file, read for Mach-O validation and optional linking | Until final publication/cleanup | Same ownership; no reloaded LLVM module |
| Destination and staging | Existing output component owns validation, temporary directory and replacement | Until commit or unwinding | Same component; handoff's RAII owner removes unpublished staging |
| Diagnostics and profiling | Owned strings/records and numeric samples | Until reporting | Remain detached; no retained `Value`, type, instruction, CFG or source-byte views |

`ExecutableReadiness` deliberately remains alive for final CLI diagnostics.
It owns copied metadata and records, and can grow with the selected program.
That retained diagnostic inventory is not a live `AnalyzedImage`, recovered
group or LLVM module. BUILD.1a does not introduce a compact semantic-summary
schema to replace it.

## 2. Detached publication identity

[`PublicationIdentity`](../../compiler/src/output/publication.h) copies the
three values the existing publisher consumes: the diagnostic source spelling,
the absolute path captured when input was opened, and the descriptor-derived
physical file ID. Capturing these values requires the already parsed input;
it does not reopen the input path. Copies outlive the image and analysis.

This is a source-protection record, not an immutable guest-content cache key.
An input's byte snapshot and its physical file identity remain different
domains. No content hash replaces inode/device identity or directory-entry
checks. `InputFile` already closes its descriptor after acquiring the snapshot,
so retaining that descriptor is not necessary to preserve the current contract.
[Input ownership](../cpp-style.md#ownership-and-borrowed-storage)

Both the detached overloads and existing `ParsedImage` overloads reach the
same publisher. They protect aliases for the captured physical input and the
original source name, including relative/absolute spellings, hard links,
symbolic links, changed working directories and replaced input entries under
the existing checks. Native publication checks the destination again before
replacement. An earlier preflight never authorizes unconditional later writes.

The inherited limits remain explicit: path-based directory comparisons are
not a descriptor-pinned directory transaction, the closed input descriptor does
not pin an unlinked inode indefinitely, and checks followed by rename are not
an atomic defense against a hostile concurrent filesystem writer. Snapshot
acquisition also does not establish a transaction with a concurrent input
writer. The refactor does not claim to strengthen these contracts.

## 3. Backend-ready state and API preservation

[`NativeCompilation`](../../compiler/src/output/executable.h) is an exclusive
owner for one publication attempt. Construction verifies the module and
finishes checked IR serialization into private staging. Its durable state is
the detached identity, owned destination/toolchain/configuration values and
private artifact paths. It retains no module, context, parsed-image, recovery,
diagnostic or temporary-string borrow.

The owning orchestration follows this order:

1. Analyze the input, capture publication identity and preflight the output.
2. Recover, analyze, emit and verify the complete module through existing
   generation APIs.
3. Destroy the analyzed image after generation's borrowers have returned.
4. Construct the handoff and finish serialization. A verification/write/close
   failure leaves no usable handoff and launches no tool.
5. Destroy the module, then its context.
6. Invoke the handoff's backend, validate the native result and publish through
   the existing output component.

The CLI's textual-IR path uses the same detached identity and original IR
publisher. It finishes publication while the module is alive, then destroys
module/context in that order. There is no serialization/reloading round trip.
The complete-module generation APIs continue to return caller-owned modules.
`publishNativeObject` and `publishExecutable` still borrow caller-owned
module/image arguments; internally they stage and publish through the same
handoff. They do not consume, destroy or invalidate their callers' objects.

Optimization selection, target configuration, tool paths, O2 pass selection,
codegen arguments, native runtime/startup linkage and Mach-O inspections remain
with the existing backend. The object interface still emits a complete ARM64
Mach-O object. A staged module is not a new production compilation unit or a
persistent artifact cache entry.

## 4. Failure and release observations

Ownership tests must establish release through destructors and surviving
detached data, rather than inferring destruction from a fall in RSS. The
backend-ready constructor cannot execute tools. Generation/verification and
serialization failures therefore prevent backend launch. Backend failures
occur after the owning CLI has released its input/module/context; detached
diagnostic paths, source identity and staging remain valid through reporting
and cleanup. Previous outputs remain protected by the existing final replace
operation.

Failure cleanup requires normal destruction or unwinding. Abrupt termination
of the compiler, such as `SIGKILL`, cannot run its RAII cleanup and may leave
unpublished private staging behind. The final replacement remains the boundary
between a staged file and a successful output; abrupt termination does not
authorize publication of a partial artifact.

The opt-in profile keeps the original `forge.compilation-profile.v1` record
unchanged. A separate `forge.compilation-lifetimes.v1` record reports
`analyzed_image`, `llvm_module` and `llvm_context` release observations only
after the corresponding destruction. Each contains a timestamp, current parent
RSS when available and cumulative parent high-water RSS. The original profile
remains the final JSON record. A historical replay of an immutable historical
producer is not broadened to accept a new stream contract.

The [ordinary producer contracts](../../tests/benchmarks/compilation/contracts.py)
select distinct historical BUILD.0 and current BUILD.1a interpretations. The
historical source/helper identities remain unchanged. Current applicability
requires the reviewed compiler, CLI and driver sources and measurement helpers;
unknown changes remain unqualified. The original profile remains separate from
the new record and remains the final compiler profile in the stream.

Both the [bounded experiment replay](compilation-backend-lifetimes/replay.py)
and ordinary harness, parser, calibration, summary and verifier use one
[lifetime validator](../../tests/benchmarks/compilation/validate_lifetimes.py).
It checks analysis release after generation/verification and before
serialization, module release after completed serialization, context release
after module release, and all three before the first external backend interval.
Successful owning IR paths require the three releases at their own completion
boundary, with no backend; O0 does not require or admit an optimizer interval.
Borrowed APIs must not claim destruction of caller-owned resources, and disabled
profiling must not emit either profile or lifetime records. A frontend failure
can have no release record or an observed prefix; missing unwind instrumentation
does not prove a lifetime violation. A failed backend must follow the required
releases but cannot be reported as a successful completed compilation.
These observations complement structural ownership tests;
the logging API cannot by itself prove the truth of an arbitrary caller's
destructor claim.

No RSS reduction is required to establish correct object destruction. Allocator
caches and unreturned pages can preserve residency after an owner is gone.
Parent lifetime high-water RSS is cumulative and cannot be interpreted as
reclaimable live memory or a stage-local peak.

## 5. Bounded paired resource comparison

The experiment reuses BUILD.0's deterministic generator, process-group
observer, outcome classification and raw measurement validators. The small
[capture wrapper](compilation-backend-lifetimes/capture.py) adds pairing and
retained-object/source identities; it does not implement a second RSS observer.
Live capture remains opt-in research. Deterministic replay controls and offline
revalidation of retained evidence run in ordinary CTest and the Linux quality job.

| Workload | Generator request | Purpose |
| --- | --- | --- |
| Small ordinary body | `large-body`, 1,000 target instructions | Fixed overhead and ordinary parent/backend lifetime control |
| Wide calls | `wide`, 3,000 target instructions | Many independently recovered callees and global catalogue retention |
| Dense calls | `dense`, 1,000 target instructions | High call/IR amplification at a bounded graph size |
| Deep calls | `deep`, 3,000 target instructions | Sequential call-graph dependencies |
| Large single body | `large-body`, 10,000 target instructions | A larger admitted body without a partitioning change |

These exact families/sizes had successful O0/O2 native compilation cells in the
historical [BUILD.0 capture](compilation-scalability/native-2eeb9eb-summary.json).
Those observations justify workload selection only. They are not the new
comparison's baseline, proof of current admission, or runtime execution tests.
The generator request also is not a recovered instruction count: each trial
must agree with the generated source graph and retained PE inventory.

Baseline and candidate use clean committed source trees, the same LLVM
23.1.5 tools, Release compiler configuration, and the same immutable generated
PE files. Three repetitions independently select O0 and O2. Baseline/candidate
order alternates by repetition, as does optimization order. The default plan
therefore contains 60 compiler invocations. Each invocation has a 30-second
timeout, a 4,096 MiB sampled group-RSS guard and a 20 ms sampling interval.
Those are experiment limits, not compilation resource guarantees.

The local comparison emits ARM64 Mach-O **objects** from Linux x86_64. It omits
native linking, macOS publication behavior, and translated guest execution.
Every produced object is retained by content hash, and each paired object and
compiler count vector must match exactly. This is bounded output equivalence,
not an independent guest-semantic oracle.

The capture retains the full planned inventory before execution, exact source
revisions/source digests, driver and tool hashes/version output, CMake caches,
input source/PE/object bytes, raw stdout/stderr, process-group scans, cleanup
observations, stage timing/RSS and release records. Interrupted or failed runs
remain explicit; they are not removed from denominators. Compiler and tool
executables are hashed but not bundled. Retained observation/source identities
do not constitute a cryptographic proof of how a host compiled its binaries.
Before any timed trial, preflight binds each CMake source directory to its clean
revision and requires the standard driver target path. It clean-rebuilds that
target with two workers, retains the command/result/output, and then hashes the
binary. Source, producer, driver and tool identities are checked again after
the run. Replay checks the retained cache hash/configuration, build command,
source revision, exact per-trial selection and exact observed process argv.

The BUILD.1a.1 [capture contract](compilation-backend-lifetimes/capture_contract.py)
independently derives the complete source inventory from each exact committed
Git tree under the original producer's scopes. It requires the complete pinned
capture/helper inventory, six LLVM tool declarations, matching clean Release
build configuration, role-specific driver identities and the exact planned
command/order for every observation. Missing entries are errors even when all
remaining hashes are valid. It also verifies the measured-source bundle and
the measured/published complete-tree relationship below. The later validator's
own revision and dependency hashes are reported separately.

This validates retained declarations and cross-record consistency. The original
capture did not retain compiler/tool executable bytes, a separate `clang++`
hash, runtime implementation/build files in its measured source inventory, or
individual post-capture rehash receipts. Those limits remain explicit. Startup
and runtime archives were unused object-mode arguments; their declarations do
not establish native linkage. A future capture requires its own reviewed
capture contract instead of silently inheriting the historical one.

The comparison reports end-to-end wall time, parent RSS at first backend
launch, parent lifetime high-water RSS, sampled process-group RSS, logical and
allocated temporary disk peaks, output bytes and observer time. Raw receipts
also preserve individual stage durations and parent/backend overlap. Process
scans are non-atomic sums: they may double-count shared pages, miss short peaks,
or span sequential children. Stage attribution uses scans wholly inside the
stage interval and remains approximate. Never add separate process peaks or
subtract independent lifetime high-water values to claim a physical working set.

Observer wall time is retained rather than subtracted from compiler wall time.
This bounded comparison does not isolate the extra three release samples from
all other instrumentation costs. A numerical change smaller than observed
variation needs a separate profile-on/off calibration before attribution.

### Reproduction

#### Restoring the measured source revision

The published implementation is
[`115051746dd08de4f651d7d1724171ae62a23fac`](https://github.com/RecastIR/forge/commit/115051746dd08de4f651d7d1724171ae62a23fac).
Its complete Git tree was verified as
`7bbc62270a88f4a4e79303768480ca7084d52e9d`, exactly equal to the measured
implementation's tree. Both commits have baseline
`7cfd438fa77baa7feff14261b03a206b8738ffe5` as parent. Publication through the
GitHub connection changed commit metadata and therefore the commit ID; exact
tree equality preserves the tracked paths, modes and file contents. It does
not mean the published commit was used by the measurements. All raw
source-revision fields remain `22702b812bb3fee7601e657c45c53b39d4786cc5`.

The [measured-source bundle](compilation-backend-lifetimes/measured-source-22702b8.bundle)
contains that original commit and the objects it adds to baseline
`7cfd438fa77baa7feff14261b03a206b8738ffe5`, which is its required prerequisite.
The bundle is 55,353 bytes; its SHA-256 is
`82ee34e660128fe899cd8f3ab3a66e4985df63ab7273b8ab810abe46dd12ea61`.
In a checkout containing the baseline history, restore it before replay:

```sh
git bundle verify docs/research/compilation-backend-lifetimes/measured-source-22702b8.bundle
git fetch --no-tags docs/research/compilation-backend-lifetimes/measured-source-22702b8.bundle \
  refs/qualifications/build-1a-measured-source:refs/qualifications/build-1a-measured-source
git rev-parse refs/qualifications/build-1a-measured-source
git rev-parse refs/qualifications/build-1a-measured-source^{tree}
```

The last two commands must report the original measured commit and tree above.
The original publication checked this in a fresh repository populated only with baseline history:
the measured commit was absent before import, the bundle restored exactly one
commit above baseline, and replay against that restored history passed all 60
cells and reproduced the retained comparison JSON byte for byte. Rebuilding
the measured source can use a separate worktree at the restored commit.
The later BUILD.1a.1 replay adds validation provenance and stricter checks while
preserving the original numerical comparison values and raw archives.

#### Rebuilding and capturing

Follow [the supported build instructions](../building.md) for each exact
revision. A standalone portable core build may use `FORGE_BUILD_CLI=OFF` and
build `compilation_scalability_driver` explicitly. Keep baseline and candidate
builds separate and select matching Release configuration, compiler and LLVM.
Use disposable directories beneath `build/tmp`; do not copy an old CMake cache.
The original capture command below must use the exact historical producer and
source revisions. Current ordinary experiments use the updated scalability
harness and explicit current producer contract; they cannot replace a historical
measurement identity.

```sh
python3 -B docs/research/compilation-backend-lifetimes/capture.py \
  --baseline-source /absolute/baseline-checkout \
  --candidate-source /absolute/candidate-checkout \
  --baseline-driver /absolute/baseline-build/tests/compilation_scalability_driver \
  --candidate-driver /absolute/candidate-build/tests/compilation_scalability_driver \
  --llvm-bin /absolute/llvm23/bin \
  --startup /absolute/baseline-build/libforge_startup.a \
  --runtime /absolute/baseline-build/libforge_runtime.a \
  --out /absolute/fresh-capture-directory

python3 -B docs/research/compilation-backend-lifetimes/replay.py \
  --capture /absolute/capture-directory \
  --history /absolute/checkout-containing-both-revisions \
  --output /absolute/comparison.json
```

The archives are identified for provenance but unused by object mode. No
network access, implicit dependency download or toolchain change is performed.
A real native comparison must separately run the native target path on macOS
ARM64 with its selected Xcode/SDK and runtime/startup archives; Linux object
results cannot be promoted to that result.

## 6. Recorded results

The capture began on 2026-12-08 at 13:06:24 EST (18:06:24 UTC in the raw receipts)
on Linux x86_64, using LLVM/Clang 23.1.5 and CMake 4.5.1. Both compilers used the
same unsanitized Release configuration. Both clean rebuilds succeeded, all 60
planned trials completed without timeout or resource-limit termination, and the post-run identity check
passed. Independent replay validated all 60 raw receipts, all 30 paired object
and count comparisons, and the release sequence in all 30 candidate trials.

The retained evidence is:

- [Raw capture archive](compilation-backend-lifetimes/linux-object-22702b8.tar.xz),
  containing 214 files: the complete plan and manifest, clean-build receipts,
  five immutable generated inputs and their construction data, 60 raw run
  directories, deduplicated native objects and completion status.
- [Independent comparison](compilation-backend-lifetimes/linux-object-22702b8-comparison.json),
  including all per-role medians/ranges, paired differences, availability counts
  and explicit interpretation limits.
- [Archive and file identities](compilation-backend-lifetimes/linux-object-22702b8-files.json).
  The 400,448-byte archive SHA-256 is
  `ffba3050167ce44dcd515f30ceae25438c6d98796cec9dec9fcd9d249b3d5c6c`.
- [Separate textual-IR comparison](compilation-backend-lifetimes/ir-equivalence.md),
  with 10/10 successful invocations and 5/5 exact byte/count matches. This uses
  IR-output mode; it does not turn the object capture's unretained temporary IR
  into independently observed bytes.

Extract and replay the retained capture with a checkout containing both source
revisions:

```sh
tar -xJf docs/research/compilation-backend-lifetimes/linux-object-22702b8.tar.xz \
  -C build/tmp
python3 -B docs/research/compilation-backend-lifetimes/replay.py \
  --capture build/tmp/linux-object-22702b8 --history . \
  --output build/tmp/linux-object-22702b8-replayed.json
```

Replay reads the retained commands and original absolute paths as evidence; it
does not execute the measured binaries or require those original paths to
exist. Reproducing the experiment itself requires separately rebuilding the
specified revisions and provisioning the identified tools.

### Actual input and output scale

The following counts agree between all repetitions, both revisions and O0/O2.
The target size in each workload name is the generator request; dense and deep
topologies do not necessarily recover that exact instruction count.

| Workload | Recovered instructions | Recovered functions | Call edges | LLVM instructions | Serialized IR bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `large-body-1000` | 1,000 | 1 | 0 | 19,154 | 727,586 |
| `wide-3000` | 2,993 | 176 | 175 | 77,322 | 3,585,703 |
| `dense-1000` | 1,252 | 44 | 946 | 92,734 | 5,200,363 |
| `deep-3000` | 2,847 | 150 | 149 | 71,680 | 3,220,490 |
| `large-body-10000` | 10,000 | 1 | 0 | 190,154 | 7,500,166 |

Source/PE hashes and the predicted reachable graphs are retained in each
`inputs/<workload>/workload.json`; the replay checks the PE inventory and
observed recovery counts. The serialized-IR counts above also match the bytes
retained by the separate textual-IR experiment.

### Residency and ownership

Each entry below is **baseline / candidate**, in MiB (1,048,576 bytes), using
the median of three trials. Backend launch means the start of `opt` for O2 or
code generation for O0 as observed at the corresponding phase boundary,
immediately before the tool invocation. The group column is the sampled simultaneous
process-group sum, including the waiting parent and observed child processes.

| Workload | Optimization | Parent RSS at backend launch | Parent lifetime high-water RSS | Sampled group peak RSS |
| --- | --- | ---: | ---: | ---: |
| `large-body-1000` | O0 | 11.516 / 11.504 | 16.207 / 16.207 | 55.035 / 56.109 |
| `large-body-1000` | O2 | 11.332 / 11.441 | 16.207 / 16.207 | 53.176 / 53.402 |
| `wide-3000` | O0 | 21.723 / 21.859 | 21.918 / 22.254 | 86.902 / 86.180 |
| `wide-3000` | O2 | 21.723 / 21.930 | 21.980 / 22.141 | 82.789 / 82.902 |
| `dense-1000` | O0 | 25.316 / 25.387 | 25.336 / 25.520 | 83.117 / 83.629 |
| `dense-1000` | O2 | 25.359 / 25.391 | 25.379 / 25.484 | 105.562 / 105.547 |
| `deep-3000` | O0 | 21.051 / 21.332 | 26.125 / 26.051 | 70.801 / 71.223 |
| `deep-3000` | O2 | 21.316 / 21.148 | 25.414 / 24.746 | 82.117 / 82.648 |
| `large-body-10000` | O0 | 41.930 / 41.836 | 44.246 / 44.164 | 152.977 / 152.348 |
| `large-body-10000` | O2 | 41.625 / 41.805 | 44.066 / 44.016 | 123.324 / 123.023 |

The candidate's live analyzed image, module and context no longer overlap
external backend execution. Its parent process still does: the handoff,
readiness records, code, allocator arenas and other process state remain while
it waits. Measured parent RSS at that boundary is effectively unchanged on these
workloads. Across the ten workload/optimization groups, the median paired
candidate-minus-baseline launch RSS difference ranges from -0.199 to +0.281
MiB. This is not evidence of a material residency improvement.

The large-body O2 first candidate trial illustrates the distinction. Its RSS
after serialization was 43,745,280 bytes, after module destruction was still
43,745,280 bytes, and after context destruction was 43,810,816 bytes. The event
ordering passed and the frontend owners were gone before `opt`; the readings
do not show an allocator returning those pages to the OS. The observations do
not identify the allocator's retained-page policy or a unique physical working
set. Likewise, the similar group peaks cannot be interpreted as proof that
larger workloads will have no benefit.

### Time and backend phases

These are median seconds, again **baseline / candidate**. The end-to-end
column is the observer's wall time; stage columns come from retained compiler
profiles. O0 does not invoke `opt`. Medians of different stages need not add to
the median total, and the total includes stages not shown here.

| Workload | Optimization | End-to-end wall | IR serialization | Optimization | Code generation and object inspection |
| --- | --- | ---: | ---: | ---: | ---: |
| `large-body-1000` | O0 | 0.082 / 0.102 | 0.006 / 0.006 | — | 0.061 / 0.073 |
| `large-body-1000` | O2 | 0.142 / 0.142 | 0.008 / 0.005 | 0.087 / 0.082 | 0.025 / 0.025 |
| `wide-3000` | O0 | 0.464 / 0.633 | 0.022 / 0.029 | — | 0.402 / 0.390 |
| `wide-3000` | O2 | 4.094 / 4.202 | 0.025 / 0.027 | 3.628 / 3.619 | 0.383 / 0.347 |
| `dense-1000` | O0 | 0.808 / 0.625 | 0.031 / 0.029 | — | 0.630 / 0.535 |
| `dense-1000` | O2 | 5.036 / 5.184 | 0.030 / 0.031 | 4.204 / 4.014 | 0.739 / 0.936 |
| `deep-3000` | O0 | 0.344 / 0.423 | 0.019 / 0.020 | — | 0.291 / 0.344 |
| `deep-3000` | O2 | 5.988 / 6.069 | 0.020 / 0.021 | 5.502 / 5.460 | 0.382 / 0.463 |
| `large-body-10000` | O0 | 6.253 / 5.610 | 0.081 / 0.056 | — | 6.042 / 5.419 |
| `large-body-10000` | O2 | 1.933 / 1.714 | 0.064 / 0.064 | 1.437 / 1.260 | 0.234 / 0.231 |

The recorded recovery, group-analysis, construction and verification stages
remain available in every raw profile, with both start/end timestamps and
parent observations. Final destination validation/replacement is also recorded;
its per-group median duration ranges from about 30 to 120 microseconds across
the two revisions. Native linking is absent from this object-only capture.

Some candidate groups were slower in this run. The median paired differences
were +0.169 seconds for wide O0, +0.178 seconds for wide O2 and +0.079 seconds for
deep O0. Large-body O0 was -0.709 seconds, while large-body O2 was +0.141 seconds.
The latter differs in sign from subtracting the two role medians: pairing is
by repetition, and a median of differences is not a difference of medians.
The comparison JSON preserves both quantities and each three-trial range.
These differences include instrumentation and host variation; three pairs do
not establish a causal speedup or production timing regression.

Observer work was visible rather than negligible. Per-role workload medians
of sampler wall time divided by trial wall time ranged from approximately
3.6% to 12.5%. That ratio is the observer's own measured work, not a calibrated
slowdown estimate, and was not subtracted. The additional release instrumentation
was not measured with a separate profile-off control. No instrumentation-cost
or small timing-effect qualification is claimed.

### Temporary storage and native artifacts

Disk columns are medians in MiB, **baseline / candidate**. Native object bytes
are exact and equal for both revisions and all three repetitions.

| Workload | Optimization | Sampled logical peak | Sampled allocated peak | Native object bytes |
| --- | --- | ---: | ---: | ---: |
| `large-body-1000` | O0 | 0.694 / 0.694 | 0.695 / 0.695 | 22,944 |
| `large-body-1000` | O2 | 0.702 / 0.709 | 0.707 / 0.715 | 7,160 |
| `wide-3000` | O0 | 3.791 / 3.793 | 3.793 / 3.797 | 391,416 |
| `wide-3000` | O2 | 3.645 / 3.558 | 3.652 / 3.562 | 91,512 |
| `dense-1000` | O0 | 4.959 / 5.018 | 4.961 / 5.020 | 749,840 |
| `dense-1000` | O2 | 5.365 / 5.366 | 5.367 / 5.371 | 160,800 |
| `deep-3000` | O0 | 3.394 / 3.394 | 3.398 / 3.398 | 338,696 |
| `deep-3000` | O2 | 3.215 / 3.215 | 3.219 / 3.219 | 82,720 |
| `large-body-10000` | O0 | 7.329 / 7.329 | 7.336 / 7.336 | 184,944 |
| `large-body-10000` | O2 | 7.238 / 7.238 | 7.246 / 7.246 | 43,336 |

The candidate did not add an IR reload or a second serialized IR artifact.
The exact compiler artifact-count vectors matched within every pair, including
serialized IR, optional optimized bitcode and native object sizes. Sampled
directory peaks differ slightly in some groups. Such differences are compatible
with short-lived output overlap falling between scans; the capture does not
isolate their cause or establish a change in the total bytes produced. Both raw
observations and observed increases remain retained.

This establishes bounded compiler ownership and output-equivalence evidence on
the stated host. Native executable equivalence, guest behavior, native resource
effects and calibrated instrumentation overhead remain unqualified here.

## 7. Remaining obligations and interpretation

BUILD.1a establishes a release boundary for callers that own their frontend and
LLVM resources. Borrowed API callers may keep their resources alive intentionally.
Recovery/analysis memory still overlaps LLVM construction while generation is
in progress; release-before-backend does not bound that peak. Readiness records,
profile observations, private IR/bitcode/object files, external backend memory
and final linker memory remain separate costs.

BUILD.1b still owns independently retained semantic summaries and verified
local reconstruction. BUILD.A1 still owns analysis-convergence attribution.
Neither is implemented or measured by this refactor. Native O0/O2 execution,
relevant macOS sanitizer/regression checks and a same-host native resource
comparison must remain explicit when unavailable. Numerical memory savings,
bounded end-to-end memory and commercial-application scalability require their
own evidence.

### Memory and Resource Safety

The audited owner chains are descriptor to snapshot, snapshot to COFF/parser
views, analyzed image to recovered/analysis borrows, LLVM context to module,
detached publication identity to later checks, and private staging to final
publication. Release events are recorded after destruction; module ownership
is declared after context ownership so failure unwinding also destroys the
module first. Public borrowed APIs retain caller ownership. Staging stays
owned across backend failures. Applicable ownership controls and sanitizer
execution must be reported with their actual host/scope; portable or compiler
only instrumentation does not qualify translated guest runtime behavior.
