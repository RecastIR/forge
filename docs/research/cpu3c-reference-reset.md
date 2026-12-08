# CPU.3c ordinary reference reset and comparison parity

## Baseline and scope

The implementation baseline is
`20b0d8d984ec8a35e253c034d59194d252bf93bb`, which contains merged CPU.3b
and CPU.3b.1. This audit concerns the existing function-level
[`differential` CTest](../../tests/integration/test_native.py), rather than the
separate whole-executable differential producer. The original CPU.3a pilot,
its per-input fresh-engine implementation, and its historical receipts remain
unchanged.

The reset helper is private test infrastructure. It does not expose a writable
guest context, modify the runtime's execution-state ownership, or enlarge the
compiler's admitted subset. Its small returned observation record copies RAX,
RBX, R10, RFLAGS, final RIP/RSP and a fixed 16-byte stack-local window after a
validated return. The ordinary comparator continues to consume only RAX.
Reset controls use the additional fields to distinguish residual-state effects.
Those controls are not instruction qualification observations.

## What the audit established

The old ordinary runner creates one Unicorn engine for an image and executes
all vectors against it. It explicitly resets four registers before each input
and checks return identity. The original CPU.3a pilot already creates one
engine per input and initializes all integer GPRs and EFLAGS. The distinction
matters: CPU.3c does not attribute the ordinary runner's state retention to the
historical research pilot.

| State | Ordinary runner at the baseline | CPU.3c ordinary runner |
| --- | --- | --- |
| General registers | RAX, RCX, RDX and RSP written before every input; remaining registers retain engine state | RAX/RBX/RCX/RDX/RDI/RSI/RBP/R8–R15 explicitly initialized to `deadbeefdeadbeef`; RCX/RDX then receive inputs; RSP receives the declared stack address |
| Aliases | Parent state outside the four written registers can survive | Parent GPR initialization establishes every integer alias; original AL/AH/AX controls check untouched parent bits |
| RIP | `emu_start` selects entry; final RIP must equal the sentinel | Entry written explicitly, then supplied to `emu_start`; exact sentinel required |
| Stack | One 4 KiB mapping, entry RSP `0x8007f8`, 8 mod 16; sentinel written once | New RW mapping and explicit zero fill for each input; same entry geometry and a freshly written sentinel |
| Arithmetic flags | No explicit initialization between inputs | EFLAGS `2` by default; isolation controls may select defined arithmetic flag and DF patterns |
| Direction flag | Can retain a previous invocation's value | Explicitly clear at ordinary entry; independently varied and observed by reset controls |
| Code memory | Containing section mapped with Unicorn's default permissions; written once | Same containing-section bytes and preferred image address, fresh RX mapping per input |
| Modified memory | Stack/local contents survive between vectors | Each input owns its memory; no modified bytes carry into another input |
| Hooks | None | None; the reserved completion page is unmapped. Unicorn stops at the exact sentinel before fetching it; another arrival in the page faults and is classified as a completion failure |
| Limits | 100 instructions; final RIP/RSP checked | Same 100-instruction ordinary budget plus a one-second Unicorn deadline; budget, timeout, emulator error and wrong return boundary are failures |
| Internal engine state | Engine and translation cache reused | Fresh engine owns context, translated blocks and completion state for one input |

New original controls reproduce retained RBX, incoming arithmetic flags, DF and
stack locals when they deliberately apply the baseline four-register reset to
a reused engine. No existing admitted fixture is claimed to miscompare at the
baseline. The demonstrated limitation is that the reset policy cannot provide
isolation for these bounded consumers. No production instruction defect was
discovered or repaired by this work.

The profile remains integer, section-local function execution with the existing
two-argument call boundary. It does not qualify SIMD/x87, external dependencies,
arbitrary PE loading, relocations, self-modifying code, cross-image state or
general architectural snapshots. RX code makes the existing absence of writable
code support explicit. Initialization of an incoming flag in the reference does
not make that flag available under Forge's function-entry proof model.

## Decision and alternatives

**Select a fresh engine per input.** The measured setup cost is small for this
bounded workload, and lifetime separation covers memory, register, hook,
completion and engine-internal state without maintaining a reset inventory.
There is no retained production reference emulator to prove equivalent across
failure histories.

| Alternative | Evaluation and decision |
| --- | --- |
| Fresh engine per input | Passes all isolation and completion controls; selected |
| Fresh engine per case batch | Amortizes setup but does not isolate inputs inside the batch; the original four-register reset fails 95 of 96 observations in the measured control |
| Context restoration plus stack restoration | Matches the fresh reference for the measured control; context alone does not restore memory. Not selected and not represented as qualified for arbitrary case/failure histories |
| Explicit GPR/flags/stack reset | Matches the fresh reference for the same measured control; requires an exhaustive mutable-state inventory as the profile evolves. Not selected |

