# Independent review handoff

Review the [freeze](contract.md), [source map](sources.json),
[Q5b.1 amendment](amendment.md), [Q5b.2 supplement](ownership.md) and
[Q5b.3 claim controls](claims.md) first.
Review the two calculations against those inputs, then the
[observations](evidence/verdict.json) against the [controls](cases.json).
The requested decision is whether this exact offline combination
demonstrates cumulative accounting and appropriate refusal. No platform,
resource policy, launch or merge decision is requested.

## Q5b.3 review fixes for independent re-review

The Q5b.2 review recommended approval with three non-blocking findings.
Q5b.3 resolves two and assigns the third to acceptance. The
[claims freeze](claims.json) fixed every expected diagnostic before the
implementation. The reviewed Q5b.2 publication `681bd809` is its
[direct baseline](baseline.py).

**Probe binding.** The producer bound a probe by the raw stimulus. Two
false-success controls therefore named themselves by ID to avoid the
injection. The [producer](dispatch_test.go) now binds a probe only when
no adverse change altered the event, which is the reader's rule. Only
those two controls alter a probe event, so all 144 dispatch records
keep their Q5b.2 bytes.

**Claim rejection.** The frozen rule rejects absent, duplicate,
unsupported and conflicting claims on held paths too. Q5b.2 exercised
only the confirmed #1473 relabel. The [reader](admission.py) now accepts
each intact record first, then changes only `participants` in a private
copy. It repairs the ledger and seal, so exactly `participants` and the
summary differ. The verifier rejected all seven copies with their frozen
diagnostics:

| Held case | Private change | Diagnostic |
| --- | --- | --- |
| child-open | Field removed | `queue-ownership dev/native_console#1580` |
| child-open | #260 probe claim repeated | `queue-ownership inventory child-open` |
| child-open | #260 probe claim omitted | `queue-ownership dev/guest_image#260` |
| child-open | #260 role changed to `observer` | `queue-ownership dev/guest_image#260` |
| child-open | #260 transferred to the `dev/guest_image#0` driver | `queue-ownership dev/guest_image#260` |
| denied | Field removed | `queue-ownership inventory denied` |
| denied | #1580 driver claim invented without an enqueue | `queue-ownership inventory denied` |

`dispatch.ownership.claims` records each intact and invalid seal. The
producer's [closure test](lifecycle_test.go) now requires `reconcile` to
reject an unclassified request, a second enqueue by the focal driver and
a cheaper request without a bound probe.

**Discoverability.** The experiment boundary in [bindings](bindings.py)
confines this branch to this directory. The TOOL.R7-Q5b entry in the
[tooling-architecture index](../README.md) and the Q5b row link in the
[roadmap](../roadmap.md) belong to the acceptance commit.

The census, the #1473 rejection and all original, Q5b.1, planning and
historical results are unchanged. Events, history, both full graphs and
the 1,765-line ledger match the Q5b.2 bytes. The verdict differs from
Q5b.2 only in `source` and `dispatch.ownership.claims`.

## Q5b.2 queue participants

[Direct comparison](baseline.py) against the reviewed Q5b.1 dispatch
recovers all 144 prior records exactly after reversing the new field
and its hashes. The [ownership census](evidence/verdict.json) counts 46
distinct named cases once, excluding twins and challenges. Fifteen have
no enqueue. Of 34 enqueues, 31 belong to the console driver, one to the
image driver and two are queue-only probes. **Zero are unexplained.**

| Case and image request | Reviewed enqueue → cancel in ns | Before | After and preserved result |
| --- | --- | --- | --- |
| cheaper-bypass #260 | 236999000000 → 236999000000 | No explicit role or image retirement | FIFO probe refused with zero launches. Console and stack cleanup confirmed at 237099000000 ns |
| child-open #260 | 238099000000 → 238639000000 | No explicit role or image retirement | Probe cancelled after 540 ms. #1581 settlement and console cleanup stay open. Aggregate held |
| q5b1/waiting #1473 | 266000000000 → 266999000000 | Started image driver and observed cleanup | Driver-owned waiter. Image cleanup ends at 267099000000 ns and console at 267199000000 ns |

