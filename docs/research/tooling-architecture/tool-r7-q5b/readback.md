# Reading the evidence

The [file manifest](evidence/SHA256SUMS) covers all evidence files other
than itself. [Comparison](evidence/comparison.json) gives byte counts and
SHA-256, including the uncompressed streams. [Reproduction](replay.md)
describes the isolated invocations. All timestamps and durations below
are integer nanoseconds unless a field explicitly gives a different unit.
JSON and JSON Lines use sorted keys, no optional spaces, and a terminal LF.
Gzip streams have deterministic headers. The maximum line length is 3 MiB.
Read the verdict and the ledger together.

## Binding

[Source map](sources.json) → [Q5a input checks](bindings.py) →
[occurrence joins](inventory.py). For each subject use the independently
exported expected stream and the v2 handoff. The leading context and ID,
identity, lane, owner, revision, tree, producer, attempt, preset, ordinal,
parent, variant, effective command digest, working directory, condition,
inputs, reference, transients and predecessors bind the projection. The
expected request retains the exact argv and environment. Check the physical
request against that request under its observed producer. Check execution
order separately from definition order. No submitted argv is executed.

Match the supplied ZIP to the observed copy, section hashes and lengths.
Join manifest hashes to actual plan and execution records. Verify file
bytes, delivered path set, stream hex, size, EOF and hash. Check scope,
selection, fixture predecessors, lock ownership through close and the
independently replayed owner reports. These checks build on the original
[Q5a.2 verifier](https://github.com/RecastIR/forge/blob/c3960bd1f9c29f973c7cf1eaadbd1dbe57ec7e4e/docs/research/tooling-architecture/tool-r7-q5a/verify.py).
Trust starts with the local pinned Git objects and the matching retained
commitments. A producer's own hash is only a consistency check.

[Verdict](evidence/verdict.json) records one profile at a time. The
`projection` vector is rows, acquired calls, stored files, file bytes and
delivery ZIP bytes. `classes` assigns a single role per occurrence. All
drivers and CTest command closes are nested, including those without a
window. `unresolved` in the planning section also lists every missing
window across roles. A physical total therefore comes from acquisition,
never a class count. A justified non-launch still incurs its logical
record. `ctest#0` is the result and `ctest#1` is the one acquired close.
A downstream user must depend on both.

Storage includes each delivered file, the delivered receipt ZIP, the
separate observed ZIP, the complete matching profile export including
owner reports and the profile verdict. Report raw stream and expanded
section bytes separately. Their encodings already occupy space within
each archive. One producer's shared output can serve several consumers,
each with its own time and stored copies. Files remain live through
readback in this model. The retention figures describe one delivery and
one export. Repeats, private caches, global indexes and the Q5b records
are verifier storage. Physical native output sizes, transient peaks and
custody copies still need bounds.

## Dispatch

[Events](evidence/events.jsonl) contain only the input, case ID and, for
a challenge, a producer-side change. The immutable [catalogue](cases.json)
is the reader's source of those inputs. [Dispatch](evidence/dispatch.gz)
has 113 entries in lockstep with the events. Each named case has a fresh
intact twin. Each of 13 challenges also has the honestly recorded failed
case with the same event digest. The producer hashes canonical event JSON
without LF, the full data object within the summary, and the complete
record excluding its seal. Independent acceptance always uses the original
trace and commitments.

* `events` gives label, start and end. The companion is a separate
  overlapping interval. A null end is still open. `queue` gives timestamp,
  occurrence and transition. `launches` gives occurrence, start, primary
  cutoff and original retirement cutoff. A late primary receives no new
  cleanup allowance. Only the two simulated child commands count here.
* Each `checks` entry gives stage, ID, now, accounts and all failures.
  Each account gives name, anchor, expiry, unchanged operation window,
  named remaining costs and signed slack. A null value blocks a fit.
  Failures give account, reason and deficit. The original suite reports a
  missing child-settlement bound, including when the permit also lacks it.
  Clock or arithmetic rejection precedes incomparable timestamps.
* `authority` identifies the Q4a journal, its line digest, the ordered
  transaction results and exclusions. `continuation` binds the appropriate
  trace after the common prefix. The hypothetical conversion uses only
  remaining ticks at enqueue. The start transaction's discrete guard is
  checked in its own clock. No sampled host epoch or absolute wall
  translation is used.
* `assertion_passed` means the first-use observation matches its expected
  return code, byte count and diagnostic. It can pass while retirement is
  open. The enclosing assertion, teardown and publication rows are still
  owed. The summary decision gives stage, reason, limiting account, deficit
  and child launches. The occurrence, semantic result, completeness,
  capacity, settlement and clearance are separate fields.
* The [reader](admission.py) reconstructs the original receipt first. For
  adverse copies it also checks every dependent field under the changed
  premise, after seal verification. The false copy must report success,
  disagree materially with the original and yield the precise frozen
  rejection. `credit-cleanup` claims primary success one nanosecond before
  cutoff and still incurs target review. Stale seals and additional
  semantic mutations are [separate controls](controls.py).

## Planning

[Parent rows](evidence/parent-rows.gz) and [jump rows](evidence/jump-rows.gz)
are in definition order. Each row gives ID, job, role, acquisition,
command window (`-1` for absent), distinct cleanup allowance, file bytes,
stream bytes and four timing triples. Each triple gives absolute start,
end and embedded FIFO wait. The order is nominal free, nominal FIFO,
upper free and upper FIFO. Wait precedes service.

The [placements](waves.json) are frozen assumptions. CTest retains
scheduling and watchdog authority. The [Go calculation](planning_test.go)
uses predecessor completion with preceding-wave barriers. The [Python
reader](planning.py) uses a topological traversal with all earlier waves.
A driver occupies its slots until its complete row, including its own
drain at close. Its service and its children's work are exclusive. The
outer suite sensitivity conservatively includes that final drain. The
ledger separately identifies publication, pre-start wait and cleanup.
Process bodies run from the first method through process publication.
The combined body row excludes outer setup, cleanup and inter-group gaps.
The conservative sum of both outer intervals remains visible too.

[Parent demand](evidence/parent-fifo.gz) and [jump demand](evidence/jump-fifo.gz)
are interleaved tagged JSON Lines.

* `hold` gives service level, producer, first use, arrival, grant, release
  and deadline relative to the simultaneous group start. All intervening
  work and the use's settlement stay protected. Later dependent uses
  remain their own work. No implicit or unpriced edges earn credit.
* `due` gives service level, first producer of the group, time, deadline,
  remaining work due, additional running service with a later deadline
  and signed slack. Evaluate at entry, each new request and each release
  while work remains due. The reader sweeps residuals by deadline. It
  independently reconstructs FIFO order using a heap with definition order
  as the tie-breaker. A running holder contributes only its remaining time
  and only once. Continuing after a deficit is counterfactual planning.
* `suite`, `body`, `sum`, `job` and `allocation` give service level,
  serialization flag, account, start, end, hard slack and target slack.
  Sums use a zero origin to express work. A null target is unassigned.
  No job acquires an inferred platform default.

[Account ledger](evidence/ledger.jsonl.gz) gives profile, scenario,
account and expanded metrics. Synthetic inputs come from the
[limits](limits.json). Sweep disjoint exclusive intervals for busy wall,
idle time, weighted worker time and simultaneous worker peak. Record CPU
at half worker time and memory at 16 MiB per simultaneous modeled worker.
These are sensitivity assumptions. A job lasting longer than a suite does
not change that suite's expiry. `fit` in a sensitivity row describes that
single account only. The host verdict remains `blocked-unknown`.

[Historical facts](evidence/history.json) contain ordered compact commands
and preparation roles. [Historical calculations](evidence/history.gz) give
Dev, Sanitize and preparation in that order. The final vector gives required
seconds, signed phase slack, required stop budget and required wall budget.
The [reader](history.py) reopens the pinned Git inventory, per-command logs,
JUnit, CTest output, stopped record, phase policy and invocation tables.
Historical and synthetic measurements remain separate.
