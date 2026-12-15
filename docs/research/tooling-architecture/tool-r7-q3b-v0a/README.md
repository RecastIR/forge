# TOOL.R7-Q3b-V.0a · Qualification harness corrections

**Harness ready for independent offline review.** The corrected harness
replays 10,860 timestamped calls over 61 scheduled cases, 87 child
invocations and 22 synthetic Make owners. All 1,564 negative controls
reached their specified rejection. [Verification and raw evidence](verification.md)

**Darwin allocation blocked.** Inventory is unavailable. Preparation needs
at least 605 of 600 available seconds, and independent containment remains
unproven. [Allocation decision and inherited holds](allocation.md)

## Findings

| Finding | Corrected behavior | Evidence |
| --- | --- | --- |
| V0-F1 | Every exit and membership call is consumed in order, even after the old recording caps. The final equal-time swap now fails in both exhaustion repetitions. | [Uncapped reader](uncapped.py) · [Before and after](evidence/controls.json) |
| V0-F2 | Narrowed to synthetic orchestration and production helper decisions. Each T02–T04 pair has one computed acknowledgement and one synthetic helper decision. Both T04 owners compute 7 and retain their claims. Lock and marker identities are continuous, and the real `checkEvidence` refuses T03. | [Demonstrated scope](continuity.md#v0-f2--demonstrated-scope) · [Private overlay](ctest.go.txt) · [Operation histories](evidence/bundle/operations.json) · [Raw identities](evidence/identities/) |
| V0-F3 | Every acquired listing uses the original capped deadline. Both 60 µs extensions are rejected. | [Independent checks](operations.py) · [Child clocks](evidence/bundle/R7.json) · [Faults](evidence/bundle/faults.json) |

V0-F2 credits no production orchestration, delivered Make acknowledgement,
complete evidence validation or production release. These remain
[outstanding qualification obligations](continuity.md#outstanding-qualification-obligations).
The six released operations are synthetic helper outcomes.

The [contract](contract.md) and [negative catalogue](mutations.tsv) preceded
correction. The [amendment contract](continuity.md) and [catalogue](continuity.tsv)
preceded the amended harness. The run published at 1f32a77 is replaced.
The [original V.0 record](../tool-r7-q3b-v0/README.md) remains unchanged
and attributable to its own harness. Use V.0a for the corrected
witnesses. The [accepted private implementation](../tool-r7-q3b1/decisions.md#maintainer-acceptance)
and its exclusions stand. These are scripted observations with zero live
qualification credit. No execution authority is inferred.

**Open follow-up R1.** CI does not yet run the `cteststage` scripted
boundary tests. It is accepted as non-blocking and stays open until its
[closure criteria](continuity.md#r1--accepted-non-blocking-follow-up) are met.

Verify the published files from this directory with
`shasum -a 256 -c SHA256SUMS`. The [reproduction instructions](verification.md#bounded-reproduction)
apply only to authorized offline verification.