All three remain failed, incomplete and without clearance. In the full
parent plan #260 is an acquired rejected-lift. The [two injection sites](dispatch_test.go)
borrow that occurrence and its 10 s window for comparison. Neither
acquires an image permit, launches an image driver or charges an image
worker. The [frozen stimulus and occurrence](ownership.json) establish
the exception. A cancelled request alone cannot establish it.

The [independent reader](admission.py) accepted the intact waiting receipt
and checked a private copy with #1473 labeled as a probe and its cleanup
and charge removed. The repriced copy still claimed confirmed settlement
at 267199000000 ns and 300 ms elapsed retirement. Worker demand for
retirement fell from 400 to 300 ms. Both repaired hashes verified before
the reader rejected the copy with `queue-ownership dev/guest_image#1473`.
See `dispatch.ownership.challenge` for both seals and the altered totals.
The 13 original adverse controls, 11 Q5b.1 controls and 14 planning
controls retain their expected results.

## Q5b.1 preserved results

The [reconstruction](admission.py) derives deadlines from launcher and
command inputs and independently prices concurrent intervals by an
endpoint sweep. The [Go simulation](dispatch_test.go) processes due timers
before each admission boundary. The [FIFO and owner checks](lifecycle_test.go)
latch closure once and merge elapsed intervals in start order. See the
[receipt changes](readback.md) and [original IDs](amendment.json).

| Original watchdog | Reviewed stop ns | Corrected stop ns | Observed lateness ns |
| --- | ---: | ---: | ---: |
| command-watchdog | 267099000000 | 266999000000 | 0 |
| command-late | 267099000001 | 266999000000 | 1 |
| companion-late | 280101000000 | 280000000000 | 1000000 |
| publication-late | 280999000000 | 280000000000 | 899000000 |

The added image link #1473 queues at 266 s with 20 s of suite slack
after 62 s protected work and 32 s remaining work. Its earlier work
through #1472 is a synthetic prefix. At 266.999 s the console command
watchdog closes admission and cancels that waiter. The image driver
cleans up while the child drains and settles. The active permit releases
at 267.099 s. Console driver cleanup occupies 267.099–267.199 s within
the original 267.999 s cutoff. The workload still fails. Including stack,
retirement costs 300 ms elapsed and 400 ms of worker demand.

| Original cases | Count | Driver result | Aggregate confirmed / held |
| --- | ---: | --- | ---: |
| Refused or cancelled before child launch | 23 | 23 timely | 18 / 5 |
| Watchdog or refusal after one child | 3 | 3 timely | 3 / 0 |
| Outstanding second child | 1 | Open, child outstanding | 0 / 1 |
| Two children and publication | 9 | 9 timely | 9 / 0 |
| Overflow before driver start | 1 | No charge | 1 / 0 |

The overflow disposition comes only from the Q4a non-start proof.
In grant-minus-ms both drivers independently retire during
237.001–237.101 s. Job and allocation each advance 100 ms while two
worker slots contribute 200 ms. Of the original 27 omissions, 26 now have
one observed interval and one remains explicitly open. Five Q4a holds
survive timely driver retirement. An unresolved child retains its intent
and exclusions. The original 21 confirmed and six held dispositions for
the affected set survive for independently checked reasons.

All nine amendment scenarios matched. Stack starts 1 ms earlier in
stack-first. Its 279.999 s expiry survives the later publication failure.
The console cleanup ends exactly at its original 280.999 s retirement
boundary and remains held. The two 280 s races suppress a tied grant or
cancel a prior grant before a tied start. The late-publication boundary
admits 280999999999 ns, holds 281000000000 and 281000000001 ns.
Missing and unconfirmed driver evidence each hold despite Q4a confirmation.

The reader accepted each of eleven intact twins before rejecting its
resealed copy. It identified the late stop, a start 50 ms into retirement,
a start exactly at expiry, replacement of the stack failure, omitted,
duplicated and substituted charges, unsupported confirmation for missing
or unconfirmed retirement, an extended cleanup cutoff and confirmation
at child release. The verdict binds each diagnostic to the affected
occurrence and both seals.

