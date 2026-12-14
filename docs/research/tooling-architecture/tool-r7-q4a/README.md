# TOOL.R7-Q4a · Synthetic host reservation and independent replay

**Private synthetic implementation for maintainer review.** The [accepted contract](../tool-r7-q3/q4a.md) governs the experiment. The [responsibility matrix](../tool-r7/transition.md) still assigns production authority to its existing owners. No host was enrolled and no workload or platform lifetime was exercised.

## Results

The measured replay passed 2,737 planned cases across C01–C03, C13 and C16–C30. Two serial exports produced identical manifests. Three Python replays, including a relocated copy, produced identical [canonical verdicts](evidence/verdicts.jsonl.gz). All 24 additional reader challenges reached the intended invariant. [Commands and resources](evidence/resources.json) · [Artifact manifest](evidence/manifest.json) · [Reader challenges](evidence/adverse.json)

| Original transaction | N | U | C | Fresh B eligible |
| --- | ---: | ---: | ---: | ---: |
| C23 paper acquisition | 44 | 1,184 | 20 | 22 |
| C24 paper release | 44 | 1,194 | 10 | 5 |
| All 2,737 cases | 98 | 2,484 | 155 | See per-case verdicts |

The 2,496 implementation rows enumerate both directions, three publications, 26 observations across 13 cuts and 16 assignments of barrier proof, replay, external veto and settlement. A fresh B grant was possible only for untouched available acquisition prefixes or committed releases with settlement. The settlement factor is immaterial for an acquisition from clean G0. The other 241 rows include 56 Q4a.1 cases alongside the intact twins, delivery and readback cuts, separate I/O faults, rebarrier failures, administrative exclusions, simultaneous requests in both orders, clock, ownership and delegation controls, and the close-witness, receipt and malformed-request controls. A failed assertion with full settlement releases capacity. A passing assertion with a pending child leaves it held. Neither result changes a root exclusion.

The measured full run took 54.179 seconds, with 321,912,832 peak sampled combined resident bytes and 123,072,192 peak scratch bytes. The [source comparison](evidence/impact.json) adds seven files and one guarded directory. Reviewed files increase from 1,942 to 1,949, application files from 1,821 to 1,828 and ordinary inputs from 1,039 to 1,046. The common prospective map increases from 339 to 346. All 29 active prospective identities change across 36 form links. The 459 direct contracts retain their inputs. The four targets each retain 54 worker compilation inputs.

## What to inspect

- The [Go package](../../../../tools/internal/hostreservation/) owns serialized decisions in a synthetic domain. It uses no registry, filesystem, operating system lock, clock or process API. Package tests supply the clock, competing requests, explicit enrollment, interruptions, independent store restores and evidence export. The only test-program handoff is to Python for verification.
- [The frozen case source](plan.py) defines requests, twins, expected steps and results. The writer only reads the input stream. The [Python model](model.py) reads canonical evidence and independently derives the decision, outstanding rights, exact journal bytes and closure proof. The [reader](reader.py) performs lock-free snapshot verification during the test and complete offline reconstruction afterward. It cannot mutate either store.
- [Transport and semantic controls](adverse.py) replay intact inputs before altering them. [Source reassessment](impact.py) records prospective effects without changing any gate or producer. [Reproduction](reproduction.md) gives the commands and resource limits.

A simulated resource has two task slots and one heavy capacity slot. G0 means both tasks registered with capacity free. G1 reserves A, G2 stops further dispatch, and G3 releases A after independent settlement. These are landmarks. Every logged denial, borrow, intent and resolution advances the actual generation. The fixture serializes a single narrowed child at a time. A non-start or settled terminal, drain and absence are immutable synthetic observations. They provide no process-lifecycle proof.

The writer publishes P, H and C under one transition lock. It hands off a detached snapshot outside the lock, then compares the full current snapshot under lock. The grant generation remains distinct from the current journal generation. Delivery requires successful readback and a current binding. A readback mismatch refuses the decision and fences the domain. Recovery preserves an unanswered reservation, never issues a capability and never dispatches. A fresh competing request runs separately through the same decision path. A local refusal while fenced leaves the pair unchanged.

## Evidence format

Version 1 uses compact UTF-8 JSON with ascending ASCII keys and ASCII identifiers. Numbers are nonnegative signed 64-bit integers. Hash canonical bytes with SHA-256, excluding transport newlines. Each compressed stream contains one canonical record per line, in plan order. Genesis is the explicit binding at index zero of both journals. Each subsequent history record binds the full request, prior head, disposition, resulting obligation digest, external veto and applicable witness. A close witness hashes the prior head, grant generation, journal prefix, earlier witnesses and the delivery receipts of journaled decisions. It excludes external facts, which must be clear before any witness exists, so a later owner loss or surviving receipt cannot invalidate a verified release. Replay recomputes the witness instead of accepting any recorded one. Two commitment records per step bind their own predecessors, transaction and exact history digest. Torn data remains raw in its damaged slot or staging residue. An interrupted store can lose volatile state without changing incarnation.

