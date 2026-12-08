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

The ADD observation sequence also requires **LAHF support in 64-bit mode**.
Architecturally this is the `LAHF_SAHF_64` capability at
`CPUID.80000001H:ECX[0]`, with that extended leaf available, rather than an
unconditional consequence of selecting x86-64 mode. See the Intel SDM's
CPUID extended-feature table and LAHF entry. The bounded producer executes LAHF
but does not capture CPUID or implement guest feature advertisement. A completed
reference run observes effective execution on that reference; it does not
establish the reference's advertised feature contract or general x64
portability. An unavailable instruction fails execution instead of becoming a
successful comparison. CPU.1 owns the broader feature-profile question.

### Admission versus execution

The initial source audit finds these exact selectors in the existing admitted
subset: byte ADD register-pair, SETO/LAHF/MOVZX, 64-bit MOV plus AH/AX/EAX writes,
SHR32rCL with known incoming flags, CMP/JB/LEA64r, and stack-relative MOV64mr,
MOV16mr and MOV64rm. Their supporting selector/proof paths and existing tests
are recorded in [the support inventory](support-inventory.md). This establishes
an **admission expectation**, not execution evidence for these new bytes.

The following links the concrete probes to stable category IDs in the
[machine-readable inventory](support-inventory.json). It is an association for
review, not a promotion of any enclosing category's qualification status.

| Probe | Principal inventory category IDs | Specific obligation |
| --- | --- | --- |
| `cpuq_add8` | `alu-pair` | Byte ADD result and six projected defined flags |
| `cpuq_alias8`, `cpuq_alias16`, `cpuq_alias32` | `mov-pair` | AH/AX preservation and EAX zero extension in RAX |
| `cpuq_shift32` | `shift-cl` | Masked dword SHR result and the four declared flag projections |
| `cpuq_sequence` | `alu-pair`, `mov-pair`, `effective-address`, `conditional-branch` | CMP carry preserved through MOV/LEA and consumed by JB |
| `cpuq_memory` | `mov-store-register`, `mov-load` | Local-slot readback after overlapping stores; `alu-immediate` adjusts/restores the stack |

Projection and setup helpers additionally use `set-condition`,
`load-status-flags`, `movzx-register`, `shift-immediate` and the listed MOV/ALU
categories; every probe uses `return`. Their use supplies evidence for each
complete sequence's declared result, not independent coverage of every helper
form, flag or preservation effect. The exact helper instructions remain in
[the original assembly](pilot.s) and each receipt's encoded bodies.

The Darwin capture must inspect and analyze each exact executable export, require
one structurally liftable function record, successfully lift with `--signature i64(i64,i64)`, and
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

On Darwin, LLVM **23.1.5** assembles the probes once, then links a no-import
Windows executable for Forge/Unicorn and a sibling no-entry DLL for the native
Windows reference. Both contain the seven exports. Before any lift, the driver
records both full-image hashes and both RVA/extent maps and requires all seven
function bodies to be byte-identical. Forge analyzes and lifts the EXE bodies;
existing `opt` verification/optimization,
`llc` and the host linker produce separate baseline and O2 programs. This is
LLVM IR optimization qualification; the independent host harness is built with
`-O2` in both variants and is not what defines their distinction. The driver
binds the Forge hash to the existing native Dev producer receipt and its source
revision, records tool hashes, generated IR/object/executable hashes and each stage's
time. It does not retarget guest x64 instructions into an x64 Forge backend.

The paired-container rule is specific to these probes: their bodies use only
registers, local stack addresses and one relative branch within a function.
They do not consume image-relative data, external addresses or relocations whose
meaning could differ between the containers. Both callers supply the declared
Win64 argument/stack contract. Future cases involving image addresses would need
an explicit memory/relocation relation; equal instruction bytes alone would not
establish equal execution context.
The EXE serves as a function-lifting container with a linker entry symbol. The
experiment invokes the selected exports through the harness; whole-application
startup and executable-admission qualification remain outside this claim.

