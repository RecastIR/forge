# Private offline receipt format v1

Use a trusted command-line profile. Reconstruct [the definitions](contract.md),
[supplement](supplement.md), [lift details](lift-detail.md),
[process revision](process-detail.md), [dependencies](precedence.md),
[pilot revision](pilot-detail.md), [Q5a.1 corrections](corrections.md)
and [Q5a.2 applicability](applicability.md)
first. The journal framing stays at v1. Older projections remain
reproducible at their original commits and cannot supply the new rows.
The submitted directory has no role in selecting Python modules,
source generation, expectations, control outcomes or policy. The input contract here applies only to these controlled
bundles. Production has no reader or writer for this format.

## Input

Supply an absolute path without symlinks. Python 3.12.16 runs in isolated
mode. Keep the root private and quiescent. The reader opens each component
relative to a held directory descriptor. It requires a regular file with a
single link, checks identity and size before and after reading it and
reconciles the directory again at the end. It never follows a path from
a receipt into a build, an earlier download or the checkout. It rejects
unexpected files, directories, alternate spellings, repeated or empty path
parts and missing files. This is a consistency check for a stable download.
It cannot protect a live tree against a concurrent writer.

* `witness`, `parent` and `jump` have one `receipts.zip` plus their
  required files. File obligations come from [the expansion](schedule.py),
  [companion commands](companions.py), [lift requests](lift_requests.py),
  [process publications](process_detail.py), [retention views](retained.py)
  and one JUnit document at each selected CTest occurrence. All
  descriptors use relative POSIX paths, exact lengths in bytes and
  lowercase 64-digit SHA-256. Paths and file sets are exact. Copies of
  the same bytes have distinct owners. A transient exception names
  the absent product in the expected request. Its acquisition and use
  still require producer testimony.
* The [journal](journal.py) is an ordinary single-disk ZIP with the
  exact five DEFLATE members below in the listed order, no comments,
  descriptors, encryption, extras, alternative names, gaps or ZIP64.
  Require matching local and central headers, version 2.0, Unix creator,
  mode 0600, the DOS epoch, full deflate consumption and CRC. No member
  is extracted to its named path. The archive limit is 32 MiB. Other
  files have a 4 MiB limit each and the aggregate read limit is 96 MiB
  per bundle. These are local format bounds only.
* JSON is canonical as in the freeze. One object per LF-terminated line.
  No duplicate keys, non-finite numbers, boolean substitutions for
  integers, partial lines, or ignored fields. Each JSONL member has at
  most 40,000 rows of at most 3 MiB each. The journal reader checks
  inflation against both the declared length and the following bounds.

| Member | Limit | Comparison |
| --- | ---: | --- |
| `context.json` | 1 MiB | Version, trusted profile, unknowns and exact lane map with producer, job, attempt, preset, suite, subject, revision and tree |
| `plan.jsonl` | 64 MiB | `id`, complete `identity`, and `request`. Reconcile membership before dependent differences. |
| `execution.jsonl` | 96 MiB | `id`, hash of lane facts, `actual` request list and exactly one entry in `terminals` |
| `manifest.jsonl` | 24 MiB | `id`, plan and execution SHA-256 over each canonical row without LF, and ordered `files` |
| `summary.json` | 1 MiB | Primary result, per-kind counts, occurrences, terminals, files, bytes, and hashes of the first four members including LFs |

The [reader](reader.py) treats the plan and execution orders as two
independent topological sorts. Each contains every ID exactly once. The
manifest is a keyed inventory. The definition order is canonical only for
hashing and export. Each fixture consumer must follow both the product
and completion of its producer, supply its own consumption evidence
and finish its own assertions. Physical requests bind argv, the owner's argument digest, the interpreter, cwd,
environment, input dependencies, deadline, reference, lane position and
parent slice. Verify cwd in the plan and physical execution independently.
The registered driver supplies the inherited directory. Explicit overrides
and absolute workspace operands follow the [source audit](corrections.md).
Logical operations have no physical request. A reference refusal can
forbid launch and still require a terminal.

[Delivery checks](delivery.md) use the committed CTest properties as
the source of lock membership. In the execution section, the interval
from `driver` through `complete` excludes a second user of the same
lock in that preset. Either order is valid. The process intervals in
JUnit must use the same order. Cross-preset and unlocked drivers
remain independent.

A terminal binds acquisition events, primary outcome and status, routed
streams, effects, retirement and publication. Each present stream has
exact hex bytes, length, digest and EOF. An absent stream is null.
The two local clock values are integer nanoseconds relative to a
simulated acquisition. Expected timeout needs the exact deadline and
a confirmed cleanup less than a second later. The driver watchdog
control also requires a failed test in XML, CTest exit 8, a failed
summary and the original cleanup exit. Each preset's build publication
precedes selection. The enclosed test result at `ctest#0` follows suite
completion. The physical command closes at `ctest#1` with the same
argv digest as the earlier request. Its primary and retirement statuses
must both be 2 for simulated Make failure or 8 for direct CTest failure,
and zero on success. Only that preset's driver watchdogs select this
failure rule. The standalone Xcode Release build keeps its own status.
Consumers must wait for the enclosing command to close. A fully
recorded driver timeout remains a semantic failure. Confirmation here only means
the simulated event sequence is present.

### Native prerequisite failure

Q5a.2 keeps receipt framing and verdict v1. The terminal now allows a
conditional disposition for a planned physical request. Its representation
uses the existing fields. For example, after the verified Dev watchdog,
`release/worker-1#1` keeps its original command in the plan, has an
empty `actual` list and the following single terminal.

