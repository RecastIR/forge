# Decisions and review boundaries

[Independent reconstruction](../tool-r7-q3/evidence.md#independent-reconstruction) · [Owner coverage](coverage.md) · [Remaining inputs](handoff.md)

## Decisions for owner review

1. **Keep the experiment private.** Put the Python support and its
   focused tests beside the research record. The production CTest
   [source list](../../../../tools/internal/ctestsession/source.go)
   includes the entire `tests` and `tools` trees. Adding this code to
   either would change existing source identities. There is no new
   Make, CMake, CI, Python package or Go interface.
2. **Trust an independently committed population.** Use the reviewed
   inventories and selectors as authorities where available. A proposed
   Python projection fills a missing occurrence rule. The graph binds
   sites, values, dependencies, applicability and expected dispositions
   before any receipt is read. The previous hashes remain prerequisites.
   An aggregate, another worker or an old trace cannot select a smaller
   population. Precedence within a driver and across required
   handoffs permits different legal serializations of independent work.
3. **Make the delivery falsifiable.** Keep a small bounded wire contract.
   Each reader admission requires a complete inventory, original byte
   comparison, closed command and terminal relationships, and the
   appropriate Python owner checks. A fully reported failure can
   satisfy completeness and still fail semantically. Unknown settlement
   never permits release. The history profile admits a preserved failure
   for inspection and keeps that verdict.
4. **Limit the inference.** The controlled writer can copy expected
   bytes. This tests the reader's rejection boundaries and exercises
   original decision code. It cannot demonstrate independent physical
   observation. The projection is fallible, particularly where the
   pinned sources contain conditional helpers or PE-dependent assertions.
   Review the [coverage limits](coverage.md) and the secondary comparisons
   to independently retained data. Real receipts require a separately
   reviewed format, custody chain and producer integration.

## Independent review and Q5a.1

The independent review of `bf649a9` reproduced the decisive omission.
It identified two blockers in the working-directory and enclosing
command expectations and a third issue in the simulated table.
[The correction record](corrections.md) identifies the source rules
and the [additional freeze](corrections.json) at
`3cfe3c249a11693cb336160240619c7f21fab08e` (tree
`fed3c84548e3714677bcf70fb630c278272b3256`) precedes the
[measured reader](replay.md).

The focused tests use the registered command properties, a separate
slot-by-slot oracle and explicit outer status pairs. The first attempt
at the new table test used a partial graph that failed the directory
coverage check. The test now checks the full frozen successor.
The [updated evidence](evidence/README.md) records the fresh runs.
A separate readback paired every [v2 handoff](handoff.md) row with its
expected row by ID in definition order. Command digests, working
directories, inputs and dependencies matched. The parent, successor
and witness have 17,724, 17,890 and 456 physical commands respectively.
Decoding the 16 simulated IR products in the relocated successor
reproduced both frozen table hashes and all 256 displacements per file.
Independent re-review of these changes and owner acceptance remain open.

## Earlier implementation self-review

The first projection left some helper requests at inventory depth.
[Companions](supplement.md) and [lift detail](lift-detail.md) add
explicit coverage without removing the earlier commitments. The
[process revision](process-detail.md) replaces incomplete controlled
data, corrects execution numbering, and requires both owner publications
and the original method summaries. The [delivery rules](delivery.md)
check locks and cross-owner evidence. A watchdog control also exposed a
contradiction between cleanup and an apparently successful outer report.
That reader required failed XML, CTest exit and summary but still
allowed a successful Make receipt. Q5a.1 closes that gap.
The old green XML is a separate focused rejection.

[Completion checks](precedence.md) now require the producer to close
before a fixture consumer starts. A separate check accounts for workflow
IDs declared on list items. For the [pilot](pilot-detail.md), the
evaluator-only exercise overstated which control results are eligible
and could not validate the separate input, target and Windows receipts.
Keep the original units as regression controls and require the v3 owner
on the additional controlled bytes. The independent qualification entry
point retains the failed baseline, suppresses positive target evidence
from the entire control arm and preserves Windows credit. Its ordinary
counterpart still leaves all seven pilot forms partial.

No control was removed or granted credit for a different failure.
The source-bound design is a proposed private adapter. It does not
establish parity with a production replacement, change a reviewed case
definition or invalidate historical evidence. Those checks were implementation self-review.

## Memory and Resource Safety

* The [monitor](limits.py) owns one private run root and oversees the
  interpreter and serial local Git reads. Source hydration checks object
  sizes, aggregate bytes, paths and content. The subprocess and network
  boundary is exercised by focused policy checks and the offline runs.
  No measurements apply to a native driver or a future job.
* The [file reader](strict.py) holds the root and each descended
  directory while opening the next component. File descriptors close
  on return or exception. Reject non-regular files, links, duplicate
  names, extra files and changes noticed at readback. Require private
  quiescent input. No guarantee against an actively changing directory.
* The [journal](journal.py) checks member count, offset, sizes,
  metadata and CRC. It bounds inflation and retains only per-row
  fingerprints between passes. Paths from the archive are never
  extraction destinations. Tests exercise malformed lengths, headers,
  duplicate keys, aliases, tails, missing files and substitutions.
* The assessment owns each disposable verified copy. Python owners
  borrow its bytes during the call. Keep partial roots on unexpected
  failure. Release only scratch created by this run after a checked
  result. C12 repeats on a private copy of the relocated submission.
  The comparison reads four distinct run roots without modifying them.
  During pilot decision replay the owner borrows a checked snapshot.
  Context managers restore the previous Git readers, working directory,
  argv and output stream. The full JSON stays local and the verdict
  commits to its canonical size and hash.
  [Measurement limits](replay.md#resource-and-custody-boundary) cover
  sampled peaks and gaps. No instrumented or native component ran.

## Original publication and target branch

The [original evidence](https://github.com/RecastIR/forge/tree/fd32ca37399c05e34af6b136f56e3b0d53d2c824/docs/research/tooling-architecture/tool-r7-q5a/evidence) was committed at
`fd32ca37399c05e34af6b136f56e3b0d53d2c824`,
tree `e7e014f2cdfc577a0aa30c92dd380b9ae0e4623f`.
A clean `replay` and `compare` at that commit reproduced the pinned
reader's verdict, all 27 replay files and the C12 comparison. Use the
[original commands](https://github.com/RecastIR/forge/blob/fd32ca37399c05e34af6b136f56e3b0d53d2c824/docs/research/tooling-architecture/tool-r7-q5a/replay.md#commands) with the same two exercise and
recheck roots and a fresh replay root. The replay took 61.0681 seconds
with a combined RSS bound of 462,749,696 bytes and 201,880,448 bytes
sampled scratch. The comparison took 2.1783 seconds with 119,259,136
and 66,075,200 bytes respectively. Both exited 0.

Before publication, the remote `codex/tool-r2-r3-base` advanced through
#138 to `9fb031674779890494dae945bd7795f350d3ace8`,
tree `6f5947d5e54182798347c6d4db8250cacdf8ce27`.
GitHub metadata and local Git objects agree. Its first parent and
the Q5a merge base are both the requested candidate
`482f269d84f4a676a0ca1b2a531c671f6e13fdec`. The only additions on
the target side were `docs/research/ci-local/README.md` and
`docs/research/ci-local/coverage.md`. No measured source, owner
definition, workflow or Q5a path changed. Keep the original pins
and lineage. Neither #138 nor #137 supplies Q5a evidence.

## Smallest remaining decisions

Application owners need to review the proposed occurrences, assumptions
about simulated inputs and which inner paths still need new evidence.
Tooling owners need to review the private delivery, generation dispatch,
failure semantics and retained-file rules. A later maintainer decision
would be needed to use the partial export for any next stage. H2 and R1
stay with [#137](https://github.com/RecastIR/forge/pull/137).
This work grants no Q3b closure, Q3c, operational Q4a, Q4b, Q5b,
native qualification or merge.
