# CPU.3a support and admission inventory

Baseline: `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`. This is the merged
CPU.0/CPU.0a revision. Windows x64 long mode to macOS ARM64 is the only
implementation profile audited here. The machine-readable
[inventory](support-inventory.json) contains **49 bounded source categories** and
**39 committed source identities**. These numbers describe the audit, not the
number or percentage of supported or certified instructions.

## 1. What the inventory establishes

The categories cover the explicit integer, special-instruction and control-flow
selectors reachable in the audited lowering implementation. They are deliberately
not a Cartesian product of operation names, LLVM suffixes, widths and addressing
modes. For example, `integerInstruction` can parse a syntactically plausible
opcode name that the actual LLVM decoder never produces. Decoder realization,
prefix admission and program-context proofs still have to succeed. [Integer
selectors][integer] · [Byte/prefix admission][cfg]

Every row has a selector, widths, shared restriction IDs, source paths, available
test definitions and selected enabled fixture IDs. `admission_status=restricted`
means a source path admits some instances under the stated conditions;
`qualification_status=unknown` means this audit has not established *every
required observation for the entire category*. This does not erase narrower
historical observations or existing regression coverage. A fresh scoped pilot
receipt qualifies only its named observations, bytes, inputs, profile and
configuration; it cannot promote its enclosing category.

The remaining denominator includes actual byte-equivalence classes, register
aliases, immediate sign extension, address and prefix variants, initialization and
origin states, entry/call contexts, effect/fault boundaries and optimization
configurations. No certification percentage is defensible from this inventory.

An instruction-form claim should therefore identify **operation + encoding and
operand roles/widths + prefix semantics + address/effect class + admitted profile
and preconditions**. Qualification is attached to named observations of that
claim. Register number substitutions can share evidence after proving identical
alias/encoding behavior; a low-byte-to-high-byte change, 16-to-32-bit write,
register-to-memory change, or immediate sign-extension change creates additional
obligations. An individual concrete case always retains its original bytes.

## 2. Admission is a sequence of gates

| Gate | Baseline owner and actual meaning | What a successful gate does not establish |
| --- | --- | --- |
| Decode | `RecoveredFunctionGroup::Decoder` creates LLVM MC for `x86_64-pc-windows-msvc`, `generic`, empty feature string; `decodeStep` requires complete successful decoding. LOCK is joined only to the selected CMPXCHG form. | A recognized opcode is not an admitted Forge form or advertised CPU capability. |
| Bytes and operands | `checkPrefix`, `checkMultibyteNop`, `InstructionOperands` and form selectors check explicit prefix, register and address rules. Inferred leaves proactively validate integer operands; ordinary recorded bodies validate operands through analysis and lowering consumers. | A suffix match is not a complete valid encoding or accepted program. |
| CFG and recovery | Recorded/inferred function windows, instruction boundaries, direct-call groups, bounded indirect mechanisms and import ownership constrain reachable paths. | An individual instruction cannot be called supported independently of its required context. |
| Proof transfer | `group_analysis`, `call_flow`, `branch_proof` and `call_inputs` derive defined bits/flags, origins, addresses, possible targets and normal-return effects. | A value fact is not a complete architectural execution snapshot. |
| Lowering | `Translator` consumes proven register/flag inputs, applies `IntegerSemantics`, and constructs memory/call/continuation checks. Unknown forms still reject here. | LLVM verifier success is structural validity, not semantic equivalence. |
| Memory and execution | `GuestMemory`, execution checks and the runtime apply current bounds, permissions, initialization, origin and protected-return rules. | Mapping retained backing does not grant new access or resumption authority. |
| Executable admission | `generateExecutableIR` and `validateExecutableStartup` additionally check PE entry/layout, TLS/unwind restrictions, reachable handlers, all eager imports and loader-written/header conflicts. | Function admission does not imply that the surrounding Windows executable can run. |

Sources: [decoder/recovery][recovery], [CFG][cfg], [operands][operands],
[leaf restrictions][leaf], [group proof][group], [call proof][call],
[lowering][lowering], [memory][memory], [executable requirements][executable].

## 3. Material boundaries within mnemonic families

The complete rows are in the JSON inventory; the following distinctions are
especially easy to lose in a mnemonic-based report.

