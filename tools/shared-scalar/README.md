# Shared-scalar memory evidence

This is isolated CONC.2a research orchestration, using Go's standard library and
the existing `internal/research.FileSHA256` helper. It does not link to the Forge
runtime or enable concurrent guest execution. The [research report](../../docs/research/shared-scalar-memory/README.md)
owns architectural conclusions and admission restrictions.

## Capture and reproduce

Use the repository's Go toolchain and the provisioned LLVM **23.1.5** directory.
No command downloads dependencies or substitutes another compiler. From `tools/`:

```sh
go test ./shared-scalar
go vet ./shared-scalar
go run ./shared-scalar capture --root .. \
  --llvm-bin /path/to/llvm/bin \
  --out ../build/tmp/shared-scalar --iterations 2000
go run ./shared-scalar validate --root .. \
  --evidence ../build/tmp/shared-scalar
```

The output directory must be new. Retain a failed capture; use a new directory
for the next attempt. `--iterations` accepts 1–100000; changing it changes the
recorded experiment. For atomicity it is the minimum number of qualifying
reader observations; full 1,024-load batches can exceed it. Each external process
is bounded by `--timeout-seconds`
(default 60, maximum 60); the capture has a five-minute subprocess budget.
A timeout kills the process group, waits for the direct child, retains stdout and
stderr, and fails the capture. The fixtures themselves use finite trials and
bounded polling. A polling timeout reports an unobserved result, not a proof that
the memory model or scheduler is incorrect. Atomicity separately records its
two-second case deadline, finite work-budget exhaustion and construction failure
as incomplete coverage. It makes one attempt and retains every reader batch;
there is no retry that discards an earlier failure.

On native macOS ARM64, add `--require-native` to capture or validation. It fails
for Linux evidence even when every supplemental test passes. Linux x86-64 and
ARM64 capture is permitted to check the harness and inspect cross-target objects;
neither counts as native macOS evidence. Unsupported hosts fail explicitly.

For a retained bundle, extract it into a directory and pass that directory as
`--evidence`. The validator resolves artifact paths against the extracted root;
the original absolute command paths remain provenance, so neither those paths
nor the original tool binaries need to exist. The current checkout must contain
the identical experiment sources. A changed observer or producer invalidates
old evidence rather than silently reclassifying it. The recorded repository
revision can precede the final commit: exact source snapshots and hashes bind
dirty research changes that were present during capture.

## What is captured

`evidence.json` uses **`forge.shared-scalar.v2`** and records the revision, dirty
state, capture time, host,
Go identity, iterations, subprocess bound, source snapshots, tools, exact command
arguments and working directories, exit states, and complete artifact hashes.
Each command's raw streams live in `logs/`. Both fixtures and the producer/checker
source are copied under `sources/` and those snapshot fixtures are compiled.

The experiment covers **O0 and O2**, each with native-host and
`arm64-apple-macosx11.0.0` targets. The ARM64 triple matches production lowering.
The O2 IR pipeline is `default<O2>` with `-verify-each`; O0 runs the verifier.
`llc` uses the matching optimization level and explicit target. Both
`optimization.ll` and `atomic-access.ll` retain optimized IR, native objects and
object disassembly. Plain/volatile diagnostic IR is only compiled and inspected;
the native threaded fixture never executes racy plain accesses.

The pinned Clang compiler builds `native.cpp` and `helpers.cpp` as C++20 at each
level, retaining compiler-generated IR as well as objects. The native binary,
its disassembly, and the complete **250-case** JSONL record stream per configuration
are retained. The C++ preprocessor inventory records compiler and standard
library version macros. This characterizes the helper extension under pinned
Clang; it is not evidence for an arbitrary C++ compiler.

The native link driver is pinned Clang on Linux and the actual `xcrun clang++`
on macOS. The driver-selected linker is identified, hashed, versioned, explicitly
selected with `--ld-path`, and checked against the retained `-###` expansion.
macOS also records the SDK path/version and `sw_vers`. Compiler, optimizer, code
generator and disassembler banners must match exactly the selected LLVM release;
Apple's native linker and driver retain their own identities.

## What validation accepts

Validation reports **evidence `ACCEPTED`**, native observation status **`COMPLETE`**
or **`BLOCKED`**, and architectural status **`CONDITIONAL`**. It never prints
`QUALIFIED`. A bounded experiment cannot prove that an allowed race outcome is
impossible, and the validator cannot accept the architecture on a maintainer's
behalf.

Acceptance requires the complete command/configuration matrix, successful exit
states, exact command arguments, all captured artifacts, unchanged input sources,
compatible LLVM identities, host/target consistency, ARM64 Mach-O cross objects,
and a native executable whose ELF or Mach-O header agrees with the executing
host. The actual emitted C++ helper IR must contain aligned volatile atomic loads
and stores of every width and each admitted ordering. This is a lowering sanity
check; review of the compiler's contract and full IR remains separate.

Each native configuration requires these records:

