# A1.CPU.1 — IMUL32rri implementation and qualification

This change adds the exact three-operand dword immediate multiply demanded by
both [frozen A1.1 binaries](../a1-1/README.md). The exact instruction claim is
**qualified** by the [authorized ordinary run](hosted-qualification.md): all eight
required configurations and all retained mandatory gates passed on attempt 1.
The maintainer approved the implementation and contract transitions before
allocation. No zlib workload execution or A1.2 comparison is claimed. The scope
follows the accepted
[INT.3 roadmap](../../architecture-integration/int3/README.md) and retains the
[A1.2 entry conditions](../a1-1/handoff.md).

Implementation baseline and A1.1 integration are both
`cc558b9006bb65249f23e8e842377638cc35475d` (PR #102, reviewed head
`c54c653cc06683ab42ba9f755bac275e6065c0e9`). The previous consolidated baseline
`67db398bc3939d45ea206eb7a12df852a5bb76f8` is historical, not this checkout's parent.
The isolated branch is `codex/a1-cpu1-imul32rri`. The locally validated
implementation/fixture/contract revision is
`f8331d0085618a66e2eba4621494c965ecb94a1e`; later publication-record changes do not alter those sources.

The applicable retained native producer is CI.5
`dcff2634f211f7c288114670b4ae92854caf0bf5`: Release and negative observations came
from attempt 1; Debug/Sanitize from attempt 3. Those observations keep their
original identities and limitations. They do not qualify this new instruction.
The thirteen ordinary and five managed active predecessor contracts are `.ci5.v1`.
[Exact successors](contract-transitions.json) retain all eighteen original objects.
No unrelated historical contract is regenerated.

## CPU-D9 acceptance record

1. **Form and encoding.** The actual instruction claim is
   `x86-64.imul.r32-r32-imm32`, kind `instruction`, in the existing
   [qualification associations](../../../../tests/differential/qualification-associations.json).
   LLVM `IMUL32rri` is opcode `69 /r id`, ModRM register mode, operand size 32.
   Valid register-extension REX bits remain subject to the existing prefix checks.
   Opcode `6b`, memory source, 16/64-bit forms, implicit accumulator multiply and
   unsigned MUL are not added. Existing register-pair and 64-bit register/memory
   multiply admission is retained.
2. **Admission.** There must be exactly three decoded operands: dword destination,
   dword source, then an immediate represented by LLVM as an unsigned 32-bit bit
   pattern in an `int64_t`. Count, kinds, widths and immediate range are validated
   before indexed consumption. The explicit source must be initialized; a distinct
   old destination is not read. Image admission, stack origin, register/flag proofs,
   call/return contracts and execution contexts retain their current authority.
3. **Architectural obligations.** `smul.with.overflow.i32` supplies the low product
   and signed overflow. The existing dword writer zero-extends into the parent GPR.
   CF and OF both receive overflow. SF/ZF/AF/PF become unavailable. The accepted
   source/immediate are signed *32-bit* values; the MC immediate's positive host
   representation does not change that interpretation. All initialized other GPRs,
   including a distinct source and RSP, are observed. This register-only form has
   no data-memory effect or arithmetic exception. No value comparison of undefined
   flags, invalid-instruction execution, SIMD/x87 state or general fault-state claim
   is introduced. The existing integer emitter cannot write direction/control/
   segment state. These exclusions and register/immediate equivalence arguments
   are explicit review subjects, not consequences of matching one scalar.
4. **Cases.** Existing arithmetic and lowering suites remain selected. New
   `imul_contract` checks the MC descriptor, five actual encodings, ten malformed
   layouts per encoding, neighboring classifiers, six admitted sequences and
   thirteen rejected sequences. `integer_semantics` adds sixteen independently
   specified product/overflow patterns under both prior flag values. The ordinary
   `arithmetic/imul_immediate` fixture has twenty cases and seventeen projections
   per case, for 340 complete results per realization. The exact cases and literals
   live in [the corpus](../../../../tests/differential/fixtures/arithmetic/imul_vectors.json),
   not in the qualification registry. Mathematical and reference-reader controls
   are `imul_observations` and `imul_reference`.
5. **Configurations and references.** Debug and Release fixtures each require
   baseline and O2 native macOS ARM64 execution, the existing Wine reference and
   additive independent native Windows x64 observations. The latter run in the
   existing `windows-integer-reference` job, using the existing 20-second lifecycle
   launcher and Windows Job ownership. The coverage owner reopens exact raw streams,
   manifest, PE, fixture metadata, source identities and retirement evidence. Its
   result is consumed in memory; there is no successful-summary-file importer.
   Missing either Windows configuration blocks the instruction claim. Local
   mathematical, Linux x64 and ARM64 code-generation checks are supplemental.
6. **Actual evidence.** See [local validation](validation.md),
   [the finite byte inventory](evidence/inventory.json), and the
   [hosted acceptance record](hosted-qualification.md). Ordinary run 48685094788,
   attempt 1, qualified the exact instruction under producer
   `266b3377029bb005b3edf36969c9b497425c5a00`. Retained failures remain failures,
   including local provisioning/space failures. The hosted gate explicitly selects
   the actual instruction ID with repeatable `--require-qualified`; the previous thirteen
   ordinary and five managed selections are unchanged.