Unicorn uses the same EXE bytes as Forge, one new VM per input, a bounded stack, known
initial GPR sentinels, RCX/RDX inputs and RFLAGS=2. Every run must reach the
sentinel return address with RSP restored and consume at most 100 instructions.
Only the declared scalar projection is compared; the extra RIP/RSP checks prove
completion of that sequence. Missing Unicorn is an explicit unavailable result,
never an emulator pass.

The Windows mode loads the sibling DLL in a short-lived Python worker per
probe. It checks the exact Darwin receipt, source identities, the separately
recorded DLL hash and every byte slice against the Forge-tested EXE bodies,
invokes the x64 exports through `ctypes`, and observes the same
pair streams. The worker writes explicit LF bytes, and subprocess streams are captured as
bytes without universal-newline conversion. The worker has a 45-second deadline;
any crash, timeout, missing output, incorrect exit or stderr fails the capture. This supplies native Windows
x64 CPU observations but does not test exceptions or Windows services.

The current research driver stops at the first failed required target stage.
Windows capture also requires a completed Darwin receipt. If Forge analysis,
lowering, baseline or O2 execution fails early, the retained DLL and command
records remain available, but the automatic Windows mode rejects that receipt
before reference execution. The first producer also collected byte identities
during the lift loop, leaving an incomplete inventory on early failure; the
corrected producer records all seven bodies in both containers before lifting.
This is a pilot orchestration limitation, not evidence that the reference failed
or that the unrun reference agreed with Forge. Independently replay the retained
bytes for diagnosis, preserving a separate observation record. A bounded
follow-up should permit an independent Windows reference observation after a
target failure using the already collected input/byte provenance. That further
orchestration extension is not implemented here.

## Attempt record

The first hosted attempt used a DLL as the Forge input. At producer
`e8113be1976e1c7d8cfe1f3f7441ebb516381307`, assembly, linking, inspection and
analysis succeeded, but the first actual lift returned
`LIFT_ERROR: 0x1000: DLL lifting is unsupported`. This is the existing container
admission restriction in `compiler/src/lift/recovery.cpp`, not an arithmetic
mismatch or a newly established production defect. A structured `liftable` record
alone did not establish final CLI admission.

