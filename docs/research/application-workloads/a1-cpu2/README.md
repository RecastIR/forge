# A1.CPU.2 — exact memory operands

**Implemented and CPU-D9 qualified in the maintainer-triggered third ordinary run.**
This change admits only AND32mi, CMP32mr, CMP32mi, CMP64mi32 and OR32rm. It does
not qualify the zlib application or start A1.2. The five instruction claims are
listed below; their statuses are derived by the existing CPU-D9 evaluator.
The maintainer approved both published candidates and their contract transitions.
All three ordinary run outcomes are retained. The [qualified producer record](qualification.md)
establishes all five instruction claims and all nineteen previously required
claims; both earlier failed runs remain unchanged.

The inspected integration base is `d180526b10b5eab2ec470d9bc9688802b03aa2af`.
A1.CPU.1's accepted publication is `89df75344d55374f1735dd65ab166b4727455cef`,
with qualified producer `266b3377029bb005b3edf36969c9b497425c5a00` and
[ordinary run 48685094788](https://github.com/RecastIR/forge/actions/runs/48685094788).
That historical success does not qualify changed sources. Original A1.1 and
A1.CPU.1 ledgers and all 314 historical observation-contract objects are retained.
The first production implementation commit is
`5e3f941` (full identities and later producer/publication boundaries are in the
[validation record](validation.md)).

## Exact scope and original sites

| LLVM form | CPU-D9 instruction claim / acceptance record | Original Debug sites (RVA) |
| --- | --- | --- |
| AND32mi | [x86-64.and.m32-imm32](and32mi.md) | 19bc |
| CMP32mr | [x86-64.cmp.m32-r32](cmp32mr.md) | 15d8 |
| CMP32mi | [x86-64.cmp.m32-imm32](cmp32mi.md) | 19d7, 19ed, 1a55 |
| CMP64mi32 | [x86-64.cmp.m64-imm32](cmp64mi32.md) | 1c61 |
| OR32rm | [x86-64.or.r32-m32](or32rm.md) | 1a03, 1a8b, 1e74 |

[The new byte inventory](evidence/inventory.json) binds every original site,
operand, encoding and edge to the original PEs. Both selected roots are `0x1530`.
Debug remains SHA-256
`bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f`;
Release remains
`cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f`.
No upstream zlib, driver, workload corpus or optimization setting changes.

## Decoded operands and ownership

Pinned LLVM MC **23.1.5** supplies these explicit operand layouts. `M` denotes
`[base register, immediate scale, index register, signed disp32, segment register]`.
The existing address decoder validates 64-bit GPR/RIP addressing, scale, absent
register markers, segment/address-size restrictions and effective-address origin.

| Form | Raw encoding | MC operands | Immediate representation | Memory access |
| --- | --- | --- | --- | --- |
| AND32mi | `81 /4 id` | `M, imm` (6) | unsigned decoded 32-bit pattern | read + write 4 bytes |
| CMP32mr | `39 /r` | `M, src32` (6) | none | read 4 bytes |
| CMP32mi | `81 /7 id` | `M, imm` (6) | unsigned decoded 32-bit pattern | read 4 bytes |
| CMP64mi32 | `REX.W 81 /7 id` | `M, imm` (6) | signed decoded int32, extended to 64 | read 8 bytes |
| OR32rm | `0B /r` | `dst32, tied-dst32, M` (7) | none | read 4 bytes |

MC descriptor definitions are zero for the memory-destination forms, one for OR;
all implicitly define EFLAGS. OR's two explicit dword registers must match and
its previous destination is consumed. Raw instruction bytes, not assembler
mnemonics alone, establish full imm32 encodings. Twelve actual decoder specimens
cover all distinct workload encodings, sign-bit immediates and extended indexed
registers. Controls remove/add operands, change kinds, scales, displacement and
immediate ranges, use invalid/wrong-width registers and break the tied OR input.
Existing unsupported neighboring widths, opcode 83 AND, segment/address-size and
LOCK-prefix refusals remain. Already supported CMP16mi/short-immediate forms and
IMUL32rri retain their contracts.

Production changes are limited to exact classifier extensions and operand-layout
validation before architectural analysis and emission. `Translator::memoryArithmetic`
continues to load/discard CMP results and to use `GuestMemory::modify` for AND.
The register-memory path reads OR's old destination and uses the existing dword
writer, which clears the parent upper half. The existing logical/subtraction flag
owner supplies CF/OF/SF/ZF/PF and all six CMP flags; logical AF remains unavailable.
There is no second emitter, resolver or flag implementation.

## Proof and checked-memory integration

The existing register initialization, write-mask, concrete/opaque stack byte,
stack-origin/address-fact, effective-address, call/return and flag-join mechanisms
remain authoritative. Compare forms perform no memory or source-register stores.
AND requires concrete readable/writable bytes before its single checked RMW.
All admitted PE backing is readable; a write-only PE route is not added. Runtime
memory-owner controls separately cover read-permission denial for registered
regions. Read-only PE data is exercised for CMP and OR, and rejected for AND.

The ordinary fixture has 130 explicit operand/route vectors and 22 scalar
projections per vector. It observes all fifteen initialized GPRs, defined flags,
RSP equality, the complete affected/source qword, both adjacent qword sentinels,
and signed/unsigned conditional consumers. Stack and writable-image vectors are
separate; immutable-image vectors exist for all read-only forms. The helper saves
state before flag/observation clobbers; its instructions are dependencies, not
additional qualified forms. Exact linked-byte inventory contains 260 sites over
the two fixture configurations. Independent integer formulas reject reversed
CMP32mr operands and zero-extension of negative CMP64mi32 immediates.

The 24-export proof fixture adds AF refusal, restoration by a later defining CMP,
join refusal, defined consumers, uninitialized OR destination/register/address
refusal, immutable writes and unsupported encoding/prefix controls. AND readback
and preservation through later operations are included. No exhaustive sequence
campaign is claimed.

Five new families in the existing managed-memory owner each have 13 inputs:
stack/image success, applicable read-only access or denial, unmapped/overflow,
protected return, first/later uninitialized byte, mapped-tail/stack boundary,
public outcome parity and accessible-cross-row rejection. P1/P2 retained stack
bytes establish prior-write preservation and following-store suppression. Fault
destinations and flags are unavailable. First-invalid-byte reporting and permission
precedence follow existing contracts. No generated guard trap is resumed; cleanup
and the primary fault are separate observations.

The independent memory reference extends the same owner with v3: 31 cases
(17 original plus 14 exact new-form stack/image success effects) and the original
five executed mutations. v1 and v2 interpretation remain available with their
original inventories. Only the explicitly recognized new producer can bind the
expanded managed catalog. Current instruction qualification reopens ordinary and
managed owner evidence together; absent or failed memory evidence cannot be
replaced by scalar success.

## Contract transition and publication boundary

[Original approved transitions](contract-transitions.json) contain **19 successors**
(the qualified IMUL, thirteen ordinary claims and five managed claims), **10 new
observation contracts**, and every affected form digest. Existing semantic inputs,
obligations and reference strengths remain unchanged in successors. All old objects
remain immutable. The five new claims are `kind: instruction`, each with six
ordinary and four managed required obligations. Required observations include
Debug/Release Windows x64, Wine, macOS ARM64 baseline/O2, and managed Dev/Sanitize
baseline/O2 plus its independent contract reference. Supplemental Linux evidence
cannot fill these cells. The hosted gate explicitly selects each new form and
retains every original required selection.

Potential A1.EXEC.1 overlaps are `.github/workflows/ci.yml`, `tests/CMakeLists.txt`,
`tests/fixtures/image.s`, and shared qualification/memory-observer source bindings.
`test_process.py`, runtime backing/lifecycle, workspace transfer and
`execution_observation.py` are unchanged. No other task's working changes were
copied or merged. Recheck main, open PRs and native allocations before publication;
if another task merges first, reconcile source bindings and revalidate affected
controls before requesting allocation. Do not qualify a superseded candidate.

Local validation preceded push and each separately authorized ordinary run.
No hosted experiment, automatic retry, merge or A1.2 work is authorized by this
record. [Local outcomes and limitations](validation.md) remain distinct from the
[first](hosted-qualification.md) and [second](second-qualification.md) failed hosted
results and the [third successful qualification](qualification.md).

## Inspected authoritative contracts

Inspection used the consolidated base above and its [design guide](../../../design-guide.md),
[C++ style](../../../cpp-style.md), [CPU-D9](../../../instruction-qualification.md),
and [guest-memory architecture](../../../guest-memory-architecture.md), together
with root `AGENTS.md`. The original [A1.1 inventory and A1.2 handoff](../a1-1/README.md),
[A1.CPU.1 acceptance/qualification](../a1-cpu1/README.md), accepted
[INT.2 decisions](../../architecture-integration/int2/decision-register.md), and
[TOOL.0 language policy](../../tooling-architecture/README.md) retain authority.
The new offline byte-inventory producer is Go; shared Python qualification owners
are extended in place. No language-policy exception or new qualification authority
is introduced.

## Ordinary runs and current qualification

The maintainer authorized published head `b1727110d5531178461a11d79794548353d808b9`
and the original transition inventory. Draft [PR #107](https://github.com/RecastIR/forge/pull/107)
triggered [ordinary attempt 48811927002](https://github.com/RecastIR/forge/actions/runs/48811927002).
[Hosted outcomes](hosted-qualification.md) remain separate from local evidence.
Two stale regression-test inventories, one missing analysis-owner entry and an
existing timestamp-dependent synthetic archive test received a
[focused correction](followup.md)
and [ten immutable managed successors](followup-transitions.json); all original
approved objects and source-bound evidence are preserved. The later approval
covered these ten successors; they do not inherit the original execution.
The first ordinary run failed; Sanitize received no runner because of hosted
capacity exhaustion. Native Windows/Wine and raw Dev memory observations are
retained, but none of the five claims is qualified by this attempt.

The second authorization covered published candidate `b33d60b` and a
content-identical trigger, `7c41d58`. Its tested merge was `1c52b9c` in
[ordinary run 48836006383](https://github.com/RecastIR/forge/actions/runs/48836006383).
Dev passed 86/86 CTests; Sanitize passed 85/86 and timed out in `guest_process`
under its unchanged 120-second watchdog. Windows/Wine, macOS Release and both raw
managed captures matched; the missing Sanitize producer and Debug differential
execution block CPU-D9. The [second record](second-qualification.md) contains full
identities, resources, retained evidence and the required process-owner diagnosis.
No third allocation was launched by the agent. The implementation remained on
draft PR #107 at that publication boundary.

The maintainer subsequently merged main into the branch at
`b525d26583142db1126f88bd7ae0f0af5abcdfd6`, triggering
[successful run 48860423553](https://github.com/RecastIR/forge/actions/runs/48860423553).
Its exact tested producer is `290427658748eb547a7c3d1cd7c9d675f8d0250a`, with an
identical tree to the maintainer's head and unchanged observation source bindings.
All 16 jobs passed, both native CTest configurations passed 86/86, and all five
instruction claims plus nineteen prior required claims are qualified. Each new
form has ten required obligations and 68 passing configuration cells. The previous
timeout remains unexplained historical evidence; no source or watchdog change
was needed for this run. [Qualification and retained receipts](qualification.md)
record the exact results, resources and remaining A1.EXEC.1/application work.
PR #107 is unmerged; its non-draft state is preserved as found after the maintainer
update. No additional workflow is scheduled by the records-only publication.