The plan is separate from the evidence stream. Raw snapshots, publication actions, readback, delivery, independent witnesses and the competing probe appear in the trace. The writer summary is separate. The reader compares both against the plan and byte-level reconstruction. A verdict reports the original transaction and the common validated prefix before the probe. Counts on uncertain rows describe retained evidence only. Eligibility describes the fresh B probe. A successful observation does not imply settlement or qualification.

The visible C29 candidate can survive the writer without established directory durability. Each fresh proof attempts file and directory barriers in P/H/C order and reopens before independent comparison. A competing denial in the unlocked interval changes the snapshot and invalidates the verdict. The C28 and C30 no-clue views are compared byte for byte with intact G0. The external experiment retains the perturbation history separately from those reader inputs. Coordinated rollback of all trusted evidence is undetectable. An erased sole prepare could not have delivered a right.

## Independent review corrections

A separate read-only Codex reviewer examined `201e2c9ac1547bb474d01008f4a747cd4ef3703b` and requested changes. Its original evidence remains at that commit. The corrected inventory adds 12 cases while preserving the full paper cross product.

- A start must have a delivered borrow and permit and fit the original permit deadline. The intended refusal is checked before any simulated dispatch. Outstanding unanswered intents stay held.
- Rechecking the journal bytes alone could miss an intervening create failure. The locked comparison now includes the local fence and storage fault. C29-gap-fault retains P-create even when the journals have identical bytes.
- The FIFO drops expired and cancelled requests without reclaiming capacity. The controls cover expiry with and without another request from the waiting owner.
- A reused transaction and stale owner attempt after a lost release are exercised through the package. The independent reader rejects a duplicated grant receipt and a resealed boolean version. The resource runner now scopes failure cleanup to the validation command group.

## Second review corrections

A further review of `98da3ff76801eeb5924cce02eedf2fef3ae1550b` found cases outside the frozen inventory where the writer and reader disagreed, and safety guards that no case exercised. Its evidence remains at that commit. Eight cases were frozen before either implementation changed. All eight, and the two changed readback cuts, failed on the earlier implementation. The [retained run](evidence/prior/review2.json) and [per-case outcomes](evidence/prior/review2-cases.json) record each failure.

- The close witness hashed the entire view, including external facts. Go replay accepted any recorded witness, while the reader rebuilt it from current facts. Owner loss or a surviving receipt after a verified release crashed recovery with a replay disagreement. Both now bind only journaled evidence, and Go recomputes the witness. C02-released-owner-lost, C18-receipt-present and C24-stale-witness cover the three paths.
- Only the reader checked delivery receipts, and it raised instead of refusing, terminating the live verifier. Both now refuse foreign, repeated or misissued receipts with the same reason. C02-duplicate-receipt and C02-forged-issuance cover them, and an adverse challenge drives the live path.
- The read cuts returned before the final comparison, so disabling it passed every case. The failed cut now loses the durable commitment and the foreign cut exposes a stray staging name. The real comparison refuses both and fences the domain. Unit tests cover the `unproven` guard, the barrier readback and canonical field order.
- An empty transaction identifier is now refused locally by both implementations, without journaling. C01-empty-tx covers it.
- Five one-line mutants each fail the suite: either half of the readback comparison, the `unproven` guard, membership-only witness checking and the Go receipt checks.

## Q4a.1 · Independent replay and admission consistency