## Original C09 results

The first 113 of [144 dispatch records](evidence/dispatch.gz) include 50 fresh intact
twins, 37 named cases, 13 additional honest refusals and 13 resealed
success claims. Six of the 37 named cases fit, one completes with review
and 30 fail with incomplete execution receipts. The reader agrees with
every honest decision. The 13 false successes fail semantic comparison
after the input commitment, ledger hash, seal and internal chronology all
verify. The original source receipt and the counterfactual have separate
identities.

| Boundary | Observation |
| --- | --- |
| Known fit | The pair retires at 238.699 s wall, publication at 239.099 s, job finalization at 264.600 s, custody at 265.600 s. Settlement is simulated and confirmed. No host clearance. |
| Enqueue, grant, start | Delays of 999,999 and 1,000,000 ns admit at both positions. 1,000,001 ns refuses by 1 ns. 2 ms refuses by 1 ms at the changed position only. No pair launch. A later use recheck refuses #1581 by 1 ms after one launch. |
| Queue ownership | Equal arrival preserves order. A cheaper 10 s request cannot bypass the 30 s head. A second pending request from the same driver fails. Shared stop cancels queued and granted work. |
| Companion | A shared fixture is charged once. Stack can finish at 138 or 142 s relative to the launcher, on opposite sides of the 139.099 s focal publication. A 180.001 s stack blocks the aggregate by 1 ms with the focal suite still inside budget. |
| Split | The original grant and start deficits survive a resealed handoff reset. Omitting the queue or shortening the window also fails. No borrowing from the companion. |
| Job and wall | Extra pre-start work or finalization of 2,915.002 s leaves the job 1 ms short at enqueue. An extra 3,611.002 s of custody instead limits the allocation by 1 ms. All refuse before launch. |
| Missing proof | Missing suffix, settlement or publication, reversed or overflowing time, unknown clock, stale generation, undelivered grant, borrow or permit, stopped or denied permit and cancellation block admission. The short permit has 6 s left against 42 s, a 36 s deficit. |
| Open obligation | #1581 matches exit 125, 448 bytes and its expected diagnostic. The child lacks settlement. The cheaper queued request is cancelled, the active intent remains held and the entire execution is incomplete. |
| Late results | The primary at exactly 30 s hits its watchdog. At 30 s plus 1 ns it is late by 1 ns. Cleanup cannot move either cutoff. Publication at 180.899 s misses the suite by 899 ms. The 146.099 s target case finishes 2.099 s over target and needs maintainer review. |

The [Q4a proof reader](rights.py) checks delivered, generation-bound
grant, borrow and permit transactions. A non-start uses only a continuation
with the same prefix. Unresolved delivery or child state keeps exclusions.
The [planning controls](controls.py) cover all 14 frozen names, including
an entry fit with 7 ns spare followed by a 1 ns deficit at release, a
later-deadline holder with 3 ns still active, shared work, ordered slots,
publication through use, partition substitution and duplicate charges.
The extra seal controls never substitute for a required semantic rejection.

## Q5a.2 applicability

| Profile | Rows | Acquired | Files | File bytes | Receipt ZIP bytes | Stream bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent | 38,732 | 17,724 | 15,603 | 21,006,139 | 14,493,801 | 4,689,195 |
| Jump | 38,692 | 17,890 | 15,698 | 21,041,959 | 14,569,792 | 4,723,337 |
| Successful witness | 730 | 456 | 310 | 281,361 | 224,466 | 50,128 |
| Failed witness | 730 | 409 | 231 | 185,907 | 203,935 | 46,494 |

Both witnesses have exactly the same ordered plan. The Dev console
watchdog produces CTest exit 8 and enclosing Make primary and retirement
exits 2 and 2. The 72 dependent rows have reasoned non-starts, including
39 differential and eight negative calls. Zero of those 47 commands
launch. The other 25 records remain in the plan. The complete failed
witness has simulated settlement and no clearance.

