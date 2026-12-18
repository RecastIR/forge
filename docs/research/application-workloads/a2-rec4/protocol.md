# A2.REC.4 · Decision criteria before measurement

**Question.** Which part of finding a legal indirect target actually needs
to be repeated for a new CALL? Decide independently for a writable image
cell and a stack-saved import. Windows x64 to macOS ARM64 AOT is fixed.

This file precedes the new census, controls and experiments. The priors
are [#150](https://github.com/RecastIR/forge/pull/150) at
`31ee52a3ab5435cd0833cc8ba72d7efca48f7332` (tree
`d1ea807f5152240c56dda8f72e56f3d846e6132a`) on
[#149](https://github.com/RecastIR/forge/pull/149) at
`3029d610076f6ceb0926470d7dfadbe5abbe8746`, the accepted
[REC decisions](../../block-oriented-code-recovery.md#10-decision-recommendations-d1d11),
and the [current contract](../../../program-architecture.md#writable-local-pointer-cells).
Preserve this record. Record departures, their evidence and any new tests
in the report. Do not silently tune the thresholds or the sample.

## What would change the decision?

1. **Safety veto.** One false acceptance, use of a downstream fact that
   depends on the candidate, stale publication, or loss of load, fault,
   IAT, guard, activation or return semantics disqualifies that variant.
   Require a grounded positive and zero false admissions on adversarial
   controls. A timeout or solver unknown is inconclusive. No discovery
   order may authorize a proof missing a premise. Budget refusal is safe.
2. **Application progress.** Record the earliest outstanding obligation
   on each build. Count obligations discharged, complete target identities,
   staged bindings, published edges and executions separately. A general
   precision improvement must discharge a missing obligation at the
   reported site and transfer to at least one independently selected site
   without a new symbol, address or application-specific assumption. Show
   what becomes possible if one premise is supplied, labelled conditional.
   Two builds of one application cannot demonstrate ecosystem coverage.
3. **Repeated work.** Compare the same semantics, graph revisions, demands
   and answers. Call a reduction substantial at **at least 2× fewer total
   position plus edge visits** on a repeated application family including
   construction, invalidation and recheck, corroborated on the corresponding
   synthetic sharing case. Require bounded retained state and report its
   cost, the no-sharing penalty and elapsed-time disagreement. This is a
   work criterion only. No claim of compiler speedup from model timings.
4. **Complexity.** Compare new fact domains, owners, dependencies, scope
   of invalidation, failure diagnostics and qualification burden. Prefer
   the smallest change giving the same evidence and comparable work.
   Identify obligations eliminated, shared, moved or still site-specific.

**Revise** for a sound, transferable precision gain or a substantial work
gain that justifies the added state. Name the affected mechanism and the
extent of the recommendation. **Retain** if the simpler design matches the
useful evidence and competitors fail the gates or offer no material gain.
**Insufficient evidence** if competing explanations cannot be distinguished.
State the strongest objection and reversal condition per verdict. End with
one bounded next assignment, prioritizing concrete progress over model cost.

## Sampling and comparison

* Verify the [A2.1 archive](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)
  and replay [public checks](../qrencode-argv/replay.md#public-checks).
  Census all register and memory CALL rows (expected 134 Debug, 126
  Release). Report the static-candidate subset separately. Group by operand,
  reaching producer, storage and identity where knowable. Analyze all
  matching writable-cell and frame-reload forms including the first Release
  reload and its twelve successors. Take the lowest RVA in every other
  shape per image as a control. Keep unresolved cases in the denominator.
* Calibrate against the [entry evidence](../a2-crt4/README.md#measured-recovery),
  [frame accounting](../a2-rec3/frame-stores.md#returns-charged-work-and-graph-growth)
  and [loop snapshots](../qrencode-argv/README.md#what-recovery-actually-saw).
  Separate observed work, projections on the recorded graph and hypothetical
  inputs. Vary only the model budget to isolate residual semantic refusals.
* Compare per-site traversal, reusable location facts and complete finite
  AOT target sets. Where the current recognizer lacks a proof domain,
  compare a fresh query and a shared query **with the same extra facts**.
  Also remove those facts. Test a legal alternate target and a missing
  remainder against the existing table and writable-cell contracts.
* Cross 1, 4, 13 and 37 demands with 0, half and full common predecessor
  chains and 0, 1, 8 and 9 late-edge batches. Hold path length constant.
  Distinguish harmless changes from lost-proof replays. Count positions,
  edges including duplicates, repeated visits, retained facts, invalidations
  and rechecks. Alternate serial trials and report elapsed medians, variation
  and peak memory where measurable. Include positive, partial overwrite,
  alias, lifetime reuse, unknown call, recursive, independent origin,
  late conflict, ordering, target closure and resource-bound controls.
* Use one ordinary slot, serial checks, committed evidence and synthetic
  inputs only. Cap observers at 30 s and Z3 at 20 s, 256 MiB, 25 s
  subprocess. No production changes, new services, guest or native runs,
  private inputs, builds, provisioning or hosted work. All freezes,
  quarantines, holds and redistribution restrictions remain in force.