The reviewed [baseline](https://github.com/RecastIR/forge/commit/e1feb234634516626ca335e2af185d79ac4ba7ea) retains the previous evidence. Commit `d499208` froze 56 additional cases and the comparison checks before either admission implementation changed. The original 2,681 input, expectation, trace, writer and verdict records are byte-identical prefixes after decompression. All 24 original reader challenges retain their outcomes.

### F1 · Delivery before a dependent decision

At the baseline, **each replay accepted eight impossible histories**. In one of them, a release with a recomputed close witness freed capacity for B despite the missing grant response. Both replays also recognized a repeated or misissued receipt only after including a dependent borrow in the validated prefix. The [baseline observations](evidence/prior/q4a1/observations.jsonl.gz) retain those histories.

For every linked request, check the rights in the preceding validated prefix before deriving its disposition. The same prerequisite applies to a denial. An unanswered grant still excludes competitors. Its commitment alone cannot authorize any operation in the table.

| Request | Mandatory evidence | Missing or undelivered |
| --- | --- | --- |
| Borrow, permit, start, release | Delivered and issued receipt for the grant generation held in the prefix | `no-delivery` |
| Permit or start with an outstanding borrow | Delivered receipt for that borrow transaction | `borrow-undelivered` |
| Start with an outstanding intent | Delivered receipt for that permit transaction | `permit-undelivered` |

Check from top to bottom. A contradictory issuance or repeated receipt retains its specific diagnostic. No receipt for another generation can substitute. An absent borrow or intent still follows ordinary decision rules. Stop, return and resolution do not gain new delivery requirements. When a journal contains an impossible operation, reconstruction stops before it, returns U and fences further decisions. The witnesses include intact twins, explicit lost answers, omissions, a previous grant still present, and an independently rebound release.

### F2 · Local refusal

Six ordinary refusals produced the wrong Python disposition. All seven follow-up requests also disagreed when passed through the ordinary path. The reader now uses one admission check for both, including duplicate transaction precedence. A valid local refusal carries the original snapshot digest, exact reason and request. It produces no publication, readback, acknowledgment, delivery, issuance or close witness. Both journals and the obligation state stay unchanged. A later competing request is a separate transition.

The [comparison](evidence/comparisons.json) checks all 56 new cases and five existing follow-up cases. It tests the seven follow-ups as ordinary requests and challenges 13 refusal traces with four independent alterations each. All 52 changes to reasons, issuance, delivery or publication actions were rejected at the intended comparison.

### F3 · Continuation of an authorized wait

The dequeue request continues the wait bound by its proof. Its `Deadline` and `Budget` fields must still be nonnegative signed 64-bit integers and are recorded in the request. They have no authority to shorten, restart or extend the wait. The original `At + Budget` must fit the original deadline and remains the exclusive expiry instant. Current time, clock, identity, authorization, cancellation, FIFO position, original proof and scope bindings still govern admission.

The wait at tick 4 with budget 80 expires at 84. Even at tick 83, a child may finish at 84 but cannot finish at 85. At 84 the wait itself expires. Zero, expired, shorter and oversized continuation inputs leave this boundary intact. All 14 cases passed before and after correction. No new policy or behavioral change was needed.

### Evidence and independent review

The [frozen comparison](evidence/prior/q4a1/comparisons.json) reported 65 failed checks across 23 cases. Several checks exercise the same defect, including adverse comparisons blocked by an earlier wrong disposition. Both standalone inspections now match the expected reason, generation and prefix head. The [15 omission controls](evidence/omissions.json) distinguish missing delivery checks in each language, a replaced dequeue deadline, inconsistent local verification and the five earlier protections. In this file, `accepted` describes an intentionally weakened implementation accepting evidence that the intact check rejected.

A fresh read-only Codex reviewer examined `e6b27a1b8b3f64a70fbbafd064771a1e8ea62ac9` against `e1feb23` and the retained results. The reviewer reported no outstanding material F1–F3 findings and verified the original prefixes and package, tools tree, manifest and verdict hashes. The review ran no workloads and preceded the documentation and checksum update.

Relative to `e1feb23`, four of the seven package files changed. Membership is unchanged in all 28 selections. Reviewed, application, guard and ordinary applicability digests change, as do all 29 prospective identities linked to 36 forms. The 346 common inputs retain their membership. Direct contracts, worker selections, bootstrap and workflow selectors retain their previous inputs. No successor is activated.

## Limits and retained decisions

Both historical exclusions and their former scratch paths remain isolated. The [CUST-01 exception](../tool-r7-q3-0a-acceptance/README.md) covers only six missing originals. Strict missing-original refusal remains in place. Administrative clearance cannot establish historical settlement or make either root reusable.

Keep [all inherited obligations](../tool-r7-q3/integration.md#contract-and-dependency-impact) open, including the nine coverage and four qualification-evidence failures, A1.2 mismatch, Disposition D, BUILD1-NATIVE-1–7, BUILD1-INTEGRATION-1–2, application F2 and the failed Release stage. No successor is activated. PRs #129 and #133 remain frozen. There is no Q3b work here.

Three decisions remain in effect within the synthetic model. A task that leaves while holding capacity cannot stop or release it, and cannot register again. The capacity stays held until explicit review, and the freed task slot can admit another task. A dequeued grant keeps the deadline of the original wait, so a late dequeue receives only what remains of that window. Refusals for an undelivered grant, borrow or permit are local and are not journaled.

Darwin lock continuity, visibility across owner loss, filesystem and media barriers, independent restore domains, operator custody, restart behavior and actual process lifetimes require separate platform qualification. This experiment makes no sealed producer equivalence, workload qualification or performance claim.