The comparison implementations for the rejected alternatives exist only in the
measurement/control test. They are not additional reference runners or execution
backends. The ordinary runner delegates its former `original_results` function
to the isolated helper and otherwise retains its fixture inventory and CTest
identity.

## Original controls and actual results

[`test_unicorn_reference.py`](../../tests/integration/test_unicorn_reference.py)
contains 16 tests using original instruction bytes. All 16 passed in **0.067 s**
on Linux x86_64 with Python 3.12.16 and the repository-pinned Unicorn 2.1.4
package/core `(2, 1, 33621247)`. The CPU model remains Unicorn 2.1.4's x86-64
default, without an override.

The tests establish explicit initialization of every integer GPR; partial
register parent bits; different incoming arithmetic/DF patterns; modified stack
restoration; identical observations for repeated, reversed and deterministically
permuted inputs; execution after an instruction-budget failure or invalid
instruction; rejection of a return to `sentinel+1`, an extra stack-pop return,
an infinite loop and an attempted code write. The order controls compare the
selected helper against a separately constructed fresh-engine baseline, while
focused cases also assert independently derived exact values.

The lifetime control disables cyclic garbage collection and checks eight
successive successful executions using weak references. Every emulator is
released before its copied observation reaches the caller. This specifically
guards against retaining the engine through a Python callback cycle.

Negative reset controls apply the historical four-register reset to original
state-dependent snippets, keeping bytes and input values fixed. The comparator
detects the second invocation's retained state. These controls demonstrate
test-infrastructure sensitivity; they do not count as additional successful
instruction-semantic evidence.

Run with the provisioned Python environment:

```sh
python3 -B tests/integration/test_unicorn_reference.py
python3 -B tests/integration/test_unicorn_reference.py \
  --measure-output path/to/new-reset-measurements.json
```

The script returns 77 when the optional package is absent, and fails if an
installed package differs from 2.1.4. The native gate requires the registered
`unicorn_reference_reset` CTest to execute, just as it requires `differential`.
Thus a local optional skip cannot supply successful hosted acceptance.

## Baseline/O2 parity

At the implementation baseline, `native` already compares both baseline and
O2 IR with arithmetic expectations, while `differential` compares only O2 with
Unicorn. CPU.3c makes the existing differential loop run both generated native
configurations against the same original guest bytes, vectors and isolated
reference observations. The reference executes before translation and logs its
completion independently. Each native variant emits its own successful
comparison record only after exact output and observation-count checks.

The baseline IR is verified with `opt -passes=verify`. O2 is constructed with
`opt -S -passes=default<O2>`. Both native variants now explicitly select
`llc -O=2 -filetype=obj`, retaining the previous default machine-code
optimization level while removing ambiguity from the executed command.
**Baseline IR is not unoptimized machine code.** The existing harness linker
and native invocation remain unchanged. The selected build's concrete LLVM and
linker paths/versions continue to be owned by existing native CI provenance.

The local Linux environment has no selected Forge/LLVM/macOS toolchain, so
native baseline/O2 execution was **not run locally**. Its result must come from
the existing Dev and Sanitize native jobs. This report does not substitute the
reset-control result for native comparisons or CPU.3b.1's outstanding hosted
named-claim acceptance. Historical CPU.3a measurements and producer contracts
have not been rewritten.

## Incremental costs

The [initial measurement record](cpu3c-reference-reset-measurements.json)
contains the exact original specimen, all 96 input pairs, three samples per
strategy, source-file SHA256 identities, baseline revision, host, Python and
Unicorn versions. This retained rerun was captured at published producer
`a50fdd0cd27a535d0ed8086f389e288dcdb3dda8`; all 15 reset controls passed in
0.297 seconds before measurement. This record describes the initial implementation
with a temporary completion hook and remains unchanged. Each row below is a median
of three serial runs on the same local host. Times are seconds per 96-input batch.
Setup includes creating and
mapping engines; reset includes input/register/memory writes; observation is the
fixed copied record. Medians of components need not sum to the median total.

