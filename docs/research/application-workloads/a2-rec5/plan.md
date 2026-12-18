# A2.REC.5 investigation plan

Can the guest choose a destination at run time while Forge guarantees execution with ahead-of-time (AOT) code alone? Give maintainers separate answers for the two frozen calls and for the compiler architecture. Record the tests of each argument before comparing results.

## In scope

1. Pin Forge [#150](https://github.com/RecastIR/forge/commit/31ee52a3ab5435cd0833cc8ba72d7efca48f7332). Check drift. Read #151, #152 and #153 separately. Reconstruct where each build stops, including what an earlier success would expose downstream.
2. Follow a call in [rev.ng](https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2) from guest semantics to discovery, isolation, dispatch, return and failure. Trace the actual build path, dependencies and tests. Check it against the papers and artifact descriptions.
3. Give current Forge, shared analysis, a guard, function lookup, block dispatch, broader translation and meaningful combinations the same incoming states and observations. Check x64, a link register guest and a further decode or sequencing complication.
4. Price viable choices against both inventories. Report limitations, the strongest contrary case, a reversal test and **one** proposed application checkpoint with a stop rule. Verify source references and the published draft.

## Criteria fixed before comparison

| Test, in order | Evidence needed | Disqualifies the claim |
| --- | --- | --- |
| Scope and admission | Identify the allowed histories, destinations and entry states. Explain how the build accounts for every legal continuation, including later predecessors. | A list of discovered addresses, a profile or a clean first traversal stands in for closure. A narrower contract is called equivalent. |
| Transfer and return | Locate the first observable difference for unchanged A, legal replacement B, caller-specific B, missing B, invalid address, faulting load, import, interior entry and newly reachable edge. | A legal transfer gains a trap, a miss masquerades as a guest exception, a host pointer comes from untrusted guest bits, or state, ordered effects, fault or protected continuation changes. |
| Cost | Separate compiler work and peak live storage from emitted bytes, hot-path cost, lost optimization and uncommon paths. Use comparable denominators and state assumptions. | A timing from a different machine, input, phase or baseline decides the winner. Unknown cost stays unknown. |
| Portability and fit | Assign decode, state, memory, ABI, service, format and host obligations to owners. Account for migration and reversibility. | A hidden x64, ELF or host unwinding dependency is counted as reusable. A missing port is counted as demonstrated. |

A correct build refusal can still fail to advance the application. Report both judgments. Preserve measured, published, inferred and unknown quantities separately. Record any change of method and what prompted it here.

## Open questions for the evidence

- Which facts about a target must hold before publishing code, which can the transfer check, and which merely improve generated code?
- Can each candidate preserve a legal pointer replacement and all effects that follow it? Which independent blockers remain?
- Which observation would overturn each recommendation?

## Deferred to maintainers

All architectural decisions, policy changes, experiments, qualification and implementation. Use one read-only research effort on existing evidence. Keep Windows x64 to native macOS ARM64 AOT as the sole production path. Preserve admission, budgets, holds and quarantines. No new execution or hosted work.
