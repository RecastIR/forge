# CPU-D9 acceptance record: x86-64.or.r32-m32

**Status: proposed; required native qualification and maintainer acceptance pending.**
Claim kind: instruction. Source baseline: `d180526b10b5eab2ec470d9bc9688802b03aa2af`.

0B /r, prior r32 destination OR four-byte memory source; MC [dst32, tied-dst32, base, scale, index, disp, segment]; no neighboring opcode/width/prefix family admission.

Prior low destination OR memory32 result; clear parent high 32 bits even when low destination is unchanged; memory preserved.
CF/OF replaced by zero; SF/ZF/PF from result; no AF value compared.

The exact admission, initialized-state, prefix/addressing, checked-memory,
retirement and observer boundaries are in the [shared implementation record](README.md).
The authoritative claim, all obligations and exact associations are in
[`qualification-associations.json`](../../../../tests/differential/qualification-associations.json).
The new ordinary association is `differential/arithmetic/memory_or32rm`;
the memory association is `managed/memory-or32rm`. Each has its own immutable
`a1cpu2.v1` observation object. [Proposed identities](contract-transitions.json).

The ordinary corpus has **24 explicit vectors × 22 projections** per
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
They establish no native Windows/macOS pass. Existing related owner evidence is
reused only within its declared scope. [Hosted acceptance](hosted-qualification.md)
remains missing until the authorized ordinary run validates this exact candidate.
