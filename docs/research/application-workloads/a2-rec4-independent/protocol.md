# A2.REC.4 independent study · Criteria fixed before measurement

**Question.** Does proving each indirect call on its own scale to real
applications, or does the evidence favour sharing proofs or establishing
legal targets differently? Answer separately for each call shape in the two
frozen qrencode builds. Windows x64 to native macOS ARM64 AOT stays the sole
production path.

This file was committed before the census, models, controls and sweeps in
this directory existed. Thresholds, sample and strategy list are not tuned
afterwards. Any departure is recorded in the report with its reason.

## Baseline and prior exposure

| Pin | Commit | Tree |
| --- | --- | --- |
| [#150](https://github.com/RecastIR/forge/pull/150), study base | `31ee52a3ab5435cd0833cc8ba72d7efca48f7332` | `d1ea807f5152240c56dda8f72e56f3d846e6132a` |
| [#149](https://github.com/RecastIR/forge/pull/149) | `3029d610076f6ceb0926470d7dfadbe5abbe8746` | `0ff9b43d137c7e71599deb583d8ca33c21d112a9` |
| `origin/main` | `2c834e19d4447bebfe357259e9e3d32433e3f754` | |

All three matched the remote on 2026-12-17. The
[public checks](../qrencode-argv/replay.md#public-checks) replayed on this
branch before this file was written: five observers agreed in both Python
modes, the arrivals digest was `118b0ed7…`, all four archive checksums
passed and the 134-site write ledger was reproduced.

**Duplicate work.** [#151](https://github.com/RecastIR/forge/pull/151) at
`521bf0f88e30a78f4af013bc8ef122d3cde7d6a5` answers the same brief. Before
writing these criteria I had read its README, its protocol, its PR body and
a summary of its census table and headline numbers. I had not read or run
its models. This study uses its own scripts. #151 is compared only after
the measurements here are complete, as an independent replication of the
census and as a second opinion on the decision.

No published follow-up to the
[stack-probe handoff](../qrencode-argv/README.md#handoff) existed on that
date: no branch, no pull request.

## Strategies

All are judged on the same sites, the same recorded graph and the same
controls.

| Id | Strategy | What admits an edge |
| --- | --- | --- |
| S0 | Current per-site proof | The [production walk](../../../../compiler/src/lift/local_call.cpp) and the existing recognizers, as written. A second run lifts only the model budget on the recorded graph. |
| S1 | Shared static proofs | The same premises as S0. Preservation facts about one storage location are kept and reused across sites, with conservative invalidation on new edges or origins. |
| S2a | Site-closed finite set | A finite set per site with a completeness proof for that site, as in the [bounded table contract](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables) for immutable tables. |
| S2b | Image-closed finite set with a live membership check | A finite set per image built from PE structure: relocated code pointers, RIP-relative address formation into code, recorded entries and loader-published import addresses. The live value is compared at full width before the frame changes. Anything else is a control fault. |

S2b leaves a checked remainder. Whether a checked remainder may count as a
[qualified policy](../../block-oriented-code-recovery.md#83-failure-scope)
is a maintainer decision. This study measures what S2b would discharge and
what it would expose. It decides nothing and changes no admission rule.

An interpreter or JIT fallback is out of scope.

## Predictions

Each can fail. A failed prediction is reported as such.

1. **P1.** Under S0 the number of application-specific premises needed at a
   writable-cell site rises with the size of its prefix.
2. **P2.** S1 lowers repeated visits. It discharges no premise that S0
   cannot discharge.
3. **P3.** S2b needs no application-specific premise at either anchor site
   or at any site of the same shape.
4. **P4.** With target identity granted at every site, other blockers still
   prevent both builds from completing recovery.

## Criteria

| # | Criterion | Measure and threshold |
| --- | --- | --- |
| K1 | Safety veto | A strategy is disqualified by one control where translated execution continues in a body other than the one at the guest's actual target, by use of a fact that depends on the edge under review, or by an answer that changes with discovery order. IAT precedence, checked loads, the full-width guard before frame mutation, fault order, protected returns and the eight-replay limit must survive. A timeout, a solver unknown or an exhausted budget is inconclusive and never an acceptance. |
| K2 | Obligation generality | Every premise needed for admission is tagged **G** (decided from PE structure or decoded code by a rule that names no application), **S** (one reviewed contract per catalogued service), **A** (a fact about this program's data or algorithms) or **P** (needs a maintainer policy decision). S0 is *accumulating* if its A count rises with prefix size across the sampled sites. An alternative *eliminates* obligations only with A = 0 at both anchors and at every site of the same shape, without a new symbol, address or application assumption. |
| K3 | Application progress | Count separately: structural candidates, target obligations discharged, staged bindings, published edges and executions. Executions are zero in this study by construction. Record the earliest outstanding obligation per build under each strategy and the conditional next frontier. A gain must also appear at one independently selected site. |
| K4 | Repeated work | Same graph, same demands, same answers. *Substantial* means at least 2× fewer position plus edge visits, charging construction, invalidation and revalidation, on the application family and on the matching synthetic case. Model timings are never reported as compiler speedups. |
| K5 | Completeness exposure | For a strategy with a checked remainder, state exactly which guest executions reach the fault. The number of census sites whose known static candidate lies outside the admitted set must be zero. Sites without a static candidate stay in the denominator as unresolved. |
| K6 | Cost and dependencies | New fact domains, owners, invalidation scope, diagnostics and qualification burden, calibrated against the measured production and test lines of each existing shape. |

## Verdicts

One verdict per call shape. Debug and Release may differ.

* **Revise** — an alternative passes K1, eliminates A premises (K2),
  transfers (K3), has zero K5 exposure on known candidates and costs no
  more than the next baseline shape would (K6). If it needs a P premise the
  verdict reads *revise, conditional on* that named decision.
* **Retain** — S0 matches the useful evidence, or every alternative fails
  K1 or K5, or adds nothing on K2 and K3.
* **Insufficient evidence** — the committed evidence cannot separate the
  explanations.

Each verdict states its decisive evidence, its strongest objection and what
would reverse it. The report ends with one follow-up that has a measurable
application checkpoint and a stopping condition.

## Sample and comparison

* **Census.** Every `CALL64r` and `CALL64m` row in both
  [A2.1 ledgers](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers).
  Expected 134 Debug and 126 Release. Group by operand form, reaching
  producer, storage class and static candidate. Unresolved sites stay in
  every denominator.
* **Deep sample.** Every writable-cell site and every stack-reload site,
  including Release `0x17901` and its twelve successors.
* **Transfer sample.** The lowest RVA of every other shape in each image.
* **Calibration.** The walk model must reproduce the documented
  [24 positions and 23 edges](../a2-rec3/frame-stores.md#returns-charged-work-and-graph-growth)
  at the Debug refusal and 282 / 318 for the settled walk through `main`
  before any projection from it is used. A mismatch is explained first.
* **Controls.** A provable positive, a partial overwrite, an unknown
  callee, same-address allocation reuse, an independent origin, a late
  conflicting path, an incomplete target set, a valid alternate target, an
  exhausted budget, every discovery order of the same edges, a mismatch in
  the high 32 bits only, and an IAT slot that must keep the import path.
* **Sweep.** Demands 1, 4, 16 and 64. Shared prefix 0, half and all.
  Late-edge batches 0, 1 and 8. Path length is held at 48 positions per
  demand. Factors vary independently. Report positions, edges, repeated
  visits, retained facts, invalidations, rechecks, the median and range of
  five alternating serial trials, and peak traced memory.

## Limits

One ordinary slot. Serial checks. 30 seconds per observer. Z3 only through
the installed CLI at `-T:20 -memory:256` with a 25-second subprocess cap.
Python 3.12 standard library only. Committed evidence and synthetic cases
only. No private PE, guest execution, provisioning, build, native product,
hosted run or qualification. No production, policy, limit or service
change. TOOL and the Darwin campaign stay postponed.
[#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) stay frozen outside the
build. [#132](https://github.com/RecastIR/forge/pull/132) stays failed,
incomplete and **UNCONFIRMED**.
[#112](https://github.com/RecastIR/forge/pull/112) stays suspended. All
holds, quarantines, evidence, resource claims and redistribution
restrictions stand. No raw image bytes are committed.

## Departures recorded after measurement

Everything above this heading is as committed in `4f7a23cb`, before any
measurement. This section was added with the report.

1. **Finer tags.** G is reported as G0 (a rule the walk has) and G1 (a
   form it does not accept). S is reported as S0, S1 and S2 by catalogue
   and declaration status. Four composition tags were added: C for a guest
   call whose cone must be clean, R for a dependence on another indirect
   site, U for an indirect call whose candidate the census does not derive
   and W for a store that overlaps the cell. A is unchanged. P appears as
   the TLS restriction and as the remainder decision.
2. **The table contract was misread, and the favoured strategy came
   late.** S2a describes the bounded table contract as applying to
   immutable tables with a completeness proof. The
   [architecture document](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables)
   says its walks also admit writable storage on initial contents and
   fault on any other live value. The comparison therefore studies a
   site-closed set with a checked remainder, which S2a did not name. This
   is the strategy the report favours. The criteria were not written for
   it, and a checked target passes K1 by construction. The report says so
   where it gives the verdict.
3. **Sweep end points.** "Shared prefix 0 and all" became 1 and 47 of 48
   positions. The entry is always shared and each demand keeps its own
   load. The sweep graph also carries one loop.
4. **Transfer sample.** Every site of every shape was classified by the
   census. Obligations were measured only for the cell and reload shapes.
   The other shapes were not examined further, and "insufficient
   evidence" for them means that.
5. **Z3 was not needed.** No check in this directory calls a solver.
6. **A third draft appeared.** [#152](https://github.com/RecastIR/forge/pull/152)
   was opened during the study. Only its description was read.
7. **A verdict the rules did not anticipate.** The reload shape has no
   rule at the pin, so the baseline "as written" admits nothing and none
   of the retain conditions applies literally. The report retains the
   per-site strategy for it and says no rule exists.
8. **Image-closed members.** The set leaves out recorded function entries
   that no instruction or relocation names. Including them would make the
   set the whole function inventory.
9. **After a second-pass review.** The control model gained a degraded
   variant and a second unsound proof. Its oracle was corrected for
   addresses inside a body. The sweep began charging the invalidation
   walk. Tables for services and cells were added. The verdicts did not
   change. The claims made for the control model were narrowed.
10. **Two residual differences were closed after publication.** The
    predecessor index counted alignment padding that no edge enters. With
    that removed, Release intra-function totals equal #151's exactly, and
    prefix sizes fell by up to 18 positions. A table of every computed
    jump was added to bound what the reload argument borrows from the
    graph of `main`. No verdict changed.
11. **The maintainer answered the policy question.** The answer was yes,
    on 2026-12-18. The follow-up was scoped in a separate document. The
    cell table gained three columns for that scope: operands that start
    just below a cell, the cell's address as a literal, and code-section
    bytes the ledger does not decode. The verdicts are as published.
