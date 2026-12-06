# Multibyte NOP admission audit

## Status and scope

This audit establishes the [multibyte NOP admission contract](../lifting.md#multibyte-nop-admission).
It follows the review of [PR #48](https://github.com/RecastIR/forge/pull/48), which admitted
`66 2E 0F 1F /0` and required ModRM.reg 0 for that spelling only.

- **Audited revision:** `main` at [`8a4d8a11a6c237cb59d87a0e064e5eb439d2d297`](https://github.com/RecastIR/forge/commit/8a4d8a11a6c237cb59d87a0e064e5eb439d2d297).
- **Decoder:** the pinned LLVM 23.1.5 release, with Forge's configuration (`x86_64-pc-windows-msvc`, CPU `generic`).
- **Forge observations:** function lifting of each candidate at RVA `0x1000` of the generated `cfg.exe`, followed by `48 89 C8 C3`. This is the construction used by the lift suite. Both the audited revision and the contract change were built locally with LLVM 23.1.5 on Linux x86-64.

Each result below is **observed** (decoded or lifted in this audit) or **sourced** (stated by a vendor manual or LLVM source). Native ARM64 execution and Windows execution of the new differential case belong to the hosted CI run of the contract change. They are not claimed here.

## Consumers of the NOP classification

All decoded instructions enter Forge through one path: `decodeStep` and then `Discovery::trace` in [cfg.cpp](../../compiler/src/lift/cfg.cpp). Recorded functions, inferred leaves and whole executables all use it, through `RecordedCFG` and `discoverCFG`. `checkPrefix` was the only admission decision for NOPs. It accepted any decoded `NOOPW` after one `66`, and any `NOOPL` or `NOOPW` after one REX byte.

After admission, `isNoop` in [operands.h](../../compiler/src/lift/operands.h) classifies the step by opcode name. Seven consumers rely on it, so a NOP admitted there is transparent to each of them:

| Consumer | Effect of a NOP |
| --- | --- |
| IR lowering (`lift.cpp`) | Emits nothing |
| Inferred-leaf effects (`leaf_recovery.cpp`) | Has no register or stack effect |
| Call-input constants (`call_inputs.cpp`) | Preserves every tracked constant |
| Branch proofs (`branch_proof.cpp`) | Preserves registers, flags and image backing |
| Bounded-table recognition (`bounded_table.cpp`) | Skipped as padding when walking around a register CALL |
| Register-call producers (`cfg.cpp`) | Skipped when searching for the LEA that produces a call target |
| Call scanning (`recovery.cpp`) | Skipped when pairing a call with its producer |

## Decoder behavior

LLVM defines `NOOPL`, `NOOPW` and `NOOPQ` with format `MRMXm`, and their register forms with `MRMXr`. The `X` formats ignore ModRM.reg (**sourced**: [`X86InstrMisc.td`](https://github.com/llvm/llvm-project/blob/llvmorg-23.1.5/llvm/lib/Target/X86/X86InstrMisc.td)). The decoder therefore gives all eight ModRM.reg values the same opcode, and the disassembly text omits the field. `llvm-mc --disassemble -show-inst` prints `0F 1F 48 00` (`/1`) as `nopl (%rax)` and `NOOPL`, exactly like the `/0` form `0F 1F 40 00`.

The neighboring hint-NOP space shows why decoder classification is not architectural evidence (**observed**). LLVM 23.1.5 decodes `0F 18 /4` as `PREFETCHRST2`, `0F 18 /6` and `/7` as `PREFETCHIT1` and `PREFETCHIT0`, and `0F 1C /0` as `CLDEMOTE`. It rejects `0F 19`, `0F 1A`, `0F 1B`, `0F 1D`, the other `0F 1C` values and `0F 1E` without `F3`.

## Architectural sources

- The Intel SDM specifies NOP as `90` and `0F 1F /0` (`NOP r/m16`, `NOP r/m32`). Its recommended sequences use only `/0`, with and without `66`. [Intel SDM Vol. 2](https://cdrdv2-public.intel.com/671110/325383-sdm-vol-2abcd.pdf), NOP
- Opcodes marked Reserved-NOP may behave as NOP on some processors. Software should not use them or depend on their behavior. Intel SDM Vol. 2, Appendix A.1
- In 64-bit mode, the CS, DS, ES and SS overrides have no effect. Intel SDM Vol. 1, §3.3.7.1, and AMD APM Vol. 2
- REX.R is ignored when ModRM.reg is an opcode extension. Intel SDM Vol. 2, §2.2.1.2

Reserved encodings may execute as NOPs on current processors. That observation does not qualify them: later extensions have reassigned parts of the same space.

## Encoding matrix

The matrix crosses three prefix spellings with all eight ModRM.reg values. It uses seven memory addressings: `[rax]`, `[rax+disp8]`, SIB, SIB with disp8 and disp32, SIB-absolute `[disp32]` and `[rip+disp32]`. It also covers the register form. "Main" is the audited revision and "contract" is the change. Every row decoded successfully.

| Spelling | ModRM | LLVM opcode | Rows | Main | Contract |
| --- | --- | --- | --- | --- | --- |
| none | memory `/0` | `NOOPL` | 7 | Admitted | Admitted |
| none | memory `/1`–`/7` | `NOOPL` | 49 | **Admitted** | `LIFT_UNSUPPORTED_INSTRUCTION` |
| none | register, any | `NOOPLr` | 8 | `LIFT_UNSUPPORTED_INSTRUCTION` | Unchanged |
| `66` | memory `/0` | `NOOPW` | 7 | Admitted | Admitted |
| `66` | memory `/1`–`/7` | `NOOPW` | 49 | **Admitted** | `LIFT_UNSUPPORTED_INSTRUCTION` |
| `66` | register, any | `NOOPWr` | 8 | `LIFT_UNSUPPORTED_PREFIX` | Unchanged |
| `66 2E` | memory `/0` | `NOOPW` | 7 | Admitted | Admitted |
| `66 2E` | memory `/1`–`/7` | `NOOPW` | 49 | `LIFT_UNSUPPORTED_PREFIX` | `LIFT_UNSUPPORTED_INSTRUCTION` |
| `66 2E` | register, any | `NOOPWr` | 8 | `LIFT_UNSUPPORTED_PREFIX` | Unchanged |

The audit also found one more admitted spelling. One REX byte with W=0 (`40`–`47`), alone or after `66`, directly before `0F 1F`. Main admitted it for every ModRM.reg value, for example `41 0F 1F 43 7F` and `66 41 0F 1F 6C 00 00`. The contract keeps the `/0` forms and rejects the reserved ones. REX.W gives `NOOPQ`, which both revisions reject as an unsupported instruction.

These neighboring rows are unchanged on both revisions:

| Input | LLVM | Forge |
| --- | --- | --- |
| `2E`, `3E`, `26`, `36`, `64`, `65`, `67`, `F2` or `F3` before `0F 1F /0` | `NOOPL` with the segment or address size | `LIFT_UNSUPPORTED_PREFIX` |
| `2E 66`, `66 66`, `66 3E`, `66 2E 2E`, `66 66 2E` or `66 2E 41` before `0F 1F /0` | `NOOPW` | `LIFT_UNSUPPORTED_PREFIX` |
| `41 66 0F 1F /0`, where the REX byte does not precede the opcode | `NOOPW` | `LIFT_UNSUPPORTED_PREFIX` |
| `F0` before any NOP | `LOCK_PREFIX` alone | `LIFT_UNSUPPORTED_PREFIX` |
| `66 90`, `2E 90`, `F3 90` (PAUSE) | `NOOP`, `NOOP`, `PAUSE` | `LIFT_UNSUPPORTED_PREFIX` |
| `48 90`, `41 90`, `49 90`, `87 C0` | `NOOP`, `XCHG32ar`, `XCHG64ar`, `XCHG32rr` | `LIFT_UNSUPPORTED_INSTRUCTION` |
| `87 00`, `66 2E 89 01`, `8B 00` | genuine memory operations | Rejected as before |
| `0F 0D`, `0F 18` and `0F 1C` forms that LLVM decodes | prefetch and cache-line instructions | `LIFT_UNSUPPORTED_INSTRUCTION` |
| `0F 19` through `0F 1E` forms that LLVM rejects | none | `LIFT_INVALID_ENCODING` |
| 16-byte candidates with repeated `66` | none | `LIFT_INVALID_ENCODING` |

The lift suite covers truncation at the function end and branches into an instruction's interior. In this harness, a truncated candidate absorbs the following `48 89 C8 C3` bytes, so those rows are omitted here. One consequence did surface: `0F 1F` followed by `48` forms the reserved `0F 1F /1`, which the contract now rejects at that instruction.

## Decisions

- **Placement.** `checkMultibyteNop` sits beside `checkPrefix` in `Discovery::trace`. That is the single decode path, so every recovery mode inherits the decision, and `isNoop` stays the only semantic classification. The PR #48 spelling test no longer inspects ModRM.reg, so the requirement has one source.
- **Order.** Prefix admission runs first. A reserved form under an admitted spelling reports `LIFT_UNSUPPORTED_INSTRUCTION`, so the CS form now matches the unprefixed and `66` forms. A reserved form under an unsupported prefix still reports the prefix.
- **ModRM.reg location.** No legacy or REX prefix byte equals `0F`, so the first `0F` in a decoded `NOOPL` or `NOOPW` is the opcode escape. The check bounds-checks the escape, opcode and ModRM bytes and needs no general prefix parser.
- **REX forms.** The REX W=0 spellings were already admitted and are architecturally `0F 1F /0`. The contract keeps them rather than reduce admission without a demonstrated need. It neither adds REX support to the CS form nor admits REX.W.
- **Admission reduction.** Main admitted 98 reserved `0F 1F /1`–`/7` memory forms in the matrix, plus their REX variants. No fixture, test or compiler padding sequence relied on them. Repository fixtures use `/0` explicitly, and LLVM's padding emits only `/0`. The differential call-padding oracle in [build.py](../../tests/differential/build.py) now requires `/0` too.

Rejected alternatives:

- Narrowing `isNoop` alone would leave reserved forms admitted until lowering. The analyses that run before lowering would classify them inconsistently, and the diagnostic would be a generic unsupported operand form.
- Rejecting every REX-prefixed NOP would reduce admission of architectural `/0` encodings without evidence of a defect.
- Reporting reserved forms as invalid encodings would be wrong: they decode completely and are reserved, not malformed.

## Coverage

- **Lift suite** ([test_functions.py](../../tests/integration/test_functions.py)):
  - Each supported spelling (none, `66` and `66 2E`) is tested with all eight ModRM.reg values. The `/0` form uses five addressings, and each reserved value takes one of them in rotation.
  - The preserved REX spellings (`41`, `44` and `66 41`) are each tested at `/0` and with one reserved value. Sanitizer runs make every process start costly, which bounds the matrix.
  - Each admitted form must produce LLVM IR identical to single-byte `90` padding of the same length between CMP and JL. That shows no decorative register read, no mapping and no flag effect. Each reserved form must report `LIFT_UNSUPPORTED_INSTRUCTION` at its RVA with its opcode and full bytes. Inferred leaves and branches into the interior of each admitted spelling are covered too.
- **Executable readiness:** reserved replacements in an inferred leaf, a recorded function and the entry must fail at the replaced file offset and keep the previous output ([test_executable.py](../../tests/integration/test_executable.py)).
- **Differential:** `control_flow/multibyte_nop` executes each admitted spelling with decorative operands built from undefined RBX, R11 and R12, an absolute address, a far RIP-relative address and the live result ([cfg_cases.S](../../tests/differential/fixtures/control_flow/cfg_cases.S)). The native suite compares 272 vectors, and the unit suite checks the NOP block for memory operations and calls. The manifest's expected output and the native reference were checked locally against Unicorn 2.1.4 x86-64 execution of the assembled leaf. Wine, Windows and native ARM64 comparisons run in hosted CI.