| Strategy | Setup | Reset | Execution | Observation | Total | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh per input, independent control | 0.052579 | 0.001844 | 0.023633 | 0.003860 | 0.081972 | 0 |
| Batch with old four-register reset | 0.000609 | 0.000844 | 0.017460 | 0.001804 | 0.023641 | 95 |
| Context plus stack reset | 0.000549 | 0.000947 | 0.014531 | 0.001621 | 0.018466 | 0 |
| Explicit GPR, flags and stack reset | 0.000626 | 0.003692 | 0.012486 | 0.001345 | 0.022699 | 0 |

Creating 96 empty engines took a median **0.000503 s**, excluding mapping,
initialization and destruction. The then-current selected helper, including input
validation, its temporary completion hook, observation copies and comparison,
took **0.102166 s** per 96-input batch. Its final exact comparison took
**0.000044 s**. The retained JSON occupies **9,347 bytes**. These costs include
the one-second execution-deadline mechanism and the unchanged 100-instruction
budget; they do not imply a throughput estimate for the ISA or larger programs.

The [follow-up measurement record](cpu3c-reference-reset-followup-measurements.json)
captures the current hook-free implementation at published producer
`0e090d51f4f337fb4c48fb757d76d7e89a2225ac` on the same Linux/Python/Unicorn
configuration. All **16 controls passed in 0.110 s** immediately before capture.
Both measured source-file hashes match that committed revision. The procedure,
96 input pairs and three samples per strategy are unchanged; these are separate
measurements, not a controlled estimate of the hook's individual cost.

| Strategy | Setup | Reset | Execution | Observation | Total | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh per input, independent control | 0.046914 | 0.001206 | 0.017871 | 0.002083 | 0.068378 | 0 |
| Batch with old four-register reset | 0.000611 | 0.000657 | 0.014282 | 0.001927 | 0.018536 | 95 |
| Context plus stack reset | 0.000871 | 0.000983 | 0.016237 | 0.002204 | 0.020641 | 0 |
| Explicit GPR, flags and stack reset | 0.000598 | 0.004262 | 0.014889 | 0.001987 | 0.022265 | 0 |

The current selected helper, including input validation, unmapped completion
guard, observation copies and comparison, took a median **0.060607 s** per
96-input batch. The final comparison took **0.000037 s**; creating 96 empty
engines took **0.000590 s**. The follow-up JSON occupies **9,339 bytes**. A
separate diagnostic 9,520-input ADD repetition with cyclic collection disabled
completed in **6.327 s** and retained zero engines. These local results do not
establish the cause or resolution of the hosted timeout.

No target translation, baseline/O2 compilation or native execution cost was
measured in this local reset experiment. Those stages require the native
producer and must remain separately identified in the overall CPU.3c report.

## Ownership and review

Each invocation owns its Unicorn engine and mappings. The binding's engine
finalizer releases the native handle. The helper registers no callbacks.
Returned observations contain only integers and copied bytes, so no caller
borrows emulator storage. A failed invocation cannot change a later invocation's
state. These are Python/reference ownership checks, not native sanitizer
evidence.

During investigation of the hosted Dev and Sanitize `differential` timeouts,
inspection of pinned Unicorn 2.1.4 and a bounded local experiment established
that a deleted ctypes hook can keep its emulator alive until cyclic garbage
collection. Eight successful executions of the initial helper retained eight
engines with cyclic collection disabled; an explicit collection released them.
This was deferred resource destruction, not cross-input architectural reuse.

The completion hook was replaced with an unmapped reserved sentinel page.
An exact `RET` to `STOP` still terminates before instruction fetch; a return to
`STOP+1` faults and retains the completion-failure outcome. The exact final stack
position and instruction/time budgets remain enforced. All original controls
still pass, and the new lifetime control proves immediate destruction after
successful calls under the selected CPython binding. No private close API or
forced garbage collection is used. The deferred callback lifetime is a concrete
finding; it has not been established as the cause of the hosted timeouts.

The follow-up hosted run 410 completed the full 35-case, 9,520-input
`differential` test under both Dev (16.3858 seconds) and Sanitize (30.7319
seconds). Every fresh-reference, baseline and O2 comparison passed. The
separately retained reference-batch logs total 3.507432 seconds for Dev and
4.156568 seconds for Sanitize. Its 96-input reset measurement records
0.037963 seconds for the selected helper. Thus the timeout did not recur in
this run; this is not an isolated experiment proving a causal speedup.
Both required native suites still failed their unchanged BUILD summary test,
which remains visible in the [implementation report](cpu3c-implementation.md).

Local validation additionally checked Python 3.9 syntax for the changed Python
files and `git diff --check`. Production C++, runtime state and native resource
owners are unchanged. Final hosted validation and native qualification outcomes
belong to the main implementation report and PR, including any still-unavailable
required evidence.