The earlier contradictory archive retains valid seals. Its first error
is `acquisition.state` at `release/inputs#0`. Among the 72 blocked rows
it reports 47 acquisitions, 23 in-process, one refusal and one non-start
with an unrelated reason. An unsupported partial Sanitize failure stays
incomplete at `sanitize/ctest#1` under `projection.unsupported`. The
two [upstream checks](evidence/upstream.json) exit 1 as required.
No projection of diagnostic uploads or gates after a full failure is
inferred.

Both full profiles retain 89 Dev and 89 Sanitize drivers, seven Release
selections and two selections per Xcode stage. The fixture streams close
before 83 consumers. The two worker partitions each carry 586 calls
distributed 155, 127, 134 and 170. Each configuration keeps 82 paired
functions, 16 reference-only rows, two exclusions and four shared
configurations. Keep all 449 negative calls, the 26 negative checks and
24 gate selections. There are 16 selected workflow jobs and 37 uploads
on the parent, 14 and 30 on the successor. The filtered legacy Windows
and Wine jobs do not contribute a job budget.

Depth follows the [pinned Q5a coverage](https://github.com/RecastIR/forge/blob/c3960bd1f9c29f973c7cf1eaadbd1dbe57ec7e4e/docs/research/tooling-architecture/tool-r7-q5a/coverage.md).
In each parent Dev and Sanitize selection, 66 of 89 drivers have only
outer coverage. All 81 missing windows per profile remain visible,
including 69 drivers, six provenance calls, five enclosing commands and
one build stage. For 33 drivers per Dev and Sanitize, the ledger shows
the 900 s fallback only conditionally on matched tooling. Preserve the
differential 180, 360 and 10 s windows, the separate 1 s cleanup and the
shorter helpers. Preserve the original output caps.

### Incremental work

The [#133 cost record](https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/cost.md)
describes the jump change. Use membership at `8da7ece` versus `7f29434`.
Five fixture images are regenerated in existing setup, including Release
and both Xcode stages. There is **no new Release test**. In each Dev
and Sanitize selection the jump projection goes from 22 methods and 75
subtests to 25 and 114, with a distinct assertion row per method.
Recovery goes from 28 to 29 main calls, with two recovered 427-entry
groups and five edge attempts.

Per applicable preset the 87 direct jump calls consist of 51 refusals,
two lifts, two queries, four optimizations, eight objects, eight links,
four 104-pair runs, four two-pair corrupted checks and four traps. That
is 424 returned values per preset. Keep the base-dependent displacement
and corruption checks in the original verifier. Separately, the parent
comparison lanes contain 52 controls, 104 rebases, 13 omissions, 10 image
and nine contract records, eight original-binding calls and two control
observers. The historical private two-build comparison and any future
omission runs remain separate obligations. Neither a net row difference
nor a changed set of filtered jobs measures incremental runtime.


## Two historical decisions

The [stopped cohort](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/attribution.md)
remains failed, incomplete and **UNCONFIRMED**. Dev console, stack and
image each timed out at 180.104 s. CTest exited 8, with 25 of 53 console
methods complete. Do not infer release or a speedup from the isolated
profiles.

| Isolated observation in s | Elapsed | Hard left | Target miss | Producer + intervening + first use | Protected total |
| --- | ---: | ---: | ---: | --- | ---: |
| Dev console | 179.646 | 0.354 | 35.646 | 47.693617 + 0.005467 + 123.960564 | 171.659648 |
| Sanitize executable | 161.110 | 18.890 | 17.110 | 39.592189 + 0.222917 + 106.066004 | 145.881110 |

The command-order proxy pairs each first use with the last successful
publisher since the preceding use in that method. There are 305 pairs
among 853 logged commands and 234 among 777. Observed first-use
median / p95 / maximum are 390.251 / 496.666 / 650.394 ms and
430.537 / 562.346 / 876.810 ms by nearest rank. These describe
heterogeneous calls in single histories. The Dev logger missed 15
Popen operations present in the full projection.

Holding only the Dev first-use component fixed leaves 56.039436 s by the
common 180 s deadline, or 20.039436 s by the console-only 144 s target.
Counting the publishers and intervening commands leaves 8.340352 s hard.
Even with all other work overlapping and no new overhead, hypothetical
5 s of protected service for each companion gives 181.659648 s, a
1.659648 s deficit. Sanitize has different companion deadlines. Neither
profile supplies a tail bound, forecast or causal attribution.

The separate [Darwin decision](https://github.com/RecastIR/forge/blob/39388b1875256cec0b189fb386a855e2a3ea24eb/docs/research/tooling-architecture/tool-r7-q3b-v0b/README.md)
still refuses `prepare`. Revision, tree, source state, tool version and
runner build require five unchanged 120 + 1 s windows. The enclosing
preparation check requires 605 s before any other cost, 5 s over 600.
After four windows only 116 s would remain. Preserve shared / BUILD /
CTest at 480 / 480 / 600 s with 396 / 322 / 420 s of original invocation
charges. Preserve 240 s replay and 300 s custody. The zero-overhead lower
bounds become 2,405 s against the 2,400 s stop and 2,705 s against the
2,700 s wall. No donor transfer or custody launch is assumed.

## Who owns the unknowns?

All real accounts remain blocked. These are the smallest missing observations
for the relevant owners to evaluate under separate authority. A single
sample can falsify a bound but cannot establish a safe upper bound.

| Cost or decision | Owner | Missing observation or review |
| --- | --- | --- |
| Launcher, service and mandatory suffix | Test, application and qualification owners | An original monotonic launcher bound, one complete command and publication sequence with ordered raw bytes, then reviewed residual bounds including outer-only and conditional work |
| Child windows and cleanup | Caller and TOOL | The effective matched-toolchain flag and applicable source deadline for each unbounded helper, explicit drain and settlement cutoffs and unchanged output ceilings |
| Queue and first use | TOOL and suite owners | One simultaneous cohort with stable arrival, grant, actual start, producer, first-use and release times, including implicit edges and later uses |
| Scheduling, fixtures and job overhead | CTest and CI owners | Slot occupancy and lock release around shared setup, pre-start gaps, build overlap and complete stage boundaries from job entry |
| Transfer, storage and readback | Evidence and CI owners | One raw upload with distinct copies, transient live-byte high-water, transfer interval, independent reopen and finalization records |
| CPU, memory and dispersion | Host and qualification owners | Synchronized worker CPU, simultaneous resident peak and service distributions from equivalent repeated complete jobs |
| Observer and retirement | TOOL with BUILD review | Bounded polling and listing overhead, successful wait, drain, no remaining family, original receipt and independent witness through release. R1 remains open |
| Preparation and containment | Darwin campaign and host owners | External monotonic wall start through verified bootstrap handoff, remaining preparation and phase overhead bounds, inventory and containment proof |
| Admission and policy | Maintainers and Q4a/Q5a owners | Review delivery, generation, clock bridge, suffix ownership, command coverage, control expectations and capacity targets. Approve no real enrollment from this evidence |

## Validation boundary and custody

[Focused and full checks](evidence/runs.json), [resource samples](evidence/resources.json),
[tool identities](evidence/tools.json), [changed consumers](evidence/impact.json)
and [upstream replay](evidence/upstream.json) cover only the pinned combination.
The original common base remains `482f269d84f4a676a0ca1b2a531c671f6e13fdec`.
The draft description lagged Q5a.2. The pinned evidence and reader
`e23cc99476d0cf66fff741715a9bd9cdf7abd6b0` govern. No Q5a code was stacked
or copied into this branch. The verified Q5a verdict including LF is
`dcbac62a3bb2e8dd3914c97b713aed0ec65aac57392fe3eba66ebf35d04c5011`.
The Q4a verdict-line SHA-256 is
`b12110f459e855956d0010687e329f637bbc5e28dc67bb36a129ca7fd7342c08`.

| Verification | Wall s | Combined RSS bytes | Incremental scratch bytes |
| --- | ---: | ---: | ---: |
| Retained Q5a.2 replay | 68.3248 | 436,125,696 | 202,110,048 |
| Q5b.3 L1 | 39.4207 | 310,820,864 | 128,073,504 |
| Q5b.3 L2 A | 50.1010 | 364,380,160 | 128,193,792 |
| Q5b.3 L2 B | 49.2223 | 367,198,208 | 128,255,296 |
| Fresh read R | 32.2608 | 365,150,208 | 3,654,976 |
| Comparison C | 0.8079 | 95,076,352 | 8,512 |
| Packaging P | 6.2953 | 205,357,056 | 2,728,864 |

Q5b.3 reused the verified Q5a.2 deliveries, replay, comparison and two
negative checks. All fresh checks above passed on their first attempt.
The monitor receipts in this package cover L1 through C. Packaging
metrics are from the separate private invocation. The Q5b.2 measurements
remain in the
[Q5b.2 receipts](https://github.com/RecastIR/forge/blob/681bd809ee6048da326e1324682d939d230c3aeb/docs/research/tooling-architecture/tool-r7-q5b/evidence/resources.json).
Before the monitored runs, a private read-only probe against the Q5b.2
records produced all seven frozen diagnostics.

Each invocation used one development slot and no heavy allocation. These
are sampled or high-water verifier measurements with the limitations in
[replay](replay.md). The monitor owns a fresh private directory and
process group per child, checks stop margins, confines caches and keeps
failure logs. Reader inputs are bounded, hash-checked and reopened from
disk. Go observes data only. Q5b transfers no real resource or process
ownership. Sampling cannot certify native containment, cleanup or any
future peak.

The first Q5b.1 focused invocation at f401d21 stopped at Go vet with
`publication redeclared in this block`. Exit 1, 23.1018 s, 313,901,056
sampled RSS bytes and 128,144,064 scratch bytes were retained with the
private logs. No Go tests or Q5b.1 readback ran after that failure. The renamed
constant passed a fresh L1 at 94621d7. Further self-review added direct
re-entry probes, required every started owner before adverse injection,
and checked the original stimulus prefix at 822a1ae. Those earlier
measurements remain in the
[Q5b.1 receipts](https://github.com/RecastIR/forge/blob/9fb1bb23c959d00b1151b5df825681305fefed77/docs/research/tooling-architecture/tool-r7-q5b/evidence/resources.json).

Earlier Q5b development failures were retained privately. Nested sandbox setup first
failed before the network-denied profile could start. Early checks
misclassified one pre-existing non-start in the bad archive, assumed
driver-only property shapes on other rows and invoked a Git fact extractor
outside the restricted child environment. The corrected checks verify
the non-start reason, decode properties only for drivers and run extraction
in the guarded environment. Private inspection probes also encountered an
argument-count mismatch, a single-row indexing error and an incorrectly
bound path in the documentation check. The corrected probes passed with
the absolute-path guard intact. Self-review
also moved driver drain to close, bound late cleanup to the original cutoff
and added independent process-body and stream checks. The measured runs
supersede the initial implementation at `dbbad52`. No frozen threshold,
expected failure or input was changed.

No new Q5a campaign, optional regeneration of absent positive exports,
Make, native CTest, guest workload, observer, inventory request, real
reservation, race build, sanitizer, provisioning, hosted run or workflow
change. The existing Q5a exports were available. No L3 or sealed
qualification, production integration, Q3b closure or Q6 work.

Keep the [owner decisions](../tool-r7-q3/decisions.md) and
[operational disposition](../tool-r7-q3-0a-acceptance/README.md).
Preserve both quarantines, markers, claims, aliases, original and protected
copies and all exclusions. CUST-01 is limited to the six missing temporary
36-byte originals with matching sealed copies. Historical settlement
remains unconfirmed. Disposition D keeps D-H unresolved, D-I bounded and
D-F withheld. Retain all nine coverage and four evidence failures, A1.2,
all nine BUILD obligations, failed Release and open application F2.
Keep #129 and #133 frozen. #137, #139 and #140 stay independent.
Darwin reservation, containment, launch authority and polling cost remain
open. R1 remains open. Stop at independent Q5b.3 re-review.