7. **Associations and review.** Six required effects cover product, zero extension,
   CF/OF, distinct-source preservation, all other initialized GPRs and RSP. Every
   effect requires all eight configuration/reference combinations. Shared bound
   test/build/coverage files require eighteen successors and update twenty-three
   existing associated form digests. Their semantic inputs, projections, reference
   roles, configurations and exact comparison policies are preserved. The maintainer
   explicitly approved each old/new identity before allocation; the dated
   [approval record](hosted-qualification.md#approval-and-producer-identity)
   supplements the unchanged pre-approval inventory. The new observer contract is
   `ordinary.arithmetic.imul_immediate.a1cpu1.v1`. Historical producer applicability
   remains separate from present source applicability.

## Implementation and proof review

The new `RegisterImmediate` classification is returned only for `IMUL32rri`.
Operand validation is reached through `destination()` by group analysis and
emission. `Translator::integer` reads operand 1 before writing operand 0; its
right-hand operand is the existing width-32 immediate reader. Arithmetic emission,
register-lane publication and flag effects are reused. There is no second multiply
implementation, widened C++ signed multiply, `nsw`/`nuw` assumption or host signed
arithmetic oracle.

Group analysis already records the destination write and CF/OF-only definition
through those shared mechanisms. The new form deliberately does not enter
old-destination address-fact propagation. It produces an unknown address fact,
which preserves the existing stack/origin restrictions. Undefined flag consumers
are rejected by the production proof, including a branch join with a predecessor
that did not execute IMUL. A later CMP restores appropriate flag availability.
A zero immediate does not exempt an unavailable source from proof.

Pinned LLVM 23.1.5 reports one explicit definition and three explicit operands;
EFLAGS is the sole implicit definition and there are no implicit uses. In
particular, `69 c1 ff ff ff ff` decodes as `[EAX, ECX, 4294967295]`, and
`69 c1 00 00 00 80` as `[EAX, ECX, 2147483648]`. The execution reader truncates
those bit patterns to i32 before signed multiplication. Tests also cover EAX/EAX,
EDX/EDX and R9D/R10D with a REX prefix.

The ordinary fixture forces opcode 69 and four immediate bytes even for 0, 1 and
-1. All fifteen non-stack GPRs are saved before observation helpers clobber them;
only SETC and SETO observe the multiply flags. RSP is compared with its saved
pre-instruction position after CF/OF capture. The later comparison defines its own
flags. Nonvolatile registers and the caller stack are restored before return.
Repeated projections use exactly the same initialized boundary and never observe
SF/ZF/AF/PF. The immediate/register equivalence argument is the shared validated
index-based dword reader, i32 intrinsic and dword writer, with separate alias,
extended-register and full-width immediate checks. It requires review.

## Frozen workload result and handoff

| Configuration | Frozen PE SHA-256 | Selected root | Original unrecognized | Remaining |
| --- | --- | --- | ---: | ---: |
| Debug | `bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f` | `0x1530` | 14 | 9 |
| Release | `cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f` | `0x1530` | 5 | 0 |

All ten original IMUL sites now classify as integer instructions. All 724 selected
instruction sites, encoded bytes, block successors and call relationships remain
unchanged. Both selected graphs still reach zero imports. The original A1.1 TSVs
are untouched; the new TSVs and production recovery reports are separate evidence.
Image metadata retained from A1.1 is explicitly historical and bound to identical
PE bytes; fresh LLVM reports and the original independent inventory recheck it.
The original upstream source, corpus, driver and optimizer settings were not edited.

The Release root passes production checked IR construction and LLVM verification.
This is a lowering result, not an executed workload. **A1.EXEC.1** still owns the
initialized writable guest workspace, payload/guard observation and readback route.
No host pointer was substituted, memory check removed, workload-specific runtime
added or A1.2 native comparison attempted. Whole-process startup, TLS and provider
admission remain distinct from this zero-import selected graph.

**A1.CPU.2** retains the nine Debug sites in five separate forms: `AND32mi`,
`CMP32mr`, `CMP32mi`, `CMP64mi32`, `OR32rm`. None is implemented here.
**TOOL.2a** may consume these records read-only; coverage ownership, evidence
validation, CI.5 lift groups, watchdogs, cumulative budget and complete compilation
summary suite remain with their existing owners. No TOOL.2a branch was supplied.

## Publication and remaining acceptance

The reviewed candidate was committed and pushed before allocation. Following
maintainer approval and a fresh main/PR/workflow preflight, dedicated draft
[PR #104](https://github.com/RecastIR/forge/pull/104) triggered **one ordinary hosted
qualification run**. All eight new instruction configurations and the retained
ordinary/managed obligations were established by their existing owners. Actual
producer identities, raw evidence, resources and preserved limitations are in
[the acceptance record](hosted-qualification.md).

No additional experiment or automatic retry was performed. The records-only
publication does not allocate another run or change the tested implementation.
Keep the PR draft and unmerged until separately authorized. Instruction
qualification does not establish complete zlib workload support; the A1.CPU.2 and
A1.EXEC.1 handoffs above remain separate.
