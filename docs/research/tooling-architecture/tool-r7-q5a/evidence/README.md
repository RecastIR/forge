# Q5a offline evidence

**Q5a.2 implementation self-review.** The [native prerequisite rules](../applicability.md)
extend the [Q5a.1 publication](https://github.com/RecastIR/forge/tree/908fc75f3eed8469b4fa70bcfb092639c72fefa7/docs/research/tooling-architecture/tool-r7-q5a/evidence).
The current results await independent re-review. The two complete exercises and the
relocated replay agree byte for byte on the applicable outputs.
The parent and successor are simulations. The preserved historical
result is **failed, incomplete, UNCONFIRMED**. Every profile denies
qualification and claim clearance. Capacity is unassessed.

[Run the commands](../replay.md) · [Check the source identities](../contract.md#trust-roots) · [Review coverage](../coverage.md) · [Check the files](SHA256SUMS)

## What establishes the result

* [Environment](environment.json) identifies the clean reader
  `e23cc99476d0cf66fff741715a9bd9cdf7abd6b0` and tree
  `741139809063e3d12d032f626f2c8a10b6d42ed0`. It pins Python
  3.12.16, Git 2.56.1 and zlib 1.2.12. The [primary
  commitments](../freeze.json) were frozen before implementation at
  `cac9b10406bc71181fb9e83f272198efaaf5ef3d`,
  tree `dac52241e2ae7068f01dc675ea1f64bcdfaae4c8`.
  The subsequent expectation commits and file digests are also
  bound in the verdict. The reader checks all of them against Git.
  The [revision history](../review.md#independent-review-and-q5a1)
  explains each extension.
* [Verdict](verdict.json) is the canonical record, including lane
  witnesses, commitments, observed member hashes and owner responses.
  Its SHA-256 over the full file including LF is
  `dcbac62a3bb2e8dd3914c97b713aed0ec65aac57392fe3eba66ebf35d04c5011`
  (`43597` bytes). Each synthetic profile's `expectation` hashes
  the **decompressed** context and ordered expansion.
* [Comparison](comparison.json) covers all 34 files in each
  [exercise](index.json) and all 31 files in the independent
  [replay](replay-index.json). Its fourth index is the
  [relocated C12 recheck](recheck-index.json), including
  [the 36 repeated control records](recheck-controls.jsonl).
  The original path was absent during readback. The recheck made
  and verified private copies before mutation.
* [37 focused tests](focused.json) cover framing, limits, offline
  policy, worker orders, repeated readback, physical bytes, owner
  decisions and conflicting receipts. For the [intact submission](valid.json)
  the reader exits 0. For the [changed submission](invalid.json)
  it exits 1 at `request.interpreter` for `dev/native_executable#0`.
  It does not run the named interpreter.
* [History](history.json) contains the original generation decisions,
  raw prefix names and remaining gaps. See [the provenance
  analysis](../history.md) for the three 180.104-second Dev timeouts,
  CTest exit 8 and missing evidence. Later successes belong to
  separate attempts.

The separate audit matched all 32 earlier test names and all 115 earlier
control IDs, intact verdicts, first rules and occurrences. The four original
profile verdicts and 27 of the 30 prior deterministic files remained
byte-identical. Only the controls, samples and run-level verdict changed.
The audit also compared planned requests, actual acquisitions, file sizes
and producer hashes across the 78,154 original rows and 730 failed rows.

## Measured population

The three expansion indexes below count artifacts declared by the
obligations. Reopened files also include the copied retention views
and JUnit documents. Those byte totals exclude the separately measured
journal. Each profile is independent. Counts are occurrences across
the declared graph, including in-process actions and non-launches.

| Profile | Lanes | Rows | Declared artifacts | Reopened files | File bytes | Journal bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [parent](parent/index.json) | 251 | 38,732 | 14,714 | 15,603 | 21,006,139 | 14,493,801 |
| [jump](jump/index.json) | 249 | 38,692 | 14,809 | 15,698 | 21,041,959 | 14,569,792 |
| [witness](witness/index.json) | 16 | 730 | 279 | 310 | 281,361 | 224,466 |

The respective [parent](parent/scope.json), [jump](jump/scope.json)
and [witness](witness/scope.json) driver maps show exactly how far each
projection goes. In particular, 66 of the 89 parent Dev selections
end at the external driver boundary. The same applies to Sanitize.
Synthetic completeness never supplies missing historical or inner
evidence. The smaller successor graph reflects changed applicability
as well as added jump work.

The `witnesses` map in the verdict is keyed by profile. In each full
subject `dev/executable_contract#3` and `#4` carry the same subtest
label under one parent with distinct ordinals. The parent fixture
`dev/fixtures#1` has 39 Dev consumers. The successor's `dev/fixtures#2`
also has 39. The small witness has only three consumers. The
`negative/controls#468` refusal on each full subject records a reference
binary digest mismatch with no commands and no products. The small
witness exercises that refusal at `negative/controls#12`.

For each full subject, compare the small submitted v3 projections with
the original owner's complete outputs using `owners.pilot` and the
exercise index. The [parent ordinary](parent/gate/cpu3c-independent.json)
and [failure control](parent/gate/cpu3c-failure-control.json) stay
separate from the [successor ordinary](jump/gate/cpu3c-independent.json)
and [failure control](jump/gate/cpu3c-failure-control.json).
The owner's decision for each deliberately incomplete control exits 2.
The simulated independent Windows reference passes. No positive
target qualification credit survives in that arm.

## Rejection ledger

Each [record](controls.jsonl) identifies its intact verdict digest,
rejected verdict digest, profile, first rule, occurrence and
disposition. The two verdict digests here hash canonical JSON without
a trailing LF. The campaign starts each case with another intact
readback in the same context. It then requires the exact rule and
occurrence in the corresponding [83 initial controls](../negative-controls.json)
or the additional [helper](../supplement.json), [lift](../lift-detail.json),
[process](../process-detail.json), [delivery](../delivery.json),
[order](../precedence.json), [pilot](../pilot-detail.json), [Q5a.1](../corrections.json)
and [Q5a.2](../applicability.json) controls. All 132 matched per exercise,
including 94 on the witness, 29 on the parent, three on the successor and six on
history. The repeat and recheck earn no additional case credit.

| Group | Matched | What the reader distinguished |
| --- | ---: | --- |
| C08 | 28 | Blocked results, watchdog contradictions, trap and status, control fault, broken pipe, merged or separate routing, EOF, timeout retirement, cleanup, enclosing command status and retirement, sentinels and forbidden effects |
| C10 | 38 | Prerequisite eligibility, joint omission, duplicate at constant count, ordinal, order, skip, setup and teardown, branch, terminal, selection, fixture and command completion, lock and consumer dependencies, partial XML |
| C11 | 24 | Revision, tree, run, attempt, producer, interpreter, command, cwd, environment, fixture, reference, variant, executable, parent and equal bytes from a different occurrence |
| C12 | 36 | Blocked files and publication, product swap, damaged slot 41, missing IR, nested results, traces, shared configuration, digest syntax, keys, aliases, archive end, generation, gate and control credit |
| C14 | 6 | Relabelling, mixed trial and BUILD generations, later success, erased timeout and successor publication substituted for subject |

[37 raw excerpts](samples.jsonl) preserve selected intact and changed
records. The positive inputs include distinct legal interleavings,
repeated labels with distinct ordinals, a shared fixture with multiple
consumers, a justified refusal without a command, correct traps,
pipe handling and a retired timeout control. For `C08.watchdog-clean`
the enclosing deadline is 180 seconds. The cleanup exit is −9 after
another 12 simulated nanoseconds. The recorded retirement, failed
JUnit, CTest exit 8 and Make primary and retirement exits of 2 agree. The reader still reports
`terminal.watchdog`, complete evidence and semantic failure. A separate
test rejects the corresponding green XML. A green Make receipt after
the watchdog and a stale successful retirement produce incomplete
evidence. A failed Make receipt after a successful test also fails
reconciliation. The Q5a.1 C12 case reopens the corrupted module and
detects the change to slot 41 at its owner after relocation.

### The watchdog and the original contradiction

The successful and [failed](watchdog.json) witness have the same plan
member SHA-256, `8b045de0687a2145da6fa47dfbbee17c14e71799d168f380102609833463f641`.
The failed branch has 730 rows, 231 retained files (185,907 bytes)
and a 203,935-byte journal. All 12 Windows fixture references remain.
There are 409 acquisitions instead of 456. The 53 Release and 19
negative rows all point to `dev/ctest#1` as their blocker. Their
47 planned calls have no actual request. Their 79 products, including
coverage views and retained streams, are absent. The differential owner
map is empty. Only `terminal.watchdog` remains at `dev/native_console#0`.

The [old archive](https://github.com/RecastIR/forge/blob/908fc75f3eed8469b4fa70bcfb092639c72fefa7/docs/research/tooling-architecture/tool-r7-q5a/evidence/samples.jsonl#L5)
reappears as `C08.post-watchdog` with SHA-256
`931314f42c3bb10b7684051babf62f6e5119011f998fb783048fe6d289137489`.
It now produces 72 contradictions beginning at `release/inputs#0`
with `acquisition.state`. The individual controls isolate launches,
invented acquisition, results, cleanup, streams, effects, publication,
manifest entries and stray bytes. Green Make and stale retirement
are rejected first at the enclosing command. Without a verified
failed close the following non-launches are also unjustified.

The full parent control with a Sanitize watchdog still trying to
start Debug fails at `debug/inputs#0`. Recording non-launch for all
788 Debug obligations on the successor reaches `projection.unsupported`
at `sanitize/ctest#1`. Both verdicts remain incomplete. See
[the boundary](../applicability.md#evidence-boundary) for details.

### The green omission

[Before and after](omission.json) retain the exact saved-dispatch
lines, target rows, producer hashes and summaries. The qualified
repeated O2 success at the second base is absent from the reduced
plan, execution, manifest and XML. The submitted dispatch lines fall
from 64 to 63. Both summaries say `passed`. Both have 15,603 files.
The byte total falls by 67. Occurrences and terminals both fall
from 38,732 to 38,731.

The [reduced-producer audit](../mutations.py) independently checks
the surviving dependencies, command sequence, slices, terminal
counts, products, row and member hashes. The unchanged expectation
still yields one missing ID, `dev/native_executable#1057`. The first
rule is `plan.missing`. The 129 dependent differences consist of one
predecessor, 126 command positions and two slices. They are reported
separately from the missing occurrence.

## Measurements

[Per-command monitoring](resources.json) records status, arguments,
sample count and local Git reads separately from deterministic bytes.
Use [the exact commands](../replay.md#commands) with the printed run
roots substituted for the four aliases. All commands used one development
slot serially and zero heavy allocations. The sandbox denied network access.

| Command | Exit | Wall seconds | Combined RSS bound in bytes | Sampled scratch in bytes |
| --- | ---: | ---: | ---: | ---: |
| `focused` | 0 | 89.856 | 277118976 | 175230720 |
| `A` | 0 | 1300.7978 | 588693504 | 401978560 |
| `B` | 0 | 1318.4631 | 598917120 | 401380544 |
| `R` | 0 | 64.2348 | 463814656 | 202110048 |
| `K` | 0 | 360.5368 | 532660224 | 236474464 |
| `comparison` | 0 | 2.3387 | 120832000 | 66075200 |
| `valid` | 0 | 3.7696 | 124649472 | 67880480 |
| `invalid` | 1 | 3.3818 | 129990656 | 66190272 |
| `watchdog` | 1 | 3.6906 | 125599744 | 67527520 |

The last two exits are intentional. No measured run stopped on a limit.
The [monitoring caveats](../replay.md#resource-and-custody-boundary)
apply. No cost, headroom, host admission or service-time inference
follows from these samples.

### Q5a.2 development runs

The reviewed-head witness probe used the monitored verifier and its
fixture writer with an intact pass before each change. The first attempt
to reproduce the non-launch refusal removed products before the writer
constructed their manifest entries and stopped with a missing key. The
corrected probe supplied empty file lists for the blocked rows and
reproduced `acquisition.state` at `release/inputs#0`. The full-profile
definition check independently counted the same-stage consumers.
The enclosing sandbox initially rejected the nested sandbox profile.
All successful verifier launches used the macOS network denial profile.

The first `focused` invocation at `83c88773b67a8c6b8348531b43cc382a5d555496`
(tree `98f12a68e7d36584fabdfe3dcbf1c7324332955f`) stopped before tests.
A new private module named `applicability` shadowed the historical pilot
owner. The measured reader renamed it to `stage_conditions` and restarted
from fresh roots. The intervening failure earns no test credit.

Native builds, Make, CTest, formatting and lint targets, sanitizers,
observers, hosted qualification and integration were outside the
offline authorization. No CI definition changed.

[Development measurements](development.json) include the failed probes and the separate readback audit.

## Earlier checks and corrections

These checkpoints are superseded. They used the same interpreter and
`focused` and `exercise` invocations at their own clean commits.
Their populations and verdict bytes are different.

| Reader | Passed tests and controls | Exercise seconds | Combined RSS bound in bytes | Sampled scratch in bytes | Earlier verdict SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| `61defd2c19fab86af3e36b4ec1fffe34929b26c4` | 20 and 87 | 385.9215 | 519503872 | 325422784 | `7671c62fb554fd8c46297d0326a25fd7f28475da59679995e315d3267f75735b` |
| `33e09f640c50df112b021739f1a84bbc82e50531` | 24 and 100 | 843.7830 | 544178176 | 376996288 | `f4367214939b733798556bac0cdebf0f480e32b9f856296fd832f144f4260924` |

The reviewed reader at `555e0ce` passed 27 focused checks and 107
controls. Its earlier [verdict](https://github.com/RecastIR/forge/blob/bf649a99745becc64e1d773bcfe7d8e3ccbe6ad5/docs/research/tooling-architecture/tool-r7-q5a/evidence/verdict.json) did not
check the corrected command and table expectations.

Development checks exposed incorrect stream accounting, a type
ambiguity between booleans and numbers, and inconsistent watchdog XML.
Review then found gaps in the command inventory, execution numbering,
publication markers, lock and fixture ordering, workflow step IDs and
pilot control eligibility. The revised reader retains the earlier
requirements and [adds specific checks](../review.md#earlier-implementation-self-review).
Exploratory failures involving a missing scratch parent, incorrect
inspection fields and the `verify` module name collision supplied no
test credit. The measurements above use fresh interpreters.

## Reproduction and custody

The [checksum list](SHA256SUMS) covers every other file in this
directory. [Check it locally](../replay.md#check-the-published-subset).
The run indexes also cover the larger local outputs. Regenerate those from the checked-in source map,
immutable local Git objects and controlled inputs with the
[offline sequence](../replay.md). They include the full journals,
expected rows, observed sizes, original owner reports and
[handoff exports](../handoff.md). The published subset omits private
paths and duplicate bulk data. No historical original, production
receipt, claim or quarantine was edited.
