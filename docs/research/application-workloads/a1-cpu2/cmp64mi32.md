# CPU-D9 acceptance record: x86-64.cmp.m64-imm32

**Status: CPU-D9 qualified by ordinary run 48860423553, attempt 1.**
Claim kind: instruction. Source baseline: `d180526b10b5eab2ec470d9bc9688802b03aa2af`.

REX.W + 81 /7 id, eight-byte memory left operand minus sign-extended imm32; MC [base, scale, index, disp, segment, signed imm32]; no neighboring opcode/width/prefix family admission.

Eight-byte memory preserved while flags encode memory64 minus sign-extended imm32, with nonzero upper-dword and negative-immediate controls.
All six subtraction flags exactly observed.

The exact admission, initialized-state, prefix/addressing, checked-memory,
retirement and observer boundaries are in the [shared implementation record](README.md).
The authoritative claim, all obligations and exact associations are in
[`qualification-associations.json`](../../../../tests/differential/qualification-associations.json).
The new ordinary association is `differential/arithmetic/memory_cmp64mi32`;
the memory association is `managed/memory-cmp64mi32`. The approved original pair retains its immutable
`a1cpu2.v1` objects. The current managed association selects an approved `.a1cpu2.v2`
successor for two regression-test source corrections; the ordinary association is
unchanged. [Original approved identities](contract-transitions.json) and
[separately approved follow-up identities](followup-transitions.json) remain separate.

The ordinary corpus has **30 explicit vectors × 22 projections** per
configuration/realization. All applicable stack, writable-image and immutable-image
routes have separate vectors. The managed family has **13 inputs** per target
variant, with **3 independently emulated success effects**
and source-specified memory/fault formulas. The six ordinary and four managed
obligations must all pass; no observation-only claim substitutes for this form.

Required configurations: Debug and Release native Windows x64, Wine and macOS
ARM64 baseline/O2; managed Dev and Sanitize baseline/O2 plus independent memory
contract reference. Reference lineage and helper limitations remain explicit.
[Exact fixture and workload encodings](evidence/inventory.json) bind the selected
instructions; [validation](validation.md) records local results and failures.

Local Linux arithmetic/memory executions, mathematical expectations, decoder/proof
controls, LLVM verification and ARM64 object generation are supplemental evidence.
They establish no native Windows/macOS pass. The first authorized run separately
retains successful Windows/Wine references and raw Dev managed observations, but
its mandatory gates failed and Sanitize received no runner. In that first run the owner reported
this instruction claim as `unknown`; that attempt did not qualify it. [Hosted outcomes and
proposed follow-up](hosted-qualification.md) preserve those exact boundaries.

The [second authorized run](second-qualification.md) retains matching native
Windows/Wine, macOS Release baseline/O2 and raw Dev/Sanitize managed observations.
Sanitize `guest_process` timed out at 120.02 seconds, preventing its producer
receipt and the required Debug differential execution. In that run the owner again
reported this claim as `unknown`. All ten obligations remain required; no raw
observation or historical success overrides the failed containing suite.

The [maintainer-triggered third run](qualification.md) qualifies this exact
instruction claim on producer `290427658748eb547a7c3d1cd7c9d675f8d0250a`.
All ten required obligations have all 68 configuration cells passed, including
Debug/Release native Windows, Wine, macOS baseline/O2 and managed Dev/Sanitize
baseline/O2 with the independent memory reference. The containing native suites
both pass 86/86 CTests. Admission restrictions and approved observation contracts
are unchanged. Both earlier failures remain historical evidence.
