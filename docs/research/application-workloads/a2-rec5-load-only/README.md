# A2.REC.5 · Load-only writable cells on a checked target

**Synthetic evidence only. The application checkpoint has not run, and
nothing here is supported.**

[Scope](../a2-rec4-independent/rec5-scope.md) ·
[Contract](../../../program-architecture.md#load-only-cells) ·
[Study that raised the question](../a2-rec4-independent/README.md)

Recovery now admits a writable local pointer cell on its relocated
initial target when the image only loads that cell. The prefix proof is
skipped for such a cell. The checked load and the 64-bit comparison before
the frame changes are unchanged, and any other value still raises
`FORGE_RT_FAULT_CONTROL`. Every other cell keeps the prefix proof exactly
as it was.

The work stopped where the scope says it must: before the private images
are read. Four decisions wait for the maintainer and are listed
[below](#waiting-for-the-maintainer).

Two research drafts opened under the same label while this was built:
[#154](https://github.com/RecastIR/forge/pull/154) and
[#155](https://github.com/RecastIR/forge/pull/155). They ask whether
ahead-of-time coverage can be separated from indirect-call optimization.
Their descriptions were read before this was pushed. Nothing in them is
used as evidence here, and neither changes code.

## State

| Item | State |
| --- | --- |
| Rule in recovery, with its diagnostic | Implemented |
| Contract text and decision log | Updated |
| Synthetic contract tests, plain and sanitized | Passed |
| Application checkpoint on the two qrencode images | **Not run.** Needs clearance to read the private images. |
| Amendment of the two accepted policy passages | **Not made.** The form is the maintainer's choice. |
| Executed controls for the fault side | **Not run.** No harness inside the allocation runs a translated fixture. |
| Whole-executable differential case | **Not added, not run.** See [limitations](#limitations). |
| Full build, CTest, `make lint`, `make sanitize`, hosted checks | **Not run.** Outside the allocation. |
| Durable record of the approval on a pull request | **Not made.** The answer exists only in the working session. |

## The rule as built

[`findCellReference`](../../../../compiler/src/lift/local_call.cpp)
returns the first place where the image can change a cell or expose its
address. It returns nothing for a load-only cell. Its inputs are the
image and the cell. It never reads what recovery has decoded.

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

| Instruction | Verdict |
| --- | --- |
| LEA into the cell | address formation |
| Call or jump through memory | harmless |
| Modeled integer store, compare and test excluded | store, if its exact extent overlaps the cell |
| Anything else that may store, has unmodeled effects or is an exchange | write of unknown extent |
| Everything else | harmless read |

A field that names the cell and that no instruction owns refuses it as a
reference outside a decoded instruction.

[`localFlow`](../../../../compiler/src/lift/recovery.cpp) asks for the
verdict once per cell, after steps 1 and 2 have passed, and keeps it for
every replay. A load-only candidate returns from `proveLocalCall` right
after the single-producer test. It records no origins, so the callback
check has nothing to compare. The published call carries
`loadOnlyCell`, and the contract executable prints a `load-only` row
for it. A cell that is not load-only goes through the walk as before.
When that walk refuses, the message ends with the reference, for example
`; the cell is not load-only: address formation at 0x1046`.

Emission, the runtime, the service catalogue, frame-store analysis, every
limit and every other recogniser are untouched. The walk in
`proveLocalCall` is unchanged.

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
has 36 test methods: the 27 that existed and nine new ones. The CTest
name stays `local_call_contract`.

| New test | What it pins |
| --- | --- |
| `test_load_only_recovery_and_checked_transfer` | The same transfer and guard as the proved cell, at two bases, plus the `load-only` row. |
| `test_load_only_ignores_the_prefix` | Admission behind a guest call, an opaque guest call, an import without a proved effect, a computed store, an exchange, `rep stosq`, `syscall`, more than 256 positions, the edge budget, a frame store, two callback origins, nine late edges and a TLS callback. Each has a refused twin on the referenced fixture. |
| `test_load_only_keeps_ownership_validation_and_the_producer` | Steps 1 and 2 and the single producer refuse with their old text and without the note. |
| `test_cell_evidence_store_extents` | Widths 1, 2, 4 and 8 at every start from two bytes clear below to the byte after the cell. |
| `test_cell_evidence_instruction_forms` | LEA of the cell, an interior byte and the byte after. Read-modify-write, exchange, bit-test, set, vector and stack forms. Stores to the next object whose displacement names the cell without its immediate. |
| `test_cell_evidence_relocations_and_literals` | A relocated value at each of the eight bytes and both neighbours, an unsupported fixup type, conflicting fixups, RVA and address literals at three preferred bases, and patterns that no instruction owns. |
| `test_cell_evidence_address_size_prefix` | Code more than 2 GiB above the cell that names it through a wrapped displacement. |
| `test_cell_evidence_covers_every_executable_section` | A second code section above the cell, 1 GiB virtual sections with four flag sets, and a zero-filled code tail. |
| `test_cell_evidence_is_independent_of_discovery` | A writer before or after `entry`, never called or reached only by a late edge. The verdict and its address are the same from the first attempt. |

### Changed expectations

No assertion was removed or weakened. Two things changed for the 27
existing tests.

1. **Their fixture gained one function.** `reference` forms the cell's
   address with an LEA and is never entered. It keeps the cell on the
   prefix proof, so every walk assertion still exercises the walk. Without
   it, 51 subtests in 15 of the 27 tests would be admitted. That was
   measured before any test was edited. The five `test_interference`
   cases the scope predicted are among them. Their admitted forms are now
   asserted in `test_load_only_ignores_the_prefix`.
2. **Two assertions were added to their helpers.** A proof or
   callback-origin refusal on the referenced fixture must end with the
   note. An admitted site there must not print a `load-only` row.

Two measured forms differ from what the scope expected, and the tests pin
what the code does.

| Case | Verdict | Reason |
| --- | --- | --- |
| `notb cell(%rip)` | write of unknown extent, not store | `Not` on memory is not a modeled integer form. |
| A 16-bit store that starts two or three bytes below the cell | store, reported one byte later | The same bytes without the `66` prefix decode as a 32-bit store that reaches the cell. Every alignment is judged. |

### Named controls

The [controls of the study](../a2-rec4-independent/named-controls.tsv)
are run-time outcomes. This assignment can show the admission side and
the IR of the guard, never an execution.

| Control | Evidence here |
| --- | --- |
| Provable positive | `test_load_only_recovery_and_checked_transfer` |
| Unknown callee, cell untouched | Guest call and opaque guest call cases |
| Unknown callee writes an entry, allocation reuse, valid alternate target, import as target | Admitted at recovery. The guard compares the live register with the one admitted target in IR at two bases. **Fault not executed.** |
| Partial overwrite, high bits only, null, mid-body address | Same guard. **Fault not executed.** |
| Independent origin | Two callback-origin cases |
| Late conflicting path | `test_cell_evidence_is_independent_of_discovery` |
| Exhausted budget | More than 256 positions and the edge budget |
| Ten late edges | Nine late edges, one more than the replay limit |
| Incomplete target set | Not applicable. One target is admitted, and no set is built. |

## Checks

`T` is a disposable directory under `build/tmp`. The build is the
[pinned focused recipe](../a2-crt4/replay.md#compiler-and-abi)
with `frame_store`, on arm64 macOS with LLVM 23.1.5 and Python 3.12.
All checks ran serially in one slot.

| Check | Result |
| --- | --- |
| `bash "$T/focus.bash" focus` | **Passed.** 37 s, 473 MB peak. One warning, in untouched `operands.cpp:179`. |
| `test_local_call.py` on that build | **Passed.** 36 tests in 17.6 s. |
| `bash "$T/focus.bash" san` | **Passed.** 41 s, 664 MB peak. |
| `test_local_call.py` on the sanitized build | **Passed.** 36 tests in 22.7 s, no sanitizer report. |
| `make format-check` | **Passed.** |
| Pinned clang-tidy recipe on the three changed units | **Passed.** No finding in the new code. The findings in `recovery.cpp` are the same set as at the base. |
| `test_process_inventory.py Admission` | **Passed.** 8 tests. |
| `literals.py`, normal and `-O`, against `literals.tsv` | **Passed.** |
| `git diff --check`, `tabnanny`, relative links | **Passed.** |
| `make lint`, `make test`, `make sanitize`, hosted checks, qualification | **Not run.** They need a configured full build or a hosted run. |
| Differential comparison and Windows capture | **Not run.** |
| Application checkpoint | **Not run.** |

The sanitized build instruments the Forge compiler units in the recipe
and the contract executable with AddressSanitizer and
UndefinedBehaviorSanitizer. The LLVM static libraries and the assembler
and linker subprocesses are not instrumented. Leak detection was off.

Three checks were also shown to fail without their code.

| Case | On the build before the change |
| --- | --- |
| The unreferenced fixture under the old rule | 51 subtests in 15 tests differ |
| A sign-extended 32-bit address at base `0xffffffff80000000` | Admitted. The test fails. |
| Three wrapped references above 2 GiB | Admitted. The test fails. |

No instruction form is added or expanded. The load and the register call
keep their semantics, so no `--require-qualified` selection and no
baseline change accompany this change. Review can disagree.

## Memory and Resource Safety

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Code bytes the search reads | `ParsedImage` owns the file bytes. `initializedBytes` lends a view that the search uses only inside one call. | Every read copies at most 16 bytes into a zero-filled local array. `StringRef::substr` clamps the copy, so a window at the end of the file-backed bytes reads zeros, as the loader would supply. | The zero-tail and section-end cases. Sanitized run. |
| Displacement arithmetic | Local values. | The field is sign-extended to 64 bits and added to a 32-bit RVA. Nothing can overflow. Truncation to 32 bits is an explicit unsigned conversion. | Negative, wrapped and out-of-image displacements in three tests. UBSan. |
| Zero-filled tail | Local values. | The bounds are clamped between the file-backed end and the virtual end before conversion to unsigned. At most 75 windows are judged there. | 1 GiB virtual sections and the widened `.text` case. |
| Relocated values | `ImageInitialization` owns the field index. The search borrows it for one call. | The parser has already placed every field inside one mapped section at its full width. Only DIR64 fields are read. Unsigned subtraction decides membership without overflow. | Values at bytes −1 to 8, unsupported type, conflict. |
| Decoded instructions | Each `Step` is a local. It borrows the opcode-name table and the image bytes. | No `Step` outlives the call. Its byte view is only compared by prefix. | Sanitized run. |
| Cached verdict | The `RecoveredFunctionGroup` constructor owns the map, beside the refusal record. Each discovery attempt borrows it by reference. | An entry holds an RVA and an enumerator. It borrows nothing. The map is declared before the attempts and outlives each one. The image is immutable for the whole recovery, so an entry cannot go stale. | Replay cases with nine late edges. |
| The cell | The guest owns it. It stays writable. | Recovery reads only its initial value from the image. Generated code still loads it through checked guest memory and compares 64 bits before RSP or the return slot changes. | IR verification at two bases. **No execution.** |

Not verified: behaviour under memory pressure, and any path that needs
the runtime. The search has no budget. Its cost is linear in the
file-backed executable bytes. One probe on the unoptimized focused build
took about 0.17 s of process time for an image with 1 MiB of added code.

## Limitations

* **The fault side is unexecuted.** The comparison and its position
  before the frame change are checked in IR. No test runs a translated
  program that takes the fault.
* **No independent reference.** No Windows capture and no differential
  case exist for this rule.
* **What the evidence cannot see.** A store through a pointer computed
  from something else. A bit-test instruction whose register operand
  selects a byte outside its own operand. An address kept in data without
  a relocation. A processor state save that starts more than 63 bytes
  below the cell. Each leads to a control fault where Windows would call
  the new target. This is the approved difference.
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
* **TLS callbacks.** Recovery no longer refuses a load-only cell because
  of them. Executable generation still refuses any image that has them.
  Both qrencode images have two.
* **One program.** The rule was motivated by one idiom in two builds of
  one application.

## Waiting for the maintainer

1. **Clearance to read the two private qrencode images.** The
   [checkpoint](../a2-rec4-independent/rec5-scope.md#application-checkpoint)
   has not started.
2. **The form of the policy amendment.**
   [Section 5.2](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid)
   and [REC-08](../../architecture-integration/int1b/capability-matrix.md#rec-08)
   predate the approval and are unchanged. Until they are amended, the
   contract and the accepted policy disagree.
3. **Whether the strict literal rule stands.** It is the safer reading. It
   would refuse Release `18170` on one coincidence.
4. **A durable record of the answer** on
   [#153](https://github.com/RecastIR/forge/pull/153).

## Reproduce

Use Bash at the repository root with `LLVM_CONFIG` set to the pinned
LLVM 23.1.5. The setup block and the build recipe are the committed ones.
Nothing here reads an application binary.

```bash
set -euo pipefail
umask 077
export R="$PWD" LLVM_CONFIG PYTHONDONTWRITEBYTECODE=1
test "$("$LLVM_CONFIG" --version)" = 23.1.5
L=$("$LLVM_CONFIG" --bindir)
SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
CXX=$(xcrun -f clang++)
MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
export L SDKROOT CXX MACOSX_DEPLOYMENT_TARGET
mkdir -p "$R/build/tmp"
T=$(mktemp -d "$R/build/tmp/rec5-XXXXXXXX")
export T
A=docs/research/application-workloads
sed -n '/^cat > "\$T\/focus.bash" /,/^BASH$/p' "$A/a2-rec3/replay.md" |
  sed '1d;$d;s/integer,local_call}/integer,local_call,frame_store}/;s/-fuse-ld=/--ld-path=/' > "$T/focus.bash"
tools=("$L/llvm-mc" "$L/lld-link" "$L/llvm-dlltool")
bash "$T/focus.bash" focus
python3.12 -B tests/integration/test_local_call.py "$T/focus/out/contract" "${tools[@]}"
bash "$T/focus.bash" san
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1 \
  python3.12 -B tests/integration/test_local_call.py "$T/san/out/contract" "${tools[@]}"
python3.12 -B tests/integration/test_process_inventory.py Admission
python3.12 -B -Werror "$A/a2-rec5-load-only/literals.py" | cmp - "$A/a2-rec5-load-only/literals.tsv"
python3.12 -B -Werror -O "$A/a2-rec5-load-only/literals.py" | cmp - "$A/a2-rec5-load-only/literals.tsv"
make format-check LLVM_CONFIG="$LLVM_CONFIG"
git diff --check
```

The lint used the
[pinned recipe](../a2-rec3/replay.md#check-recovery-and-unoptimized-ir)
on `compiler/src/lift/local_call.cpp`, `compiler/src/lift/recovery.cpp`
and `tests/unit/local_call.cpp`. Remove `$T` afterwards.
