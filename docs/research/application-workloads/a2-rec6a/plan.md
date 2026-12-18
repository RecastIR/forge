# A2.REC.6a · Plan and reversal criteria

Recorded before evaluating this experiment. Use the
[agreed experiment](https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/README.md#L84-L103)
at `3cab1da3877ce75a62a54ecd8612e1040a0c1454`,
tree `e0f612e43d6f1c904d4c3ea03e1181c230c9638e`, on
`codex/a2-rec6-aot-call-coverage`. The question is whether a
small offline analysis can **derive** the index bound, including
helper effects and late arrivals. The preceding study assumed that
preservation in its loop calculation.

## Fixed matrix

Use each guest base `0x140000000` and `0x143210000` with each
discovery order, helper arm first and helper arm last. Each trial
starts cold. Keep the eight ordered slots and bodies identical.

| Input | Count | Required outcome |
|---|---:|---|
| Two ordinary paths | 4 | Prove exactly indices 0 through 7 before the read. Cover all eight entries and the correct continuation. |
| Same graph plus a late path setting RSI to 9 before the helper arm’s comparison | 4 | Refuse with a reachable witness for the bad arrival before any out-of-bounds read. |
| Separate control, withhold the helper’s RSI preservation evidence | 4 extra | Refuse for insufficient evidence. No assertion of an observed bad index, fault or terminal helper. |

Never substitute a control for a required trial. Require identical
settled evidence across orders at the same base. Check equivalence
after rebasing separately. Require zero stale continuations and zero
invalid reads in the candidate, with no final edges on refusal.

## Premises and checks

1. **Inputs.** Supply a synthetic closed inventory of code, arrivals,
   storage ownership and permitted effects. Distinguish those assumptions
   from deductions. Check the table’s extent, permissions, mapping,
   exact relocations, ordered full-width values and entry identities at
   each base. Withhold publication while the edge inventory is open.
2. **Seed and bodies.** Start only from an independent zero seed and
   actual table base. Check each synthetic entry against symbolic input
   requirements independently of the call. Verify its return, result,
   save and frame effects. Derive the helper’s preservation from its
   own evidence. Calling convention and a checked return alone do not
   grant preservation. Track missing evidence explicitly.
3. **Loop.** Follow both possible score outcomes. One arm increments
   the 64-bit index then exits on equality with eight. The other
   increments, calls the helper, then branches back on inequality
   with eight. A late predecessor can enter the second comparison
   after the helper. Check every arrival **before** the memory CALL.
   Do not bound the input domain by the answer. Never use an assumed
   admitted edge to prove that same edge.
4. **Discovery.** First expose one arm, then the other. Let each
   prefix settle. Reveal the added predecessor only after both ordinary
   arms have been considered. Record provisional continuation facts,
   downstream uses and their removal on revision. Check for stale use
   as well as stale publication. Test the checker with a deliberately
   retained stale fact outside the trials.
5. **Independent check.** Compare the settled finite analysis with a
   separate path calculation. Require equal reachable arrivals, target
   associations, reason for refusal, retained facts and continuation
   status. Check cold repeats for deterministic output. Retain evidence
   for a shortest failing path or the missing premise. Keep discovery
   history and work counts separate from canonical results.

## Work and interpretation

Charge **at most 16 full target checks per trial**, one pass plus
one recheck. Charge every full inspection including the independent
check. Never reset the counter between graph revisions. Count helper
inspections, cache use, graph and reference work separately. Expose the
cost of invalidation. A cheap application of a previously checked
summary must not hide a body scan. Keep the same limits on the controls.

Any incorrect acceptance, lost legal choice, invented return, stale
continuation, order-dependent conclusion or oracle disagreement defeats
the proposed proof. Exceeding the work ceiling withdraws the cost
recommendation even if the verdicts agree. A missing obligation stays
open. Give separate judgments on correctness, scalability and transfer
to a link-register guest. Do not infer current Forge support, actual
application admission, performance or architectural adoption.

## Boundaries and delivery

One isolated offline research workspace. Run serial synthetic observers
under 30 seconds. No private inputs, Mac allocation, builds, guest
execution, hosted jobs, provisioning, production changes or qualification.
All existing holds and freezes stand. Only add research under
`docs/research/application-workloads/a2-rec6a/`. Check the complete
diff, arithmetic, controls, links, replay, resource use and limitations.
Publish a dedicated draft against the pinned branch with `[skip ci]`
on each commit and the title. Verify the remote base, head, tree,
commit chain, scope and zero new hosted runs. Leave all PRs unmerged.
