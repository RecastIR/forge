# Lifting Windows binaries

Forge uses LLVM 23 MC to decode x86-64 instructions, lowers supported
forms explicitly to LLVM IR, and uses LLVM’s AArch64 backend for native
ARM64 code. Function mode publishes verified LLVM IR. Executable mode
starts at the PE header entry and builds a macOS Mach-O.
See the [compiler architecture](program-architecture.md#current-architecture)
and [CLI reference](cli-reference.md#commands-and-options).

## Function lifting

Function lifting takes an AMD64 PE32+ EXE and an exact unwind-backed
function start accepted by [discovery](inspection.md#function-discovery).
The selected range must be file-backed, at most 64 KiB, and free of code
relocations and other known loader writes. Recovery follows supported
statically resolved calls, including recursive calls to eligible recorded
functions and calls to [validated inferred leaves](program-architecture.md#recovering-a-called-leaf-without-unwind-metadata).
A call into a decoded instruction produces `LIFT_INVALID_CALL_TARGET`
regardless of the order of the functions in the PE.

The default register-state interface uses seven in-place register slots.
`--signature 'i64(i64,i64)'` adds an import-free native wrapper with two
integer arguments and an integer result. For a group that reaches a native
service, select the typed entry with `--runtime` for scalar services or
`--checked-memory` for services that access guest buffers.

- [Function entry ABI, guest stack, and call frames](program-architecture.md#guest-stack-memory)
- [PE image memory, relocation, and backing limits](program-architecture.md#pe-image-memory)
- [Runtime-enabled entry and checked buffers](runtime-architecture.md#12e--windows-x64-abi-bridge)
- [Build and link a runtime-enabled function](../runtime/README.md#link-a-lifted-windows-function)

### Lift and run a function

From a [provisioned development build](getting-started.md#prepare-the-development-build),
select the [LLVM tools](building.md#llvm-and-host-tools) so `LLVM_CONFIG`
points to `llvm-config`. The fixture generator compiles
[add.c](../tests/fixtures/add.c) and adds a PE unwind record for the leaf.
Forge lifts the five-byte function at RVA `0x1000`. The native harness reads
pairs of hexadecimal integers and prints each result in hexadecimal.

```sh
make fixtures
llvm_bin="$("$LLVM_CONFIG" --bindir)"
build/dev/forge analyze build/dev/fixtures/Debug/add.exe --functions
build/dev/forge lift build/dev/fixtures/Debug/add.exe --rva 0x1000 \
  --signature 'i64(i64,i64)' --output build/dev/add.ll
"$llvm_bin/opt" -passes=verify -disable-output build/dev/add.ll
"$llvm_bin/llc" -filetype=obj build/dev/add.ll -o build/dev/add.o
"$llvm_bin/llvm-readobj" --file-headers build/dev/add.o
xcrun clang++ -arch arm64 -std=c++20 tests/support/native_harness.cpp build/dev/add.o -o build/dev/add-harness
printf 'a 14\nffffffffffffffff 1\n' | build/dev/add-harness
```

The object reports `Mach-O arm64`. The harness prints `1e` and `0` for 10 + 20 and
−1 + 1. It accepts empty input and reports failure for an incomplete pair or an
input or output error.

### Supported x86-64 forms

| Supported x86-64 forms | Semantics |
| --- | --- |
| MOV, MOVZX, MOVSX, MOVSXD | Register views share their 64-bit parent. Byte and word writes preserve the other bits, including writes to AH, BH, CH and DH. All sixteen GPRs have low-byte, word, doubleword and quadword views. Doubleword writes clear the upper half. Extension instructions read the encoded source width. MOV loads bytes, words, doublewords and quadwords from the stack or supported PE image memory. Stack and writable image stores accept registers and immediates. A quadword immediate store sign-extends its encoded 32-bit immediate. MOVZX and MOVSX accept supported memory sources. MOVSXD loads a doubleword into a 32- or 64-bit destination. The 32-bit form clears the upper half of its parent. The 16-bit destination form is unsupported. |
| ADD, ADC, SUB, SBB, CMP, INC, DEC, NEG | Arithmetic wraps at 8, 16, 32 or 64 bits. CF represents unsigned carry or borrow, OF signed overflow, and AF carry or borrow between bits 3 and 4. INC and DEC preserve CF. CMP only updates flags. Comparing a scratch register with itself sets ZF and PF and clears CF, SF, OF and AF even on first use. SBB of a register with itself produces zero or all ones according to incoming CF. Both idioms require identical register views. |
| AND, OR, XOR, TEST, NOT | Logical results define ZF, SF and even low-byte parity, clear CF and OF, and leave AF undefined. TEST only updates flags. NOT preserves all flags. Same-register XOR and SUB can define zero even on first use of a scratch register. |
| Two-operand IMUL | At 16, 32 and 64 bits the low product is stored. The 64-bit form also accepts a memory source. CF and OF indicate whether the signed product fits. The other four flags become undefined. |
| Three-operand IMUL32rri | Exactly a dword register source and full encoded imm32 produce a zero-extended dword destination. The old distinct destination is not read. CF/OF indicate signed i32 overflow; SF/ZF/AF/PF are unavailable. Neighboring forms are not added. [A1.CPU.1 acceptance and qualification status](research/application-workloads/a1-cpu1/README.md). |
| SHL/SAL, SHR, SAR | Counts of one, an immediate byte or CL use the x86 five-bit mask (six for 64-bit operands). Effective zero preserves flags. Nonzero counts define ZF, SF and PF and invalidate AF. Only a single-bit shift defines OF. SHL and SHR invalidate CF at or beyond the operand width. |
| REP STOSQ, CLD, STD | The 64-bit-address `F3 48 AB` form stores RAX at guest RDI once per RCX count. DF selects a stride of +8 or −8 and starts clear on external entry. A zero count consumes neither RDI nor RAX. A nonzero count requires a concrete RDI and eight initialized RAX bytes on the executed path. A stack destination can preserve opaque saved-register bytes. Each completed qword advances RDI and decrements RCX before the next checked access. The six arithmetic flags are preserved. Forge checks that DF is clear on function return and at native service calls. |
| LOCK CMPXCHG m64,r64 and XCHG m64,r64 | Use a sequentially consistent exchange on checked, readable and writable memory. CMPXCHG sets comparison flags and returns the previous value in RAX. Memory XCHG returns the previous value in the register and preserves flags. This implementation requires eight-byte alignment of the guest address and native backing. A managed run reports an unsupported access on an unaligned operand. |
| SETcc, CMOVcc, LAHF | All sixteen conditions use the architectural flags. SETcc writes a byte. Register-source CMOVcc selects at 16, 32 or 64 bits. A 32-bit CMOVcc clears the upper half on either outcome. LAHF packs SF, ZF, AF, PF and CF into AH. |
| JMP rel8, JMP rel32 outside a recorded function | A direct jump transfers the live guest frame to an eligible unwind-backed guest entry or a validated linker import thunk. A normal return resumes the original caller. [Tail-transfer recovery](program-architecture.md#direct-tail-transfers) |
| CALL rel32, resolved CALL r64, RET | A validated call enters an eligible unwind-backed function or a validated inferred leaf in the same executable. PE-entry recovery also accepts an [adjacent load from a proven writable local cell](program-architecture.md#writable-local-pointer-cells) targeting a recorded function. Plain RET returns to the matching guest caller. The [guest stack contract](program-architecture.md#guest-stack-memory) describes the call frame, ABI checks and return-address protection. |
| CALL qword ptr [RIP + disp32] | In an eligible caller, an exact ordinary IAT slot can call a validated native binding. The [runtime bridge](runtime-architecture.md#12e--windows-x64-abi-bridge) describes function-level and process services and the requirements for checked guest pointers. |
| CALL r64 through a saved import | At managed PE entry, a [qword stack save and reload](program-architecture.md#stack-saved-ordinary-imports) can carry an ordinary IAT binding. The live target must match the checked slot before the return push. |
| PUSH, POP, LEAVE | Register pushes and pops transfer eight bytes. Immediate pushes sign-extend the encoded byte or doubleword. PUSH RSP stores its old value. POP RSP installs the popped value. LEAVE sets RSP to RBP and pops the previous RBP. These instructions preserve flags. |
| Memory arithmetic and conversions | ADD and SUB support register or immediate updates to 8-, 16-, 32- and 64-bit memory destinations and register destinations with a memory source. INC and DEC update memory at the same four widths and preserve CF. Supported comparisons include a 16-bit memory operand with a full 16-bit immediate (`66 81 /7 iw`), 32- and 64-bit memory operands with a sign-extended byte immediate, and `cmp r32, dword ptr [mem]`. XOR also supports a 32-bit register destination with a memory source. A read-modify-write reads the original bytes before storing the wrapped result. CMP only sets flags. CWDE sign-extends AX into EAX and CDQE sign-extends EAX into RAX. The unprefixed one-byte NOP and the [admitted multibyte NOPs](#multibyte-nop-admission) have no operand or flag effects. |
| Bounded table CALL | A forward loop may load an aligned slot into a register, skip NULL, and call the loaded value. A persistent-cursor walk reloads a writable cursor cell after each call and ends at the first NULL slot. Reverse constructor loops read the live slot at the call. Each site dispatches only to its recovered targets. [Pointer-table call contract](program-architecture.md#bounded-indirect-calls-through-pointer-tables) |
| Bounded table JMP | In an unwind-backed function, an unsigned range check, RIP-relative base, indexed signed dword load and ADD can prove the destinations of a register JMP. This includes exact AL zero extension and, at managed PE entry, a checked reload of the same live RIP-relative dword. The out-of-range edge and duplicate table entries retain their guest semantics. [Jump-table contract](program-architecture.md#bounded-indirect-branches) |
| LEA, direct JMP/Jcc, plain RET | LEA accepts a 64-bit base/index expression and a 32/64-bit destination. Short and near jumps can target any reachable instruction boundary in the selected function, including its entry. Loops, shared continuations, and multiple return sites use explicit LLVM terminators. |

Register and applicable immediate arithmetic forms use LLVM MC's decoded operands.
Forge decodes reachable paths from the entry and rejects conflicting instruction
boundaries, out-of-range transfers, and fallthrough beyond the function. Bytes
skipped by every edge may contain data or invalid encodings.

A register or flag read requires the observed bits to be defined on every
incoming path. If the proof fails, the lift diagnostic identifies the
consuming instruction’s RVA, opcode, and bytes. See the
[register and flag proofs](program-architecture.md#register-and-flag-proofs)
for joins, shifts, and conditional moves.

The operand-size prefix selects verified 16-bit forms. REP and LOCK are accepted
for the string store and compare-exchange forms listed above.

Multibyte NOPs follow the [admission contract](#multibyte-nop-admission) below.

Unsupported forms
include other prefixed string and atomic updates, memory-operand and 16-bit
PUSH/POP, writable executable sections, unmanaged heap access, other
memory-indirect calls, virtual dispatch, other indirect branches, indirect and
recursive inter-function tail jumps, division, other multiply forms, rotates, and
SIMD. Every lift mode rejects code recovered from a writable executable section: a
selected function reports `ENTRY_WRITABLE_CODE`, and an ordinary callee or inferred
leaf reports `LIFT_UNSUPPORTED_CONTROL_FLOW` at its call site. Specialized table
and callback paths retain their `LIFT_INVALID_CALL_TARGET` diagnostics. The
[independent target observer](diagnostics.md#independent-writable-target-observations)
checks the destination separately from the eligible diagnostic-owning caller.
Function and embedded-process admission remain region-specific; PE-entry also
rejects otherwise unused writable executable sections. [Executable-content
stability](guest-memory-architecture.md#executable-content-stability-contract) · [Called leaf recovery
rules](program-architecture.md#recovering-a-called-leaf-without-unwind-metadata) ·
[Intel instruction
reference](https://cdrdv2-public.intel.com/671110/325383-sdm-vol-2abcd.pdf)

### Multibyte NOP admission

LLVM MC decodes every ModRM.reg value of `0F 1F` as `NOOPL` or `NOOPW` because its
NOP definitions ignore that field. The decoded opcode therefore does not establish
an architectural NOP. The SDM specifies the multibyte NOP as `0F 1F /0`. The other
ModRM.reg values are reserved hint-NOP space, which later extensions have partly
reassigned. Execution on one processor does not qualify such an encoding.

CFG discovery applies this contract to every decoded instruction. Function lifting,
inferred-leaf recovery and executable recovery therefore agree. Prefix admission runs
first, so a reserved form under an unsupported prefix reports the prefix.

| Encoding | Decoded as | Outcome |
| --- | --- | --- |
| `90` | `NOOP` | Admitted |
| `0F 1F /0`, memory form | `NOOPL` | Admitted |
| `66 0F 1F /0`, memory form | `NOOPW` | Admitted |
| `66 2E 0F 1F /0`, memory form, in that prefix order | `NOOPW` | Admitted. LLVM's ten-byte padding is `66 2E 0F 1F 84 00 00 00 00 00`. In 64-bit mode the CS override has no effect. |
| One REX byte with W=0 (`40`–`47`) directly before the unprefixed or `66` form | `NOOPL`, `NOOPW` | Admitted, as before this contract. REX.B and REX.X select only decorative registers. REX.R does not extend a ModRM.reg opcode extension. |
| `0F 1F /1` through `/7` under any admitted spelling | `NOOPL`, `NOOPW` | `LIFT_UNSUPPORTED_INSTRUCTION`, reserved multibyte NOP encoding |
| REX.W (`48`–`4F`) | `NOOPQ` | `LIFT_UNSUPPORTED_INSTRUCTION` |
| Register form (ModRM.mod 11) | `NOOPLr`, `NOOPWr` | `LIFT_UNSUPPORTED_INSTRUCTION`, or `LIFT_UNSUPPORTED_PREFIX` after `66` |
| `2E 66`, repeated `66`, another segment override, a CS-only form, REX after `2E`, `67`, `F2`, `F3` or LOCK | Various | `LIFT_UNSUPPORTED_PREFIX` |
| `66 90`, PAUSE (`F3 90`) and REX forms of `90` | Their own identities | Rejected with their existing diagnostics |
| Truncated within the opcode or operand bytes, or longer than 15 bytes | None | `LIFT_INVALID_ENCODING` |

An admitted NOP's operand is not a data access. The NOP reads no guest memory or
register, requires no mapping or defined register value, and preserves all registers
and flags. Forge keeps its full decoded extent, so a branch into its interior is
rejected. Before this contract, Forge also admitted `0F 1F /1` through `/7` without a
CS override. The reserved CS form already failed, with `LIFT_UNSUPPORTED_PREFIX`.
[Encoding matrix and sources](research/multibyte-nop-admission.md) ·
[NOP regressions](../tests/integration/test_functions.py) ·
[Differential fixture](../tests/differential/fixtures/control_flow/cfg_cases.S)

## Standalone executables

Follow [Getting started](getting-started.md#run-a-native-executable) to
build and run the bundled CRT-free console fixture. These are the input
requirements for `lift --executable`.

The input is an AMD64 PE32+ console or GUI-subsystem image with standard section
and file alignment. Sections must occupy adjacent aligned RVAs in section-table
order. A section with raw data must declare a nonzero virtual size. Forge rejects
embedded application manifests, required load-time signature verification, load
configuration, delay or bound imports, and writable sections marked executable or
shared. Ordinary resources such as icons can be present.

Every eager import needs a supported function binding or a supported DLL data
export, including imports used only by error paths. Its header entry RVA must
exactly match an eligible unwind-backed function in a complete AMD64 exception
directory. The entry can be unexported. Each reachable call must resolve through
the existing recovery rules or bind to a supported native service.

Startup supplies a Windows x64 stack. A returning entry must define RAX. An entry
or nested helper may also end the process through the imported `ExitProcess`.
Entry code that reads unspecified input registers is rejected. The launcher
supplies an ASCII Windows command line and process-owned guest storage.

PE TLS startup, managed (CLR) images, general DLL loading, cross-module guest calls, executable-memory modification, and Windows exception dispatch remain unsupported.

See the [conventional MinGW startup results](../tests/differential/fixtures/startup/README.md#startup-comparison-results)
for the recorded blockers and comparison outcomes. These fixtures track
progress toward wider compatibility.

### Native compilation

Forge verifies the process module, runs the configured LLVM 23 `opt` O2
pipeline and `llc`, and invokes `xcrun` with the macOS SDK to link the active
Forge startup and runtime archives with the native C++ driver. These tools
and archives must be available at compile time. Forge checks the linked
artifact’s architecture, executable type, and macOS platform before
replacing the output file. See the [readiness report](diagnostics.md#executable-readiness)
and [guest PE headers contract](program-architecture.md#standalone-pe-headers).

### Execution and termination

Guest writes go to the selected inherited streams. For a guest return or
an explicit `ExitProcess` call, the host exits with the low eight bits of
the guest result. Startup or execution failure exits 125 with a diagnostic
on stderr. Normal completion adds no diagnostic. See the
[runtime lifecycle](runtime-architecture.md#12f--process-lifecycle-integration)
for full selected-root results and fault handling. The standalone adapter maps
its admitted run result to host process status under the current single-chain
profile. This does not establish complete Windows process-termination semantics.
[CI.4c](research/entry-lifecycle-semantics.md) records documented raw-entry and
thread-exit hypotheses; its retained native/Wine lifecycle observations remain
pending. Selected-function returns keep their full width.

The profile-specific boundary is accepted under **INT2-D06**, approved on
**2026-12-09 (EST)** in the
[maintainer decision](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576).
The [runtime completion contract](runtime-architecture.md#int2-accepted-completion-and-retirement-contract)
owns its normative requirements. This acceptance supplies no missing CI.4c
C02–C04 observations and changes no standalone adapter or public ABI.
