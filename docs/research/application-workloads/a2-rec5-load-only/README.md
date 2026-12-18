# A2.REC.5 · Guarded initial targets for writable cells

**Experimental. Synthetic evidence only. The application checkpoint is
pending clearance, and nothing here is supported.**

[Scope](../a2-rec4-independent/rec5-scope.md) ·
[Contract](../../../program-architecture.md#guarded-initial-target) ·
[Report fields](../../../diagnostics.md#writable-cell-calls) ·
[Study that raised the question](../a2-rec4-independent/README.md)

Recovery can admit a writable local pointer cell on its relocated initial
target when a scan of the image finds nothing that names the cell. The
prefix proof is skipped for such a call. The checked load and the 64-bit
comparison before the frame changes are unchanged, and any other value
still raises `FORGE_RT_FAULT_CONTROL`. Every other cell keeps the prefix
proof exactly as it was.

The first version of this report called such a cell *load-only*. That
name claimed more than the scan shows, and review found two further gaps.
This revision corrects all three. The directory keeps its name because
[#156](https://github.com/RecastIR/forge/pull/156) already links it.

## Review findings

| Finding | Disposition |
| --- | --- |
| **F4.** The contract said nothing can change a load-only cell. The scan excludes only references that the image itself makes. A store through a computed alias can install another legal function pointer. Windows would call it. Forge raises a control fault. | **Corrected.** The basis is now a [guarded initial target](../../../program-architecture.md#guarded-initial-target). The contract lists what the scan excludes and what it does not, states the difference from Windows and marks the basis experimental. The decision log, three guides, the code comments and the refusal note follow. Recovery behaviour is unchanged. |
| **F5.** Forge's output could not tell a guarded call from a proved one. Only the contract executable printed a `load-only` row. | **Fixed.** Recovery carries a typed basis with the cell. Readiness carries caller, call, producer, cell, expected target and basis. Both renderers print them and say that the guard is static evidence. [Details](#what-reports-say) |
| **F6.** The scan's cost was unmeasured as the number of cells grows. | **Measured** on synthetic images. One scan per distinct cell per recovery, across replays. Time grows with cells × executable bytes. Memory does not grow. [Details](#what-the-scan-costs) |

F4 and F5 blocked production acceptance. Their correction does not grant
it. The basis stays experimental until the
[decisions below](#decisions-that-remain) are made.

Five other drafts share the A2.REC.5 or A2.REC.6 label or its inputs:
[#154](https://github.com/RecastIR/forge/pull/154),
[#155](https://github.com/RecastIR/forge/pull/155),
[#157](https://github.com/RecastIR/forge/pull/157),
[#158](https://github.com/RecastIR/forge/pull/158) and
[#159](https://github.com/RecastIR/forge/pull/159). The last three opened
while this revision was built. Their descriptions were read before it was
pushed. Nothing in them is used as evidence here, none is changed, and
this work starts nothing under A2.REC.6.

## State

| Item | State |
| --- | --- |
| Contract, decision log and guides | Corrected (F4) |
| Admission basis in text and JSON reports | Implemented (F5) |
| Scan cost on a synthetic matrix | Measured (F6) |
| Synthetic contract tests, plain and sanitized | Passed, 41 tests |
| Application checkpoint on the two qrencode images | **Pending.** Needs the maintainer's clearance. [Replay](#application-checkpoint) |
| Executed controls for the fault side | **Not run.** No focused harness executes a translated fixture. The guard is checked in IR only. |
| Attribution of an observed control fault to a site | **Not built.** Needs a runtime change. [Gap](#runtime-attribution) |
| Amendment of the two accepted policy passages | **Not made.** The form is the maintainer's choice. |
| Durable record of the approval on a pull request | **Not made.** The answer exists only in the working session, as the [scope on #153](../a2-rec4-independent/rec5-scope.md#what-was-approved) records. |
| Whole-executable differential case | **Not added, not run.** See [limitations](#limitations). |
| Full build, CTest, `make lint`, `make sanitize`, hosted checks, qualification | **Not run.** Outside the allocation. |

## The basis as built

[`findCellReference`](../../../../compiler/src/lift/local_call.cpp)
returns the first place where the image names a cell: a store to it, a
write that may reach it, its address in code or its address in relocated
data. Its inputs are the image and the cell. It never reads what recovery
has decoded.

1. Any conflicting fixups, or any fixup that is not DIR64, refuse every
   cell. Such a fixup has no single 64-bit value to inspect.
2. A DIR64 value that resolves into the cell's eight bytes refuses it.
3. A writable or discardable executable section refuses every cell.
4. Every executable section is searched over its whole virtual extent, at
   every byte offset. Bytes past the file-backed part read as zero.

At each offset the four bytes are judged twice. As a value, they refuse
the cell when they equal its RVA or its preferred address. As a signed
RIP-relative displacement followed by 0, 1, 2 or 4 immediate bytes, they
are of interest when the target lies in the cell or up to 63 bytes below
it. Every instruction that decodes with that field as its displacement is
then classified.

| Instruction | Result |
| --- | --- |
| LEA into the cell | address formation |
| Call or jump through memory | not a reference |
| Modeled integer store, compare and test excluded | store, if its exact extent overlaps the cell |
| Anything else that may store, has unmodeled effects or is an exchange | write of unknown extent |
| Everything else | a read, not a reference |

A field that names the cell and that no instruction owns refuses it as a
reference outside a decoded instruction.

**Finding nothing does not make the cell constant.** It stays private,
writable guest memory. The scan cannot see a store through a register or
stack slot that holds a computed address, a write made by a runtime
service that receives such a pointer, a bit-test whose register operand
selects a byte outside its own operand, an address kept in data without a
relocation, or a state save that starts more than 63 bytes below the cell.
After any of them the cell can hold another legal function pointer.
Windows would call it. Forge compares the live register with the one
admitted target and raises `FORGE_RT_FAULT_CONTROL`.

[`localFlow`](../../../../compiler/src/lift/recovery.cpp) asks for the
scan result once per cell, after steps 1 and 2 have passed, and keeps it
for every replay. A candidate on this basis returns from `proveLocalCall`
right after the single-producer test. It records no origins, so the
callback check has nothing to compare. A cell that the scan refuses goes
through the walk as before. When that walk refuses, the message ends with
the reference, for example
`; the image scan refused a guarded initial target: address formation at 0x1046`.

Emission, the runtime, the service catalogue, frame-store analysis, every
limit and every other recogniser are untouched. The walk in
`proveLocalCall` is unchanged. `call_inputs.h`, `call_inputs.cpp` and
`frame_store.cpp` are byte-identical to the #153 base, so the 256
positions, the 256 edges and the eight replays of an ordinary proof are
the same constants.

## What reports say

The admission basis travels with the call.

| Stage | Record |
| --- | --- |
| [Recovery](../../../../compiler/src/lift/recovery.h) | `GuestCallTarget::writableCell` holds the cell RVA and a [`CellAdmission`](../../../../compiler/src/lift/cell_admission.h): `PrefixProof` or `GuardedInitialTarget`. The evidence RVA is the producer. |
| [Readiness](../../../../compiler/src/lift/lift.h) | `ExecutableCall` and `ExecutableUnresolvedCall` gain an optional `ExecutableWritableCell` with producer, cell and basis. |
| [Renderers](../../../../cli/src/diagnostic.cpp) | JSON adds a `writable_cell` object to the row. Text adds one indented line under the call. |

```text
  0x1000 calls 0x1021 at 0x101a
    through writable cell 0x3008 loaded at 0x1013: guarded initial target, cell value not proved; static guard expects 0x1021, any other value raises FORGE_RT_FAULT_CONTROL where Windows would call it
```

```json
{"caller_rva": "0x1000", "instruction_rva": "0x101a", "target_rva": "0x1021",
 "writable_cell": {"admission": "guarded-initial-target", "cell_rva": "0x3008",
                   "cell_value_proved": false,
                   "guard": {"evidence": "static", "expected_target_rva": "0x1021",
                             "mismatch_fault": "FORGE_RT_FAULT_CONTROL"},
                   "producer_rva": "0x1013"}}
```

A proved cell prints `prefix-proof`, `cell_value_proved: true` and the
same guard. The [diagnostics guide](../../../diagnostics.md#writable-cell-calls)
defines every field.

* **Complete and partial readiness.** The basis is printed when recovery
  completes, when a later body or the target's own body fails, when
  startup admission refuses the image and when IR generation fails.
* **Admitted target without a body.** The site appears under
  `unresolved_calls` with the same object.
* **No basis without an admission.** A refused site has none. A site that
  an abandoned attempt staged has none: a late edge around the load, a
  callback origin found later and a late producer bypass all end with the
  site refused and no object.
* **Other records are unchanged.** Direct calls, imported services, an
  import-slot register call and bounded table calls keep exactly their old
  keys and lines.

[`renderers.py`](renderers.py) compares the starting revision with this
one on eight fixtures, each with a referenced and an unreferenced cell.
The starting revision prints no basis in any of the 16. This revision
prints one per admitted site. With the new object and line removed, the
two outputs are equal. The one normalization is the reworded refusal note.
[Table](renderers.tsv)

### Runtime attribution

The rows above are **static**. They say where a guard exists and what it
expects. They are never a fault that a run observed.

The emitted guard calls the shared check with `FORGE_RT_FAULT_CONTROL`
and nothing else. The recorded fault holds neither the call site nor the
live value. Only table calls record an origin. Every other control check
raises the same code. A run that stops there therefore cannot tell

* a legal replacement, which Windows would have called, from an invalid
  address, which would have faulted on Windows too, or
* this guard from another control check.

Closing the gap needs the guard to record the site and the live value,
and the process result to carry them. That changes emission and the
runtime ABI. Both were outside this assignment and are untouched. It is
reported as an [open need](#decisions-that-remain), not started.

## What the scan costs

**Method.** [`scan_cost.py`](scan_cost.py) adds five counters and one
timer to a disposable copy of the compiler sources and builds
[a driver](scan_cost.cpp) against it. The working tree is never
instrumented. Each synthetic image has one function with a fixed number
of calls through unreferenced cells, plus a second code section filled
with `mov rax, rcx; ret`. No byte of the filler is `00` or `ff`, so no
window comes near a cell and every scan reads every executable byte. A
*window* is one four-byte field judged at one byte offset. The driver
times the scan inside recovery, the whole recovery and, in `generate`
mode, recovery plus IR generation. Parsing the image is excluded. Each
case ran seven times in a fresh process.

One Apple M2 Max, macOS 26.7.3, LLVM 23.1.5, commit `fe041ab5`. `O0` is
the pinned focused build. `O2` is the same recipe with one flag changed
and is labelled wherever it appears. Neither is a product build.

**One scan per distinct cell per recovery.** The script requires it in
every case and fails otherwise. The counts are identical in both builds
and in every run. [Counts](scan-counts.tsv)

| Case | Calls | Cells | Attempts | Scans | Cache reuses |
| --- | ---: | ---: | ---: | ---: | ---: |
| One cell shared by 37 calls | 37 | 1 | 1 | 1 | 36 |
| One cell shared by 256 calls | 256 | 1 | 1 | 1 | 255 |
| 64 calls over 8 cells | 64 | 8 | 1 | 8 | 56 |
| The same, replayed for an observer | 64 | 8 | 2 | 8 | 120 |
| The same, replayed after a lost proof | 64 | 8 + 1 | 2 | 9 | 120 |
| 64 direct calls, no cell | 64 | 0 | 1 | 0 | 0 |

The lost-proof image adds one referenced cell. Its scan stops at the
first reference after 1,083 windows. The second attempt refuses that site
before it consults the cache.

**Cells, at 64 calls and 263,054 windows per scan.** Median of seven.

| Distinct cells | Windows | Scan `O0` (ms) | Recovery `O0` (ms) | Scan `O2` (ms) | Recovery `O2` (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 263,054 | 52.5 | 55.1 | 2.11 | 2.48 |
| 2 | 526,108 | 104.3 | 107.0 | 4.06 | 4.42 |
| 4 | 1,052,216 | 208.4 | 211.2 | 8.05 | 8.50 |
| 16 | 4,208,864 | 834.3 | 837.9 | 30.8 | 31.3 |
| 32 | 8,417,728 | 1,660.7 | 1,665.1 | 59.3 | 59.8 |
| 64 | 16,835,456 | 3,321.4 | 3,327.6 | 116.0 | 116.6 |

**Executable bytes, at 64 calls and 8 cells.** `IR` is recovery plus IR
generation.

| Code added | Windows | Scan `O0` (ms) | IR `O0` (ms) | Scan `O2` (ms) | IR `O2` (ms) | IR `O2` without a cell (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 KiB | 531,568 | 107.6 | 131.1 | 5.15 | 11.7 | 3.81 |
| 256 KiB | 2,104,432 | 429.0 | 435.2 | 15.8 | 21.8 | 3.87 |
| 1 MiB | 8,395,888 | 1,688.9 | 1,701.4 | 59.1 | 65.4 | 3.85 |
| 4 MiB | 33,561,712 | 6,900.9 | 6,676.4 | 231.1 | 239.1 | 3.93 |

The scan column is from `recover` mode and the IR column from `generate`
mode, so the two are separate runs. [All 52 rows](scan-observed.tsv)
give the median, minimum and maximum of each.

**Scaling.** Time is linear in distinct cells and linear in executable
bytes: about 200 ns per window at `O0` and 7 to 8 ns at `O2`. It does not
depend on how many calls share a cell. A replay costs nothing extra. In
these images the scan is nearly all of recovery: without a cell, recovery
takes 1.3 ms at `O0` and 0.25 ms at `O2` at every code size.

**Memory.** Peak resident size follows the image and not the scan. With
4 MiB of code it is 13.5 MiB with eight cells and 13.3 MiB with none, at
`O0`. The scan allocates nothing that grows with the image.

**Variability.** The medians are stable. Across the 28 rows that scan,
the rate stays between 197 and 220 ns per window at `O0` and between 6.9
and 11.6 ns at `O2`, where the highest values belong to the smallest
images. Single runs are not stable. In seven of those rows the slowest of
seven runs exceeds the median by more than 15 %, and by 61 % in the worst
(131 ms median, 211 ms maximum). No run is more than 6 % faster than its
median. The machine was not isolated. Read the medians and the minimum,
not the maximum.

**Build time.** Built back to back, the focused contract executable took
51.0 s at the starting revision and 48.5 s at this one, which also
compiles the renderer. A later rebuild took 36.1 s. The difference is
noise. The instrumented driver took 49.6 s at `O0` and 59.5 s at `O2`.

**Limits of the measurement.**

* The images are synthetic and the filler never comes near a cell. A real
  image has windows that do, and each of those decodes up to four
  instruction candidates. A refused cell stops at its first reference and
  costs less than a full scan.
* The longest runs repeat one instruction pattern, which favours the
  branch predictor and the cache.
* The timer and counters sit inside the measured code. The counters add
  one increment per window.
* One machine, seven runs, no product build and no application image.

**Is further work warranted?** Not for this experiment. The
[committed ledger](../a2-rec4-independent/cells.tsv) shows at most one
cell per qrencode image that can reach the scan, and the files are 578 KB
and 483 KB. Even if every byte were code, one scan would take about
0.12 s at `O0` and 4 ms at `O2` at the measured rates. That is a
prediction. It is untested until the
[checkpoint](#application-checkpoint) runs.

The approach does not scale as it stands. Cost is cells × bytes, and both
grow with a program. At the measured `O2` rate, 64 cells over 4 MiB of
code would take about 1.8 s and 1,000 cells over 16 MiB about two
minutes. The scan also has no budget of its own. One pass that indexes
every candidate field would make it linear in bytes. Indexing and a new
budget were deferred by the assignment and are not started. Either should
come before any use on a larger program.

## Departures from the scope

Each of these narrows the rule or reports a gap. None widens it.

| Scope | Built | Reason |
| --- | --- | --- |
| A matching literal is harmless when a decoded instruction owns it and only reads. | A value equal to the cell's RVA or preferred address always refuses. | The ModRM byte before a RIP-relative displacement (`05`, `0D`, … `3D`) is also an accumulator-immediate opcode. The image cannot show which decoding executes. |
| Targets in signed 64-bit arithmetic. | Also judged by their low 32 bits. | An address-size prefix truncates the address. The two differ only in an image that spans more than 2 GiB. |
| The preferred address as a literal. | A 32-bit value is compared after zero and after sign extension. | An instruction widens a 32-bit immediate either way. |
| No relocation of any type resolves into the cell. | A fixup of another type, or a conflict, anywhere in the image refuses every cell. | Recovery resolves DIR64 values only. |
| Each admission case checked at two image bases. | The opaque guest call, the computed store, both budgets and the nine late edges are verified at two bases. The other cases are checked at recovery only. | Their fixtures read a register that the entry never defines (`LIFT_UNDEFINED_REGISTER`), or exceed the one argument store and one call that the contract executable's IR verifier accepts. IR generation refuses TLS callbacks (`EXECUTABLE_UNSUPPORTED_STARTUP`). |
| Executed fault controls where a harness exists. | Not run. | The contract executable verifies IR. Nothing in the focused units executes a translated fixture. |
| One whole-executable differential case. | Not added. | A case needs a Windows capture and a full native build. Both are outside the allocation, and an enabled case without them would break the reviewed baseline. |
| Start by linking a durable record. | Not linked. | Posting on a pull request needs the maintainer's explicit permission. |
| A report under `a2-rec5/`. | This directory, `a2-rec5-load-only/`. | Draft [#155](https://github.com/RecastIR/forge/pull/155) uses `a2-rec5/` for a research assignment with the same label. |
| The term *load-only*. | *Guarded initial target*. | F4. The scope is part of [#153](https://github.com/RecastIR/forge/pull/153) and keeps its wording. |

The first row has a cost that the committed evidence already shows.
[`literals.py`](literals.py) reads both A2.1 ledgers and lists every
decoded value that equals an address in a relocated call cell.

| Image | Cell | Sites | Match |
| --- | --- | --- | --- |
| Debug | `0x1c1e0` | 37 | none |
| Release | `0x18170` | 35 | `0x2880`: `lea rax, [rip + 0x18174]` |

The displacement of an unrelated LEA in Release equals an RVA inside the
cell. The strict rule would refuse `18170` there as an address literal.
Release is outside this assignment, and its three operand forms have no
rule yet. The result still matters for the next one. [Table](literals.tsv)

The ledger holds no instruction bytes. It cannot show a window that
straddles two instructions, the 40 undecoded code bytes or the
unrecorded relocated values. Only the private image can settle `1c1e0`.

## Tests

[`test_local_call.py`](../../../../tests/integration/test_local_call.py)
has 41 test methods: the 27 that predate this work, the nine of the first
revision and five new ones. The CTest name stays `local_call_contract`,
and the inventory stays at 90 entries.

| New in this revision | What it pins |
| --- | --- |
| `test_admission_basis_reaches_both_renderers` | Complete readiness at two bases. Both bases, with caller, call, producer, cell and expected target by RVA, in JSON and in text. |
| `test_admission_basis_leaves_other_calls_unchanged` | A direct call, a bounded table call, an imported service and an import-slot register call keep exactly their old keys and lines. |
| `test_admission_basis_survives_a_later_failure` | Another body fails, the target's body fails twice, startup admission refuses and IR generation fails. The basis is still reported, for both bases. |
| `test_admission_basis_excludes_abandoned_and_refused_sites` | A late producer bypass, a late edge, a callback origin and a refused second site end without a basis for the refused site. |
| `test_admission_basis_for_two_sites_sharing_a_target` | Two sites through one cell report one basis each. On the referenced fixture the second is refused and the first, proved, is reported. |

All five fail on the starting revision `c906f759`: 15 subtests with
`KeyError: 'writable_cell'` and three on the reworded note. That revision
had no `readiness` mode, so the demonstration builds it with this
revision's contract executable and the basis row read from the old field.
[Reproduce](#reproduce)

The nine tests of the first revision are unchanged in what they assert.
Three were renamed.

| Test | What it pins |
| --- | --- |
| `test_guarded_target_recovery_and_checked_transfer` | The same transfer and guard as the proved cell, at two bases, plus the basis row. |
| `test_guarded_target_ignores_the_prefix` | Admission behind a guest call, an opaque guest call, an import without a proved effect, a computed store, an exchange, `rep stosq`, `syscall`, more than 256 positions, the edge budget, a frame store, two callback origins, nine late edges and a TLS callback. Each has a refused twin on the referenced fixture. |
| `test_guarded_target_keeps_ownership_validation_and_the_producer` | Steps 1 and 2 and the single producer refuse with their old text and without the note. |
| `test_cell_evidence_store_extents` | Widths 1, 2, 4 and 8 at every start from two bytes clear below to the byte after the cell. |
| `test_cell_evidence_instruction_forms` | LEA of the cell, an interior byte and the byte after. Read-modify-write, exchange, bit-test, set, vector and stack forms. Stores to the next object whose displacement names the cell without its immediate. |
| `test_cell_evidence_relocations_and_literals` | A relocated value at each of the eight bytes and both neighbours, an unsupported fixup type, conflicting fixups, RVA and address literals at three preferred bases, and patterns that no instruction owns. |
| `test_cell_evidence_address_size_prefix` | Code more than 2 GiB above the cell that names it through a wrapped displacement. |
| `test_cell_evidence_covers_every_executable_section` | A second code section above the cell, 1 GiB virtual sections with four flag sets, and a zero-filled code tail. |
| `test_cell_evidence_is_independent_of_discovery` | A writer before or after `entry`, never called or reached only by a late edge. The result and its address are the same from the first attempt. |

### Changed expectations

No assertion was removed or weakened in either revision.

In this revision:

1. **The refusal note was reworded**, from `; the cell is not load-only: `
   to `; the image scan refused a guarded initial target: `. The reference
   that follows is unchanged. One constant in the test carries the text.
2. **Every admitted cell call now prints one basis row**,
   `prefix-proof SITE CELL` or `guarded-initial-target SITE CELL`. Before,
   only the scan-based basis printed `load-only SITE`, and the helper
   required its absence for a proved call. The helper now requires exactly
   one row with the right basis and cell. This is stricter.
3. **Three tests and one keyword were renamed**, `load_only` to
   `guarded`. Their bodies are otherwise unchanged.
4. **The IR guard check folds five live values** where it folded one.

In the first revision:

1. **The fixture of the 27 older tests gained one function.** `reference`
   forms the cell's address with an LEA and is never entered. It keeps the
   cell on the prefix proof, so every walk assertion still exercises the
   walk. Without it, 51 subtests in 15 of the 27 tests would be admitted.
   That was measured before any test was edited.
2. **Two assertions were added to their helpers**: the note on a proof
   refusal, and the basis row.

Two measured forms differ from what the scope expected, and the tests pin
what the code does.

| Case | Result | Reason |
| --- | --- | --- |
| `notb cell(%rip)` | write of unknown extent, not store | `Not` on memory is not a modeled integer form. |
| A 16-bit store that starts two or three bytes below the cell | store, reported one byte later | The same bytes without the `66` prefix decode as a 32-bit store that reaches the cell. Every alignment is judged. |

### Named controls

The [controls of the study](../a2-rec4-independent/named-controls.tsv)
are run-time outcomes. No existing focused harness executes a translated
fixture, so **every fault-side row below is IR-only evidence**. The
contract executable replaces the live register in the emitted comparison
with a constant and folds the comparison. It also checks that the
comparison dominates the return-slot store, the RSP update and the
transfer, so neither has changed when the fault edge is taken. Nothing
runs.

| Control | Evidence here |
| --- | --- |
| Provable positive | `test_guarded_target_recovery_and_checked_transfer`, at two bases |
| Unknown callee, cell untouched | Guest call and opaque guest call cases |
| Valid alternate target, unknown callee writes an entry, allocation reuse, independent origin with another entry, late conflicting path | Admitted at recovery. **IR only:** another recorded guest entry as the live value selects the fault edge, at two bases. **Not executed.** This is the case where Windows calls the replacement. |
| Partial overwrite, low dword | **IR only:** the admitted high half with a different low half selects the fault edge. **Not executed.** |
| High bits only | **IR only:** identical low 32 bits and one changed high bit select the fault edge. **Not executed.** |
| Null cell | **IR only:** zero selects the fault edge. **Not executed.** |
| Mid-body address, partial overwrite of the low byte | **IR only:** the target plus one selects the fault edge. **Not executed.** |
| Alternate target is an import | Same comparison. **No injected value. Not executed.** |
| Independent origin, same value | Two callback-origin cases |
| Late conflicting path, late producer bypass | `test_cell_evidence_is_independent_of_discovery`, the late-edge cases and `test_admission_basis_excludes_abandoned_and_refused_sites` |
| Exhausted budget | More than 256 positions and the edge budget are admitted on this basis and refused on the referenced fixture. `test_budget` and `test_frame_budgets` are unchanged. |
| Ten late edges | Nine late edges, one more than the replay limit |
| Incomplete target set | Not applicable. One target is admitted, and no set is built. |
| Strict literals | RVA and address literals at three preferred bases in `test_cell_evidence_relocations_and_literals` |
| Fallback to the proof | Every refused twin, and `test_admission_basis_for_two_sites_sharing_a_target` |

The replay limit itself has no test that reaches
`local call replay budget exhausted`, before or after this work. It was
rechecked by inspection: the constant and its one use are unchanged.

## Application checkpoint

**Pending. Not run.** The prerequisite is the maintainer's explicit
clearance to read the two pinned qrencode images, with the approved
absolute root that holds `Debug-1` and `Release-1`. The assignment that
produced this revision granted no private access, so no image was looked
for, opened or read. The marker checks in the script confer no clearance.

Everything that needs no image was done first. The observers below were
built for both revisions, plain and sanitized, and run on two synthetic
images by `checkpoint.py selftest`.

### What it will record

| Question | Source |
| --- | --- |
| Does the #153 base still match its record? | The compiler at `9d8e0d56` is byte-identical to the A2.CRT.4 candidate. Its [public digests](../a2-crt4/replay.md#private-entry-observations) and first refusals are required for both images. A difference disqualifies the comparison. |
| Is cell `0x1c1e0` admitted, and for how many of its 37 sites? | Counts at admission, at settlement and in the published group. |
| Does `0x3c81` → `0x3c88` → `0x1aa50` survive settlement and partition? | The same three points. Losing it at any of them stops the checkpoint. |
| What is the first refusal now? | The failure row and diagnostic. A refusal that is still a writable-cell proof stops the checkpoint. |
| What would the old walk have said? | A diagnostic walk on a copy of each admitted call, in a disposable source copy. Its result goes to a log and never to discovery. The script requires the traced observer to repeat the untraced one once the added rows are removed. |
| What does the scan cost? | The [instrumented driver](scan_cost.cpp): scans, reuses, windows, time and peak memory. |
| Is Release unchanged? | Its streams at the head must equal the base. The expected refusal is still `0x17901`. |

The next blocker is predicted to lie behind the guest's own `fprintf` at
`0x1573`. That is a hypothesis from the ledger. The checkpoint records
the first refusal and stops there. It does not pursue it.

### Stop conditions

Stop and record the evidence at the first of: a failed synthetic control,
a base that no longer matches its record, a lost edge at settlement or
partition, the first new refusal, or any need to widen the scope. Do not
relax the scan, add a service, a target or an operand form, or start
A2.REC.6.

### Replay

Run the [setup](#reproduce) and the synthetic checks first. All of them
must pass. Then set `Q` to the approved root. The images are read only
through the [pinned input checks](../a2-crt4/private_input.py): absolute
path, no indirect ancestor, no reservation marker, one hard link, pinned
size and SHA-256, verified before and after every observer. Each observer
has 30 seconds. **Never execute or redistribute qrencode.** Keep `$T` and
every stream private.

```bash
export B=9d8e0d56012e747710d8d4a0a5078494d270cb84
export H=$(git rev-parse HEAD)
export W=tests/differential/workloads/qrencode D="$A/a2-rec5-load-only"
git diff --quiet "$H" -- compiler runtime/include cli/src
test "$(git rev-parse "$B^{tree}")" = 75423ac92d1f88d6a49e18e19c0e2787502476d5

# The scan-cost driver, plain and sanitized, from a disposable instrumented copy.
P=$(mktemp -d "$T/scan-XXXXXXXX")
mkdir "$P/src"
git archive "$H" cmake compiler runtime/include runtime/src cli/src | tar -xf - -C "$P/src"
python3.12 -B -Werror "$D/scan_cost.py" instrument "$P/src"
sed 's|tests/unit/local_call.cpp|scan_cost.cpp|' "$T/focus.bash" > "$P/focus.bash"
(export R="$P/src" T="$P"; bash "$P/focus.bash" focus; bash "$P/focus.bash" san)

for variant in ordinary instrumented; do (
  cost="$P/focus/out/contract"
  T=$(mktemp -d "$T/checkpoint-$variant-XXXXXXXX")
  export T TMPDIR="$T"
  echo "$variant $T"
  if [[ "$variant" = instrumented ]]; then
    cost="$P/san/out/contract"
    export DRIVER="$CXX" ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
    printf '#!/bin/bash\nexec "$DRIVER" -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all "$@"\n' > "$T/clangxx"
    chmod 700 "$T/clangxx"
    export CXX="$T/clangxx"
  fi
  python3.12 -B -Werror "$D/checkpoint.py" prepare
  bash "$T/observe.bash"
  cd "$R"
  python3.12 -B -Werror "$D/checkpoint.py" sources
  bash "$T/link.bash"
  COST="$cost" python3.12 -B -Werror "$D/checkpoint.py" selftest
  if [[ -n "${Q:-}" ]]; then
    COST="$cost" python3.12 -B -Werror "$D/checkpoint.py" run
  fi
); done
python3.12 -B -Werror "$D/checkpoint.py" same "$T"/checkpoint-ordinary-* "$T"/checkpoint-instrumented-*
```

Without `Q` the block stops after the synthetic run, which is what was
done here. `same` requires byte-identical streams from the plain and the
sanitized observers, apart from the timing columns of the cost rows.

**Recipe adaptations, all pinned in [`checkpoint.py`](checkpoint.py).**

| Adaptation | Pin |
| --- | --- |
| The [A2.REC.3 observer recipe](../a2-rec3/replay.md#rebuild-both-pe-entry-observers) is taken from its file. | SHA-256 `d443ef28…3d0f28` of `replay.md` |
| Both revisions link `local_call` and `frame_store`, and the linker is named with `--ld-path`. | The two substitutions of [A2.CRT.4](../a2-crt4/replay.md#private-entry-observations), each required to match once |
| The base is `9d8e0d56`, the head is the commit under test. | `recovery.cpp` SHA-256 `b9be4254…5ef704c` and `ce5c0b2d…1682ee` |
| The binding observer and its report are unmodified. | Report SHA-256 `c3bdc9c1…517f97fa` at both revisions |
| The head gains a `trace` observer: the report plus one `cell` row per published cell call, linked with a traced copy of `recovery.cpp`. | Two anchors, each required to match once, and [`checkpoint.inc`](checkpoint.inc) |
| The A2.CRT.4 snapshot is not used. | Its `0x3c88` snapshot anchors no longer exist at the head. |
| Base expectations come from the public A2.CRT.4 record. | Four digests and two failure rows in `PINNED` |

**Exercised here, on synthetic images only.** One image puts a computed
store before the load: the base refuses the cell and the head admits and
publishes three calls. The other loses a proof for a second cell: the
head's first refusal is still a writable-cell proof, and the script
reports the stop. An absent edge is reported as a stop in both. Plain and
sanitized streams were identical. `checkpoint.py run` was started once
with a root that does not exist and failed before opening anything. **No
part of `run` beyond that has executed.**

## Checks

`T` is a disposable directory under `build/tmp`. The build is the
[pinned focused recipe](../a2-rec3/replay.md#check-recovery-and-unoptimized-ir)
with the adaptations in [Reproduce](#reproduce), on arm64 macOS with
LLVM 23.1.5 and Python 3.12. All checks ran serially in one slot. The
last run executed the blocks of this report in order from a fresh
directory, on the code of commit `fe041ab5`. Timed separately with the
same recipe, the plain build took 36 s with a 476 MB peak and the
sanitized build 57 s with a 758 MB peak. The whole replay, without the
private step, took 13.5 minutes with a 1.04 GB peak.

| Check | Result |
| --- | --- |
| `bash "$T/focus.bash" focus` | **Passed.** One warning, in untouched `operands.cpp:179`. |
| `test_local_call.py` on that build | **Passed.** 41 tests in 17.9 s. |
| `bash "$T/focus.bash" san` | **Passed.** The same warning. |
| `test_local_call.py` on the sanitized build | **Passed.** 41 tests in 26.1 s, no sanitizer report. |
| The five `admission_basis` tests on the starting revision | **Failed as required.** 5 of 5: 15 subtests with `KeyError: 'writable_cell'`, three on the reworded note. |
| `renderers.py`, normal and `-O`, against `renderers.tsv` | **Passed.** With the two executables swapped it fails, as it must. |
| `scan_cost.py counts` against `scan-counts.tsv`, both builds | **Passed.** |
| `scan_cost.py measure` | **Ran.** 52 rows of 7 runs. An observation, not a pass or fail. |
| `checkpoint.py selftest`, plain and sanitized, and `same` | **Passed.** |
| `checkpoint.py run` | **Not run.** Needs clearance. |
| `test_process_inventory.py Admission` | **Passed.** 8 tests. |
| `literals.py`, normal and `-O`, against `literals.tsv` | **Passed.** |
| `make format-check` | **Passed.** |
| Pinned clang-tidy recipe on the five changed units | **Passed.** Compared with the same recipe on the starting revision, one finding is new: `#pragma once` in the new header, which is the repository's convention. |
| `git diff --check`, `tabnanny`, relative links | **Passed.** |
| Executed fault controls | **Not run.** No focused harness executes a translated fixture. |
| `make lint`, `make test`, `make sanitize`, hosted checks, qualification | **Not run.** They need a configured full build or a hosted run. |
| Differential comparison and Windows capture | **Not run.** |

The sanitized builds instrument the Forge compiler units in the recipe,
the renderer, the contract executable and the observers with
AddressSanitizer and UndefinedBehaviorSanitizer. The 41 tests exercise
recovery, the scan, readiness and both renderers under them. The LLVM
static libraries and the assembler and linker subprocesses are not
instrumented. Leak detection was off.

`tests/CMakeLists.txt` now compiles `cli/src/diagnostic.cpp` into
`local_call_contract`, as `lift_command` already does. No CMake build
ran here. The focused recipe compiles the same two sources.

Three checks of the first revision were also shown to fail without their
code: the unreferenced fixture under the old rule (51 subtests in 15
tests), a sign-extended 32-bit address at base `0xffffffff80000000`, and
three wrapped references above 2 GiB.

No instruction form is added or expanded. The load and the register call
keep their semantics, so no `--require-qualified` selection and no
baseline change accompany this change. Review can disagree.

## Memory and Resource Safety

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Admission record | `GuestCallTarget` owns an optional `WritableCellCall` by value: one RVA and one enumerator. `ExecutableReadiness` owns copies in its two call vectors. | Nothing is borrowed. Readiness is filled from the recovered group while the group is alive, on the complete path and on the failure path, and holds only integers afterwards. | The five `admission_basis` tests, plain and sanitized. |
| Renderers | The caller owns the readiness value and the stream. The JSON objects own their strings. | The fault name is a string literal. A row's target is range-checked before it is narrowed to 32 bits, and the cell line is printed only when that check passes. | Both renderers under ASan and UBSan in the same tests. |
| Scan result per cell | The `RecoveredFunctionGroup` constructor owns the map. `cellReference` returns a reference into it. | A `std::map` keeps references valid across later insertions. The one caller uses the reference before the next lookup. The map outlives every discovery attempt. The image is immutable for the whole recovery, so an entry cannot go stale. | Replay cases, and the scan counts in [F6](#what-the-scan-costs). |
| Code bytes the search reads | `ParsedImage` owns the file bytes. `initializedBytes` lends a view that the search uses only inside one call. | Every read copies at most 16 bytes into a zero-filled local array. `StringRef::substr` clamps the copy, so a window at the end of the file-backed bytes reads zeros, as the loader would supply. | The zero-tail and section-end cases. Sanitized run. Unchanged in this revision. |
| Displacement arithmetic | Local values. | The field is sign-extended to 64 bits and added to a 32-bit RVA. Nothing can overflow. Truncation to 32 bits is an explicit unsigned conversion. | Negative, wrapped and out-of-image displacements in three tests. UBSan. Unchanged. |
| Zero-filled tail | Local values. | The bounds are clamped between the file-backed end and the virtual end before conversion to unsigned. At most 75 windows are judged there. | 1 GiB virtual sections and the widened `.text` case. Unchanged. |
| Relocated values | `ImageInitialization` owns the field index. The search borrows it for one call. | The parser has already placed every field inside one mapped section at its full width. Only DIR64 fields are read. Unsigned subtraction decides membership without overflow. | Values at bytes −1 to 8, unsupported type, conflict. Unchanged. |
| The cell | The guest owns it. **It stays writable.** | Recovery reads only its initial value from the image. Generated code still loads it through checked guest memory and compares 64 bits before RSP or the return slot changes. Nothing protects it from a guest store. | IR verification at two bases with five injected values. **No execution.** |
| Measurement and checkpoint code | The counters and trace rows exist only in disposable copies under `build/tmp`. | No instrumentation is in the tree. The diagnostic walk in the trace runs on a copy of the candidate and writes to a log. | Both scripts require every anchor to match once. The trace must repeat the untraced streams. |

Not verified: behaviour under memory pressure, any path that needs the
runtime, and the fault side at run time. The scan has no budget.

## Limitations

* **The fault side is unexecuted.** The comparison and its position
  before the frame change are checked in IR. No test runs a translated
  program that takes the fault.
* **A legal program can fault.** After a store through a computed alias,
  Windows calls the new target and Forge stops. The scan cannot exclude
  this. It is the difference the session answer accepted for an
  experiment, and it is not accepted policy.
* **An observed fault is not attributed.** See
  [runtime attribution](#runtime-attribution).
* **No independent reference.** No Windows capture and no differential
  case exist for this basis.
* **False refusals.** Any instruction that may store within 63 bytes
  below the cell, for example a vector store, a push through the cell or
  an unmodeled read-modify-write. A zero-filled code tail that ends at the
  cell. A coincidental literal, as in Release.
* **The ownership test is defensive.** A field counts as owned when any
  decoding gives an instruction that ends at the right place with the
  same RIP target. A duplicate of the displacement inside that
  instruction's immediate is therefore treated as owned. Executed code is
  always decoded by recovery itself, so this affects only bytes that never
  run.
* **TLS callbacks.** Recovery no longer refuses such a cell because of
  them. Executable generation still refuses any image that has them. Both
  qrencode images have two.
* **Cost grows with cells × bytes** and has no budget.
* **One program.** The basis was motivated by one idiom in two builds of
  one application.

## Decisions that remain

The working-session answer of 2026-12-18 allowed this experiment. The
[scope on #153](../a2-rec4-independent/rec5-scope.md#what-was-approved)
records the question and that the answer is not on a pull request. That
session decision is not an approval of the basis. Each item below is
still open.

1. **Clearance to read the two private qrencode images.** The
   [checkpoint](#application-checkpoint) is ready and has not started.
2. **Whether the guest-visible difference is acceptable at all**, now that
   it is stated plainly: a legal replacement faults under Forge.
3. **The form of the policy amendment.**
   [Section 5.2](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid)
   and [REC-08](../../architecture-integration/int1b/capability-matrix.md#rec-08)
   exclude this basis as written and are unchanged. Until they are
   amended, the experimental contract and the accepted policy disagree.
4. **Whether the strict literal rule stands.** It is the safer reading. It
   would refuse Release `18170` on one coincidence.
5. **A durable record of the answer** on
   [#153](https://github.com/RecastIR/forge/pull/153).
6. **Runtime attribution of the control fault.** Needed before an observed
   fault can be told from a legal replacement. It changes emission and the
   runtime ABI. Not started.
7. **Indexing and a budget for the scan**, before any larger program.
   Deferred. Not started.

## Reproduce

Use Bash at the repository root with `LLVM_CONFIG` set to the pinned
LLVM 23.1.5. Nothing in this section reads an application binary.

```bash
set -euo pipefail
umask 077
export R="$PWD" LLVM_CONFIG PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
test "$("$LLVM_CONFIG" --version)" = 23.1.5
L=$("$LLVM_CONFIG" --bindir)
SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
CXX=$(xcrun -f clang++)
MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
export L SDKROOT CXX MACOSX_DEPLOYMENT_TARGET
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/rec5-XXXXXXXX")
export T A=docs/research/application-workloads
E="$A/a2-rec5-load-only"
tools=("$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool")
```

The focused recipe is the committed one with four changes: `frame_store`
joins the units, the linker is named with `--ld-path`, `cli/src` is on
the include path and the renderer is compiled and linked.

```bash
sed -n '/^cat > "\$T\/focus.bash" /,/^BASH$/p' "$A/a2-rec3/replay.md" | sed '1d;$d' |
  perl -pe 's/integer,local_call\}/integer,local_call,frame_store}/; s/-fuse-ld=/--ld-path=/;
            s{-Icompiler/src }{-Icompiler/src -Icli/src };
            s{^(libs=\()}{"\$CXX" "\${flags[@]}" "\${san[@]}" -MMD -MF "\$D/obj/render.d" -c cli/src/diagnostic.cpp -o "\$D/obj/render.o"\nobjs+=("\$D/obj/render.o")\n$1}' > "$T/focus.bash"
test "$(grep -c -e frame_store -e ld-path -e 'Icli/src' -e render.o "$T/focus.bash")" = 5
bash "$T/focus.bash" focus
python3.12 -B tests/integration/test_local_call.py "$T/focus/out/contract" "${tools[@]}"
bash "$T/focus.bash" san
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
  python3.12 -B tests/integration/test_local_call.py "$T/san/out/contract" "${tools[@]}"
python3.12 -B tests/integration/test_process_inventory.py Admission
for opt in '' -O; do
  python3.12 -B -Werror $opt "$E/literals.py" | cmp - "$E/literals.tsv"
done
```

The starting revision gets this revision's contract executable, with the
basis row read from the old field. Its five new tests must fail, and the
renderer comparison must reproduce its table.

```bash
mkdir "$T/start-src" "$T/start"
git archive c906f759b32bd573fe02e5bc39a8bbdb063e5d12 | tar -xf - -C "$T/start-src"
python3.12 -B - "$T/start-src/tests/unit/local_call.cpp" <<'PY'
import subprocess, sys
text = subprocess.run(["git", "show", "HEAD:tests/unit/local_call.cpp"], check=True,
                      capture_output=True, text=True).stdout
start = text.index("            if (const auto &cell = site.guest().writableCell) {")
end = text.index("            }\n", start) + len("            }\n")
old = ('            if (site.guest().loadOnlyCell) {\n'
       '                outs() << "load-only " << site.instruction << \'\\n\';\n            }\n')
open(sys.argv[1], "w").write(text[:start] + old + text[end:])
PY
(export R="$T/start-src" T="$T/start"; bash "$T/../focus.bash" focus)
if python3.12 -B tests/integration/test_local_call.py "$T/start/focus/out/contract" "${tools[@]}" \
    -k admission_basis > "$T/start/tests.log" 2>&1; then exit 1; fi
grep -q "^Ran 5 tests" "$T/start/tests.log"
grep -q "^FAILED (failures=3, errors=15)" "$T/start/tests.log"
test "$(grep -c "^KeyError: 'writable_cell'" "$T/start/tests.log")" = 15
test "$(grep "^ERROR: " "$T/start/tests.log" | cut -d' ' -f2 | sort -u | wc -l)" -eq 5
for opt in '' -O; do
  python3.12 -B -Werror $opt "$E/renderers.py" "$T/start/focus/out/contract" \
    "$T/focus/out/contract" "${tools[@]}" | cmp - "$E/renderers.tsv"
done
if python3.12 -B -Werror "$E/renderers.py" "$T/focus/out/contract" "$T/focus/out/contract" \
    "${tools[@]}" > /dev/null 2>&1; then exit 1; fi
```

The scan counts are deterministic and are compared. The timing table is
an observation of one machine and is only regenerated.

```bash
P=$(mktemp -d "$T/scan-XXXXXXXX")
mkdir "$P/src"
git archive HEAD cmake compiler runtime/include runtime/src cli/src | tar -xf - -C "$P/src"
python3.12 -B -Werror "$E/scan_cost.py" instrument "$P/src"
sed 's|tests/unit/local_call.cpp|scan_cost.cpp|' "$T/focus.bash" > "$P/focus.bash"
sed 's/^\(flags=(-std=c++20\) -O0/\1 -O2/' "$P/focus.bash" > "$P/focus-o2.bash"
(export R="$P/src" T="$P"; bash "$P/focus.bash" focus; bash "$P/focus-o2.bash" opt)
for build in focus opt; do
  python3.12 -B -Werror "$E/scan_cost.py" counts "$L/llvm-mc" "$L/lld-link" \
    "$P/$build/out/contract" | cmp - "$E/scan-counts.tsv"
done
python3.12 -B -Werror "$E/scan_cost.py" measure "$L/llvm-mc" "$L/lld-link" \
  O0="$P/focus/out/contract" O2="$P/opt/out/contract" > "$T/scan-observed.tsv"
```

Formatting, lint and whitespace. The lint is the
[pinned recipe](../a2-rec3/replay.md#check-formatting-ownership-and-targeted-lint)
with `cli/src` on the include path, on the five changed units.

```bash
make format-check LLVM_CONFIG="$LLVM_CONFIG"
sed -n '/^cat > "\$T\/tidy.bash" /,/^BASH$/p' "$A/a2-rec3/replay.md" | sed '1d;$d' |
  perl -pe 's{-Icompiler/src }{-Icompiler/src -Icli/src }' > "$T/tidy.bash"
bash "$T/tidy.bash" compiler/src/lift/{local_call,recovery,executable}.cpp \
  cli/src/diagnostic.cpp tests/unit/local_call.cpp > "$T/tidy.log" 2>&1
python3.12 -B -m tabnanny "$E" tests/integration/test_local_call.py
git diff --check
git diff --check 9d8e0d56012e747710d8d4a0a5078494d270cb84 HEAD
```

The [checkpoint block](#replay) continues from here. Remove `$T`
afterwards.
