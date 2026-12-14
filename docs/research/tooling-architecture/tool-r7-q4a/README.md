# TOOL.R7-Q4a · Synthetic host reservation and independent replay

**Private synthetic implementation for maintainer review.** The [accepted contract](../tool-r7-q3/q4a.md) governs the experiment. The [responsibility matrix](../tool-r7/transition.md) still assigns production authority to its existing owners. No host was enrolled and no workload or platform lifetime was exercised.

## Results

The measured replay passed 2,673 planned cases across C01–C03, C13 and C16–C30. Two serial exports produced identical manifests. Three Python replays, including a relocated copy, produced identical [canonical verdicts](evidence/verdicts.jsonl.gz). All 23 additional reader challenges reached the intended invariant. [Commands and resources](evidence/resources.json) · [Artifact manifest](evidence/manifest.json) · [Reader challenges](evidence/adverse.json)

| Original transaction | N | U | C | Fresh B eligible |
| --- | ---: | ---: | ---: | ---: |
| C23 paper acquisition | 44 | 1,184 | 20 | 22 |
| C24 paper release | 44 | 1,194 | 10 | 5 |
| All 2,673 cases | 92 | 2,464 | 117 | See per-case verdicts |

The 2,496 implementation rows enumerate both directions, three publications, 26 observations across 13 cuts and 16 assignments of barrier proof, replay, external veto and settlement. A fresh B grant was possible only for untouched available acquisition prefixes or committed releases with settlement. The settlement factor is immaterial for an acquisition from clean G0. The other 177 rows retain the intact twins, delivery and readback cuts, separate I/O faults, rebarrier failures, administrative exclusions, simultaneous requests in both orders, clock, ownership and delegation controls. A failed assertion with full settlement releases capacity. A passing assertion with a pending child leaves it held. Neither result changes a root exclusion.

The measured full run took 50.281 seconds, with 324,878,336 peak sampled combined resident bytes and 123,039,072 peak scratch bytes. The [source comparison](evidence/impact.json) adds seven files and one guarded directory. Reviewed files increase from 1,942 to 1,949, application files from 1,821 to 1,828 and ordinary inputs from 1,039 to 1,046. The common prospective map increases from 339 to 346. All 29 active prospective identities change across 36 form links. The 459 direct contracts retain their inputs. The four targets each retain 54 worker compilation inputs.

## What to inspect

- The [Go package](../../../../tools/internal/hostreservation/) owns serialized decisions in a synthetic domain. It uses no registry, filesystem, operating system lock, clock or process API. Package tests supply the clock, competing requests, explicit enrollment, interruptions, independent store restores and evidence export. The only test-program handoff is to Python for verification.
- [The frozen case source](plan.py) defines requests, twins, expected steps and results. The writer only reads the input stream. The [Python model](model.py) reads canonical evidence and independently derives the decision, outstanding rights, exact journal bytes and closure proof. The [reader](reader.py) performs lock-free snapshot verification during the test and complete offline reconstruction afterward. It cannot mutate either store.
- [Transport and semantic controls](adverse.py) replay intact inputs before altering them. [Source reassessment](impact.py) records prospective effects without changing any gate or producer. [Reproduction](reproduction.md) gives the commands and resource limits.

A simulated resource has two task slots and one heavy capacity slot. G0 means both tasks registered with capacity free. G1 reserves A, G2 stops further dispatch, and G3 releases A after independent settlement. These are landmarks. Every logged denial, borrow, intent and resolution advances the actual generation. The fixture serializes a single narrowed child at a time. A non-start or settled terminal, drain and absence are immutable synthetic observations. They provide no process-lifecycle proof.

The writer publishes P, H and C under one transition lock. It hands off a detached snapshot outside the lock, then compares the full current snapshot under lock. The grant generation remains distinct from the current journal generation. Delivery requires successful readback and a current binding. Recovery preserves an unanswered reservation, never issues a capability and never dispatches. A fresh competing request runs separately through the same decision path. A local refusal while fenced leaves the pair unchanged.

## Evidence format

Version 1 uses compact UTF-8 JSON with ascending ASCII keys and ASCII identifiers. Numbers are nonnegative signed 64-bit integers. Hash canonical bytes with SHA-256, excluding transport newlines. Each compressed stream contains one canonical record per line, in plan order. Genesis is the explicit binding at index zero of both journals. Each subsequent history record binds the full request, prior head, disposition, resulting obligation digest, external veto and applicable witness. Two commitment records per step bind their own predecessors, transaction and exact history digest. Torn data remains raw in its damaged slot or staging residue. An interrupted store can lose volatile state without changing incarnation.

The plan is separate from the evidence stream. Raw snapshots, publication actions, readback, delivery, independent witnesses and the competing probe appear in the trace. The writer summary is separate. The reader compares both against the plan and byte-level reconstruction. A verdict reports the original transaction and the common validated prefix before the probe. Counts on uncertain rows describe retained evidence only. Eligibility describes the fresh B probe. A successful observation does not imply settlement or qualification.

The visible C29 candidate can survive the writer without established directory durability. Each fresh proof attempts file and directory barriers in P/H/C order and reopens before independent comparison. A competing denial in the unlocked interval changes the snapshot and invalidates the verdict. The C28 and C30 no-clue views are compared byte for byte with intact G0. The external experiment retains the perturbation history separately from those reader inputs. Coordinated rollback of all trusted evidence is undetectable. An erased sole prepare could not have delivered a right.

## Independent review corrections

A separate read-only Codex reviewer examined `201e2c9ac1547bb474d01008f4a747cd4ef3703b` and requested changes. Its original evidence remains at that commit. The corrected inventory adds 12 cases while preserving the full paper cross product.

- A start must have a delivered borrow and permit and fit the original permit deadline. The intended refusal is checked before any simulated dispatch. Outstanding unanswered intents stay held.
- Rechecking the journal bytes alone could miss an intervening create failure. The locked comparison now includes the local fence and storage fault. C29-gap-fault retains P-create even when the journals have identical bytes.
- The FIFO drops expired and cancelled requests without reclaiming capacity. The controls cover expiry with and without another request from the waiting owner.
- A reused transaction and stale owner attempt after a lost release are exercised through the package. The independent reader rejects a duplicated grant receipt and a resealed boolean version. The resource runner now scopes failure cleanup to the validation command group.

## Limits and retained decisions

Both historical exclusions and their former scratch paths remain isolated. The [CUST-01 exception](../tool-r7-q3-0a-acceptance/README.md) covers only six missing originals. Strict missing-original refusal remains in place. Administrative clearance cannot establish historical settlement or make either root reusable.

Keep [all inherited obligations](../tool-r7-q3/integration.md#contract-and-dependency-impact) open, including the nine coverage and four qualification-evidence failures, A1.2 mismatch, Disposition D, BUILD1-NATIVE-1–7, BUILD1-INTEGRATION-1–2, application F2 and the failed Release stage. No successor is activated. PRs #129 and #133 remain frozen. There is no Q3b work here.

Darwin lock continuity, visibility across owner loss, filesystem and media barriers, independent restore domains, operator custody, restart behavior and actual process lifetimes require separate platform qualification. This experiment makes no sealed producer equivalence, workload qualification or performance claim.
