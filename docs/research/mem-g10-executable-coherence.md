# MEM.G10 — Executable-content immutability and compiled-code coherence

**Status: implemented enforcement for the stated scope.** The authoritative contract is
[Executable-content stability](../guest-memory-architecture.md#executable-content-stability-contract).
This report keeps the baseline reproduction, the admission-path inventory and the
validation record. Source observations of the previous behaviour refer to Forge `main` at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b).
Results of the corrected behaviour were observed on the MEM.G10 change itself, on
macOS ARM64 with the `dev` preset. They are not a qualification of later revisions.
[Evidence revision policy](evidence-revisions.md)

## 1. Defect

Gap G10: only PE-entry executables rejected writable executable sections, through the
whole-image `validateExecutableSections` check that runs after recovery. Function lifts
(`forge lift --rva`) and embedded process artifacts (`--emit-process`) translated the file
snapshot of code in a writable executable section. The runtime had no rule that kept guest
writes away from executable bytes.

Silent stale-code execution was not reachable through compiler-produced artifacts. The image
planner gives a section that is both writable and executable no row, so a guest read or write
of those bytes faults as unmapped. The defect was therefore two admission errors:

- **Compile time.** Lift and process-artifact emission succeeded for compiled code whose bytes
  the image declares writable. The output depended on content the image does not promise to
  keep.
- **Runtime.** A host could register a row that is both writable and executable, or a writable
  row over the native bytes of an executable row. A guest write then changed the bytes behind
  an executable view.

## 2. Baseline reproduction

The new tests and a runtime probe were run against the unmodified sources (test sources
and fixture added, production sources at the baseline).

**Compile time.** `tests/integration/test_functions.py WritableCode` with the `.wcode` section
of the new `writable-code` fixture marked writable (`IMAGE_SCN_MEM_WRITE`):

| Path | Baseline result |
| --- | --- |
| Selected root in `.wcode` | Lift succeeded (exit 0) |
| Recorded direct callee | Lift succeeded |
| LEA register-call target | Lift succeeded |
| Guarded read-only-cell register-call target | Lift succeeded |
| Inferred leaf | Lift succeeded |
| Tail-jump target | Already rejected: `LIFT_UNSUPPORTED_CONTROL_FLOW`, "tail jump requires immutable target code" |
| Root in `.text` with `.text` writable | Lift succeeded |

Positive controls passed at baseline: every root lifts from the unmodified fixture, the
inspection report places every inventory function in the `r-x` `.wcode` section, an
unrelated writable data section does not restrict lifting, and relocation overlap keeps `ENTRY_RELOCATION_OVERLAP`.
The run ended `FAILED (failures=7)`: five inventory paths, the inventory-equality assertion
and the writable `.text` root.

**Runtime.** `tests/unit/runtime_memory.cpp` failed at its first new assertion:
`forge_rt_register_image(instance.get(), &mixed) == FORGE_RT_INVALID_ARGUMENT` (a W|X row was
accepted). A standalone probe against `forge_runtime` recorded the effect:

| Probe | Baseline | Corrected |
| --- | --- | --- |
| Register one row with READ\|WRITE\|EXECUTE over `mov eax, imm` bytes | `FORGE_RT_OK` | `FORGE_RT_INVALID_ARGUMENT` |
| Guest write of 42 to that row's first byte; first code byte afterwards (was `0xb8`) | Write `FORGE_RT_OK`; byte 42 | Not registered; byte `0xb8` |
| Register RX image, then an RW image over the same native bytes | Both `FORGE_RT_OK` | Second: `FORGE_RT_MAPPING_CONFLICT` |
| Guest write through the RW alias; byte behind the RX view | Write `FORGE_RT_OK`; byte 42 | Not registered; byte `0xb8` |

## 3. Admission-path inventory

