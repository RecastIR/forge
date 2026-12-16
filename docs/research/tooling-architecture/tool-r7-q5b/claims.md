# Q5b.3 claim controls before implementation

The [frozen expectations](claims.json) extend the [original freeze](contract.md),
[Q5b.1 amendment](amendment.md) and [Q5b.2 supplement](ownership.md).
They answer the independent review of the
[Q5b.2 publication](https://github.com/RecastIR/forge/blob/681bd809ee6048da326e1324682d939d230c3aeb/docs/research/tooling-architecture/tool-r7-q5b/README.md).
Verify its [manifest](https://github.com/RecastIR/forge/blob/681bd809ee6048da326e1324682d939d230c3aeb/docs/research/tooling-architecture/tool-r7-q5b/evidence/SHA256SUMS)
and [dispatch](https://github.com/RecastIR/forge/blob/681bd809ee6048da326e1324682d939d230c3aeb/docs/research/tooling-architecture/tool-r7-q5b/evidence/dispatch.gz)
before comparison.

## One stimulus rule

Both calculations bind a probe only to an unaltered canonical event whose
digest is frozen. A private adverse change that alters any event field
creates a different effective stimulus, as the reader's corrected event
already does. The producer names no control. The false copies in
`grant-bypass` and `ignore-child` keep their deliberate false premise
without an exception. Their honest twins keep the probe. Require the
expanded Q5b.2 dispatch, stimuli, history, graphs and ledger byte for byte.

## Claim controls

After a named record passes its ordinary checks, change only its
`participants` claim in a private copy. Recompute the ledger hash and the
seal and verify both. Require exactly `participants` and the summary's
ledger hash to differ. Then require the frozen diagnostic. Both cases hold
settlement. `denied` never enqueues.

| Case | Private change | Diagnostic |
| --- | --- | --- |
| `child-open` | Remove the claim list | `queue-ownership dev/native_console#1580` |
| `child-open` | Repeat the probe entry | `queue-ownership inventory child-open` |
| `child-open` | Drop the probe entry | `queue-ownership dev/guest_image#260` |
| `child-open` | Give the probe the unsupported role `observer` | `queue-ownership dev/guest_image#260` |
| `child-open` | Transfer the probe to driver `dev/guest_image#0` | `queue-ownership dev/guest_image#260` |
| `denied` | Remove the empty claim list | `queue-ownership inventory denied` |
| `denied` | Add a `#1580` driver claim at the stop | `queue-ownership inventory denied` |

Keep the #1473 control and every earlier control with its result. Report
each claim control with both seals and the changed fields. Before sealing,
the producer's closure test must reject an unclassified request, a
duplicate enqueue and a cheaper request without a bound probe.

## Scope

The verdict changes only in its source identity and the new claim
controls. A link from the tooling index waits for acceptance, because this
branch may change only its own directory. No live execution or capacity
claim follows.