| Family | Admitted source boundary | Excluded or separately required behavior |
| --- | --- | --- |
| MOV | Register/immediate and selected scalar load/store forms at 8/16/32/64 bits; narrower extension forms; special `MOVSX32rm32`. | Absolute no-base/no-index memory, generic segment forms and generic source/destination-width products. |
| ADD/SUB | Register/immediate plus load, memory-register and selected memory-immediate forms. | Generic LOCK arithmetic; implicit claims of atomicity. |
| ADC/SBB | Register/immediate forms with valid incoming CF. | Memory variants; reading an undefined carry. |
| CMP | Register forms; memory only `CMP32rm`, `CMP16mi`, `CMP32mi8`, `CMP64mi8`. | `CMP16mi8` and `CMP32mi` are explicit neighboring exclusions, despite the same mnemonic. |
| IMUL | Two-register 16/32/64-bit forms and `IMUL64rm`; CF/OF defined. | Immediate and one-operand multiplication, other memory widths, consumption of undefined ZF/SF/PF/AF. |
| XOR | Register/immediate and `XOR32rm`. | `XOR64rm` and generic memory forms; LAHF after XOR because AF is undefined. |
| SHL/SHR/SAR | Register operands, one/immediate/CL counts. Masked zero, effective one and other counts are distinct claims. | Memory shifts, rotates, treating variable-count OF/AF as defined. |
| SETcc/CMOVcc | Register SETcc and register-register CMOV16/32/64 for the sixteen predicates, with required flags available. | Memory forms; implicit validity of both undefined operands. |
| Stack | 64-bit PUSH register/immediate, POP register and LEAVE under checked stack and continuation rules. | Other widths, stack changes in inferred leaves, general fault restart. |
| REP | Exactly `f3 48 ab` (`REP STOSQ`); zero count and committed qword progress are distinct. | Generic repeated operations, other STOS widths, restart/retry certification. |
| Atomic forms | `LOCK CMPXCHG64rm` and implicit-atomic `XCHG64rm`, requiring aligned guest and host addresses. | Other widths, unlocked CMPXCHG, explicit LOCK XCHG, unaligned atomics, a general shared-memory guarantee. |
| GS access | Exact managed-primary-thread `MOV r64, GS:[0x30]` shape. | General TLS or segment emulation. |
| NOP | `90`, validated `0f 1f /0` memory spellings and selected prefix variants including the padding `66 2e` exception. | Reserved `/1..7`, arbitrary ignored-prefix combinations, data accesses from a memory-looking NOP. |
| Calls and branches | Near direct transfers and explicit proved import/register/table patterns. | Arbitrary indirect/far transfers, RET immediate/far return and general exception resumption. |

These boundaries come from [integer selectors][integer], [operands][operands],
[CFG/prefix checks][cfg], [special step predicates][step], [lowering][lowering]
and [atomic alignment][memory]. The inventory names existing tests without
claiming that every row/width/address combination appears in those tests.

## 4. Where semantic agreement must be maintained

The implementation already shares `IntegerInstruction`, `RegisterView`, address
decoding, `writesRegister`, cancellation classification and `flagEffect` across
analysis and lowering. This is useful reuse; a second CPU state or universal IR
is not required for the audited consumer. Nevertheless, shared helpers do not
eliminate these separate semantic interpretations:

1. **Defined flag transfer and flag value generation.** `flagEffect` and
   `IntegerSemantics` must agree on preserved, generated and undefined flags,
   especially zero/variable shifts and carry operations. Existing
   `checkFlagAvailability` tests compare availability across incoming masks;
   constant-value and independent execution checks establish different claims.
   [Semantic implementation][integer] · [unit checks][unit]
2. **Register bits, defined masks and byte origins.** `RegisterView::writeMask`,
   `recordWrite`, `storeView` and saved-value paths separately represent the
   consequences of partial writes. Sequence tests need a later full-register
   observation and, for opaque saves, return/origin validation. [Register
   views][views] · [group summaries][group] · [lowering][lowering]
3. **Proof arithmetic and emitted arithmetic.** `branch_proof` uses APInt
   comparison and bounded MOV/SUB/CMP facts, `call_inputs` has a smaller argument
   fact transfer, and `group_analysis` propagates symbolic addresses. They
   intentionally track different facts, but widths, cancellation, invalidation,
   relocation bases and caller joins must agree with emitted code. A proof that
   incorrectly removes a branch can bypass an otherwise correct lowering path.
   [Branch proofs][branch] · [call inputs][inputs] · [address proof][group]
4. **Special instructions across summary, address tracking and emission.**
   Stack, REP, atomics, calls and DF have hand-written handling in several owners.
   The REP zero-count path and PUSH/LEAVE effects before a terminal fault deserve
   explicit sequence observations. This is an audit risk, not a reproduced new
   production defect. CPU.2/EXEC own state/effect meaning; CPU.4/MEM own applicable
   memory-event behavior. [Group analysis][group] · [lowering][lowering]
5. **Admission facts versus final executable readiness.** Source analysis,
   lowering and executable import/startup admission answer different questions.
   A qualification case must retain the gate reached and reason for rejection,
   rather than report any successful analysis as executable support.
   [Executable checks][executable]

No production defect was proved solely by this inventory. No production selector,
test expectation or gate was changed. The separate pilot's actual receipts take
precedence over an expected admission annotation for its exact byte sequence.

## 5. Reproduction and applicability

From the repository root:

```sh
python3 -B docs/research/guest-instruction-qualification/inventory.py
```

The checker uses the existing `evidence_revisions.History` to verify all 39
committed blobs, SHA-256 values, byte/line counts, unique category IDs, restriction
references, enabled fixture IDs and truthful status/count accounting. It compares
the audited source scope with HEAD and fails if that scope changed. Use
`--target 34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f` to check historical integrity
after a later implementation change. Missing history remains missing evidence.

This checker does not regenerate production selectors or prove the hand-reviewed
semantic mapping. Source equality is only applicability of the audit, and does
not establish equal toolchains or requalification. The JSON is a research
inventory, not a new execution manifest or CPU plugin interface.

[integer]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/integer.cpp
[cfg]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/cfg.cpp#L43-L218
[recovery]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/recovery.cpp#L1484-L1533
[operands]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/operands.cpp#L14-L206
[leaf]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/leaf_recovery.cpp#L54-L100
[group]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/group_analysis.cpp
[call]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/call_flow.cpp
[lowering]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/lift.cpp#L184-L584
[memory]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/memory.cpp#L35-L209
[executable]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/executable.cpp#L238-L347
[step]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/cfg.h#L57-L84
[unit]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/integer.cpp#L52-L110
[views]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/operands.h#L10-L17
[branch]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/branch_proof.cpp#L102-L176
[inputs]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/call_inputs.cpp
