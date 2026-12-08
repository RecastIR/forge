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

The opt-in profile keeps the original `forge.compilation-profile.v1` record
unchanged. A separate `forge.compilation-lifetimes.v1` record reports
`analyzed_image`, `llvm_module` and `llvm_context` release observations only
after the corresponding destruction. Each contains a timestamp, current parent
RSS when available and cumulative parent high-water RSS. The original profile
remains the final JSON record. A historical replay of an immutable historical
producer is not broadened to accept a new stream contract.

The [bounded experiment replay](compilation-backend-lifetimes/replay.py)
recognizes the new record explicitly. It checks analysis release before
serialization, module release after completed serialization, context release
after module release, and all three before the first external optimizer or
codegen interval. These observations complement structural ownership tests;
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
It lives beside this investigation and is outside ordinary CTest and CI.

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

Follow [the supported build instructions](../building.md) for each exact
revision. A standalone portable core build may use `FORGE_BUILD_CLI=OFF` and
build `compilation_scalability_driver` explicitly. Keep baseline and candidate
builds separate and select matching Release configuration, compiler and LLVM.
Use disposable directories beneath `build/tmp`; do not copy an old CMake cache.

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

## 6. Remaining obligations and interpretation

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
