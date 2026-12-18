# A2.REC.6b · Can the Release listing support the proof?

Record the tests before evaluating the transfer from
[the synthetic experiment](https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-rec6a/README.md) to the actual
`Mask_mask` memory CALL at RVA `0x7e96`. The working base is
`codex/a2-rec6a-sealed-index-proof` at
`1e8854cc04bb43bbf8135111134e9787d9ce0c73`, tree
`ec0ade61f9edcbbc092b4da71854a839617cd334`.
Use only committed records at that revision. Prior results are
hypotheses to check. No new application observation is authorized.

## Questions and reversal conditions

1. **The local loop may suffice for a bound.** Reconstruct the real
   seed, full-width base and index, address, direct and copy latches,
   actual comparisons and flag producers. Distinguish a proof for
   all reachable arrivals from evidence that all eight occur.
   A predecessor that bypasses the seed, an unbounded input to either
   comparison or an unaccounted return defeats an unconditional proof.
   Preserve a conditional result if the missing premises are explicit.
2. **The array may be stable.** At guest bases `0x140000000` and
   `0x143210000` require 16 ordered slot projections. Check the full
   qword before selection, backing, relocations, owner, exclusions,
   post-loader stability and distinct entry identities. Separate what
   a listing records from what the original bytes or a live mapping
   would prove. No target guard can justify an unsafe read.
3. **A successful return may preserve the loop.** Check all eight
   initial entries, the actual functions between the CALL and both
   latches, their descendants and any service boundary. Require
   independent origins for every register, saved value, return and
   live memory effect the argument needs. Test whether a later
   definition or a checked execution rule actually discharges an
   obligation. ABI convention, helper names and a guessed fallthrough
   cannot do this by themselves.
4. **The recorded graph may close.** Establish the caller’s origins
   without assuming the candidate. Account for alternate entries,
   unresolved transfers, late returns, table users and omitted edges.
   A path through a provisional return cannot certify that return.
   Find the earliest missing premise and any additional independent
   ones. One feasible out-of-range path refutes safety. An invented
   path refutes only the inference it challenges.
5. **The result should survive order changes.** Compare both bases
   with the copy arm first and last. Keep the evidence-only judgment
   separate from a conditional replay of the listed loop. In the
   latter test the added predecessor setting RSI to 9 before the
   second comparison and the loss of helper preservation evidence.
   Identify which facts are supplied for each control. Require
   identical settled facts, no invalid reads, no stale continuations
   and no publication on a refusal. Count body inspections, helper
   work and graph work separately. Keep the prior 16 full indexed
   inspections per trial as a comparison ceiling. A cost overrun
   withdraws a cost inference, even with correct results.

## Method and stop

Use the [committed inventory](https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-1/inventory.md), its
receipt archive, tool listings, architecture contracts and owning
source. Reconstruct what is independently checkable. Check arithmetic,
instruction identities, paths, negative cases and order equivalence.
Record a narrower result when an obligation cannot be derived. Give
separate judgments on semantic fidelity, compilation work and transfer
to other guest ISAs. Do not treat a compiler refusal as proof that
a guest path is impossible.

One isolated offline workspace. Run serial observers within 30 seconds.
No private inputs, Mac allocation, builds, guest execution, hosted
jobs, provisioning, qualification, implementation or policy changes.
Keep all holds and freezes. Review and publish only
`docs/research/application-workloads/a2-rec6b/` in an unmerged
draft. Check replay, links, scope, whitespace, both commit and title
`[skip ci]` markers, the remote base, head and tree, and zero new
hosted runs. Stop at the investigation.