| Family | Required combinations | Records |
| --- | --- | ---: |
| Sequential and concurrent scalar observations | Four widths × three orderings × four checked/optimized path pairs × two families | 96 |
| Publication and polling | Four widths × acquire/release or SC × four path pairs × two families | 64 |
| MP, SB and LB litmus | 64 bits × three orderings × four path pairs × three families | 36 |
| Authority/admission controls | Load and store × four supported widths × permission, extent, identity, ordering and null address | 40 |
| Misalignment controls | Load and store × 16/32/64 bits | 6 |
| Unsupported-width controls | Load and store × widths 0, 1, 24 and 128 | 8 |

Each JSONL record uses **`forge.shared-scalar.observation.v2`**. V1 captures and
observations are explicitly incompatible; their successful status strings do
not satisfy the revised coverage obligation. The original v1 Linux bundle and
readable copies remain preserved in the [evidence ledger](../../docs/research/shared-scalar-memory/evidence/README.md)
as superseded evidence.

### Atomicity coverage records

An atomicity record's `observations` and A/B/invalid outcomes account for **all**
reader loads, including unqualified batches. Its required `coverage` object
records worker entry and active-phase participation, completed writer and reader
operations, raw batches, derived qualifying counts and failure flags.
The writer operation total includes the first setup burst; qualifying reader
batches start after its publication and must demonstrate additional progress.

Each raw batch contains `writer_before`, `writer_after`, `a`, `b` and `invalid`.
The writer publishes one monotonically increasing epoch after a burst of 32
complementary pairs (64 scalar stores). Pair order alternates between B/A and
A/B for each 64-burst group, with a scheduler yield at each group boundary.
The reader brackets 1,024 scalar loads with epoch snapshots and yields after
256, 512 and 768 loads. These coarse scheduling opportunities introduce no
peer acknowledgement or per-access synchronization. The validator derives a
qualifying batch from an epoch increase of
at least two, checks monotone snapshots against final writer progress, checks
every batch's load count, and reconstructs all outcome/coverage totals. The
[research report](../../docs/research/shared-scalar-memory/README.md#conc2a1-active-observation-contract)
explains why two advances establish an intervening write burst without claiming
simultaneous native instructions or serializing each tested scalar operation.

Acceptance requires both workers and the active phase, positive completed writer
work, at least the requested number of qualifying loads, both A and B in those
qualifying loads, and no invalid value in any batch. Qualifying aggregate
counters must equal the totals independently derived from raw batches. The
maximum is 1,000,000 writer bursts and 4,096 reader batches. Deadline, work-budget
or construction failure rejects the evidence even when the producer claims
`passed`; an invalid observation rejects it even if coverage is otherwise
complete. The fixture emits `incomplete` for coverage deficiencies and `failed`
for forbidden observations or failed accesses. Completed records are flushed
so an external process timeout retains preceding evidence.

### Individually identifiable admission records

The case ID is `authority-{load|store}-{reason}`, with the requested `width` as
part of its matrix key. Each record contains one attempted rejection and an
`admission` object: `accepted` must be false; `output_unchanged` and
`storage_unchanged` must be true. Each attempted operation is checked immediately
against its saved sentinel/storage, so a later operation cannot mask damage.
An unexpected accepted access or changed state fails independently of the
`rejected` counter. One-byte values have no misalignment case because every
address meets their natural alignment. Unsupported widths represent zero,
sub-byte, unsupported intermediate and above-profile widths.

These controls use safe byte-address construction and compare storage after the
helper returns. They do not perform a misaligned typed dereference or treat byte
storage as a live admitted scalar. Null and unsupported accesses must return
before any scalar operation. The source-bound shim, rather than production MEM
authority, is the subject of these tests.

The validator independently checks outcome counters, their exact inventory and
sum, expected trial counts, and permitted/forbidden LLVM outcomes. A forged
zero `forbidden` counter cannot conceal a forbidden raw outcome. MP `10` is
forbidden with acquire/release or SC; SB `00` is forbidden with SC; LB `11` is
forbidden with acquire/release or SC. Relaxed outcomes remain observations,
including those that would not satisfy the x64 guest profile. Guest-ordering
acceptance is deliberately not inferred from these scalar results.

Missing, duplicate, null, unknown, malformed, stale, incomplete, failed or timed-out
receipts fail validation. Tests include changed source/artifact snapshots,
missing configurations, weakened flags, missing zero counters, duplicate JSON
keys, null counters, incompatible tool versions, invalid outcome totals,
forbidden observations hidden by a success counter, weakened helper IR and an
actual process timeout. V2 adds missing participant/phase fields, zero qualifying
observations, single-pattern batches, inconsistent progress/operation/outcome
counts, hidden invalid observations in unqualified batches, explicit incomplete
flags behind success, omitted admission cases and incompatible historical
schemas. Hashes detect accidental alteration; they are not a
cryptographic attestation that an untrusted publisher executed a command.

## Ownership and limits

Capture owns its new directory and child process groups. Fixtures own their live
scalar storage, borrow it from joined host threads and release it after joins.
No source snapshot, binary or native pointer becomes production guest state.
The memory-model analysis, native scheduling observations, C++ helper ABI,
guest-specific ordering and access authority remain distinct obligations.
The experiment does not implement production memory revocation, arbitrary byte
storage object lifetime, mixed-width overlap, locked guest instructions or
general concurrent guest execution.