```json
{"acquisition":["planned","not-started"],"effects":{"blocked_by":"dev/ctest#1"},"primary":{"outcome":"not-started","status":null},"publication":[],"retirement":null,"streams":null}
```

The [frozen rule](applicability.json) applies to logical rows too.
The reader derives the affected IDs after validating the enclosing
primary and retirement. It requires the original plan, one execution
row per ID and an empty, correctly linked file list per blocked ID.
It checks for forbidden bytes even without descriptors. Reference
products stay mandatory. Owner results omit blocked stages and the
outcome histogram counts their terminals as `not-started`.
Summary and XML must independently reconcile before completeness.
An out-of-projection watchdog yields `projection.unsupported` with
its reason after execution checks, without granting downstream credit.

### Owner readback

The [owner adapters](owners.py) operate on private copies made from
verified bytes. The [XML checks](junit.py) require a closed, bounded
UTF-8 subset with exact membership, streams, attributes and serialization.
No DTD, processing instruction or arbitrary XML extension is supported.
Neither stream may bypass the 1 MiB CTest bound. Simulated durations
are fixed. Process and lift markers go back to the inventory readers.
The service and saved-dispatch readers consume the physical XML.
Coverage receives the submitted result and separate coverage fields,
reopened products and streams, reference observations and retirement
receipts. Recheck the five report roles using the pinned associations
and original evaluation rules. [The gate checks](gate_checks.py)
join the ordinary and managed inputs to their replays and rehash every
retained package against its owner list.

[The pilot reader](pilot_checks.py) uses the two separate v3 target
receipts, shared inputs, control and independent Windows receipt.
The original qualification entry point reads previously checked private
copies with relative paths. Its historical lookup adapter answers only
the queries verified against local Git objects during hydration. It
cannot read any producer paths. The selected target is the immutable
application subject. The reader checkout is a distinct commit. Restore
module bindings, argv, stdout and working directory on every exit.
Require exits 0 and 2, no contract or validation errors, exact ownership,
unchanged recorded source objects, the complete control truth table and
agreement with the submitted seven-case projections. Retain the full
canonical owner JSON for both decisions. The prior evaluator units are
separate required artifacts and confer no pilot credit.

The [process adapter](process_checks.py) reopens both owner publications.
Require 36 ordinary records and their manifest marker in JUnit. Its
original path is an assertion only. The digest comes from the retained
manifest, and the managed marker uses the actual memory receipt. Compare
all separate method summary files against the pinned inventories. Reuse
the v3 directory reader and replay every event sequence, unique invocation,
scenario-specific return, selected module, input, effect and REP boundary.
Bind corresponding raw and traced products and separate streams.

For managed evidence use the original producer schema, input preparation,
command, group, variant and independent reference readers. Check compiler
and runtime tree identities at both subjects before leaving local Git.
Reuse the parent's unchanged process source bytes after checking the
whole non-documentation delta. Require common tool products across the
two groups. The host inventory and current-checkout applicability wrappers
require a real producer. They are outside this experiment. Embedded
reference eligibility and platform labels are inputs to the simulated
owner tests only.

The [lift adapter](lift_checks.py) binds each inventory token once and
passes the checked field views to the original Python transfer observer.
Only its two external command interfaces receive simulated responses.
Match their requests, options, outputs, order and exact consumption.
Remap the verified logical image, source and preset helper paths into
isolated storage. A regular non-executable layout marker selects the
preset helper location. The observer cannot invoke that marker. Restore
the two modules' subprocess references on both success and refusal.
These controlled decisions establish no live PE or disassembler evidence.

## History

The separate `history` profile supplies `history.json` and selected
raw samples. The record map contains the exact [frozen roles](historical.json)
plus `sample`, either null or the descriptor of `ROLE.json`. Seal the
canonical map without an LF under `sha256` in the version 1 envelope.
[Historical verification](historical.py) binds every source digest,
reopens retained Git material and invokes the applicable original readers
or the disclosed partial reconstruction. A sample cannot override the
original, select its own parser or replace a failed run. No field from
a later generation fills an earlier gap.

## Results

The last stdout line of `check` is the canonical profile verdict. An
invalid submission exits 1. A complete recorded watchdog failure also
exits 1. A correctly preserved historical failure is a valid history
submission and exits 0 with `semantic=failed`, `completeness=incomplete`
and `settlement=UNCONFIRMED`. Interpret `accepted` as admission to
this offline record only. A source mismatch, resource stop or failed
test assertion terminates the run without certifying its results.

`discrepancies` gives the first violated rule and occurrence at each
detected conflict, with small values or content hashes. Missing IDs and
duplicates have priority over secondary field differences in that
section. Invalid framing, order, or a failed stage stops dependent
interpretation. No attempt is made to infer facts from later untrusted
sections. An invalid submission keeps settlement unknown, evaluation
unassessed and completeness incomplete. All profiles deny qualification
and claim clearance. Capacity is always unassessed.

`records/PROFILE/` has `index.json`, `scope.json`, `expected.jsonl.gz`,
`observed.zip`, `file-sizes.json` and `handoff.jsonl.gz` after successful
synthetic readback. The first decompressed expectation line is the
context. Each subsequent line is the complete obligation. SHA-256 of
the decompressed stream must equal its frozen commitment. The observed
ZIP preserves the submitted journal exactly. For each full subject the
same output directory has the two owner reports `cpu3c-independent.json` and `cpu3c-failure-control.json`.
Full product bytes remain under the relocated bundle. The run-level
`index.json` seals the output files, including `records/verdict.json` and any exercised controls.
Machine versions, paths and measured resource samples are outside the
canonical verdict. Keep partial roots for diagnosis on a stop.
