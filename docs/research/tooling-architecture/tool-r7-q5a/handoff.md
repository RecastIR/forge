# Q5b input status

**Partial.** The ordering and identity records support review of the
workload definition. No resource envelope can be justified from them.
The [replay](replay.md) produces one independent export per subject.
The witness is a small control set and has no workload credit.

## Reading the export

1. Check `index.json`, `records/verdict.json` and the source pins.
   Select `records/parent/` or `records/jump/`. Do not combine jobs
   or attempts from distinct trees.
2. Read the first line of `expected.jsonl.gz` as the context.
   Resolve each `identity.lane` in `lanes` for the producer, run,
   attempt, revision, tree and preset. Join the remaining lines on
   `id` within that context. Verify the full decompressed commitment.
3. Read `handoff.jsonl.gz` the same way. Use `q5a-handoff-v2` for
   [Q5a.1](corrections.md) and [Q5a.2](applicability.md). Version 2
   adds `cwd` to each row, null for logical
   work. Earlier v1 exports lack this field and use the earlier graph.
   Verify the directory against the matching expected request. Rows
   follow definition order.
   `after` gives the necessary predecessor IDs. Preserve the attached
   helper lanes, fixture owners, `identity.parent` and each consumer's
   own assertions. The build-ready record owns the product. Follow
   `ctest#0` to the enclosing command's completion at `ctest#1` before
   using its result. Count the command only once. Respect the CTest
   properties, including exclusive groups. Use `owners.locks` in the
   verdict for the observed lock orders. Independent workers can finish
   in different orders.
4. `condition`, `acquisition`, `expected`, `inputs`, `reference` and
   `transient` distinguish launched work from in-process checks,
   refusals, filters and missing transient bytes. A conditional
   non-launch is still an obligation. The command digest indexes the
   exact argv and slice in the expected stream. A method, operation
   token and attached physical request can describe different aspects
   of the same work. Row count is never a count of launches.
5. `files` and `streams` give observed simulated byte lengths. Use
   `file-sizes.json`, `observed.zip` and the matching bundle for
   readback. Count a shared product once under its owner. Its consumers
   still have distinct requirements. Duplicate publications are
   separate storage even with identical digests. The archive contains
   its own copies of journal data. Review `scope.json` and the
   [coverage limits](coverage.md) before interpreting a lane.

## Failed witness readback

Q5a.2 keeps v2. Join `records/watchdog/handoff.jsonl.gz` to the
same `records/witness/expected.jsonl.gz` as the successful witness.
The two exports have identical obligation IDs, planned command digests,
working directories and order requirements. Use `acquisition == "acquired"`
for launches and check the actual request in the matching observed ZIP.
`command` identifies a planned request even when it never ran.

For each of the 72 blocked rows the effective `expected` and
`acquisition` are `not-started`. Files and streams are empty.
`condition` retains the original plan branch. The terminal's
`effects.blocked_by` names the native close. This includes the local
reference-refusal test whose own branch was never reached. The
[readback](records.py) checks every row against the journal, all
47 withheld commands and the 231 remaining files in both exercises
and the separate replay. The [watchdog verdict](evidence/watchdog.json)
records the actual failure. Neither witness supplies workload credit.

## Missing inputs

The pinned durations and limits are constraints or simulated values.
The evidence index measures only the private verifier. Historical
timings describe specific prior producers, including the failed
cohort. Neither can establish service time, queue behavior, concurrency,
peak live storage, archive growth, transfer, verification or cleanup
cost for new executions. Real platform and tool identities, complete
conditional and transient evidence, independent observer inputs,
producer artifacts and descendant settlement remain unavailable for
affected work. The original applications and controls stay frozen.
The incomplete historical ledger cannot clear a claim.

No budget model, cumulative admission, queue accounting, headroom
decision, C09 experiment or execution plan is part of Q5a. Any next
stage requires a separate maintainer decision.
