# CPU.3a bounded qualification pilot

This is an original, opt-in research experiment. It neither adds production
instruction support nor changes the `differential` CTest, fixture catalog,
coverage baseline, or `regression-gate`.

## Claims and case selection

There are **five semantic categories, seven functions and 464 input vectors**.
The functions have the existing `i64(i64,i64)` Windows-x64 guest entry contract.
`RCX` and `RDX` hold the inputs, the caller supplies the protected return and
stack, and no uninitialized input is consumed. Each function returns one exact
64-bit observation. Every expected bit is checked, including zero/fixed bits;
there is no bitmask applied to an observed return value.

| Category | Original function | Vectors | Required observation | Deliberate limitation |
| --- | --- | ---: | --- | --- |
| Arithmetic and flags | `cpuq_add8` | 64 | ADD byte result, OF, and LAHF's SF/ZF/AF/PF/CF plus fixed bits | Other GPRs and later flags are not a full-state snapshot |
| Partial register aliases | `cpuq_alias8`, `cpuq_alias16`, `cpuq_alias32` | 192 | Entire RAX after an AH, AX or EAX write, including preserved bits and EAX zero extension | No other aliases or byte origins claimed |
| Shift count boundaries | `cpuq_shift32` | 80 | SHR dword result and CF/PF/ZF/SF at raw counts 0, 1, 2, 31, 32, 33, 63, 64, 65 and 255 | AF/OF are not read or claimed, including inputs where they would be defined |
| Flag-dependent sequence | `cpuq_sequence` | 64 | CMP's unsigned branch choice through MOV and LEA; selected 64-bit result | Other condition codes and all other flags remain outside this claim |
| Memory readback | `cpuq_memory` | 64 | All eight bytes of a local slot after a two-byte overlapping store, projected through RAX | No complete memory write-set, untouched-region, fault or partial-commit claim |

The common input set is 0, 1, 0x7f, 0x80, 0xff, 0x80000000,
0x8000000000000000 and 0xffffffffffffffff. Cases use its Cartesian product;
shift cases instead use the explicit counts above. No randomized generator or
implicit seed is involved. These are boundary samples, not exhaustive input
coverage. Memory is a local stack slot initialized by the function before read.
Its offset avoids the return slot and its stack allocation is restored before
RET. No guest pointer is passed to a native host API.

### Admission versus execution

The initial source audit finds these exact selectors in the existing admitted
subset: byte ADD register-pair, SETO/LAHF/MOVZX, 64-bit MOV plus AH/AX/EAX writes,
SHR32rCL with known incoming flags, CMP/JB/LEA64r, and stack-relative MOV64mr,
MOV16mr and MOV64rm. Their supporting selector/proof paths and existing tests
are recorded in [the support inventory](support-inventory.md). This establishes
an **admission expectation**, not execution evidence for these new bytes.

The Darwin capture must inspect and analyze each exact PE export, require one
liftable function record, successfully lift with `--signature i64(i64,i64)`, and
run both emitted variants. A failed analysis, lift, compile or invocation is
retained as a failure; the driver never widens admission to make the pilot pass.
A Linux-only run establishes neither Forge admission nor translated behavior.

## Observation and definedness policy

`architectural_flags_observed` is a reviewable description of which flags the
probe deliberately projects; it is not an executable comparison mask.
ADD uses `0x8d5` (CF/PF/AF/ZF/SF/OF), SHR uses `0xc5`
(CF/PF/ZF/SF), and the branch sequence uses `0x1` (CF). Alias and memory
probes make no flag claim. LAHF's fixed bit 1 and clear bits 3/5 are preserved in
the expected return. The probe first initializes flags with CMP when a masked
zero shift must preserve them. For nonzero dword SHR the effective count is
1..31, so CF is not the undefined narrow-operand out-of-range case.

These rules follow the x86-64 ADD, MOV, SHR, CMP, LEA, SETcc, LAHF and Jcc
instruction definitions in the [Intel architecture manuals][intel-sdm]. The
[independent formulas](pilot.py) compute modulo arithmetic, carry, nibble carry,
sign, zero, parity and signed overflow using Python integers, rather than
reusing Forge's lowering. The alias formulas preserve the parent bits or zero
extend a dword as appropriate. The memory formula replaces precisely bits
16..31 of the original eight-byte slot.

The SHR projection intentionally excludes AF/OF even when an individual input
would define them. That is an explicit incomplete observation class, not a
claim that those flags are undefined for all counts. A broader SHR certification
would need the missing observations and Forge's flag-availability restrictions
resolved. No disagreement is normalized away. There are no floating-point,
SIMD, implementation-defined, nondeterministic or undefined-input cases here.

## Reused mechanisms and bounded additions

The driver reuses:

- `tests/support/native_harness.cpp` for exact hexadecimal pair input and return
  output, on both Linux x64 and Darwin ARM64.
- `tests/integration/native_inputs.py::verified_variants` for separate baseline
  and `verify,default<O2>,verify` IR variants.
- `tests/integration/pe_layout.py::Layout` to locate exact linked PE bytes.
- `tests/differential/comparison.py::Observation` and `differences` for exact exit
  code/stdout/stderr comparison.
- `tests/differential/manifests.py::unique_keys` for duplicate-key rejection.
- `docs/research/evidence_revisions.py::History` and `sha256` for source identity.

