# Q5a offline evidence

**Q5a.1 implementation self-review.** The [independent findings and
corrections](../corrections.md) apply to the [earlier
publication](https://github.com/RecastIR/forge/tree/bf649a99745becc64e1d773bcfe7d8e3ccbe6ad5/docs/research/tooling-architecture/tool-r7-q5a/evidence).
The current results await independent re-review. The two complete exercises and the
relocated replay agree byte for byte on the applicable outputs.
The parent and successor are simulations. The preserved historical
result is **failed, incomplete, UNCONFIRMED**. Every profile denies
qualification and claim clearance. Capacity is unassessed.

[Run the commands](../replay.md) · [Check the source identities](../contract.md#trust-roots) · [Review coverage](../coverage.md) · [Check the files](SHA256SUMS)

## What establishes the result

* [Environment](environment.json) identifies the clean reader
  `8c20446d27edadbd42f747de6a2b7ee90a117ee8` and tree
  `9c9dc012ab35ca9373c33ac45d9b0b30f9e779cc`. It pins Python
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
  `cd43094c29b7d623dbfaa2722704d660d7c4af5f337d0600dcceec05eda7964c`
  (`43448` bytes). Each synthetic profile's `expectation` hashes
  the **decompressed** context and ordered expansion.
* [Comparison](comparison.json) covers all 30 files in each
  [exercise](index.json) and all 27 files in the independent
  [replay](replay-index.json). Its fourth index is the
  [relocated C12 recheck](recheck-index.json), including
  [the 33 repeated control records](recheck-controls.jsonl).
  The original path was absent during readback. The recheck made
  and verified private copies before mutation.
* [32 focused tests](focused.json) cover framing, limits, offline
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
[order](../precedence.json), [pilot](../pilot-detail.json) and
[Q5a.1](../corrections.json) controls. All 115 matched per exercise,
including 79 on the witness, 28 on the parent, two on the successor and six on
history. The repeat and recheck earn no additional case credit.

| Group | Matched | What the reader distinguished |
| --- | ---: | --- |
| C08 | 21 | Trap and status, control fault, broken pipe, merged or separate routing, EOF, timeout retirement, cleanup, enclosing command status and retirement, sentinels and forbidden effects |
| C10 | 31 | Joint omission, duplicate at constant count, ordinal, order, skip, setup and teardown, branch, terminal, selection, fixture and command completion, lock and consumer dependencies, partial XML |
| C11 | 24 | Revision, tree, run, attempt, producer, interpreter, command, cwd, environment, fixture, reference, variant, executable, parent and equal bytes from a different occurrence |
| C12 | 33 | Product swap, damaged slot 41, missing IR, nested results, traces, shared configuration, digest syntax, keys, aliases, archive end, generation, gate and control credit |
| C14 | 6 | Relabelling, mixed trial and BUILD generations, later success, erased timeout and successor publication substituted for subject |

[32 raw excerpts](samples.jsonl) preserve selected intact and changed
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
reconciliation. The new C12 case reopens the corrupted module and
detects the change to slot 41 at its owner after relocation.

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
| `focused` | 0 | 55.3916 | 269942784 | 155804224 |
| `A` | 0 | 1286.1829 | 556646400 | 391115424 |
| `B` | 0 | 1271.8615 | 546619392 | 391168384 |
| `R` | 0 | 63.8321 | 467042304 | 201831296 |
| `K` | 0 | 362.5404 | 541179904 | 236445792 |
| `comparison` | 0 | 2.5949 | 118767616 | 66075200 |
| `valid` | 0 | 4.0429 | 127107072 | 67880480 |
| `invalid` | 1 | 3.5301 | 125714432 | 66190272 |

The last refusal is intentional. No measured run stopped on a limit.
The [monitoring caveats](../replay.md#resource-and-custody-boundary)
apply. No cost, headroom, host admission or service-time inference
follows from these samples.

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
