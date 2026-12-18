# A2.REC.5 · Admit load-only writable cells on a checked target

**This is the scope of the next assignment. Nothing in it is implemented.**

On 2026-12-18 the maintainer answered **yes** to the
[question this study raised](README.md#decision-required-from-the-maintainers)
and asked for the follow-up to be scoped. REC.5 adds one admission basis
to the [writable-cell contract](../../../program-architecture.md#writable-local-pointer-cells),
proves it on synthetic fixtures and measures it once on the Debug image.
It ends at the first new refusal.

## What was approved

> For a writable local pointer cell that passes steps 1 and 2 of its
> contract, and that no decoded instruction stores to or takes the address
> of, may recovery admit the relocated initial target without the step 3
> prefix proof, keeping the full-width live comparison before the frame
> changes and a control fault for any other value?

The answer was given in the working session, to a short form of this
question. It is not yet recorded on a pull request. REC.5 starts by
linking a durable record, as the
[INT.2 handoff](../../block-oriented-code-recovery.md#int2-build-handoff)
links its approval.

| Waived for this basis only | Kept |
| --- | --- |
| The step 3 preservation proof | Import precedence (step 1) and candidate validation (step 2) |
| Refusal of independent or unknown callers | Recovery rooted at the PE entry, the adjacent full-width load, RSP ineligible |
| Refusal at pre-entry TLS callbacks | The checked load and the 64-bit comparison before RSP or the return slot changes |
| The 256-position and 256-edge budgets | `FORGE_RT_FAULT_CONTROL` for any other value, fault order, protected returns |
| | Step 3, its budgets and the eight-replay limit for every cell that fails the new condition |

Scoping settled two points the question left open. Both narrow the
change, and both belong in the contract text the maintainer reviews.

1. **"Decoded" cannot mean "decoded so far".** A verdict that reads
   discovery state would depend on discovery order. The evidence below is
   a function of the image and the cell alone.
2. **Step 4 keeps one test.** The report said a yes would leave step 4
   nothing to revalidate. That was too strong. A late edge can still
   reach the call around its load, so the settled graph must show the
   same single producer. Losing it refuses the site as it does today.
   Callback origins and the repeated walk no longer apply.

## The rule

A **load-only cell** is a writable local pointer cell for which all of
the following hold. The verdict is computed once per cell, before any
site that uses it is staged, and is cached by value.

| | Condition | Reason |
| --- | --- | --- |
| L1 | Steps 1 and 2 pass unchanged. | The yes covers validated cells only. |
| L2 | Every executable section is immutable, and the evidence covers every byte of each. | The bytes examined must be the bytes that run. Bytes recovery has not visited are "unclaimed", not free of references. [Policy](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid) |
| L3 | Every place the code names the cell reads it. | See below. |
| L4 | No relocation of any type resolves to an address inside the cell's eight bytes. | A relocated pointer is an address taken in data or in an immediate. |

**L3 in full.** The code can name the cell in two ways that are visible
in its bytes: a RIP-relative operand, and a displacement or immediate
equal to the cell's RVA or preferred address. A reference is harmless
when a decoded instruction owns it, that instruction writes no memory and
does not produce the address. A load, a compare and an indirect call or
jump qualify. An LEA, a store, a read-modify-write or an exchange fails
the cell. So does a store that starts below the cell and can reach it,
and so does a matching byte pattern that no decoded instruction owns.

A raw search of the executable bytes meets L2 without a second decoder.
For each offset, read a signed 32-bit displacement and allow a trailing
immediate of 0, 1, 2 or 4 bytes. Compute targets in signed 64-bit
arithmetic. A false match refuses, which is safe. Another mechanism is
acceptable if it meets L2 and the report says why it was chosen.

**On a pass.** Admit the relocated initial target. Record the basis with
the call so that reports separate a proved cell from a checked one.
Emission does not change.

**On a failure.** The cell keeps step 3 exactly as it is. The diagnostic
names the condition, the form and the address of the reference.

**What a pass does not show.** A store through a pointer computed from
something else can still change the cell. The program then runs to that
call and takes a control fault before the frame changes. Windows would
have called the new target. This is the approved change in guest-visible
behaviour, and the contract sentence "This check cannot supply missing
recovery evidence" has to be rewritten to say so.

## What the committed evidence already shows

[Cell table](cells.tsv), regenerated by the [replay](replay.md).

| Fact | Debug `1c1e0` | Release `18170` |
| --- | --- | --- |
| RIP-relative operands inside the cell | 37 loads | 33 memory calls, 1 memory jump, 1 load |
| Stores with a known destination that overlap it | 0 | 0 |
| LEA of its address | 0 | 0 |
| Operands starting up to 63 bytes below it | 0 | 0 |
| Its RVA or preferred address as a literal in code | 0 | 0 |
| Recorded relocated values pointing into it | 0 | 0 |
| Relocated values the archive does not record | 42 | 41 |
| Code-section bytes the ledger does not decode | 40 | 40 |

The ledger decodes the one executable section contiguously from its
start. The last 40 bytes hold the constructor list. Two things stay
unknown until the compiler reads the private image: the unrecorded
relocated values, and those 40 bytes. Either can fail L3 or L4.

## Expected changes

| Where | What |
| --- | --- |
| [Contract](../../../program-architecture.md#writable-local-pointer-cells) | Add the basis, L1 to L4, the residual and the rewritten sentence. Add a [decision log](../../../program-architecture.md#decision-log) entry with the alternatives from this study. |
| Accepted policy | [Section 5.2](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid) rules out a "trap-based substitute for a missing destination". [REC-08](../../architecture-integration/int1b/capability-matrix.md#rec-08) excludes "computed function-pointer targets". Both need an amendment that cites the approval. The form of the amendment is the maintainer's choice. |
| [`local_call.cpp`](../../../../compiler/src/lift/local_call.cpp) | The image evidence beside `localPointerTarget`. The walk is untouched. |
| [`recovery.cpp`](../../../../compiler/src/lift/recovery.cpp) | `localFlow` consults the verdict before `proveCell`. The settled recheck keeps only the producer test for these sites. `changedOrigin` does not apply to them. |
| [Contract tests](../../../../tests/integration/test_local_call.py) and [IR checks](../../../../tests/unit/local_call.cpp) | See below. |
| [Testing guide](../../../testing.md) and a report under `a2-rec5/` | Decision, measurements, replay, Memory and Resource Safety. |

Not touched: emission, the runtime, the service catalogue, frame-store
analysis, every limit, and every other recogniser.

## Tests

1. **The evidence, at the lowest level.** One case per reference class
   and boundary: each store width at each overlapping offset, a wide
   store from below, a store ending exactly at the cell, read-modify-write
   and exchange forms, LEA of the cell, of an interior byte and of the
   byte after it, a relocated value at each of the eight bytes and at the
   ninth, the RVA and the preferred address as literals, a matching
   pattern outside every function, a writable executable section, and a
   displacement that wraps.
2. **Admission through recovery.** A load-only cell is admitted after an
   unknown guest callee, an uncatalogued import, a store through a
   computed pointer, more than 256 positions, an independent origin, a
   TLS callback and more than eight late edges. Each is checked at two
   image bases by the existing guard verification.
3. **Fallback.** A cell that fails any of L2 to L4 reaches step 3 and
   reports the same refusal text as today.
4. **Order.** A store to the cell in a function reached only through a
   late edge refuses from the first attempt. Reordering functions in the
   fixture gives identical reports.
5. **The fault side.** Today the guard is pinned in IR only: the
   comparison on the live register dominates the frame change. Add
   executed controls where an existing harness can run a translated
   fixture inside the allocation: another valid entry, a low-dword
   overwrite, high bits only and null. Each must fault with RSP and the
   return slot unchanged. If none can run, report them as not run.
6. **Differential.** One whole-executable case that calls through a
   function-pointer global after an opaque guest call. The Windows
   capture is [deferred](../a2-crt4/replay.md#opt-in-windows-comparison)
   on this stack. An unrun comparison is never recorded as passed.
7. **Qualification.** No instruction form is added or expanded: the load
   and the register call keep their semantics. So no `--require-qualified`
   selection and no baseline change is expected. The pull request states
   this so that review can disagree. Keep the CTest name
   `local_call_contract`, which the native test inventory lists.

**Existing expectations that change.** These five cases of
`test_interference` refuse today and are admitted after the change,
because the image never writes or names the cell:

| Before the load | Today's refusal |
| --- | --- |
| `movb $1, (%rdx)` | unknown store destination |
| `xchgq %rax, (%rdx)` | unknown write extent |
| `rep stosq` | unknown write extent |
| `syscall` | unknown write extent |
| `callq accessor` | unproved returning call effects |

The last is the shape of `3c88` and becomes the regression case. The
overlapping stores, the locked exchange on the cell and both LEA cases
keep their refusals. A store to the cell after the load stays admitted
through step 3.

The other 20 or so cases were not read line by line for this scope.
Expect every case that refuses in the walk on an otherwise unreferenced
cell to flip, including the frame-store, budget, callback and replay
cases. Classify each before changing any. **No walk assertion is
deleted.** Move each onto a fixture whose cell is referenced, for example
by an LEA in a function that is never called, and keep its expected
text. List every changed expectation and its reason in the pull request.

## Application checkpoint

Measure with the [pinned observer recipe](../a2-crt4/replay.md#private-entry-observations)
on both cleared images, baseline against candidate, ordinary and
instrumented. The walk runs as a diagnostic in the disposable
instrumented copy only and supplies nothing to discovery.

* **Pass.** The settled and partitioned Debug group reports the guest
  call at `3c88` with producer `3c81` and target `1aa50`, and the first
  refusal is not a writable-cell proof.
* **Record.** How many of the 37 Debug cell sites are staged and how many
  are published. The new first refusal, its site and its reason. What
  the diagnostic walk would have said. The Release result, which is
  expected to stop at `17901` unchanged. Time and peak memory of the scan.
* **Predicted before measuring.** The next refusal lies behind the
  guest's own `fprintf` at `1573`, where 31 call sites reach services
  outside the catalogue. This is an inference from the ledger.

## Stop conditions

Stop at the first of these and report it.

1. The scan finds a reference that fails `1c1e0`. The rule then does not
   apply to qrencode. Record the reference and do not widen the rule.
2. A fixture for a [named control](named-controls.tsv) fails.
3. The edge does not survive settle and partition on the first attempt.
4. The new first refusal is recorded. Do not pursue it.
5. Progress needs a service, an operand form, a limit change, a second
   admitted target or another policy answer.

## Delivery and boundaries

Branch from this branch's head and open one draft against it. The
contract change cites this study. Use `[skip ci]` while the stack's
allocation rules hold, and leave every pull request unmerged.

Follow [AGENTS.md](../../../../AGENTS.md). Report each check as passed,
failed or not run. The report's Memory and Resource Safety section covers
at least: bounds and overflow checks on every displacement and relocation
the scan reads, the lifetime of the cached verdict against staging and
replay, and that the cell stays guest-owned writable memory read through
checked access.

Carried forward unless the maintainer says otherwise: one ordinary slot,
serial checks, 30 seconds per observer, focused build units, no full
build, hosted run, qualification or provisioning. No guest run of
qrencode. TOOL and the Darwin campaign stay postponed.
[#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) stay frozen.
[#132](https://github.com/RecastIR/forge/pull/132) stays failed,
incomplete and **UNCONFIRMED**.
[#112](https://github.com/RecastIR/forge/pull/112) stays suspended. All
holds, quarantines and redistribution restrictions stand.

Under these limits the change stays a draft. Nothing in it may be
described as supported.

## Not in this assignment

* The three Release operand forms. All 36 uses of `18170` stay without a
  rule.
* The stack-reload rule and the two switch guard forms in Release `main`.
* Services, the stack probe at `c929`, and TLS callback execution.
* A dispatcher or a second admitted target.
* Retiring step 3. After this change no qrencode cell uses it. Whether to
  keep it is a later question that needs more than one program.

## Still with the maintainer

1. A durable record of the answer on
   [#153](https://github.com/RecastIR/forge/pull/153).
2. Clearance to read the two private images for the checkpoint. This
   study used none.
3. Whether REC.5 runs inside the focused allocation or a wider one.
4. How to amend the two accepted policy passages.
