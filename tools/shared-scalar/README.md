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
recorded experiment. Each external process is bounded by `--timeout-seconds`
(default 60, maximum 60); the capture has a five-minute subprocess budget.
A timeout kills the process group, waits for the direct child, retains stdout and
stderr, and fails the capture. The fixtures themselves use finite trials and
bounded polling. A polling timeout reports an unobserved result, not a proof that
the memory model or scheduler is incorrect.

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

`evidence.json` records the schema, revision, dirty state, capture time, host,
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
its disassembly, and the complete 200-case JSONL record stream per configuration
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
| Denied authority controls | Four widths, six denied operations each | 4 |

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
actual process timeout. Hashes detect accidental alteration; they are not a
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
