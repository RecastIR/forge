# TOOL.R7-Q3b-V.0a · Qualification harness corrections

**Harness ready for independent offline review.** The corrected harness
replays 10,860 timestamped calls over 61 scheduled cases, 87 child
invocations and 22 synthetic Make owners. All 1,334 negative controls
reached their specified rejection. [Verification and raw evidence](verification.md)

**Darwin allocation blocked.** Inventory is unavailable. Preparation needs
at least 605 of 600 available seconds, and independent containment remains
unproven. [Allocation decision and inherited holds](allocation.md)

## Findings

| Finding | Corrected behavior | Evidence |
| --- | --- | --- |
| V0-F1 | Every exit and membership call is consumed in order, even after the old recording caps. The final equal-time swap now fails in both exhaustion repetitions. | [Uncapped reader](uncapped.py) · [Before and after](evidence/controls.json) |
| V0-F2 | Each T02–T04 pair has a single final decision. Both T04 owners acknowledge 7 once and retain their claims. | [Private overlay](ctest.go.txt) · [Operation histories](evidence/bundle/operations.json) |
| V0-F3 | Every acquired listing uses the original capped deadline. Both 60 µs extensions are rejected. | [Independent checks](operations.py) · [Child clocks](evidence/bundle/R7.json) · [Faults](evidence/bundle/faults.json) |

The [contract](contract.md) and [negative catalogue](mutations.tsv) preceded
correction. The [original V.0 record](../tool-r7-q3b-v0/README.md) remains
unchanged and attributable to its own harness. Use V.0a for the corrected
witnesses. The [accepted private implementation](../tool-r7-q3b1/decisions.md#maintainer-acceptance)
and its exclusions stand. These are scripted observations with zero live
qualification credit. No execution authority is inferred.

Verify the published files from this directory with
`shasum -a 256 -c SHA256SUMS`. The [reproduction instructions](verification.md#bounded-reproduction)
apply only to authorized offline verification.
