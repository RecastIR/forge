# PATCH.1a — Provenance and bounded-work correction

This record covers the correction of F1 and F2 in PR #88. The original
[PATCH.1 validation](validation.md), inventory, observations, replay and history
bundle retain their original identities. The
[canonical contract](../../../binary-transformation.md) and
[experiment guide](README.md) describe the corrected boundaries.

## Reviewed source and historical reproductions

The reviewed source is `9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67`.
The original research baseline remains
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`. Main was reconciled through
`49405676941d95289b7e6fd7d3993eed2519ae0f`, including ARCH.2 and CPU.3d;
the audited production compiler/runtime implementations are unchanged by those
intervening commits.

### F1 — Expected provenance was copied into the observation

A bounded test exported the exact reviewed Go sources and added one reproduction
test. It constructed two valid plans for the same complete five-byte MOV target,
one with a file locator and one with an RVA locator. Both executed successfully
and produced identical derived bytes. The original `qualificationObserve` and
`AssessQualification` accepted the second plan's bytes under the first plan's
expected contract.

| Identity | Actual retained value |
| --- | --- |
| Original content | `7d638dce4bc62cc9b1825a1731e596cde941fede42011f883005e8965eab7111` |
| Equal derived content | `4e9ce09048b3a080e65c9b0c067d6557140cd034f6223469c9986693ccb0f47c` |
| Plan A, file locator | `0384f9d367692b9458fa47e6e6cf01afd08c1230b5dd9b1920a64b35b0912fe0` |
| Plan B, RVA locator | `78d0ad038607eae49aeab72465486ff2b692c0e97aa0c85a7e44fa03c1a855d1` |
| Successful receipt A | `afa0f7eef7577325d7ffad761592ba75f8588c49b3e90dcc735e10d2d69a5147` |
| Successful receipt B | `73e82960e99837e7c471efa76dc3f338c0aff65d9f7a571d05d390fc7b08c6bb` |
| Historical assessment of B under A | `accepted-model-observations` — the reproduced defect |

The corrected owned `TransformationResult` validates the actual original,
resolved plan, successful receipt and owned derived bytes through the existing
plan/receipt authorities. Original and modified observation entry points take no
expected contract. Actual observer authority survives public binding mutations;
assessment verifies that authority before comparing the independently selected
requirement. Equal content no longer permits cross-plan substitution.

### F2 — Oversized rejection still processed the rejected bytes

A separate export of the exact reviewed sources added one test-only append of
the input length at `contentIdentity` entry. The ordinary rejected path itself
was unchanged. `ResolvePlan` rejected a 1,048,577-byte input, yet the witness
recorded hash extents `[0, 1048577]`: an empty candidate hash and a full rejected
original hash. The outcome was `resource-limit-image`, with no derived output or
successful receipt. This establishes the defect without elapsed-time inference.

The corrected path checks policy, input extent and bounded descriptions before
content acquisition. Pre-admission failures retain observed length and explicit
unavailable identity. Their hash, parser, candidate and target-resolution counters
must all be zero. Later failures retain only acquired bounded identities and
private diagnostic state. A separate execution-stage injection fails after one
completed private stage; neither it nor final validation failure publishes a
derived image or successful receipt.

## Version and regression boundary

Successful transformation contract `PATCH.1/model-v1` and identity encoding
`PATCH.1/identity-v1` retain their fields, semantics and fixed vectors.
Qualification and observer semantics use
`PATCH.1a/qualification-model-v2` and `PATCH.1a/state-observer-model-v2`.
Processing observations use `PATCH.1a/processing-v2`; report, case inventory and
capture have explicit v2 schemas. Original v1 observations remain historical
observations of the v1 implementation, including its reproduced weaknesses.

The reviewed successor inventory retains all 62 transformation and eight
qualification objectives and adds 20 F1 and 22 F2 controls. The producer runs its
own fixed inventory; the committed expected inventory independently requires
complete IDs and dispositions. The behavioral oracle still requires original
40 and modified 42, full RAX/zero extension, preserved registers and flags,
memory address/contents, effect counts, initial state, next PC, completion,
faults and complete observation inventory.

## Evidence and remaining production gates

The corrected capture is separate from `evidence/linux-amd64-v1`. Historical
verification selects producer and capture commits independently, reads their
source/inventory Git objects, validates raw outcomes, reconstructs substantive
provenance relationships and checks exact finite processing witnesses. Current
source applicability is separate from historical integrity. The original bundle
and publication-verification record are preserved unchanged.

All observations are bounded Go research models. No Windows reference, macOS
native run, production Forge admission, real filesystem publication or MEM
sealing qualification is established. MEM.G10 remains open, and PATCH.2 must
implement the owner boundaries and native evidence listed in the
[implementation handoff](../../../binary-transformation.md#15-patch2-implementation-and-admission-handoff).
