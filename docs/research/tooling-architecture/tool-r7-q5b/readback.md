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
and [amendment](amendment.json) bind the inputs. [Dispatch](evidence/dispatch.gz)
has 144 entries in lockstep with the events. The first 113 input lines
are byte-identical to the reviewed stimuli. Each of the original 37
named cases has a fresh intact twin. Each of the original 13 challenges also
has the honestly recorded failed case with the same event digest. The producer hashes canonical event JSON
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
  premise, after seal verification. Each of the original 13 false copies must report success,
  disagree materially with the original and yield the precise frozen
  rejection. `credit-cleanup` claims primary success one nanosecond before
  cutoff and still incurs target review. Stale seals and additional
  semantic mutations are [separate controls](controls.py).

### Q5b.3 claim controls

A probe binds only to its unaltered frozen event in both the producer and
the reader. An adverse change to any event field makes a different
stimulus. The false successes in `grant-bypass` and `ignore-child` alter
the probe event, so neither copy carries the injection. No producer
branch names a scenario. Dispatch bytes are unchanged.

`dispatch.ownership.claims` has one entry per [frozen control](claims.json),
keyed by case and change. Each entry gives the intact and invalid seals,
the fields that differ from the reconstruction and the exact rejection.
Only `participants` and the summary ledger hash change in each copy.
The reader requires all seven entries and compares the remaining dispatch
verdict with the reviewed Q5b.2 publication.

### Q5b.2 queue ownership

Each dispatch data object adds `participants`, one entry per actual
`enqueue` in queue order. Each entry contains the timestamp, request,
role and owning driver. A `driver` entry identifies its launcher.
A `queue-only-probe` entry has a null owner. An empty list means no
enqueue. A duplicate attempt, shared stop and held continuation are
distinct transitions. The started driver set also includes those that
never enqueue, such as the stack companion.

The [supplement](ownership.json) binds the two exceptions to canonical
stimuli and exact occurrences. The [producer](lifecycle_test.go) checks
probe placement, transitions, cost and absence of service before sealing.
The [reader](admission.py) reconstructs the roles independently, checks
the submitted queue and validates all cleanup obligations even when
settlement is held. The false successes in `grant-bypass` and
`ignore-child` carry no injection, as described above. Their honest twins
retain it. Both false copies still fail the original semantic checks.

See `dispatch.ownership.cases` and `dispatch.ownership.census` in the [verdict](evidence/verdict.json)
for the 46 named scenarios. The new `challenge` gives both seals, the
source, recomputed costs and summary, changed fields and precise rejection
for the private copy of `q5b1/waiting`. It adds no dispatch stimulus.

All 144 data hashes and record seals change. [Baseline replay](baseline.py)
removes only the new field and recomputes both hashes to recover every
reviewed line byte for byte. The 37 dispatch ledger entries carry new
hashes. The stimulus stream, planning entries, graph files and history
remain identical. The comparison, verdict, source identity and run records
bind the new implementation and measurements.

### Q5b.1 receipt changes

[Baseline replay](baseline.py) uses the pinned Git objects and checks the
five original files separately from the amendment. It joins only the 37
original case IDs. See `dispatch.reconciliation` for the four before/after
comparisons and all 27 previously missing drivers by ID, with raw Q4a
disposition, launch count, corrected owner record, aggregate and costs.
The original checks, authorities, continuations, launch windows, non-starts,
assertions, decision vectors, outcomes and clearance are verified unchanged.

A field comparison of all 113 original records, including repetitions,
found 37 changes to existing event lists (26 named cleanups and 11
honest twins) and 27 changes to existing queues (19 explicit stops on
empty queues, six corrected watchdogs and two suppressed tied grants).
These counts include repeats only for the wire comparison. None of the
other original payload fields changed. All 113 summary ledger hashes and
record seals changed because the data gained the fields below.

* `stop` is null on normal completion. Otherwise it gives the first effective
  timestamp, stage, cause, account and occurrence. `watchdogs` records
  occurrence, original expiry, observation and lateness independently.
  The earlier deadline wins even when its observation comes later.
  `queue` records stop even before first enqueue, then immediate cancellations.
  Zero-delay cancellation also suppresses a tied grant. The staggered start
  control separately proves cancellation of a previously granted request.
  An overflow before launch records refusal at the last valid synthetic
  instant. No foreign clock or Q4a tick is converted to an absolute time.
* `q4a` is the child or non-start disposition. The original proof and
  exclusions stay local to that owner. `retirements` gives each driver ID,
  exclusive cleanup cutoff, observed start, end, state and reason. Open rows
  carry null endpoints. The original driver, stack and any waiting image
  driver have distinct obligations. `events` retains completed observations
  and adds the observed cleanup spans. A stopped in-flight publication keeps its actual observation. No observation follows from
  the unused part of a reserve.
* `settlement` now combines all applicable owners. `settled_ns` gives the last
  required confirmed cleanup end, or null when held or no driver started.
  The decision's launch count remains the count of focal children.
  `closed` describes admission only. Workload failure and clearance remain
  independent of the disposition.
* `costs` records the union of observed job intervals (including waits), the
  last observed job and allocation endpoints, weighted worker demand, and
  the union and sum of retirement intervals. The wall begins at zero.
  Job time excludes the leading offset and final custody. The simulation
  assigns three workers to build, two to the shared fixture, zero to the
  external queue, scheduling gap and prework offset, and one to each
  other exclusive job interval. An in-driver queue occupies its slot.
  Child service replaces the enclosing span during that service. Open
  intervals contribute no guessed remainder. Endpoints are observations,
  never a claim that an incomplete job finished.
* `waiter` is null without the added FIFO request. Otherwise it records the
  image link, first use, original launcher, arrival, suite expiry, protected
  and remaining suite costs, and suite, job and allocation slack at entry.
  The input adds `wait` from the frozen amendment for that case. A forged
  start adds `foreign_start`, an open event and a held disposition.
* The last 31 entries contain nine new honest scenarios and eleven pairs
  of intact and adverse receipts. `dispatch.amendment` gives their outcomes
  and exact semantic diagnostics. Each adverse copy is checked against
  its own single changed premise and against the independent reconstruction.
  Changes confined to aggregate claims preserve the data hash while changing
  the record seal. Data changes also replace the ledger digest. The ledger
  retains 37 dispatch summaries and the unchanged planning lines.
  The verdict, comparison and impact records bind the amended source.
  Resource, upstream and run records describe the fresh invocations.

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