The current fixture manifest is an executable/source/expected-stream contract;
it cannot express an optional research capture spanning a supplementary Linux
CPU reference, a separately loaded Windows DLL, Unicorn and seven target leaf
exports, with per-probe byte identities and declared flag projections. Therefore
`forge.cpu3a-pilot.v1` is a **local research receipt**, following the existing
research capture convention. It is not a replacement manifest, public
qualification format, generic architectural-state schema or production API.
The catalog is derived deterministically from the driver, so there is no second
hand-maintained expected-value file.

On Linux, GNU assembler emits the same original function bodies into ELF.
A small bridge moves System V arguments into RCX/RDX and provides Windows shadow
space before calling the leaf. The shared pair harness observes the scalar
return. This is supplementary native-x64 ISA evidence; it says nothing about
Windows loader, ABI transitions, Windows faults or Darwin code generation.
The receipt retains exact body bytes so cross-platform byte identity can be
checked rather than assumed.

On Darwin, LLVM **23.1.5** emits one no-import Windows DLL with the seven exports.
Forge analyzes and lifts those bytes; existing `opt` verification/optimization,
`llc` and the host linker produce separate baseline and O2 programs. This is
LLVM IR optimization qualification; the independent host harness is built with
`-O2` in both variants and is not what defines their distinction. The driver
binds the Forge hash to the existing native Dev producer receipt and its source
revision, records tool hashes, generated IR/object/executable hashes and each stage's
time. It does not retarget guest x64 instructions into an x64 Forge backend.

Unicorn uses the same PE bytes, one new VM per input, a bounded stack, known
initial GPR sentinels, RCX/RDX inputs and RFLAGS=2. Every run must reach the
sentinel return address with RSP restored and consume at most 100 instructions.
Only the declared scalar projection is compared; the extra RIP/RSP checks prove
completion of that sequence. Missing Unicorn is an explicit unavailable result,
never an emulator pass.

The Windows mode loads **the exact Forge-tested DLL** in a short-lived Python
worker per probe. It checks the input receipt, source identities, DLL hash and
all byte slices, invokes the x64 exports through `ctypes`, and observes the same
pair streams. The worker writes explicit LF bytes, and subprocess streams are captured as bytes
without universal-newline conversion. The worker has a 45-second deadline; any crash, timeout, missing
output, incorrect exit or stderr fails the capture. This supplies native Windows
x64 CPU observations but does not test exceptions or Windows services.

## Reproduction

Capture into a **new** directory. Commit the producer files before retained
qualification; `--allow-dirty` is only for local development and labels the
receipt accordingly. For a PR merge checkout, use its actual `git rev-parse
HEAD`/`GITHUB_SHA`, not the audited baseline.

```sh
python3 -B docs/research/guest-instruction-qualification/pilot.py capture \
  --mode linux-reference --expected-revision "$(git rev-parse HEAD)" \
  --output build/tmp/cpu3a-linux
```

After the ordinary macOS Dev build and `tools/host_evidence.py` capture (the
existing `native-test` action provides `build/dev/producer.json`), with the pinned
LLVM tools:

```sh
python3 -B docs/research/guest-instruction-qualification/pilot.py capture \
  --mode darwin --forge build/dev/forge --llvm-bin "$LLVM_BIN" \
  --expected-revision "$(git rev-parse HEAD)" --output build/tmp/cpu3a-darwin
```

Copy that capture's `pilot.dll` and `receipt.json` together to Windows x64 and
use the same committed producer sources. From PowerShell:

```powershell
python -B docs/research/guest-instruction-qualification/pilot.py capture `
  --mode windows-reference --image cpu3a-darwin/pilot.dll `
  --input-receipt cpu3a-darwin/receipt.json --expected-revision $env:GITHUB_SHA `
  --output cpu3a-windows
```

Reopen any retained receipt against its recorded commit, independent of current
working files (the recorded commit must exist locally):

```sh
python3 -B docs/research/guest-instruction-qualification/pilot.py verify path/to/receipt.json
```

Add `--require-current-sources` for a separate current-source applicability check.
A changed current tree does not invalidate historical integrity. A missing recorded
commit or shallow ancestry is incomplete evidence (exit 2), not a pass or a
contradiction. Use a full-history checkout for hosted captures.

The main report and retained capture ledger state which of these environments
actually ran. A recipe alone is not a successful experiment.

## Failure detection, evidence and costs

Each completed capture is validated before publication, then ten independent
mutations must fail: arithmetic result, defined flag, untouched parent register
bits, memory readback, declared flag mask, a missing probe, a skipped probe,
stale case digest, stale reference identity and stale producer identity. The
flag-mask control changes the declaration and is rejected against the fixed
case policy; because scalar outputs are compared exactly, the comparator has
no facility to mask a mismatching defined result bit. These controls validate
this bounded projection mechanism, not a future arbitrary state-mask engine.

The receipt retains input vectors, expected and actual exact streams, original
body bytes, source commit and file digests, compiler/runtime/cmake/tests/CLI/build Git object
identities, reference/tool identities, execution
outcomes, commands, limits and timings. It distinguishes target baseline/O2 and
reference producers. Generated artifacts are either retained with the capture
or identified by content hashes and complete reproduction commands. Raw case
streams are inside the receipt even when executable artifacts are omitted from
versioned evidence.

The measured dimensions are per-command assembly/link/lift/O2/codegen/run times,
per-probe observations, total capture duration and artifact bytes. These are
small-pilot observations, not compilation scalability estimates. BUILD owns
larger compilation measurement. A failure is reproduced first with its recorded
input pair and bytes; remove inputs or instructions only while preserving the
same admission prerequisites and mismatching observation. No automated sequence
reducer is implemented.

[intel-sdm]: https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html