The [Darwin failure receipt](evidence/darwin-dll-rejected.json) retains the exact
failure and 5.542-second attempt. It has **zero** Forge baseline, Forge O2 or
Unicorn observations. The [Windows failure receipt](evidence/windows-prerequisite-rejected.json)
retains the subsequent 2.078-second prerequisite rejection, with **zero** Windows
observations. Neither attempt ran its ten semantic-comparator controls. Both
came from [workflow run 47941290391](https://github.com/RecastIR/forge/actions/runs/47941290391).
The [ledger](captures.json) binds their raw bytes and archive provenance.
The ordinary Windows integer-reference steps after the research capture were
skipped in that job. The initial `regression-gate` failed; its remaining Sanitize
allocation was cancelled when the corrected producer superseded the run. The
ordinary macOS native and differential stages had passed before the research
failure. This initial run is not presented as a passing overall regression gate.

The corrected producer links an admitted executable container for Forge and a
sibling DLL for Windows from the same original object, checks every function's
byte equality, and records their separate image identities. `pilot.s`, the input
vectors and expected formulas are unchanged. Production DLL admission remains
unchanged. The completed captures below establish the corrected target and
reference execution; the container correction alone is not that evidence.

### Completed comparison

The selected comparison uses the [Darwin receipt](evidence/darwin-exe.json),
[Windows receipt](evidence/windows-dll.json) and repeated
[Linux receipt](evidence/linux-exe-producer.json), all produced at
`9e6d5b325b09b059ccfb9f59c25bf6e1d9699107`. The two hosted captures are from
[run 47945791168, attempt 1](https://github.com/RecastIR/forge/actions/runs/47945791168).
All seven functions passed actual Forge lifting admission. Each configuration
executed the same 464 input vectors and matched every declared scalar result:

| Configuration | Functions | Scalar observations | Outcome |
| --- | ---: | ---: | --- |
| Forge baseline LLVM IR → ARM64 | 7 | 464 | Passed |
| Forge `verify,default<O2>,verify` → ARM64 | 7 | 464 | Passed |
| Unicorn 2.1.4 x64 reference | 7 | 464 | Passed |
| Native Windows x64 reference | 7 | 464 | Passed |
| Supplementary native Linux x64 reference | 7 | 464 | Passed |

This is **2,320 scalar observations across five configurations**, derived from
464 vectors, not 2,320 distinct architectural cases. All ten control types were
rejected in each of the three selected capture receipts. The original v1
backend-specific controls used only the first available backend in each capture;
they did not independently corrupt Forge O2 and Unicorn. The separate
[CPU.3a.1 validation](#cpu3a1-supplemental-validation) closes that validation gap
without changing the recorded control results. The
earlier Linux success is retained as historical evidence and is not counted
again; both failed hosted attempts contribute zero observations.

All seven function bodies are byte-identical across the linked EXE, sibling DLL
and Linux object. The EXE SHA-256 is
`179ce5696ab4a4f58993b26ffd738b90a7040df596df4ebe90118549756dbef7`;
the DLL SHA-256 is
`27a09733331b279b4abf97c1099b5705a78a2e8275ffabd093fe26336be4ac1a`.
The DLL is also identical to the initial rejected attempt's DLL. Windows binds
the exact successful Darwin receipt, not just a similarly named image.

| Environment | Recorded identity and scope |
| --- | --- |
| Target | macOS 26.7.2 / build 25G332, ARM64 VM, runner image `macos26` version `20261130.0538.1`, three logical CPUs and 7 GiB memory; Xcode 26.6 / 17F113, SDK 26.5 / 25F70; Apple clang 21.0.0 (`clang-2100.1.1.101`), CMake 4.5.1, Python 3.12.10, LLVM 23.1.5; Dev producer |
| Emulator | Unicorn Python package 2.1.4, core version tuple `[2, 1, 33621247]`, default x86-64 CPU model with no override; per-input fresh VM |
| Windows | Windows Server 2022, build `10.0.20348`, AMD64 Family 25 Model 1 Stepping 1, Python 3.12.10; native DLL workers |
| Supplementary Linux | Linux 6.18.64 x86_64, AMD EPYC 9V74 / family 25 model 17 stepping 1 / microcode `0x1000065`; GCC 14.2.0 (Debian 14.2.0-19), GNU binutils 2.44, Python 3.12.16 |

These are bounded result/flag/readback observations. In the retained
`cpuq_memory.o2.ll`, the public `forge_lifted` wrapper has `memory(none)` and
computes the readback with masks, a shift and an OR. Thus its O2 result checks the
observable scalar value after the guest stack operations; it does not establish
native store occurrence, a write-set or fault preservation. The artifact hash
is in the Darwin receipt and the file is reproducible from the recorded commands.
No full instruction category is promoted to qualified by this result.

All 16 jobs in the corrected hosted run completed successfully, including
`macos-dev`, `macos-sanitize`, `macos-presets`, `quality-linux`, ordinary Windows
reference stages and `regression-gate`. The pilot itself used the Dev producer;
the ordinary Sanitize result does not claim separate sanitizer instrumentation
of the research probe. Temporary capture steps are removed from the final
workflow; the inactive [step recipe](hosted-capture-steps.yml) preserves replay
instructions without changing the established gate.

## CPU.3a.1 supplemental validation

The [v2 reader](validate_evidence.py) strengthens evidence validation without
repeating the experiment. The six original receipts, capture ledger, original
producer script and assembly, catalog/expected results, source inventory and
support inventory remain byte-for-byte unchanged. The two initial hosted
failures remain failures with zero semantic observations. The selected cohort
still contains seven functions, five semantic categories, 464 vectors, five
execution configurations and **2,320 scalar observations with zero mismatches**.
All 49 whole-category qualification statuses remain unknown.

The versioned [supplemental validation report](supplemental-validation-v2.json)
records its own validator revision and source digests, the unchanged ledger and
receipt digests, historical verification, execution/applicability checks and
new control results. It never replaces a receipt's `negative_controls` field.
The report separates these responsibilities:

| Responsibility | What is checked |
| --- | --- |
| Integrity | Receipt, catalog, source, reference and producer identity records agree with their recorded digests |
| Historical provenance | Recorded Git objects supply the actual producer and comparison dependencies; Dev producer revision/run/attempt agree with the capture ledger |
| Applicability | The original pilot's mandatory reference, native platform, toolchain, container and optimization requirements hold independently of self-reported identity digests |
| Semantic qualification | The original case/definedness policy checks every required scalar observation; execution evidence must also be complete and consistent |
| Current qualification | Current production-source identity is reported separately; historical success or unchanged source identities do not claim new instruction certification |

### Execution and artifact binding

The [execution validator](execution_evidence.py) connects each native probe to
exactly one successful command, its exact input stream, matching exit/stdout/
stderr, completion timing, generated artifact identities and successful
preceding stages. Missing, duplicate, failed, incomplete, out-of-order or
contradictory records are rejected even if a semantic observation looks correct.
PE inspection/analysis output must identify the same input containers, export
RVAs and function extents used by lifting. Generated COFF assembly is checked
against the actual producer's assembly source and original prefix. Linux symbol extents, retained
instruction bodies, text identity and per-probe bridge identities must agree.

Forge baseline IR, O2 IR, their native objects and executables, and their
respective executions remain distinct configuration identities. The recorded
`verify,default<O2>,verify` stage must consume baseline IR and produce the O2
input used by code generation. Substituting baseline execution for O2 is
rejected. Equal baseline/O2 content hashes are legitimate when the separate
paths, stages and configuration provenance remain consistent.

Windows workers retain their native DLL-loading contract. Their input streams,
probe arguments and outputs are checked, and the ledger binds the loaded image
identity to the exact completed Darwin receipt and its sibling DLL build.
There is no invented Windows compilation stage. Unicorn retains its in-process
contract: exact case identity, 100-instruction limit, per-input return/stack
completion declaration and complete observation counts. It has no invented
subprocess or native build record. An unavailable Unicorn reference is reported
as unavailable and cannot enter the five-configuration selected cohort.

### Reference and toolchain applicability

The [applicability validator](applicability.py) freezes this pilot's required
LLVM 23.1.5 release/archive, Unicorn 2.1.4 package/core/default-model policy,
actual Dev producer/source revision, Darwin ARM64 target, Windows x64 reference
and supplementary Linux x64 reference. It checks repeated identity/version
records, native compiler target, deployment compatibility and the EXE/DLL
profile. Recomputing an identity digest cannot make an incompatible profile
applicable. Linux's supplementary GNU toolchain has no invented LLVM obligation.

OS build, processor model, microcode and other descriptive metadata are not
required to equal one historical machine's values. Repeated descriptions within
one receipt must agree; required architecture/version/configuration constraints
remain mandatory. These requirements describe the recorded pilot, not whatever
toolchain a future checkout selects.

### Historical contracts and control accounting

The reader stages source bytes from each completed receipt's actual producer
revision and runs its original validator and ten controls in a separate Python
process with those original dependencies. Source integrity is checked before
that process runs. Today's helper modules and comparison policy are not
substituted into historical validation. Missing revisions, dependencies or an
unavailable historical validation process are incomplete evidence, never a
successful check. This is validation of retained data; no native instruction
probe is re-executed.

The [supplemental controls](supplemental_controls.py) independently corrupt every
available backend's arithmetic, defined flags, register preservation, memory
readback, probe presence, completion and case association. Native controls also
remove/duplicate/fail commands, alter actual inputs, contradict outputs, remove
artifacts/build stages and substitute baseline/O2 execution. Unicorn controls
remove or invalidate completion evidence and its instruction limit. Applicability
controls deliberately recompute digests after incompatible version/platform/
backend/model substitutions. Each mutation must fail for its intended invariant;
an unrelated earlier rejection is reported separately and fails validation.

| Supplemental accounting | Selected three captures | All four completed captures |
| --- | ---: | ---: |
| Unique control types | 34 | 34 |
| Backend-specific control executions | 87 | 106 |
| Capture-level control executions | 20 | 25 |
| Mutations rejected for the intended reason | 107 | 131 |
| Unexpectedly accepted mutations / unexpected rejection reasons | 0 / 0 | 0 / 0 |
| Unavailable controls | 0 | 0 |
| Non-applicable controls | 3 | 3 |
| New instruction-semantic observations | 0 | 0 |

The three non-applicable controls concern a locally generated executable and
local build stages on Windows; Windows loads the separately bound Darwin DLL.
Its missing DLL identity is tested separately. The earlier Linux capture adds
24 supplemental executions outside the selected cohort, without adding its
464 historical observations to that cohort. Original v1 results remain ten
recorded controls per completed receipt, 30 for the selected captures and 40
across all completed captures; the two failures ran none.

### Retained evidence limitations

Generated binary payloads are identified but not permanently versioned. The v2
reader checks their recorded identities and stage relationships, not an
independent rehash of unavailable payloads or execution attestation. The original
`verify-and-O2` record reports successful checked-subprocess completion under a
30-second deadline but contains no optimizer stdout/stderr. Unicorn's completion
assertion covers every input, but individual RIP/RSP readings are not retained.
Those limits are explicit in the supplemental report; no missing fact is filled
in by a successful scalar result.

CPU.3c still owns independent reference execution after a failed target stage.
This correction does not change that orchestration, observation projections,
instruction admission, production semantics or CI regression requirements.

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

Copy that capture's sibling `pilot.dll` and `receipt.json` together to Windows x64 and
use the same committed producer sources. From PowerShell:

```powershell
python -B docs/research/guest-instruction-qualification/pilot.py capture `
  --mode windows-reference --image cpu3a-darwin/pilot.dll `
  --input-receipt cpu3a-darwin/receipt.json --expected-revision (git rev-parse HEAD) `
  --output cpu3a-windows
```

Use the verifier from the receipt's **recorded producer revision** to reopen
historical evidence; that commit and its ancestors must exist locally. Historical
source checks read the recorded Git objects, not today's production files:

```sh
python3 -B docs/research/guest-instruction-qualification/pilot.py verify path/to/receipt.json
```

This verifier deliberately implements one fixed v1 pilot contract: it compares
the stored catalog, baseline and source-scope declarations with the executing
verifier's definitions. It is not a generic verifier for future changed pilot
contracts. Preserve and execute the recorded verifier when those definitions
change; do not reinterpret an old receipt under a new case catalog.

Add `--require-current-sources` for a separate current-source applicability check.
A changed production tree does not invalidate historical integrity. A missing
recorded commit or shallow ancestry is incomplete evidence (exit 2), not a pass
or a contradiction. Use a full-history checkout for hosted captures.

The main report and retained capture ledger state which of these environments
actually ran. A recipe alone is not a successful experiment.

### Retained evidence and history

The [capture ledger](captures.json) names each retained receipt, its exact digest,
outcome and producer revision. Hosted entries additionally identify the workflow
run, attempt, job, artifact and archive digest. The hosted producer's actual PR
merge checkout is retained in this research branch's ancestry; it is distinct
from both the PR head that triggered the run and the audited main revision.
The corrected merge includes the concurrent MEM.2a.3 update described in the
[applicability addendum](main-update-applicability.md); the initial failures retain
their earlier source bindings. Raw Windows JSON receipts retain their CRLF bytes.
The local data attributes disable newline conversion and recognize CRLF while
retaining ordinary trailing-space, blank-EOF and space-before-tab checks.
Fetch the research history if a recorded commit is absent locally:

```sh
git fetch origin refs/pull/65/head:refs/remotes/origin/cpu3a-evidence
python3 -B docs/research/guest-instruction-qualification/validate_evidence.py
python3 -B docs/research/guest-instruction-qualification/inventory.py
python3 -B docs/research/guest-instruction-qualification/validate_sources.py
```

The evidence reader checks exact receipt bytes and source identities, reruns the
ten historical controls using their original producers and separately executes
the supplemental controls, keeps every backend outcome separate,
validates the selected three-capture cohort and derives its observation total,
and cross-binds Windows to the exact Darwin receipt, sibling DLL and identical
Forge input bodies. It also reports
whether the Linux and PE function bytes are identical. A failed capture retains
its diagnosis and partial observations without promoting them to a completed
qualification. Workflow metadata is recorded provenance, not a cryptographic
attestation of execution. The original receipts and raw streams remain the
authority for the bounded observations.

Generated objects, DLLs and executables are identified in the receipts and can
be regenerated with the recorded tools and commands. Their hosted archives have
finite retention; they are not described as permanently retained binaries.
Historical receipt integrity and current production-source applicability are
reported separately. Neither establishes applicability to an unrecorded host,
toolchain, feature profile or observation claim.

## Failure detection, evidence and costs

Each original completed capture was validated before publication, then ten
mutations had to fail: arithmetic result, defined flag, untouched parent register
bits, memory readback, declared flag mask, a missing probe, a skipped probe,
stale case digest, stale reference identity and stale producer identity. The
control named `incorrect-definedness-mask` changes the declaration and is
rejected against the fixed case policy. It is a **policy-integrity check**;
it does not exercise mask application. Scalar outputs are compared exactly,
so this comparator has no facility to mask a mismatching defined result bit.
These controls validate the bounded projection mechanism. A future full-state
comparator that applies definedness masks still needs an actual mask-application
negative control; this experiment supplies no result for that unimplemented
mechanism. Their original backend-specific controls selected the first available
backend; the supplemental v2 controls independently exercise all five selected
configurations and enforce the execution/artifact relationships above.

The receipt retains input vectors, expected and actual exact streams, original
body bytes, source commit and file digests, compiler/runtime/cmake/tests/CLI/build
Git object identities, reference/tool identities, execution outcomes, commands,
limits and timings. It distinguishes target baseline/O2 and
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

### Measured capture costs

The following are elapsed times from the selected receipts, rounded to
milliseconds. Native execution rows sum the seven recorded subprocess command
times, including process startup and stream capture; Unicorn sums its seven
in-process probe timers. They are not instruction latency measurements.

| Stage | Observed duration |
| --- | ---: |
| Darwin: assemble object and link both PE containers | 0.149 s |
| Darwin: seven Forge lifts | 0.193 s |
| Darwin: IR verification and O2 | 0.238 s |
| Darwin: shared host harness compilation | 1.526 s |
| Darwin: baseline code generation + linking | 0.567 s |
| Darwin: O2 code generation + linking | 0.506 s |
| Darwin: baseline native execution, 464 vectors | 0.028 s |
| Darwin: O2 native execution, 464 vectors | 0.029 s |
| Darwin: Unicorn reference, 464 vectors | 0.114 s |
| Darwin: complete capture | 8.804 s |
| Windows: seven native workers, 464 vectors | 0.656 s |
| Windows: complete capture | 4.875 s |
| Linux: native execution, 464 vectors | 0.014 s |
| Linux: complete supplementary capture | 1.213 s |

The three complete captures sum to 14.891 seconds on separate hosts. This is
not an end-to-end CI wall time: it excludes runner queues, provisioning, the
ordinary Forge build and cross-job artifact transfer. Darwin's total includes
tool/SDK discovery, hashing, comparison and controls in addition to the listed
phases; the SDK query alone took 2.166 seconds. These single measurements have no
variance estimate. They support trying small batches inside existing producers,
not a throughput projection for all admitted forms or a new CI budget.

| Retained material | Bytes and retention |
| --- | --- |
| Three selected raw receipts | 286,937 bytes, versioned with exact streams and hashes |
| All six raw receipts, including earlier success and failures | 469,980 bytes, versioned |
| Selected Darwin generated artifacts before receipt | 616,459 bytes in 48 files; all downloaded content hashes verified against the receipt |
| Selected Darwin capture including receipt | 757,589 uncompressed bytes; hosted ZIP 102,538 bytes |
| Selected Windows archive | One 70,756-byte receipt; hosted ZIP 7,096 bytes; DLL reused from Darwin |
| Selected Linux generated artifacts before receipt | 123,924 bytes; identities and replay commands retained |

Hosted archives had seven-day retention at capture. Their ZIP digests and sizes
were verified against GitHub artifact metadata before extracting the receipts.
Versioned receipts retain results and reproducible artifact identities after
archive expiration; the binary archives are not a permanent storage guarantee.

## Repository verification

Local checks were repeated at corrected merge revision
`9e6d5b325b09b059ccfb9f59c25bf6e1d9699107` while the final report/evidence files
were being assembled. Production source files were clean. The final PR records
hosted checks separately at its exact head; historical capture success is not a
substitute for that gate.

| Check | Actual result |
| --- | --- |
| `python3 -B docs/research/test_evidence_revisions.py` | 21 passed, zero skipped, after fetching the recorded PR #46/#48 histories |
| `python3 -B tests/differential/test_manifests.py` | 6 passed |
| `python3 -B tests/differential/test_coverage.py` | 38 passed, including expected rejection controls |
| `python3 -B tests/differential/test_differential.py` | 50 passed; one case-insensitive-filesystem test skipped on the local case-sensitive volume |
| `inventory.py` | 39 source identities and 49 bounded categories verified; all whole-category qualification remains unknown |
| `validate_sources.py` | 107 revision/path identities, source-link bounds, relative artifacts and all 12 proposed decision IDs verified |
| Optional pinned upstream cache validation | All 7 cached LLVM/Unicorn files match their recorded content identities; four primary-document metadata records checked |
| `validate_evidence.py` | Retained outcomes, exact receipts, source bindings and completed-capture controls checked; failed attempts remain failed |
| Local `make format-check` | Unavailable: `cmake` is not installed in this Linux workspace |
| Local `make lint` | Unavailable: the lint preset and required LLVM toolchain are not provisioned |
| `git diff --check` | Passed; a deliberate ordinary trailing-space mutation in a Windows receipt was still rejected with its CRLF-aware data attributes |

### CPU.3a.1 verification

The correction adds [27 focused validator tests](test_validate_evidence.py),
with hermetic retained-structure/mutation checks and a separately identified
history-dependent group. All 27 passed with the recorded history available;
the history group explicitly reports a skip when it cannot run, while the
validator itself reports incomplete evidence and exits unsuccessfully. The
original evidence revision tests also passed all 21 cases without skips.
Manifest, coverage and differential-infrastructure tests retained their original
results: 6, 38 and 50 passed, respectively, with one additional differential
case skipped because the local filesystem is case-sensitive.

```sh
python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py
python3 -B docs/research/guest-instruction-qualification/validate_evidence.py
python3 -B docs/research/test_evidence_revisions.py
python3 -B docs/research/guest-instruction-qualification/inventory.py
python3 -B docs/research/guest-instruction-qualification/validate_sources.py
git diff --check
```

`validate_evidence.py` prints a fresh versioned report without changing the
receipts or the retained supplemental report. Its validator revision/source
digests identify the code actually checked; an uncommitted validator tree is
explicitly labelled. The retained supplemental report was generated after the
validator implementation was committed, and then committed separately with its
unchanged inputs. Local `make format-check` remains unavailable because CMake
is absent; `make lint` remains unavailable because its preset/toolchain is not
provisioned. Hosted quality, native and regression checks are recorded on the
final PR head, separately from both original native experiments and supplemental
offline validation. No CI regression requirement was changed.

The full-history evidence tests additionally need their historical research
objects, which need not be reachable from a squash-merged main checkout:

```sh
git fetch origin refs/pull/46/head:refs/remotes/origin/rtp2a refs/pull/48/head:refs/remotes/origin/prefixed-nop
```

Upstream cache validation is optional and offline. With the exact source files
retrieved for this investigation available locally, use:

```sh
python3 -B docs/research/guest-instruction-qualification/validate_sources.py \
  --llvm-cache path/to/llvm-document-cache \
  --unicorn-cache path/to/unicorn-source-responses.json
```

The validator checks supplied bytes; it does not fetch dependencies or claim a
new upstream download. Missing caches are not replaced with a different version.

[intel-sdm]: https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html