Owners follow the [runtime boundaries](../runtime-architecture.md#runtime-component-boundaries)
and the MEM contract: REC is compiler recovery, MEM is the runtime address space.

| Mode × path | Previous | Corrected | Owner and location | Test | Result | Limitation |
| --- | --- | --- | --- | --- | --- | --- |
| Function lift and process artifact: selected root | Admitted | `ENTRY_WRITABLE_CODE`, no output written | REC `validateFunction`, `lift/recovery.cpp` | `WritableCode.test_writable_code_is_rejected_on_every_path` (`selected_root`), `test_writable_root_section_rejects_the_root`, `GuestProcess.test_writable_code_is_not_emitted` | Pass | — |
| Recorded direct callee | Admitted | `LIFT_UNSUPPORTED_CONTROL_FLOW` at the call site, target recorded | REC `validateFunction` through `validateCallee` | `direct_callee` subtest, `test_writable_code_is_not_emitted` | Pass | — |
| LEA register-call target | Admitted | Same as callee | REC `validateFunction` | `lea_register_target` subtest | Pass | — |
| Guarded read-only-cell register-call target | Admitted | Same as callee | REC `validateFunction` | `cell_register_target` subtest | Pass | — |
| Inferred leaf and leaf-return probe | Admitted | `LIFT_UNSUPPORTED_CONTROL_FLOW`, "inferred leaf requires immutable executable bytes" | REC `LeafRecovery::window`, `lift/leaf_recovery.cpp` | `inferred_leaf` subtest, `test_writable_code_is_not_emitted` | Pass | — |
| Tail-jump target | Rejected (`immutable()`) | Unchanged | REC `validateCallee` | `tail_target` subtest | Pass | — |
| Bounded-table targets, initializer and termination callbacks, import thunks, jump-table dispatch | Rejected (`immutable()`) | Unchanged. Recorded callback targets also pass through `validateFunction`. | REC, `lift/recovery.cpp`, `lift/jump_table.cpp` | Existing suites only | Pass (existing) | No new writable-section regression case. Their reference fixtures keep targets in `.text` beside roots, and this change does not edit reference fixtures. |
| Caller-side gates: IAT tail jump, import-thunk proof and register call in writable caller code | `LIFT_UNSUPPORTED_CONTROL_FLOW`, "mutable" | `ENTRY_WRITABLE_CODE` for the root. Every caller is a root, callee or leaf, so its own admission now rejects first. The caller-side gates stay as defence in depth. | REC | `guest_imports` `test_direct_iat_tail_boundaries`, `test_direct_import_thunk_proofs`; `guest_indirect` `test_validation_and_stability` | Pass (expectations updated for the new precedence) | Diagnostic code changes for these images. |
| PE-entry: recovered code in a writable executable section | `EXECUTABLE_UNSUPPORTED_STARTUP` | `ENTRY_WRITABLE_CODE` for the entry (region diagnostic first) | REC, then `validateExecutableSections`, `pe/pe.cpp` | `Readiness.test_writable_executable_sections` | Pass | Diagnostic code changes for this case. |
| PE-entry: unused writable executable section | `EXECUTABLE_UNSUPPORTED_STARTUP` (untested) | Unchanged, now tested | `validateExecutableSections` | `Readiness.test_writable_executable_sections` | Pass | — |
| Function modes: unrelated writable executable section | Admitted | Admitted. No compiled code depends on it, and the image plan gives it no row. | `image_memory.cpp` | `test_writable_code_does_not_restrict_other_code_or_data` | Pass | Region-specific policy, by decision. |
| Ordinary writable data beside code | Admitted | Admitted | — | `test_writable_code_does_not_restrict_other_code_or_data`, `write_data` root | Pass | — |
| Differential oracle expectation | No writable-code restriction | `SelectedFunction.writable_code` from independent section permissions, after DLL and relocation, before size | `tests/differential/lift_diagnostics.py`, `differential.py` | `test_differential.py` `test_writable_code_entry_diagnostic`, permission subtests | Pass | Leaf windows are not classified by the oracle. |
| Host `forge_rt_register_image` / `forge_rt_enter`: W\|X row | Accepted | `FORGE_RT_INVALID_ARGUMENT`, nothing claimed | MEM `validImage`, `core/address_space.cpp` | `runtime_memory.cpp` `testExecutableContent` | Pass | — |
| Host: executable and writable rows over the same native bytes in one descriptor | Accepted | `FORGE_RT_INVALID_ARGUMENT` | MEM `AddressSpace::admit` | `testExecutableContent`, `runtime_page_state.cpp` `checkExecutableAliases` | Pass | — |
| Host: writable image, heap or stack over bytes of a live executable view, and the reverse | Accepted | `FORGE_RT_MAPPING_CONFLICT`, records unchanged | MEM `AddressSpace::admit` | `checkExecutableAliases` (whole, partial and single-byte overlap; adjacent accepted), `testExecutableContent` (stack lent over code) | Pass | Instances are independent. Cross-instance aliasing stays a host contract. |
| Process artifact: executable row over a per-process writable copy | Accepted | `FORGE_RT_INVALID_ARGUMENT` | MEM `ProcessImage::bindRegions`, `core/process.cpp` | `runtime_process.cpp` `checkRegistration` | Pass | — |
| Process artifact: W\|X row | Accepted | `FORGE_RT_INVALID_ARGUMENT` | MEM `validImage` | `checkRegistration` | Pass | — |
| Guest write to an executable view (`forge_rt_write_guest`, scalar resolver, checked copies, service outputs) | Permission fault | Unchanged, now asserted with bytes unchanged | MEM view ceilings | `testExecutableContent` | Pass | — |
| `VirtualProtect` | Only exact read-write data sections | Unchanged | Win32 over MEM page state | Existing suites | Pass (existing) | — |
| TLS callbacks, SEH handlers | Not lifted in function modes; PE-entry rejects | Unchanged | REC, PE-entry startup | Existing suites | Pass (existing) | — |

## 4. Loaded-content coherence

The bytes Forge translates must be the bytes the guest would execute after loading. No new
code was needed:

- Admission rejects a root, callee or leaf whose extent overlaps a base relocation
  (`ENTRY_RELOCATION_OVERLAP`, or `LIFT_UNSUPPORTED_CONTROL_FLOW` for callees). The writable
  check runs after it, so existing relocation diagnostics keep their precedence
  (`test_unsupported_relocation_keeps_its_diagnostic`).
- Forge applies no other loader write to code: imports bind through data cells, and TLS and
  startup writes target data sections.
- Code read as data uses relocated image bytes, and only of immutable sections.

So the translated snapshot equals the loaded content at every guest base the artifact admits.

## 5. Compatibility

No structure, ABI or artifact version changed. At baseline the image planner emitted
executable rows only over non-writable template backing (`emitProcess` and the checked-row
plan in `image_memory.cpp`), so every artifact Forge produced still registers. The existing
`checkExecuteBoundary` unit case had aliased one backing as both RW and RX to test the
execute boundary. It now uses separate backings for that assertion, and the aliased form
moved to `checkExecutableAliases` as a rejected case. Hand-built descriptors that violate the
rules are rejected for every version.

## 6. Effects on other owners

- **CPU qualification.** The differential oracle (`lift_diagnostics.py`, `differential.py`) gains the
  `ENTRY_WRITABLE_CODE` catalogue entry and a writable-code entry restriction. Every active ordinary
  observation contract binds both files, so each of the thirteen is retained unchanged and gains one
  successor that binds the new observer sources. Its case, observations, inputs, manifest,
  definitions, comparison policy, scope and limitations are unchanged. The eighteen affected form
  contracts and the thirteen observation contracts each have one recorded transition in
  `qualification-baseline.json`. The transitions record review, not fresh execution. They need
  code-owner review, and the hosted gate must still supply fresh evidence.
- **BUILD evidence.** No change. The hermetic BUILD checks read frozen source fixtures, not the
  current `diagnostics.def`. A future BUILD capture of a compiler with this change needs its own
  reviewed source contract, as for any compiler change after BUILD.1a.

## 7. Validation

Commands ran from the repository root on macOS ARM64 with the pinned LLVM 23.1.5 tools, after
merging `main` at `bcf919a`.

| Command | Result |
| --- | --- |
| `make format-check` | Passed |
| `make lint` | Passed. `AddressSpace::admit` now exceeds the 80-line function-size advisory (86 lines): the alias check must run at this one publication boundary before any claim. |
| `ctest --preset dev -C Debug` | 72 of 74 passed. `build_provisioning` skipped by its own guard (exit 77). `compilation_scalability_summary` failed: see below. |
| `make test PRESET=release CONFIG=Release` | Same as Debug |
| `make sanitize` (ASan and UBSan on Forge's native targets) | Same as Debug; `compilation_scalability_summary` timed out at 30 s |

`compilation_scalability_summary` fails in the local sandbox, and fails identically on unmodified
`main` `bcf919a`. Ten BUILD.0c process-cleanup tests cannot signal a process group
(`SIGKILL process group: Operation not permitted`). The other 232 tests in that suite pass. This
change does not touch BUILD sources. Windows reference execution and the hosted `regression-gate`
were not run locally. They run in CI.

## 8. PATCH.2 handoff

See the [contract](../guest-memory-architecture.md#executable-content-stability-contract).
PATCH.2 compiles a validated derived snapshot. Its derived code is admitted by the same
recovery and registration rules as an original image, so PATCH.2 needs no write check of its
own. It must keep derived code in non-writable executable sections, bind BUILD identities to
the derived snapshot and introduce no runtime code mutation.
