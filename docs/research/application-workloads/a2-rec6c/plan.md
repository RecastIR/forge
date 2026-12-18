# A2.REC.6c · Release input contract, before evaluation

Execute [the proposed experiment][proposal] against the committed
Release record at `d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a`,
tree `f582ed95ae11029024b4813d6d90b4fa2119a60f`. The
[earlier caller study][caller] is a starting hypothesis. No new application
observation is available. Stop at the CALL at RVA `0x35cd`.

## What would count

1. Enumerate the six external transfers to `0x3160` independently.
   Identify each caller, its input producer, control and stack state,
   including the distinction between a CALL and a tail transfer.
   Include a noncandidate. A missing edge or unknown return cannot
   establish impossibility. A necessary instruction need not establish
   its value.
2. Hypothesis V. The version after conversion is valid at each access.
   The same value reaches the width and frame constructors through
   the saved dword. Check field reloads, all reaching stores, byte
   overlaps, aliases, helper effects, joins and the timing of guards.
   A later successful comparison can refine a fact at the goal. It
   cannot justify a preceding read in retrospect.
3. Hypothesis F. ECX contains the matching QR width, and RDX names a
   still-live, readable and initialized w²-byte frame. Check allocation
   success, identity, size, fills, potential clobbers and every free
   on paths to the call. Separate source constants from image values.
   A live pointer bit pattern or a balanced return is insufficient.
4. Hypothesis L. The last level load through the input object yields
   0–3 in R8D on every incoming path. Bound the reload independently
   if possible. Retain disjointness, lifetime and callback obligations
   through the last use. Include a valid call frame and continuation.
5. Test the conjunction on each entry. An unproved premise, conflicting
   predecessor or unsupported effect withholds that conclusion. Record
   specific gaps and any narrower conditional proof. Distinguish
   an invalid inference from an actual guest failure.

## Matrix and reversal

Use forward and reverse predecessor discovery for every entry. Require
12 baselines and 36 negative runs. Withhold the version spill, source
lifetime and level preservation separately on each of the 12 runs.
Every control must lose the relevant justification, even where the
baseline is already open. Compare complete settled obligations and
named gaps in both orders. Exercise a late loss of evidence and require
zero stale consumers and zero publication on refusal. Report visits,
joins, unresolved joins and work outside the matrix. **No indexed-body
passes.** A difference in settled meaning or an insensitive control
withdraws the affected result. A conditional positive needs explicit
premises and a separate counterexample test. Evaluate correctness,
compilation cost and portability independently.

## Scope and verification

Only public committed records, owning sources and offline observers
under `docs/research/application-workloads/a2-rec6c/`. One isolated
workspace, serial observations under 30 seconds. No private inputs,
Mac use, allocation, builds, guest execution, hosted jobs, qualification,
implementation or adoption. Preserve all holds and freezes. Use the
repository service solely to read committed records and publish and
verify the draft. Review the exact diff and replay the published files.
Check pins, negative gates, output stability, links, whitespace, scope,
remote parent and tree, draft status, `[skip ci]` on each commit and
the title, and no hosted runs. Leave every PR unmerged.

[proposal]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/README.md#L78-L90
[caller]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/closure.md#L1-L53
