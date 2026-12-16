# V.0a frozen expectations

Parent 9912b01f9a215dc49e06db178825892c685b294d (tree
f6a141b42eb72724fb242f8517d3d4c93d346dd2) published the [V.0
bundle](../tool-r7-q3b-v0/README.md) measured at b877033. Keep its
b794e29 freeze, all 61 cases, 87 children, 22 synthetic Make owners,
five producer selections, and the original source pins. This amendment
changes the witness requirements below. No live dispatch or native credit.

[Mutation catalogue](mutations.tsv) identifies the new controls. Preserve
the 1,140 labels and purposes in [the original report](../tool-r7-q3b-v0/evidence/controls.json),
mapping moved assertions individually. Each control must reach its named
check after an intact positive replay. Distinguish genuine ambiguity from
rejection. Never count the extra fault fixtures as scheduled operations.

## F1 · full call order

Read [the owner](../../../../tools/internal/reservedwait/owner.go) and
[the virtual platform](../../../../tools/internal/reservedwait/testkit/script.go)
as the contract. The [capped projection](../tool-r7-q3b1/lifecycle.md)
is a compatibility check only. Consume every raw call once, in order.

* Preserve the exact construction refusals. After acquisition bind one
  leader. Respect the primary poll loop (pending, interruption, stop
  request, final sample), cancellation and cutoff. Check the first
  terminal across authority, settlement and consumption. A failed query
  is distinct from disappearance. A pending wait consumes nothing.
* Query membership before intervention. An observation error vetoes
  intervention. A terminal and lone leader needs no stop. Otherwise
  require fresh authority, recheck a terminal's membership, and signal
  at most once before sealing and before expiry. Reconcile each error
  and any terminal conflict to its precise step.
* A settlement iteration starts with exit, retries interruption within
  budget, and queries membership only on a valid terminal with time
  remaining. Save the first survivor witness, require the same protocol
  for every later poll, and finish on error, lone terminal or expiry.
  Validate the scripted clock, including 1 ms primary and 2 ms settlement
  pauses clipped to the relevant window. Only the first five exits and
  memberships and four waits advance the kit clock by 10 µs. Equal
  timestamps do not make different operations interchangeable.
* Seal permanently before waiting. Check legal interrupted and pending
  retries, one consumption followed by final lookup even on conflict,
  and one local handle release. A boundary-refused call is absent.
  Exhaustion forbids consumption, proves no absence and preserves the
  claim. Refuse unaccounted calls, including extra complete poll pairs.
* Both original T10 rows have 5,010 calls. At 5,000,090,000 ns swap only
  the last exit and membership. V.0 accepts both, V.0a must reject both.
  The length and timestamp identify the reproducer only.

## F2 · one operation per Make occurrence

For each repetition use the following fields in order and one shared
15 s outer expiry. Start the next child on the preceding completion
clock. Reserve each child's five seconds from the remaining window.
Keep one original configuration lock and marker identity across both
legs, one acknowledgement after the last attempted leg, a separate
synthetic Make completion, one logical release decision, then one lock
close. Verify the claim before and after child custody. Retain failed
claims and prove reuse is refused. Child handle releases do not release
the operation. T09 companions remain independent owners.

| Pair | First | Second | Final acknowledgement | Release |
| --- | --- | --- | ---: | --- |
| T02 | FullRegistration, cli and extra | Registration, cli | 0 | Yes, only with both Release prerequisites |
| T03 | Registration | Execution, valid cli fixture XML | 0 | Yes, bounded fixture only |
| T04 | Registration | Execution, diagnostic and exit 7 | 7 | No, preserve claim |

Keep the missing-claim downstream sentinel and error-suppression probes
on separate copies, outside the operational event stream. No admission
oracle. For each pair also fail the first child (no second attempt) and
delay the second to cutoff (refusal before Start). Both must refuse
success and keep the claim. These are additional synthetic controls.

## F3 · drain timing

For every listing record the actual drain call on the same clock as the
owner. A pre-start refusal has no retirement window, a zero supplied
deadline and bounded descriptor cleanup only. After acquisition require
entry after local release, original budget capped by the enclosing
expiry, supplied deadline exactly retirement start plus budget, and
completion and final elapsed consistent with the independent script.
No second window. Timely EOF may complete. Timeout, late EOF, overflow,
read error or an unresolved owner veto success and keep any received
prefix. Execution with inherited streams has no listing drain.

In both T06 repetitions retirement starts at 40,000 ns. Drain entry at
100,000 ns leaves 4,999,940,000 ns. The writer timeout must end at
5,000,040,000 ns. A test-only restarted deadline of 5,000,100,000 ns
passes the old duration check but must fail the corrected comparison
even with the same timeout diagnostic. Also exercise a shortened window
after a delayed acquisition, a pre-launch refusal and a late clean EOF.
